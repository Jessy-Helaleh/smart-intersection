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
