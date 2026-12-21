"""Role A, H4: heartbeat jitter from a pi_link log (plain Python, runs on the Pi or the laptop).

Usage:  python3 jitter.py LOG.csv [LABEL]
Reads the TX FRAME rows of pi_link_log.csv (column t_us), computes the intervals between
consecutive $TL frames (target 100 ms, EX01: 100 ms +/- 10 ms) and prints the statistics.
With a LABEL, it also appends one line to h4_summary.csv next to the log.
"""
import csv
import math
import os
import sys


def stats(path):
    t = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row.get("direction") == "TX" and row.get("event") == "FRAME" and row.get("t_us"):
                t.append(int(row["t_us"]) / 1000.0)            # ms
    if len(t) < 3:
        raise SystemExit("not enough frames in %s" % path)
    iv = [b - a for a, b in zip(t, t[1:])]
    iv_sorted = sorted(iv)
    n = len(iv)
    mean = sum(iv) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in iv) / n)
    pct = lambda p: iv_sorted[min(n - 1, int(p / 100.0 * n))]
    dev = [abs(x - 100.0) for x in iv]
    return {
        "frames": len(t), "duration_s": round((t[-1] - t[0]) / 1000.0, 1),
        "mean_ms": round(mean, 3), "sd_ms": round(sd, 3),
        "min_ms": round(iv_sorted[0], 3), "p1_ms": round(pct(1), 3), "p50_ms": round(pct(50), 3),
        "p99_ms": round(pct(99), 3), "max_ms": round(iv_sorted[-1], 3),
        "max_dev_ms": round(max(dev), 3),
        "within_10ms_pct": round(100.0 * sum(1 for d in dev if d <= 10.0) / n, 2),
    }


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    s = stats(sys.argv[1])
    for k, v in s.items():
        print("%-16s %s" % (k, v))
    if len(sys.argv) > 2:
        out = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "h4_summary.csv")
        new = not os.path.exists(out)
        with open(out, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["label", "log"] + list(s.keys()))
            w.writerow([sys.argv[2], os.path.basename(sys.argv[1])] + list(s.values()))
        print("appended to", out)


if __name__ == "__main__":
    main()
