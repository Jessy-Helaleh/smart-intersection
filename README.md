# Carrefour intelligent sous assurance à l'exécution
### Smart Intersection with Runtime Safety Assurance

CSI 4900 — Honours Research Project, Fall 2026 — School of Electrical Engineering and Computer Science, University of Ottawa
Jessy Helaleh · Ahmed Omar · Daniella Phemba Disonama — Supervisor: Mohamed Ali Ibrahim

---

## ⚠️ The code is NOT on `main` — please check the branches

Each team member worked on their own role, and **each role is kept on its own branch on purpose**.
`main` only holds the shared documents (requirements, protocol, decision log).

| Branch | Role | Owner | What you will find |
|---|---|---|---|
| [`role-a-jessy`](https://github.com/Jessy-Helaleh/smart-intersection/tree/role-a-jessy) | **A – Raspberry Pi + AI (QNX 8.0)** | Jessy Helaleh | Car counter in C on QNX (`role-a/vision_qnx/`), Pi ↔ STM32 link with max-pressure and signed emergencies (`role-a/link/`), H4 jitter kit (`role-a/h4/`), SUMO simulation (`sim/`), siren CNN (`ai/`), YOLOv8n offline detector (`vision/`), experiment data H2, H3, H4, H5, H6, H7 and demo logs (`data/role-a/`), work notes (`role-a/NOTES.md`) |
| [`role-b-ahmed`](https://github.com/Jessy-Helaleh/smart-intersection/tree/role-b-ahmed) | **B – STM32 safety monitor** | Ahmed Omar | Monitor firmware in C under FreeRTOS on a NUCLEO-L552ZE-Q (`stm32/traffic_intersection_freertos/`): phase state machine, yellow and all-red timing, safe mode, pedestrian buttons |
| [`role-c-daniella`](https://github.com/Jessy-Helaleh/smart-intersection/tree/role-c-daniella) | **C – Protocol, test bench, experiments** | Daniella Phemba Disonama | Protocol v1 and v2 (`docs/protocol/`), frame simulator and fault-injection bench (`tools/`), analysis scripts and figures, experiment plan, mock-up sketch and pin map, progress and final report drafts (`docs/`) |
| [`role-a/dataset-script`](https://github.com/Jessy-Helaleh/smart-intersection/tree/role-a/dataset-script) | A (helper) | Jessy Helaleh | UrbanSound8K download script |

**On GitHub:** click the branch selector (top left, it says `main`) and pick a branch.
**From the command line:**
```bash
git clone https://github.com/Jessy-Helaleh/smart-intersection.git
cd smart-intersection
git branch -r                 # list all branches
git checkout role-b-ahmed     # switch to the role you want
```

---

## Overview

A Raspberry Pi 4 under QNX 8.0 watches a model intersection with a camera, counts waiting cars, detects emergency vehicles (flashing light) and **proposes** a light phase every 100 ms using the max-pressure rule.
An STM32 board is the only board wired to the lights. It **checks every proposal** before applying it: no conflicting greens, yellow (2 s) and all-red (1 s) always completed, emergency preemption only if authenticated (HMAC-SHA-256 with SPARKNaCl), and flashing red if the Pi is silent for 300 ms.

**Honest scope.** The project plan aimed for a monitor written in SPARK and proven with GNATprove. In the end, only the emergency authentication uses formally proven code (SPARKNaCl); the rest of the monitor is written in C and validated by tests on the real board. The deviations from the plan, with their dates and reasons, are in [`decision.md`](decision.md).

## Milestones — plan vs. what happened

Dates come from the commit history and the data files on each branch.

| Milestone (plan) | Planned | What happened |
|---|---|---|
| J0 — Launch | Sept 18 | Done Sept 16–18: repo, requirements and safety properties v0, protocol sketch, roles |
| J1 — Platforms alive | Oct 2 | Late: protocol v1 Oct 23; first QNX program on the Pi Oct 21; first STM32 project Oct 28 |
| J2 — Components ready | Oct 23 | Partly: siren CNN Oct 16, SUMO baseline and max-pressure Oct 14–21, YOLOv8n run 1 Oct 29. No SPARK proof of the monitor; no QNX adaptive partitions (not available in QNX 8.0, see decision of Nov 21) |
| J3 — Full loop | Nov 13 | Serial fallback documented (Nov 4–10). Pi ↔ STM32 link with full phase cycle Nov 25; camera → Pi → STM32 → lights loop with preemption Dec 7 |
| J4 — Data frozen | Nov 27 | Late: H4 Nov 21–22, H3/H5/H7 Dec 2, H2 pilot and H6 trials Dec 7 |
| J5 — Ready to present | Dec 9 | Demo video recorded Dec 10; presentation Dec 17 |
| Final report | Dec 24 | In progress |

## Shared documents on `main`

- [`requirement.md`](requirement.md) – requirements and safety properties, with their final status
- [`protocol.md`](protocol.md) – Pi ↔ STM32 protocol (pointer to the final v1 and v2 on `role-c-daniella`)
- [`decision.md`](decision.md) – dated decision log for the whole team
