/*
 * car_counter.c — Rôle A, comptage des véhicules par approche (version simple, plan section 7.1)
 *
 * Runs on the Raspberry Pi 4 under QNX 8.0 with the Camera Module 3 (sensor unit 3).
 * Based on QNX's camera_example1_callback (Apache 2.0).
 *
 * Method (no machine learning):
 *   1. Take the luma (Y) plane of each camera frame and shrink it to a small grid.
 *   2. Learn a background image from the first frames, with the intersection EMPTY.
 *      The background is then frozen, so cars waiting at a red light are not absorbed.
 *   3. Pixels that differ from the background by more than a threshold are "foreground".
 *   4. In each of the 4 approach zones, count connected blobs of foreground pixels
 *      that are big enough to be a car, and report how much of the zone is occupied.
 *
 * Output, twice per second:
 *   - one line on the console
 *   - one UDP datagram to 127.0.0.1:<port> (default 6000) so the Python decision
 *     logic on the Pi can read the counts, as a small JSON object:
 *     {"t":12.50,"counts":{"N":2,"E":0,"S":1,"W":3},"occ":{"N":0.21,...},"ready":true}
 *
 * Usage:
 *   car_counter [-u unit] [-z zones.txt] [-p port] [-T threshold] [-a min_area]
 *               [-s snapshot.bmp] [-m mask.bmp]
 *   -s  save one camera frame as a grayscale BMP and exit (to draw the zones)
 *   -m  after learning, save the foreground mask as BMP every second (debugging)
 *
 * Build on the Pi (self-hosted):   clang car_counter.c -o car_counter -lcamapi -lsocket
 * Cross-build on the laptop:       qcc -Vgcc_ntoaarch64le car_counter.c -o car_counter -lcamapi -lsocket
 */

#include <errno.h>
#include <limits.h>
#include <math.h>
#include <pthread.h>
#include <signal.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

#ifndef CC_TEST
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <camera/camera_api.h>
#endif

/* ---------- Settings ---------- */

#define GRID_W        160   /* width of the small working image  */
#define GRID_H         90   /* height of the small working image (16:9) */
#define LEARN_FRAMES   30   /* frames averaged to learn the empty background */
#define NUM_ZONES       4
#define REPORT_MS     500   /* how often counts are reported */

static const char* ZONE_NAMES[NUM_ZONES] = { "N", "E", "S", "W" };

typedef struct {
    float x[4], y[4];   /* 4 corners in order (around the shape), as fractions of the image (0..1) */
} zone_t;

#define RECT(x0, y0, x1, y1) { { x0, x1, x1, x0 }, { y0, y0, y1, y1 } }
/* Default zones: a simple cross. Replace them with zones.txt once you have a snapshot. */
static zone_t g_zones[NUM_ZONES] = {
    RECT(0.40f, 0.00f, 0.60f, 0.40f),   /* N: top    */
    RECT(0.60f, 0.40f, 1.00f, 0.60f),   /* E: right  */
    RECT(0.40f, 0.60f, 0.60f, 1.00f),   /* S: bottom */
    RECT(0.00f, 0.40f, 0.40f, 0.60f),   /* W: left   */
};

/* Which grid cells belong to each zone, filled by build_zone_masks(). */
static uint8_t g_inzone[NUM_ZONES][GRID_W * GRID_H];

/* Point-in-polygon (ray casting) for a 4-corner zone. Works for tilted camera views. */
static int point_in_zone(const zone_t* z, float px, float py)
{
    int inside = 0;
    for (int i = 0, j = 3; i < 4; j = i++) {
        if (((z->y[i] > py) != (z->y[j] > py)) &&
            (px < (z->x[j] - z->x[i]) * (py - z->y[i]) / (z->y[j] - z->y[i]) + z->x[i]))
            inside = !inside;
    }
    return inside;
}

static void build_zone_masks(void)
{
    for (int z = 0; z < NUM_ZONES; z++)
        for (int y = 0; y < GRID_H; y++)
            for (int x = 0; x < GRID_W; x++)
                g_inzone[z][y * GRID_W + x] = (uint8_t)point_in_zone(
                    &g_zones[z], (x + 0.5f) / GRID_W, (y + 0.5f) / GRID_H);
}

