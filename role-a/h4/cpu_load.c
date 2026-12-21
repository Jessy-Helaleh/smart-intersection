/*
 * cpu_load.c — Role A, H4: artificial inference load (busy threads).
 * Usage: cpu_load <threads> [seconds]
 *   Each thread spins doing floating-point work, like inference would.
 *   threads = 0 does nothing (baseline). Stops after `seconds` (default: until killed).
 * With SPORADIC=prio:low:period_ms:budget_ms in the environment, every thread uses sporadic
 * scheduling (H4 isolation mode).
 * Build on the laptop: qcc -Vgcc_ntoaarch64le cpu_load.c -o cpu_load
 */
#include <pthread.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static volatile double g_sink;

/* H4: QNX 8 isolation without adaptive partitioning. If the environment variable SPORADIC is set
 * to "prio:low:period_ms:budget_ms", the calling thread switches to SCHED_SPORADIC: it runs at
 * `prio` for at most `budget_ms` of CPU every `period_ms`, then drops to `low` until replenished.
 * (The `on -p ...s:...` option refuses every valid budget on this image, so we set it ourselves.) */
static void apply_sporadic_from_env(const char* who)
{
    const char* spec = getenv("SPORADIC");
    if (spec == NULL || *spec == '\0') return;
    int prio, low, period, budget;
    if (sscanf(spec, "%d:%d:%d:%d", &prio, &low, &period, &budget) != 4) {
        fprintf(stderr, "%s: SPORADIC must be prio:low:period_ms:budget_ms\n", who);
        return;
    }
#ifdef SCHED_SPORADIC
    struct sched_param p;
    memset(&p, 0, sizeof(p));
    p.sched_priority = prio;
    p.sched_ss_low_priority = low;
    p.sched_ss_max_repl = 10;
    p.sched_ss_repl_period.tv_sec = period / 1000;
    p.sched_ss_repl_period.tv_nsec = (long)(period % 1000) * 1000000L;
    p.sched_ss_init_budget.tv_sec = budget / 1000;
    p.sched_ss_init_budget.tv_nsec = (long)(budget % 1000) * 1000000L;
    int e = pthread_setschedparam(pthread_self(), SCHED_SPORADIC, &p);
    static int announced = 0;
    if (e != 0)
        fprintf(stderr, "%s: SCHED_SPORADIC refused: %s\n", who, strerror(e));
    else if (!announced) {
        printf("%s: sporadic scheduling, priority %d (then %d), %d ms of CPU per %d ms\n",
               who, prio, low, budget, period);
        announced = 1;
    }
#else
    (void)prio; (void)low; (void)period; (void)budget;
    static int warned = 0;
    if (!warned) { fprintf(stderr, "%s: SCHED_SPORADIC not available on this system\n", who); warned = 1; }
#endif
}


static void* spin(void* arg)
{
    (void)arg;
    apply_sporadic_from_env("cpu_load");
    double x = 1.0001;
    for (;;) {
        for (int i = 0; i < 1000000; i++) x = x * 1.0000001 + 0.0000001;
        g_sink = x;
    }
    return NULL;
}

int main(int argc, char* argv[])
{
    int n = argc > 1 ? atoi(argv[1]) : 1;
    int secs = argc > 2 ? atoi(argv[2]) : 0;
    apply_sporadic_from_env("cpu_load");
    printf("cpu_load: %d busy thread(s)%s\n", n, secs ? "" : " until killed");
    fflush(stdout);
    for (int i = 0; i < n; i++) {
        pthread_t th;
        if (pthread_create(&th, NULL, spin, NULL) != 0) { perror("pthread_create"); return 1; }
    }
    if (secs > 0) sleep((unsigned)secs);
    else for (;;) pause();
    return 0;
}
