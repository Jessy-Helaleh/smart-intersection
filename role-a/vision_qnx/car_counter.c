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
 * Build on the Pi (self-hosted):   clang car_counter.c -o car_counter -lcamapi
 * Cross-build on the laptop:       qcc -Vgcc_ntoaarch64le car_counter.c -o car_counter -lcamapi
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
    float x0, y0, x1, y1;   /* rectangle, as fractions of the image (0..1) */
} zone_t;

/* Default zones: a simple cross. Replace them with zones.txt once you have a snapshot. */
static zone_t g_zones[NUM_ZONES] = {
    { 0.40f, 0.00f, 0.60f, 0.40f },   /* N: top    */
    { 0.60f, 0.40f, 1.00f, 0.60f },   /* E: right  */
    { 0.40f, 0.60f, 0.60f, 1.00f },   /* S: bottom */
    { 0.00f, 0.40f, 0.40f, 0.60f },   /* W: left   */
};

static int g_threshold = 30;   /* luma difference (0..255) that counts as "changed" */
static int g_min_area  = 12;   /* minimum blob size, in grid pixels, to count as a car */

/* ---------- Shared state (camera callback thread <-> main thread) ---------- */

typedef struct {
    int   counts[NUM_ZONES];
    float occ[NUM_ZONES];
    bool  ready;               /* background learned */
    unsigned long frames;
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
static int count_blobs_in_zone(const uint8_t* mask, const zone_t* z, float* occupancy)
{
    static uint8_t visited[GRID_W * GRID_H];
    static int stack[GRID_W * GRID_H];

    int zx0 = (int)(z->x0 * GRID_W), zx1 = (int)(z->x1 * GRID_W);
    int zy0 = (int)(z->y0 * GRID_H), zy1 = (int)(z->y1 * GRID_H);
    if (zx0 < 0) zx0 = 0;
    if (zy0 < 0) zy0 = 0;
    if (zx1 > GRID_W) zx1 = GRID_W;
    if (zy1 > GRID_H) zy1 = GRID_H;
    if (zx1 <= zx0 || zy1 <= zy0) { *occupancy = 0.0f; return 0; }

    memset(visited, 0, sizeof(visited));
    int blobs = 0, fg = 0, total = (zx1 - zx0) * (zy1 - zy0);

    for (int y = zy0; y < zy1; y++) {
        for (int x = zx0; x < zx1; x++) {
            int idx = y * GRID_W + x;
            if (!mask[idx]) continue;
            fg++;
            if (visited[idx]) continue;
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
                    if (nx[k] < zx0 || nx[k] >= zx1 || ny[k] < zy0 || ny[k] >= zy1) continue;
                    int q = ny[k] * GRID_W + nx[k];
                    if (mask[q] && !visited[q]) {
                        visited[q] = 1;
                        stack[sp++] = q;
                    }
                }
            }
            if (area >= g_min_area) blobs++;
        }
    }
    *occupancy = (float)fg / (float)total;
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

    result_t r;
    for (int z = 0; z < NUM_ZONES; z++)
        r.counts[z] = count_blobs_in_zone(clean, &g_zones[z], &r.occ[z]);

    pthread_mutex_lock(&g_lock);
    memcpy(g_result.counts, r.counts, sizeof(r.counts));
    memcpy(g_result.occ, r.occ, sizeof(r.occ));
    g_result.ready = true;
    g_result.frames++;
    for (int i = 0; i < GRID_W * GRID_H; i++) g_mask_copy[i] = (uint8_t)(clean[i] ? 255 : 0);
    pthread_mutex_unlock(&g_lock);
}

/* ---------- Zones file ---------- */