static int g_threshold = 30;   /* luma difference (0..255) that counts as "changed" */
static int g_min_area  = 12;
static int g_dilate    = 1;    /* grow blobs by this many grid cells so pieces of one car join (-d) */   /* minimum blob size, in grid pixels, to count as a car */

/* ---------- Shared state (camera callback thread <-> main thread) ---------- */

typedef struct {
    int   counts[NUM_ZONES];
    float occ[NUM_ZONES];
    bool  ready;               /* background learned */
    unsigned long frames;
    int   emerg_zone;          /* zone with a flashing light (0..3), or -1 */
    int   emerg_conf;          /* 0..100 */
    int   bright[NUM_ZONES];   /* very bright pixels per zone in the last frame (for tuning, -L) */
} result_t;

static pthread_mutex_t g_lock = PTHREAD_MUTEX_INITIALIZER;
static result_t g_result;
static volatile sig_atomic_t g_stop = 0;

static float   g_bg_sum[GRID_W * GRID_H];
static uint8_t g_bg[GRID_W * GRID_H];
static int     g_learned = 0;
static uint8_t g_mask_copy[GRID_W * GRID_H];   /* last mask, for -m */

static const char* g_snapshot_path = NULL;
static volatile sig_atomic_t g_snapshot_done = 0;

/* ---------- Image helpers ---------- */

/* Shrink a luma plane to GRID_W x GRID_H by averaging blocks of pixels. */
static void downsample_luma(const uint8_t* y_plane, uint32_t width, uint32_t height,
                            uint32_t stride, uint8_t* out)
{
    for (int gy = 0; gy < GRID_H; gy++) {
        uint32_t y0 = (uint32_t)((uint64_t)gy * height / GRID_H);
        uint32_t y1 = (uint32_t)((uint64_t)(gy + 1) * height / GRID_H);
        if (y1 <= y0) y1 = y0 + 1;
        for (int gx = 0; gx < GRID_W; gx++) {
            uint32_t x0 = (uint32_t)((uint64_t)gx * width / GRID_W);
            uint32_t x1 = (uint32_t)((uint64_t)(gx + 1) * width / GRID_W);
            if (x1 <= x0) x1 = x0 + 1;
            /* sample a 2x2 set of points inside the block: cheap and good enough */
            uint32_t xa = x0, xb = (x0 + x1) / 2, ya = y0, yb = (y0 + y1) / 2;
            unsigned sum = y_plane[ya * stride + xa] + y_plane[ya * stride + xb]
                         + y_plane[yb * stride + xa] + y_plane[yb * stride + xb];
            out[gy * GRID_W + gx] = (uint8_t)(sum / 4u);
        }
    }
}

/* Write an 8-bit grayscale image as a BMP file (opens in Windows Photos/Paint). */
static int write_gray_bmp(const char* path, const uint8_t* img, int w, int h, int stride)
{
    FILE* f = fopen(path, "wb");
    if (f == NULL) return -1;
    int row = (w + 3) & ~3;
    uint32_t data_size = (uint32_t)(row * h);
    uint32_t offset = 14 + 40 + 256 * 4;
    uint32_t file_size = offset + data_size;
    uint8_t hdr[54] = { 'B', 'M' };
    #define PUT32(p, v) do { (p)[0]=(uint8_t)(v); (p)[1]=(uint8_t)((v)>>8); (p)[2]=(uint8_t)((v)>>16); (p)[3]=(uint8_t)((v)>>24); } while (0)
    PUT32(hdr + 2, file_size);
    PUT32(hdr + 10, offset);
    PUT32(hdr + 14, 40u);
    PUT32(hdr + 18, (uint32_t)w);
    PUT32(hdr + 22, (uint32_t)h);
    hdr[26] = 1;            /* planes */
    hdr[28] = 8;            /* bits per pixel */
    PUT32(hdr + 34, data_size);
    PUT32(hdr + 46, 256u);  /* colours used */
    #undef PUT32
    fwrite(hdr, 1, sizeof(hdr), f);
    for (int i = 0; i < 256; i++) {
        uint8_t c[4] = { (uint8_t)i, (uint8_t)i, (uint8_t)i, 0 };
        fwrite(c, 1, 4, f);
    }
    uint8_t pad[3] = { 0, 0, 0 };
    for (int y = h - 1; y >= 0; y--) {          /* BMP rows go bottom-up */
        fwrite(img + (size_t)y * stride, 1, (size_t)w, f);
        fwrite(pad, 1, (size_t)(row - w), f);
    }
    fclose(f);
    return 0;
}

