"""Role A, H4: summary table of the campaign (plain Python).
Usage: python3 h4_table.py h4_summary.csv
Averages the repetitions (r1, r2, r3; test runs r0 are ignored) for each mode and load."""
import csv
import sys
from collections import defaultdict

# Keep only the LAST line for each run name: a shorter test campaign run earlier with the same
# names (e.g. "sh h4_campaign.sh 20") appends lines that the real campaign must replace.
latest = {}
with open(sys.argv[1] if len(sys.argv) > 1 else "h4_summary.csv", newline="") as f:
    for r in csv.DictReader(f):
        latest[r["label"]] = r
rows = defaultdict(list)
for label, r in latest.items():
    parts = label.split("_")                     # h4_MODE_L#_r#
    if len(parts) != 4 or parts[3] == "r0":
        continue
    rows[(parts[1], parts[2])].append(r)

loads = {"L1": "car_counter only", "L2": "+ 2 busy threads", "L3": "+ 4 busy threads"}
print("%-5s %-18s %4s %9s %9s %10s %9s %12s" % ("mode", "load", "reps", "mean_ms", "sd_ms", "p99_ms", "max_dev", "within_10ms"))
for load in ("L1", "L2", "L3"):
    for mode in ("none", "iso"):
        rs = rows.get((mode, load), [])
        if not rs:
            continue
        avg = lambda k: sum(float(r[k]) for r in rs) / len(rs)
        worst = max(float(r["max_dev_ms"]) for r in rs)
        print("%-5s %-18s %4d %9.3f %9.3f %10.3f %9.3f %11.2f%%" % (
            mode, loads[load], len(rs), avg("mean_ms"), avg("sd_ms"), avg("p99_ms"), worst, avg("within_10ms_pct")))
print("sd_ms, p99_ms and within_10ms: averages over the repetitions; max_dev: worst over the repetitions.")
