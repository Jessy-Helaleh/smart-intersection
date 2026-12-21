"""
Politique de régulation adaptative : règle de pression maximale (plan, section 7.1).

Principe : à chaque instant, la phase verte qui doit être servie est celle dont
la « pression » est la plus forte :
    pression(phase) = somme, sur les mouvements verts de la phase,
                      de (véhicules sur la voie d'entrée - véhicules sur la voie de sortie)
Contraintes (comme le moniteur SPARK les imposera) :
    - vert minimal MIN_GREEN, vert maximal MAX_GREEN
    - jaune de YELLOW s, puis tout-rouge de ALL_RED s à chaque changement

Mêmes mesures que baseline.py (attente moyenne, file moyenne et maximale),
pour comparer directement au cycle fixe.

Usage : python max_pressure.py             (graines 1 à 5)
        python max_pressure.py 1 2 3       (graines choisies)
        SUMO_GUI=1 python max_pressure.py 1   (pour regarder)
"""
import csv
import os
import statistics
import sys
import xml.etree.ElementTree as ET

import traci

INCOMING = ["N2C", "S2C", "E2C", "W2C"]
SUMO_BIN = "sumo-gui" if os.environ.get("SUMO_GUI") else "sumo"

MIN_GREEN = 10   # s, vert minimal
MAX_GREEN = 60   # s, vert maximal
YELLOW = 3       # s
ALL_RED = 2      # s
HYSTERESIS = 2   # changer seulement si l'autre phase a au moins 2 véhicules de pression en plus


def green_phases(tls):
    """Les phases vertes du programme SUMO (sans jaune) : liste de chaînes d'état."""
    logic = traci.trafficlight.getAllProgramLogics(tls)[0]
    return [p.state for p in logic.phases
            if "y" not in p.state.lower() and any(c in "Gg" for c in p.state)]


def pressure(state, links):
    """Pression d'une phase = entrants - sortants sur ses mouvements verts."""
    seen = set()
    total = 0
    for i, ch in enumerate(state):
        if ch not in "Gg":
            continue
        for in_lane, out_lane, _via in links[i]:
            if (in_lane, out_lane) in seen:
                continue
            seen.add((in_lane, out_lane))
            total += (traci.lane.getLastStepVehicleNumber(in_lane)
                      - traci.lane.getLastStepVehicleNumber(out_lane))
    return total


def yellow_of(state):
    """Le jaune qui suit une phase verte : chaque vert devient jaune."""
    return "".join("y" if c in "Gg" else c for c in state)


def run(seed: int) -> dict:
    trip_file = f"tripinfo_mp_{seed}.xml"
    traci.start([SUMO_BIN, "-c", "intersection.sumocfg",
                 "--seed", str(seed),
                 "--tripinfo-output", trip_file,
                 "--no-step-log", "true"])
    tls = traci.trafficlight.getIDList()[0]
    links = traci.trafficlight.getControlledLinks(tls)
    phases = green_phases(tls)
    all_red = "r" * len(phases[0])
    lanes = [l for l in traci.lane.getIDList()
             if any(l.startswith(e + "_") for e in INCOMING)]

    current = 0          # indice de la phase verte en cours
    mode = "green"       # green, yellow ou allred
    timer = 0            # secondes passées dans le mode actuel
    next_phase = 0
    switches = 0
    traci.trafficlight.setRedYellowGreenState(tls, phases[current])

    queue_per_step = []
    while traci.simulation.getMinExpectedNumber() > 0:
        traci.simulationStep()
        timer += 1
        queue_per_step.append(sum(traci.lane.getLastStepHaltingNumber(l) for l in lanes))

        if mode == "green" and timer >= MIN_GREEN:
            p = [pressure(s, links) for s in phases]
            best = max(range(len(phases)), key=lambda k: p[k])
            others_waiting = any(p[k] > 0 for k in range(len(phases)) if k != current)
            if best != current and p[best] >= p[current] + HYSTERESIS:
                next_phase = best
            elif timer >= MAX_GREEN and others_waiting:
                next_phase = max((k for k in range(len(phases)) if k != current),
                                 key=lambda k: p[k])
            else:
                continue
            mode, timer = "yellow", 0
            traci.trafficlight.setRedYellowGreenState(tls, yellow_of(phases[current]))

        elif mode == "yellow" and timer >= YELLOW:
            mode, timer = "allred", 0
            traci.trafficlight.setRedYellowGreenState(tls, all_red)

        elif mode == "allred" and timer >= ALL_RED:
            current, mode, timer = next_phase, "green", 0
            switches += 1
            traci.trafficlight.setRedYellowGreenState(tls, phases[current])

    traci.close()

    trips = list(ET.parse(trip_file).getroot().iter("tripinfo"))
    waits = [float(t.get("waitingTime")) for t in trips]
    return {
        "seed": seed,
        "vehicles": len(trips),
        "avg_wait_s": round(statistics.mean(waits), 2),
        "avg_queue_veh": round(statistics.mean(queue_per_step), 2),
        "max_queue_veh": max(queue_per_step),
        "phase_switches": switches,
    }


def mean_of(csv_path, key):
    with open(csv_path) as f:
        return statistics.mean(float(r[key]) for r in csv.DictReader(f))


def main():
    seeds = [int(s) for s in sys.argv[1:]] or [1, 2, 3, 4, 5]
    rows = [run(s) for s in seeds]

    with open("max_pressure.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)

    for r in rows:
        print(r)
    print(f"\n=== Pression maximale (vert {MIN_GREEN}-{MAX_GREEN} s, "
          f"jaune {YELLOW} s, tout-rouge {ALL_RED} s), moyenne sur {len(rows)} graines ===")
    for k in ("avg_wait_s", "avg_queue_veh", "max_queue_veh"):
        print(f"{k}: {statistics.mean(r[k] for r in rows):.2f}")

    if os.path.exists("baseline.csv"):
        print("\n=== Comparaison avec le cycle fixe (baseline.csv) ===")
        for k in ("avg_wait_s", "avg_queue_veh", "max_queue_veh"):
            base = mean_of("baseline.csv", k)
            mp = statistics.mean(r[k] for r in rows)
            print(f"{k}: cycle fixe {base:.2f} -> pression max {mp:.2f} "
                  f"({(mp - base) / base * 100:+.1f} %)")


if __name__ == "__main__":
    main()