/* ---------- Counting ---------- */

/* Count blobs of foreground pixels inside one zone (4-connected flood fill). */
static int count_blobs_in_zone(const uint8_t* mask, int zi, float* occupancy)
{
    static uint8_t visited[GRID_W * GRID_H];
    static int stack[GRID_W * GRID_H];
    const uint8_t* in = g_inzone[zi];

    memset(visited, 0, sizeof(visited));
    int blobs = 0, fg = 0, total = 0;

    for (int idx = 0; idx < GRID_W * GRID_H; idx++) {
        if (!in[idx]) continue;
        total++;
        if (!mask[idx]) continue;
        fg++;
        if (visited[idx]) continue;
        {
            /* flood fill this blob, staying inside the zone */
            int sp = 0, area = 0;
            stack[sp++] = idx;
            visited[idx] = 1;
            while (sp > 0) {
                int p = stack[--sp];
                area++;
                int px = p % GRID_W, py = p / GRID_W;
                const int nx[4] = { px - 1, px + 1, px, px };
                const int ny[4] = { py, py, py - 1, py + 1 };
                for (int k = 0; k < 4; k++) {
                    if (nx[k] < 0 || nx[k] >= GRID_W || ny[k] < 0 || ny[k] >= GRID_H) continue;
                    int q = ny[k] * GRID_W + nx[k];
                    if (in[q] && mask[q] && !visited[q]) {
                        visited[q] = 1;
                        stack[sp++] = q;
                    }
                }
            }
            if (area >= g_min_area) blobs++;
        }
    }
    *occupancy = total ? (float)fg / (float)total : 0.0f;
    return blobs;
}

/* Process one small luma image: learn background, or compute counts. */
static void process_grid(const uint8_t* grid)
{
    if (g_learned < LEARN_FRAMES) {
        for (int i = 0; i < GRID_W * GRID_H; i++) g_bg_sum[i] += grid[i];
        g_learned++;
        if (g_learned == LEARN_FRAMES) {
            for (int i = 0; i < GRID_W * GRID_H; i++)
                g_bg[i] = (uint8_t)(g_bg_sum[i] / LEARN_FRAMES + 0.5f);
        }
        pthread_mutex_lock(&g_lock);
        g_result.ready = (g_learned == LEARN_FRAMES);
        g_result.frames++;
        pthread_mutex_unlock(&g_lock);
        return;
    }

    static uint8_t mask[GRID_W * GRID_H];
    for (int i = 0; i < GRID_W * GRID_H; i++) {
        int d = (int)grid[i] - (int)g_bg[i];
        mask[i] = (uint8_t)((d > g_threshold || d < -g_threshold) ? 1 : 0);
    }

    /* Light clean-up: drop isolated pixels (noise) */
    static uint8_t clean[GRID_W * GRID_H];
    for (int y = 0; y < GRID_H; y++) {
        for (int x = 0; x < GRID_W; x++) {
            int i = y * GRID_W + x, n = 0;
            if (!mask[i]) { clean[i] = 0; continue; }
            if (x > 0 && mask[i - 1]) n++;
            if (x < GRID_W - 1 && mask[i + 1]) n++;
            if (y > 0 && mask[i - GRID_W]) n++;
            if (y < GRID_H - 1 && mask[i + GRID_W]) n++;
            clean[i] = (uint8_t)(n >= 1);
        }
    }

    /* Join the pieces of one car (windows, stripes and reflections can split it):
       grow every blob by g_dilate cells. Two cars must then be about 2 cells apart to count as two. */
    static uint8_t grown[GRID_W * GRID_H];
    static uint8_t tmp[GRID_W * GRID_H];
    memcpy(grown, clean, sizeof(grown));
    for (int it = 0; it < g_dilate; it++) {
        memcpy(tmp, grown, sizeof(tmp));
        for (int y = 0; y < GRID_H; y++) {
            for (int x = 0; x < GRID_W; x++) {
                int i = y * GRID_W + x;
                if (tmp[i]) continue;
                for (int dy = -1; dy <= 1 && !grown[i]; dy++)
                    for (int dx = -1; dx <= 1; dx++) {
                        int xx = x + dx, yy = y + dy;
                        if (xx < 0 || yy < 0 || xx >= GRID_W || yy >= GRID_H) continue;
                        if (tmp[yy * GRID_W + xx]) { grown[i] = 1; break; }
                    }
            }
        }
    }

    result_t r;
    for (int z = 0; z < NUM_ZONES; z++)
        r.counts[z] = count_blobs_in_zone(grown, z, &r.occ[z]);

    pthread_mutex_lock(&g_lock);
    memcpy(g_result.counts, r.counts, sizeof(r.counts));
    memcpy(g_result.occ, r.occ, sizeof(r.occ));
    g_result.ready = true;
    g_result.frames++;
    for (int i = 0; i < GRID_W * GRID_H; i++) g_mask_copy[i] = (uint8_t)(grown[i] ? 255 : 0);
    pthread_mutex_unlock(&g_lock);
}

