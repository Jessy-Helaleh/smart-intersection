# Requirements & Safety Properties — v0


## Functional Requirements (draft refine as each role's work solidifies)

| ID | Requirement |
|---|---|
| EX01 | The system shall detect vehicles present at each of the four approaches. |
| EX02 | The system shall detect pedestrians requesting to cross. |
| EX03 | The system shall detect an emergency vehicle via a fused vision (light bar) + audio (siren) signal. |
| EX04 | The AI shall propose a light phase based on approach occupancy (rule-based baseline; learned policy as enhancement). |
| EX05 | The conflict monitor shall accept or reject every phase request from the AI before it reaches the lights. |
| EX06 | A preemption request shall only be honored if authenticated. |
| EX07 | Loss of heartbeat from the Pi beyond a timeout shall cause the intersection to fail safe (flashing red). |
| EX08 | Every monitor decision (accept/reject) shall be logged with a reason, and no log entry shall be silently lost. |
| EX09 | The Pi↔STM32 link shall detect corrupted or out-of-sequence frames. |
| EX10 | The system shall support a manual stop that overrides all other states except hardware/Pi failure. |

## Safety Properties (proven by the SPARK conflict monitor, GNATprove)

These are non-negotiable and take priority over all functional requirements above.

- **P1** : Absence of runtime errors anywhere in the monitor (no overflow, no invalid index, no division error).
- **P2** : At no point do two conflicting approaches both show green.
- **P3** : Every green→red transition passes through a yellow of at least the minimum duration, then an all-red of at least the minimum duration.
- **P4** : An accepted pedestrian request receives a minimum-duration walk signal before any phase change.
- **P5** : A granted preemption still respects P2–P4, caps the emergency green at a maximum duration, and returns to the normal cycle only via legal transitions.
- **P6** : No preemption request without valid authentication changes the light state.
- **P7** : After heartbeat loss beyond the timeout, the state becomes flashing red within a bounded number of ticks.
- **P8** : Every decision (accept or reject) produces an audit entry; the queue signals rather than silently drops any entry.
- **P9** : Priority order: Pi/hardware loss or fault > manual stop > emergency preemption > minimum pedestrian green > AI regulation.

## Notes

- Requirements are expected to gain detail as each role's design solidifies this is v0, written at project kickoff.
- Any change to a safety property (P1–P9) is a team decision will be logged in `decisions.md` with a date and reason.

---
*v0 — written at project launch (J0). Last updated: 16-09-2026.*

---

## v1 — Final status (updated Dec 19, 2026)

The v0 text above is kept unchanged as written at launch. This section records what each requirement and property became by the end of the project. Dates come from the commit history and data files; details are in [`decision.md`](decision.md) and the final report.

The detailed French requirements by Role C (`docs/requirements/exigences-v0.md` on `role-c-daniella`, Oct 27, updated Nov 10) refine this list.

### Changes since v0

- **Monitor language (P1–P9).** The plan called for a monitor in SPARK proven with GNATprove. The monitor running on the board is written in C under FreeRTOS. Only the authentication of emergency requests (HMAC-SHA-256) uses formally proven code, the SPARKNaCl library. P1–P5 and P7–P9 are therefore **validated by testing, not proven**.
- **Board.** NUCLEO-L552ZE-Q instead of the Nucleo-H563ZI (Role B project created Oct 28).
- **Timing values.** Yellow 2 s, all-red 1 s, minimum green 10 s (Dec 10), heartbeat timeout 300 ms, return to normal after 10 valid frames in a row.
- **EX03 (emergency detection).** The USB microphone does not work under QNX 8.0 (Nov 9). Emergency detection on the model is by vision only (flashing light, red/blue colour check). The siren CNN exists and was evaluated offline only.
- **EX04 (phase policy).** Max-pressure rule; no learned (DQN) policy (dated decision of Oct 23).
- **Link.** Serial UART at 115200 baud instead of Ethernet (decision of Nov 4–10).

### Status per requirement

| ID | Status | Evidence |
|---|---|---|
| EX01 | Done — car counting by background subtraction in 4 zones, in C on QNX | `role-a/vision_qnx/` (Nov 10–21), counting test Nov 21 |
| EX02 | Done differently — two pedestrian push-buttons on the STM32 instead of camera detection | `role-b-ahmed`, Dec 10 |
| EX03 | Partly — vision only on the model; audio offline only; fusion not finished | Decisions Nov 9 and Nov 21; H6 data Dec 7 |
| EX04 | Done — max-pressure; fixed cycle kept for comparison | `role-a/link/pi_link.py`, SUMO `sim/` |
| EX05 | Done — every `$TL` frame gets `ACK` or `REJ` with a reason code | Protocol v1/v2, link tests Nov 25 and Dec 2 |
| EX06 | Done — HMAC-SHA-256 truncated to 64 bits, checked with SPARKNaCl (about 242 µs per check). Known limit: the sequence number wraps after about 1 h 49 at 10 Hz, so a recorded emergency could be replayed; the epoch counter proposed in v2 is not implemented | Protocol v2 (Dec 6), H7 30/30 on Dec 2, final report 3.4 and 4.2 |
| EX07 | Done — flashing red after 300 ms without a valid frame | H3 6/6 on Dec 2 |
| EX08 | Not met — audit log of 32 entries kept in RAM; the oldest entry is overwritten without a signal and the log is not sent off the board | Final report 4.3 |
| EX09 | Done — CRC-16 and sequence numbers in protocol v1 | Protocol v1 (Oct 23) |
| EX10 | Not done — no manual stop was built | Final report 4.3 |

### Status per safety property

| Property | Status |
|---|---|
| P1 | Not proven (monitor in C) |
| P2 | Guaranteed by construction (one phase variable drives the LEDs); never seen violated in tests; not proven |
| P3 | Respected in normal operation and during emergencies, **but not when entering safe mode**: after 300 ms without frames the STM32 goes straight to flashing red, cutting the yellow (a yellow of about 0.4 s was seen on video). Not proven. Final report 6.11 |
| P4 | Pedestrian crossing coded (Dec 10) and shown in the demo; no test combined an emergency with a crossing |
| P5 | Preemption keeps the yellow and all-red (H5: 20 yellows and 20 all-reds complete, Dec 2). **Maximum emergency green not coded**: the emergency green lasts as long as the Pi sends the emergency |
| P6 | SPARKNaCl library proven by its authors (the Ada bridge that calls it is not); self-test at start-up; forged and replayed requests rejected (H7 30/30, Dec 2) |
| P7 | Tested (H3, Dec 2); not proven |
| P8 | Not met — the 32-entry audit log overwrites its oldest entry without a signal |
| P9 | Coded in C (safe mode > emergency > pedestrian > AI), not proven; the manual stop level does not exist |

Note: the final report numbers some properties differently (it follows Role C's `exigences-v0.md`, e.g. its P5 is the pedestrian crossing and its P8 the maximum emergency green). The table above uses the v0 numbering of this file.