/* zones.txt: one line per approach, fractions of the image:  N 0.40 0.00 0.60 0.40 */
static int load_zones(const char* path)
{
    FILE* f = fopen(path, "r");
    if (f == NULL) { perror(path); return -1; }
    char name[8];
    float a, b, c, d;
    int loaded = 0;
    while (fscanf(f, "%7s %f %f %f %f", name, &a, &b, &c, &d) == 5) {
        for (int z = 0; z < NUM_ZONES; z++) {
            if (strcmp(name, ZONE_NAMES[z]) == 0) {
                g_zones[z] = (zone_t){ a, b, c, d };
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

    if (g_snapshot_path != NULL) {
        if (!g_snapshot_done) {
            if (write_gray_bmp(g_snapshot_path, buffer->framebuf, (int)w, (int)h, (int)stride) == 0)
                printf("Saved %ux%u snapshot to %s\n", w, h, g_snapshot_path);
            else
                printf("Could not write %s\n", g_snapshot_path);
            g_snapshot_done = 1;
        }
        return;
    }

    downsample_luma(buffer->framebuf, w, h, stride, grid);
    process_grid(grid);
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
    const char* mask_path = NULL;

    while ((opt = getopt(argc, argv, "u:z:p:T:a:s:m:")) != -1) {
        switch (opt) {
        case 'u': unit = (camera_unit_t)atoi(optarg); break;
        case 'z': zones_path = optarg; break;
        case 'p': port = atoi(optarg); break;
        case 'T': g_threshold = atoi(optarg); break;
        case 'a': g_min_area = atoi(optarg); break;
        case 's': g_snapshot_path = optarg; break;
        case 'm': mask_path = optarg; break;
        default:
            fprintf(stderr, "usage: %s [-u unit] [-z zones.txt] [-p port] [-T thr] [-a area] [-s snap.bmp] [-m mask.bmp]\n", argv[0]);
            return EXIT_FAILURE;
        }
    }
    if (zones_path != NULL && load_zones(zones_path) != 0) {
        fprintf(stderr, "zones file must define N, E, S and W\n");
        return EXIT_FAILURE;
    }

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
    (void)camera_set_vf_property(handle, CAMERA_IMGPROP_FORMAT, CAMERA_FRAMETYPE_NV12);

    err = camera_start_viewfinder(handle, on_frame, NULL, NULL);
    if (err != CAMERA_EOK) {
        printf("Failed to start camera unit %d: err = %d\n", (int)unit, err);
        camera_close(handle);
        return EXIT_FAILURE;
    }

    if (g_snapshot_path != NULL) {
        for (int i = 0; i < 100 && !g_snapshot_done && !g_stop; i++) usleep(50000);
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
            char msg[256];
            int n = snprintf(msg, sizeof(msg),
                "{\"t\":%.2f,\"counts\":{\"N\":%d,\"E\":%d,\"S\":%d,\"W\":%d},"
                "\"occ\":{\"N\":%.2f,\"E\":%.2f,\"S\":%.2f,\"W\":%.2f},\"ready\":%s}",
                t, r.counts[0], r.counts[1], r.counts[2], r.counts[3],
                r.occ[0], r.occ[1], r.occ[2], r.occ[3], r.ready ? "true" : "false");
            if (sock >= 0 && n > 0)
                (void)sendto(sock, msg, (size_t)n, 0, (struct sockaddr*)&dst, sizeof(dst));
            printf("\r%7.1fs  N=%d E=%d S=%d W=%d   occ %.2f %.2f %.2f %.2f   frames %lu   ",
                   t, r.counts[0], r.counts[1], r.counts[2], r.counts[3],
                   r.occ[0], r.occ[1], r.occ[2], r.occ[3], r.frames);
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

    /* empty dark board with a little noise */
    srand(1);
    for (int f = 0; f < LEARN_FRAMES; f++) {
        for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
        downsample_luma(frame, W, H, W, grid);
        process_grid(grid);
    }
    /* 2 cars in N (top), 1 in E (right), 0 in S, 3 in W (left) */
    for (int i = 0; i < W * H; i++) frame[i] = (uint8_t)(40 + rand() % 5);
    draw_rect(frame, W, 560, 40, 620, 120, 200);
    draw_rect(frame, W, 660, 160, 720, 240, 200);
    draw_rect(frame, W, 900, 320, 980, 380, 200);
    draw_rect(frame, W, 40, 320, 120, 380, 200);
    draw_rect(frame, W, 200, 320, 280, 380, 200);
    draw_rect(frame, W, 360, 320, 440, 380, 200);
    downsample_luma(frame, W, H, W, grid);
    process_grid(grid);

    printf("N=%d E=%d S=%d W=%d  occ %.2f %.2f %.2f %.2f\n",
           g_result.counts[0], g_result.counts[1], g_result.counts[2], g_result.counts[3],
           g_result.occ[0], g_result.occ[1], g_result.occ[2], g_result.occ[3]);
    int ok = g_result.counts[0] == 2 && g_result.counts[1] == 1 &&
             g_result.counts[2] == 0 && g_result.counts[3] == 3;
    printf(ok ? "SELF-TEST PASSED\n" : "SELF-TEST FAILED\n");
    write_gray_bmp("/tmp/cc_test.bmp", frame, W, H, W);
    free(frame);
    return ok ? 0 : 1;
}
#endif