/* ---------- Flashing light (emergency vehicle) ----------
 * Simple rule, no learning (plan section 7.1): in each zone, count the very bright pixels
 * (the beacon LED saturates the sensor) in every frame. A beacon makes that count go up and
 * down again and again; a parked white car or a lamp gives a steady count.
 * A zone is flagged when, over the last g_blink_win seconds, its count swings by at least
 * g_blink_delta pixels and rises at least g_blink_edges times. */
static int    g_blink_y     = 245;   /* luma at or above which a pixel is "very bright" (-Y) */
static int    g_blink_delta = 30;    /* minimum swing of the count, in sampled pixels (-D) */
static int    g_blink_edges = 3;     /* minimum number of rises within the window */
static double g_blink_win   = 3.0;   /* seconds */

#define BLINK_HIST 256
typedef struct { double t[BLINK_HIST]; int v[BLINK_HIST]; int head, n; } blink_hist_t;
static blink_hist_t g_blink[NUM_ZONES];

/* Count very bright pixels per zone (every 2nd pixel and row) and update the detector.
 * Returns the zone with a flashing light (or -1) and its confidence through the pointers. */
static void blink_update(const uint8_t* y_plane, uint32_t w, uint32_t h, uint32_t stride,
                         double t, int bright[NUM_ZONES], int* zone_out, int* conf_out)
{
    for (int z = 0; z < NUM_ZONES; z++) bright[z] = 0;
    for (uint32_t yy = 0; yy < h; yy += 2) {
        const uint8_t* line = y_plane + (size_t)yy * stride;
        int gy = (int)(yy * GRID_H / h);
        for (uint32_t xx = 0; xx < w; xx += 2) {
            if (line[xx] < g_blink_y) continue;
            int cell = gy * GRID_W + (int)(xx * GRID_W / w);
            for (int z = 0; z < NUM_ZONES; z++)
                if (g_inzone[z][cell]) { bright[z]++; break; }
        }
    }

    int best_zone = -1, best_edges = 0;
    for (int z = 0; z < NUM_ZONES; z++) {
        blink_hist_t* hz = &g_blink[z];
        hz->t[hz->head] = t;
        hz->v[hz->head] = bright[z];
        hz->head = (hz->head + 1) % BLINK_HIST;
        if (hz->n < BLINK_HIST) hz->n++;

        /* oldest to newest, inside the window */
        int lo = INT_MAX, hi = INT_MIN, count = 0;
        int idx0 = (hz->head - hz->n + BLINK_HIST) % BLINK_HIST;
        for (int k = 0; k < hz->n; k++) {
            int i = (idx0 + k) % BLINK_HIST;
            if (t - hz->t[i] > g_blink_win) continue;
            if (hz->v[i] < lo) lo = hz->v[i];
            if (hz->v[i] > hi) hi = hz->v[i];
            count++;
        }
        if (count < 6 || hi - lo < g_blink_delta) continue;

        /* count rises with hysteresis around the middle, so noise does not count */
        int mid = (hi + lo) / 2, band = (hi - lo) / 6;
        int state = 0, edges = 0;                 /* 0 unknown, -1 low, +1 high */
        for (int k = 0; k < hz->n; k++) {
            int i = (idx0 + k) % BLINK_HIST;
            if (t - hz->t[i] > g_blink_win) continue;
            int v = hz->v[i];
            if (v >= mid + band) { if (state == -1) edges++; state = 1; }
            else if (v <= mid - band) state = -1;
        }
        if (edges >= g_blink_edges && edges > best_edges) { best_edges = edges; best_zone = z; }
    }
    *zone_out = best_zone;
    *conf_out = best_zone < 0 ? 0 : (40 + 15 * best_edges > 100 ? 100 : 40 + 15 * best_edges);
}

