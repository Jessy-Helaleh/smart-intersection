"""Référence à cycle fixe : attente moyenne et longueur de file.

Lance la simulation sur plusieurs graines et écrit baseline.csv.
Usage : python baseline.py            (graines 1 à 5)
        python baseline.py 1 2 3      (graines choisies)
        SUMO_GUI=1 python baseline.py 1   (pour regarder)
"""
import csv
import os
import statistics
import sys
import xml.etree.ElementTree as ET

import traci

INCOMING = ["N2C", "S2C", "E2C", "W2C"]
SUMO_BIN = "sumo-gui" if os.environ.get("SUMO_GUI") else "sumo"


def run(seed: int) -> dict:
    trip_file = f"tripinfo_{seed}.xml"
    traci.start([SUMO_BIN, "-c", "intersection.sumocfg",
                 "--seed", str(seed),
                 "--tripinfo-output", trip_file,
                 "--no-step-log", "true"])
    lanes = [l for l in traci.lane.getIDList()
             if any(l.startswith(e + "_") for e in INCOMING)]

    queue_per_step = []
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        queue_per_step.append(sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes))
    traci.close()

    trips = list(ET.parse(trip_file).getroot().iter("tripinfo"))
    waits = [float(t.get("waitingTime")) for t in trips]
    return {
        "seed": seed,
        "vehicles": len(trips),
        "avg_wait_s": round(statistics.mean(waits), 2),
        "avg_queue_veh": round(statistics.mean(queue_per_step), 2),
        "max_queue_veh": max(queue_per_step),
    }


def main():
    seeds = [int(s) for s in sys.argv[1:]] or [1, 2, 3, 4, 5]
    rows = [run(s) for s in seeds]

    with open("baseline.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    for r in rows:
        print(r)
    print("\n=== Référence cycle fixe (90 s), moyenne sur", len(rows), "graines ===")
    for k in ("avg_wait_s", "avg_queue_veh", "max_queue_veh"):
        print(f"{k}: {statistics.mean(r[k] for r in rows):.2f}")


if __name__ == "__main__":
    main()
