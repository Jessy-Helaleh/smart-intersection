"""Role A / C, H2 on the model: waiting measures from pi_link's per-second counts file.

Usage:  python3 h2_metrics.py RUN_counts.csv [LABEL]
The model has no per-vehicle timing, so waiting is measured from the counting zones (the queues):
  - mean queue       : average number of cars waiting in the 4 zones (all roads together)
  - car-seconds      : sum over the run of the cars waiting each second ("vehicle-seconds of delay")
  - max queue        : largest total queue seen
  - switches         : number of light changes proposed
With a LABEL, appends one line to h2_summary.csv next to the file.
"""
import csv
import os
import sys


def metrics(path):
    rows = list(csv.DictReader(open(path, newline="")))
    if len(rows) < 2:
        raise SystemExit("not enough rows in %s" % path)
    total = [int(r["N"]) + int(r["S"]) + int(r["E"]) + int(r["W"]) for r in rows]
    switches = sum(1 for a, b in zip(rows, rows[1:]) if a["phase_proposed"] != b["phase_proposed"])
    return {
        "policy": rows[0].get("policy", ""),
        "duration_s": round(float(rows[-1]["t_s"]) - float(rows[0]["t_s"]), 1),
        "mean_queue": round(sum(total) / len(total), 2),
        "car_seconds": sum(total),
        "mean_queue_NS": round(sum(int(r["waiting_NS"]) for r in rows) / len(rows), 2),
        "mean_queue_EW": round(sum(int(r["waiting_EW"]) for r in rows) / len(rows), 2),
        "max_queue": max(total),
        "switches": switches,
        "emergency_s": sum(1 for r in rows if r.get("emergency", "-") != "-"),
    }


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    m = metrics(sys.argv[1])
    for k, v in m.items():
        print("%-14s %s" % (k, v))
    if len(sys.argv) > 2:
        out = os.path.join(os.path.dirname(os.path.abspath(sys.argv[1])), "h2_summary.csv")
        new = not os.path.exists(out)
        with open(out, "a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["label", "file"] + list(m.keys()))
            w.writerow([sys.argv[2], os.path.basename(sys.argv[1])] + list(m.values()))
        print("appended to", out)


if __name__ == "__main__":
    main()