/* ---------- Zones file ---------- */

/* zones.txt: one line per approach, fractions of the image (0..1). Two formats:
 *   rectangle:  N x0 y0 x1 y1
 *   4 corners:  N x1 y1 x2 y2 x3 y3 x4 y4   (corners in order around the shape; for tilted views)
 * Lines starting with # are comments. */
static int load_zones(const char* path)
{
    FILE* f = fopen(path, "r");
    if (f == NULL) { perror(path); return -1; }
    char line[256], name[8];
    float v[8];
    int loaded = 0;
    while (fgets(line, sizeof(line), f) != NULL) {
        if (line[0] == '#') continue;
        int n = sscanf(line, "%7s %f %f %f %f %f %f %f %f", name,
                       &v[0], &v[1], &v[2], &v[3], &v[4], &v[5], &v[6], &v[7]);
        zone_t zz;
        if (n == 9) {
            for (int i = 0; i < 4; i++) { zz.x[i] = v[2 * i]; zz.y[i] = v[2 * i + 1]; }
        } else if (n == 5) {
            zone_t r = RECT(v[0], v[1], v[2], v[3]);
            zz = r;
        } else {
            continue;
        }
        for (int z = 0; z < NUM_ZONES; z++) {
            if (strcmp(name, ZONE_NAMES[z]) == 0) {
                g_zones[z] = zz;
                loaded++;
            }
        }
    }
    fclose(f);
    printf("Loaded %d zone(s) from %s\n", loaded, path);
    return loaded == NUM_ZONES ? 0 : -1;
}

#ifndef CC_TEST
/* ---------- Camera ---------- */

static double now_s(void);

