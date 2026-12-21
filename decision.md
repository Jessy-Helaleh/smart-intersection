# Decision Log

Every dated decision the project plan calls for, plus any other team decision worth recording, goes here — one entry per decision, most recent first.

## Format

```
### [Date] — [Short title]
**Decision:** what was decided
**Why:** the reason / context
**Made by:** who was involved
```

> **Note (Dec 19, 2026).** This log was not kept up to date on `main` after Sept 18; decisions were recorded on each role's branch instead (`role-a-jessy/decision.md`, `role-c-daniella/docs/journal.md`). The entries below were consolidated on Dec 19 from those logs, the commit history and the data files. Entries marked *(reconstructed)* were not written down at the time; their date is the date of the commit or data file that shows the decision.

### Dec 17 — Presentation: honest wording on formal verification
**Decision:** In the presentation and the report, we state that only the emergency authentication (SPARKNaCl) is formally proven; the monitor itself is in C and validated by tests. H1 is presented as "guaranteed by design, not tested on hardware".
**Why:** The plan's goal of a SPARK monitor proven with GNATprove was not reached; claiming it would be false.
**Made by:** whole team *(reconstructed — presentation of Dec 17)*

---

### Dec 10 — Pedestrian push-buttons and 10 s minimum green
**Decision:** Two pedestrian push-buttons on the STM32 (one per axis): a press leads to yellow, all-red, then a crossing phase. Minimum green raised to 10 s.
**Why:** Replaces camera pedestrian detection (EX02), which was not built; gives the demo a pedestrian scenario.
**Made by:** Ahmed *(reconstructed — commit `bdbac6f`, Dec 10)*

---

### Dec 10 — Demo recorded on video (plan B)
**Decision:** The demonstration (adaptive traffic, ambulance, forged request rejected, Pi unplugged) is recorded on video and shown during the presentation.
**Why:** Plan, week 12: "plan B enregistré en vidéo si le direct échoue". Logs of the recording sessions are archived in `data/role-a/demo/`.
**Made by:** whole team *(reconstructed — commit `d73c40d`, Dec 10)*

---

### Dec 7 — H2 on the model: pilot only; SUMO is the quantitative result
**Decision:** H2 on the physical model is reported as a pilot (one repetition per profile, 2 cars per road, no new arrivals). The main H2 result is the SUMO simulation (−60 % mean waiting time). One p3 max-pressure run was discarded (up to 12 cars counted for at most 8 present).
**Why:** The model only holds 2 cars per road and time was short; the deviation from the plan (3 profiles × 2 policies with repetitions) is documented in `data/role-a/H2/README.md` on `role-c-daniella`.
**Made by:** whole team *(reconstructed — data of Dec 7, README of Dec 17)*

---

### Dec 7 — H6: vision trials only, fusion not finished
**Decision:** H6 is reported with the vision trials of Dec 7 (flashing-light detection and false alarms) and the offline evaluation of the siren CNN (AUC 0.95). Vision + audio fusion on the model was not completed.
**Why:** No working microphone under QNX (Nov 9); the laptop-to-Pi audio streaming was not integrated into the loop in time.
**Made by:** Jessy *(reconstructed — commits `86a78c4`, `1c218e4`, Dec 7)*

---

### Dec 2 — Emergency replay counter after a Pi restart
**Decision:** Known issue: the STM32 keeps the last emergency sequence number across link losses, so after a Pi restart with lower sequence numbers every emergency is refused as a replay (H5 from N, first try 0/5; again on Dec 7, the 4 emergencies of the second H6 session). Proposed fix in `main.c` (`CheckLinkTimeout`): reset the emergency counter on link loss. For the tests and the demo, the Nucleo is reset before starting `pi_link`; the N run then passed 5/5.
**Why:** Trade-off noted at the time: resetting the counter on link loss lets old frames be replayed after a loss (the STM32 must still go through safe mode and 10 good frames first). The team reports that the fix was made after Dec 7 and re-checked on the board, but the fixed code is not in the repository (the `role-b-ahmed` branch of Dec 10 still keeps the counter) — final report 6.11.
**Made by:** Jessy and Ahmed (documented in `role-a-jessy/data/role-a/link/README.md`, Dec 2)

---

### Dec 1 — Reason codes confirmed
**Decision:** Reason codes returned in `REJ` confirmed with Role B.
**Made by:** Daniella and Ahmed (recorded in protocol v2, Dec 6)

---

### Nov 30 — Yellow 2 s, all-red 1 s
**Decision:** Yellow lasts 2 s and all-red 1 s on the model; the fault-injection harness uses the same values.
**Why:** Values of the working firmware. This is shorter than the 3 s minimum proposed in the requirements (NEMA TS-2); to be discussed as a limitation of the scale model.
**Made by:** Ahmed and Daniella *(reconstructed — commit `c048cf1` and `data/role-b/README.md`, Nov 30)*

---

### Nov 26 — Monitor stays in C (no Ada/SPARK integration of the monitor)
**Decision:** The working STM32 firmware in C (v2) is kept as the monitor. Only SPARKNaCl is used for HMAC verification.
**Why:** The Ada ↔ FreeRTOS integration (risk listed in section 6 of the plan, decision date Oct 2) was not ready; the C firmware worked on the board.
**Made by:** Ahmed *(reconstructed — commits `974522f` and `80a3276`, Nov 26: "Save working STM32 firmware v2 before Ada integration"). ⚠ Exact date and reasons to confirm with Ahmed.*

---