static void on_frame(camera_handle_t handle, camera_buffer_t* buffer, void* arg)
{
    (void)handle;
    (void)arg;
    static uint8_t grid[GRID_W * GRID_H];

    if (buffer->frametype != CAMERA_FRAMETYPE_NV12) {
        static bool warned = false;
        if (!warned) {
            printf("Frame type %d not supported (need NV12)\n", (int)buffer->frametype);
            warned = true;
        }
        return;
    }
    uint32_t w = buffer->framedesc.nv12.width;
    uint32_t h = buffer->framedesc.nv12.height;
    uint32_t stride = buffer->framedesc.nv12.stride;

    static int frames_seen = 0;
    frames_seen++;

    /* Mean brightness, sampled like QNX's camera_example1 (every 8th pixel). */
    double sum = 0.0;
    uint32_t n = 0;
    for (uint32_t y = 0; y < h; y += 8) {
        const uint8_t* line = buffer->framebuf + (size_t)y * stride;
        for (uint32_t x = 0; x < w; x += 8) { sum += line[x]; n++; }
    }
    double mean = n ? sum / n : 0.0;

    if (g_snapshot_path != NULL) {
        if (g_snapshot_done) return;
        if (frames_seen % 10 == 0)
            printf("frame %d: %ux%u stride %u, mean brightness %.1f\n", frames_seen, w, h, stride, mean);
        /* Wait for auto-exposure: at least 60 frames AND a non-black image (give up at 150). */
        if (frames_seen < 60 || (mean < 5.0 && frames_seen < 150)) return;
        if (mean < 5.0) printf("Warning: image still dark (mean %.1f)\n", mean);
        /* Copy the luma plane first, so the camera can't reuse the buffer while we write. */
        uint8_t* copy = malloc((size_t)w * h);
        if (copy == NULL) { printf("Out of memory\n"); g_snapshot_done = 1; return; }
        for (uint32_t y = 0; y < h; y++)
            memcpy(copy + (size_t)y * w, buffer->framebuf + (size_t)y * stride, w);
        if (write_gray_bmp(g_snapshot_path, copy, (int)w, (int)h, (int)w) == 0)
            printf("Saved %ux%u snapshot to %s (frame %d, mean brightness %.1f)\n",
                   w, h, g_snapshot_path, frames_seen, mean);
        else
            printf("Could not write %s\n", g_snapshot_path);
        free(copy);
        g_snapshot_done = 1;
        return;
    }
    if (frames_seen < 60) return;   /* let auto-exposure settle before learning the background */

    downsample_luma(buffer->framebuf, w, h, stride, grid);
    process_grid(grid);

    int bright[NUM_ZONES], ez, ec;
    blink_update(buffer->framebuf, w, h, stride, now_s(), bright, &ez, &ec);
    pthread_mutex_lock(&g_lock);
    g_result.emerg_zone = ez;
    g_result.emerg_conf = ec;
    memcpy(g_result.bright, bright, sizeof(bright));
    pthread_mutex_unlock(&g_lock);
}

static void on_signal(int sig)
{
    (void)sig;
    g_stop = 1;
}

static double now_s(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec + (double)ts.tv_nsec / 1e9;
}

int main(int argc, char* argv[])
{
    int opt, port = 6000;
    camera_unit_t unit = (camera_unit_t)3;
    const char* zones_path = NULL;
    bool show_bright = false;
    const char* mask_path = NULL;

    while ((opt = getopt(argc, argv, "u:z:p:T:a:d:s:m:Y:D:L")) != -1) {
        switch (opt) {
        case 'u': unit = (camera_unit_t)atoi(optarg); break;
        case 'z': zones_path = optarg; break;
        case 'p': port = atoi(optarg); break;
        case 'T': g_threshold = atoi(optarg); break;
        case 'a': g_min_area = atoi(optarg); break;
        case 'd': g_dilate = atoi(optarg); break;
        case 'Y': g_blink_y = atoi(optarg); break;
        case 'D': g_blink_delta = atoi(optarg); break;
        case 'L': show_bright = true; break;
        case 's': g_snapshot_path = optarg; break;
        case 'm': mask_path = optarg; break;
        default:
            fprintf(stderr, "usage: %s [-u unit] [-z zones.txt] [-p port] [-T thr] [-a area] [-d grow] [-Y bright] [-D swing] [-L] [-s snap.bmp] [-m mask.bmp]\n", argv[0]);
            return EXIT_FAILURE;
        }
    }
    if (zones_path != NULL && load_zones(zones_path) != 0) {
        fprintf(stderr, "zones file must define N, E, S and W\n");
        return EXIT_FAILURE;
    }
    build_zone_masks();
    g_result.emerg_zone = -1;

    signal(SIGINT, on_signal);
    signal(SIGTERM, on_signal);

    int sock = socket(AF_INET, SOCK_DGRAM, 0);
    struct sockaddr_in dst;
    memset(&dst, 0, sizeof(dst));
    dst.sin_family = AF_INET;
    dst.sin_port = htons((uint16_t)port);
    dst.sin_addr.s_addr = htonl(INADDR_LOOPBACK);

    camera_handle_t handle = CAMERA_HANDLE_INVALID;
    int err = camera_open(unit, (CAMERA_MODE_RO | CAMERA_MODE_PWRITE), &handle);
    if (err != CAMERA_EOK || handle == CAMERA_HANDLE_INVALID) {
        printf("Failed to open camera unit %d: err = %d\n", (int)unit, err);
        return EXIT_FAILURE;
    }
    /* Use the camera's configured format (NV12 on the Pi 4), like QNX's camera_example1. */

    err = camera_start_viewfinder(handle, on_frame, NULL, NULL);
    if (err != CAMERA_EOK) {
        printf("Failed to start camera unit %d: err = %d\n", (int)unit, err);
        camera_close(handle);
        return EXIT_FAILURE;
    }

    if (g_snapshot_path != NULL) {
        for (int i = 0; i < 300 && !g_snapshot_done && !g_stop; i++) usleep(50000);
    } else {
        printf("Learning the empty background (%d frames): keep the intersection EMPTY...\n", LEARN_FRAMES);
        printf("Sending counts to UDP 127.0.0.1:%d. Ctrl+C to stop.\n", port);
        double t0 = now_s(), last_mask = 0.0;
        bool was_ready = false;
        while (!g_stop) {
            usleep(REPORT_MS * 1000);
            result_t r;
            pthread_mutex_lock(&g_lock);
            r = g_result;
            pthread_mutex_unlock(&g_lock);
            double t = now_s() - t0;

            if (r.ready && !was_ready) {
                printf("Background learned. You can place the cars now.\n");
                was_ready = true;
            }
            const char* ez = r.emerg_zone >= 0 ? ZONE_NAMES[r.emerg_zone] : "-";
            char msg[320];
            int n = snprintf(msg, sizeof(msg),
                "{\"t\":%.2f,\"counts\":{\"N\":%d,\"E\":%d,\"S\":%d,\"W\":%d},"
                "\"occ\":{\"N\":%.2f,\"E\":%.2f,\"S\":%.2f,\"W\":%.2f},"
                "\"emergency\":{\"zone\":\"%s\",\"conf\":%d},\"ready\":%s}",
                t, r.counts[0], r.counts[1], r.counts[2], r.counts[3],
                r.occ[0], r.occ[1], r.occ[2], r.occ[3], ez, r.emerg_conf, r.ready ? "true" : "false");
            if (sock >= 0 && n > 0)
                (void)sendto(sock, msg, (size_t)n, 0, (struct sockaddr*)&dst, sizeof(dst));
            static int last_ez = -2;
            if (r.ready && r.emerg_zone != last_ez) {          /* one line when the beacon appears/goes */
                if (r.emerg_zone >= 0)
                    printf("\n%7.1fs  ** FLASHING LIGHT on %s (confidence %d) **\n", t, ez, r.emerg_conf);
                else if (last_ez >= 0)
                    printf("\n%7.1fs  flashing light gone\n", t);
                last_ez = r.emerg_zone;
            }
            printf("\r%7.1fs  N=%d E=%d S=%d W=%d   occ %.2f %.2f %.2f %.2f   frames %lu   ",
                   t, r.counts[0], r.counts[1], r.counts[2], r.counts[3],
                   r.occ[0], r.occ[1], r.occ[2], r.occ[3], r.frames);
            if (show_bright)
                printf("bright N=%d E=%d S=%d W=%d   ", r.bright[0], r.bright[1], r.bright[2], r.bright[3]);
            fflush(stdout);

            if (mask_path != NULL && r.ready && t - last_mask >= 1.0) {
                static uint8_t copy[GRID_W * GRID_H];
                pthread_mutex_lock(&g_lock);
                memcpy(copy, g_mask_copy, sizeof(copy));
                pthread_mutex_unlock(&g_lock);
                (void)write_gray_bmp(mask_path, copy, GRID_W, GRID_H, GRID_W);
                last_mask = t;
            }
        }
        printf("\n");
    }

    camera_stop_viewfinder(handle);
    camera_close(handle);
    if (sock >= 0) close(sock);
    return EXIT_SUCCESS;
}

#else  /* CC_TEST: desktop self-test with synthetic frames, no camera needed */