### Nov 24 — Emergency authentication: HMAC-SHA-256, 64 bits
**Decision:** HMAC-SHA-256 truncated to 64 bits over bytes 1–34 of `$TL` (comma included). Simulator and harness aligned with the Pi.
**Why:** A signature (64 bytes) would not fit in the fixed frame; Poly1305 needs a nonce per message. Details in protocol v2.
**Made by:** Jessy (scheme), Daniella (protocol v2), Ahmed (STM32) — commit `24ee649`, Nov 24

---

### Nov 21 — H4 without QNX adaptive partitioning
**Decision:** H4 measured with QNX 8 scheduling isolation (priority 40 FIFO and core 0 for the heartbeat; sporadic budget of 60 ms per 100 ms on cores 1–3 for inference) instead of adaptive partitioning.
**Why:** Adaptive partitioning is not supported in QNX 8.0. To be confirmed with the supervisor. Details in `role-a-jessy/decision.md`.
**Made by:** Jessy

---

### Nov 21 — Emergency preemption by vision; flashing-light rule with colour check
**Decision:** Preemption is triggered by vision only: flashing-light rule (at least 3 rises in 3 s) with a red/blue colour check.
**Why:** Simple version from section 7.1 of the plan, runs on QNX without ML libraries.
**Made by:** Jessy

---

### Nov 21 — Counting zones with 4 corners, tilted camera
**Decision:** Tilted camera above the model; quadrilateral counting zones (`zones.txt`).
**Why:** All 4 approaches visible; counting correct on 11 of 13 configurations, then 3 of 3 after the fix.
**Made by:** Jessy

---

### Nov 10 — Phase numbers confirmed
**Decision:** 0 all-red, 1 green N-S, 2 yellow N-S, 3 green E-W, 4 yellow E-W. The Pi only proposes 0, 1 or 3.
**Made by:** Ahmed and Daniella (recorded in `role-c-daniella/docs/journal.md`)

---

### Nov 9 — Inference fallback on QNX (plan, section 6)
**Decision:** No ONNX Runtime port; the simple versions of section 7.1 run on the Pi (background subtraction in C, flashing-light rule, max-pressure in Python). YOLOv8n kept as the learned version, evaluated offline.
**Why:** Python 3.14 on QNX has neither numpy nor onnxruntime. Decision planned for Oct 9, delayed by hardware problems.
**Made by:** Jessy

---

### Nov 9 — Microphone and network
**Decision:** The USB microphone is refused by the QNX audio driver; audio is captured on the laptop and streamed to the Pi. Static IP `192.168.137.50` on the Pi's Ethernet cable.
**Made by:** Jessy

---

### Nov 4–10 — Serial link instead of Ethernet
**Decision:** UART 115200 baud, 8N1, 3 wires. Ethernet becomes future work.
**Why:** Fallback rule of section 6 (decision of Nov 6): no Ethernet frame received by week 7.
**Made by:** Jessy, Ahmed and Daniella

---

### Oct 28 — Board NUCLEO-L552ZE-Q; Camera Module 3
**Decision:** Role B uses a NUCLEO-L552ZE-Q instead of the Nucleo-H563ZI. A Camera Module 3 is bought because QNX 8.0 has no driver for the Camera Module 2.
**Why:** The Nucleo-H563ZI was on back order when we wanted to buy it; after confirming with the supervisor, we agreed to use the NUCLEO-L552ZE-Q instead.
**Made by:** whole team, with the supervisor's agreement (board — *(reconstructed — first commit `a14ea37`, Oct 28)*), Jessy (camera)

---

### Oct 23 — Protocol v1; regulation policy: max-pressure (no DQN)
**Decision:** Protocol v1 (fixed-length frames, CRC-16, 300 ms timeout, authentication tag reserved). Max-pressure is the project's policy; the DQN agent is not trained.
**Why:** Dated decision of Oct 23 in section 7.4 of the plan; in SUMO max-pressure already reduces mean waiting by 60 % (14.9 s → 5.9 s).
**Made by:** Daniella (protocol), Jessy (policy)

---

### Oct 14–16 — Simulation and siren classifier
**Decision:** SUMO 4-approach intersection with a 90 s fixed-cycle baseline (14.9 s mean wait, 6.2 vehicles mean queue). Siren CNN on UrbanSound8K evaluated with the 10 official folds (AUC 0.95, recall 0.75), exported to ONNX.
**Made by:** Jessy

---

### Sept 18 — Role assignment
**Decision:** Jessy Helaleh → Role A, 
Daniella Phemba Disonama → Role C,
Ahmed Omar → Role B
**Why:** based on comfort/interest discussed as a team
**Made by:** whole team

---

### Sept 16 — Requirements, protocol, and safety properties v0
**Decision:** Added `requirements.md` (functional requirements + all nine safety properties from the plan) and `protocol.md` (rough Pi↔STM32 sketch: sequence numbers, CRC, target heartbeat) ahead of final role assignment.
**Why:** needed for the J0 milestone (Sept 18); doesn't require roles to be locked first since these are kickoff level drafts, not deep technical work.
**Made by:** Jessy protocol.md ownership transfers to whoever is assigned Role C, for refinement into v1 in week 2

---

### Sept 16 — Repository setup
**Decision:** Created GitHub repo `smart-intersection`. Used a custom multi-toolchain .gitignore instead of a GitHub template (Python, Ada/Alire/GNATprove, STM32CubeIDE/Eclipse, and SUMO artifacts all excluded, no single built-in template covers all three roles).
**Why:** the team spans three different toolchains from day one; a single-language template would miss two of them.
**Made by:** Jessy

---