static void draw_rect(uint8_t* img, int w, int x0, int y0, int x1, int y1, uint8_t v)
{
    for (int y = y0; y < y1; y++)
        for (int x = x0; x < x1; x++)
            img[y * w + x] = v;
}

int main(void)
{
    const int W = 1280, H = 720;
    uint8_t* frame = malloc((size_t)W * H);
    uint8_t grid[GRID_W * GRID_H];
    build_zone_masks();

    /* 4-corner zones: a tilted square must contain its centre but not a point outside it */
    zone_t tilt = { { 0.5f, 0.7f, 0.5f, 0.3f }, { 0.3f, 0.5f, 0.7f, 0.5f } };
    if (!point_in_zone(&tilt, 0.5f, 0.5f) || point_in_zone(&tilt, 0.32f, 0.32f)) {
        printf("SELF-TEST FAILED (tilted zone)\n");
        return 1;
    }

    /* empty dark board with a little noise */
    srand(1);
    for (int f = 0; f < LEARN_FRAMES; f++) {
        for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
        downsample_luma(frame, W, H, W, grid);
        process_grid(grid);
    }
    /* 2 cars in N (top), 1 in E (right), 1 split car in S, 3 in W (left) */
    for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
    draw_rect(frame, W, 560, 40, 620, 120, 200);
    draw_rect(frame, W, 660, 160, 720, 240, 200);
    draw_rect(frame, W, 900, 320, 980, 380, 200);
    /* one car in S split by a dark stripe (1 grid cell = 8 px): must still count as 1 */
    draw_rect(frame, W, 560, 520, 620, 560, 200);
    draw_rect(frame, W, 560, 568, 620, 610, 200);
    draw_rect(frame, W, 40, 320, 120, 380, 200);
    draw_rect(frame, W, 200, 320, 280, 380, 200);
    draw_rect(frame, W, 360, 320, 440, 380, 200);
    downsample_luma(frame, W, H, W, grid);
    process_grid(grid);

    printf("N=%d E=%d S=%d W=%d  occ %.2f %.2f %.2f %.2f\n",
           g_result.counts[0], g_result.counts[1], g_result.counts[2], g_result.counts[3],
           g_result.occ[0], g_result.occ[1], g_result.occ[2], g_result.occ[3]);
    int ok = g_result.counts[0] == 2 && g_result.counts[1] == 1 &&
             g_result.counts[2] == 1 && g_result.counts[3] == 3;

    /* Flashing light: a bright spot in E that blinks at ~3 Hz (camera at 30 fps) must be found;
       a steady bright spot in N (white car, lamp) must not. */
    {
        int bright[NUM_ZONES], ez = -1, ec = 0;
        double t = 0.0;
        for (int f = 0; f < 90; f++, t += 1.0 / 30.0) {
            for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
            draw_rect(frame, W, 560, 40, 620, 120, 255);             /* steady in N */
            if ((f / 5) % 2 == 0) draw_rect(frame, W, 900, 330, 940, 370, 255);   /* blinking in E */
            blink_update(frame, W, H, W, t, bright, &ez, &ec);
        }
        printf("flashing light: zone %s, confidence %d\n", ez >= 0 ? ZONE_NAMES[ez] : "-", ec);
        ok = ok && ez == 1;
        /* then the beacon stops: after the window, no zone must be flagged */
        for (int f = 0; f < 120; f++, t += 1.0 / 30.0) {
            for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
            draw_rect(frame, W, 560, 40, 620, 120, 255);
            draw_rect(frame, W, 900, 330, 940, 370, 255);             /* light now steady */
            blink_update(frame, W, H, W, t, bright, &ez, &ec);
        }
        printf("after it stops: zone %s\n", ez >= 0 ? ZONE_NAMES[ez] : "-");
        ok = ok && ez == -1;
    }
    printf(ok ? "SELF-TEST PASSED\n" : "SELF-TEST FAILED\n");
    write_gray_bmp("/tmp/cc_test.bmp", frame, W, H, W);
    free(frame);
    return ok ? 0 : 1;
}
#endif
