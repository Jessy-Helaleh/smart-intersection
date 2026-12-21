# Pi <-> STM32 link tests (role A)

Setup for all runs: Raspberry Pi 4 (QNX 8.0) to Nucleo (Ahmed's firmware), USART2 at 115200 8N1.
Wires: Pi pin 8 (TX) -> PD6, Pi pin 10 (RX) -> PD5, Pi pin 6 -> GND. No camera in these tests.

## Nov 25: first working link

| File | What |
|---|---|
| `link_cycle_ok.csv` | `pi_link.py --fixed-cycle 10`: every frame sent and ACK received |
| `link_cycle_summary.txt` | Phase sequence reported by the STM32: 00 -> 01 -> 02 -> 00 -> 03 -> 04 -> 00 (yellow 2 s, all red 1 s) |

Fixed that day: crossed data wires; 3 firmware bugs (old sequence numbers dropped after a Pi
restart, phase always reported as 0, frozen HAL millisecond clock).

## Dec 2: H7, H3, H5

`dec2_session.txt` is the full terminal output of the session (all commands and printed results).

| Test | Files | Command | Result |
|---|---|---|---|
| Link check | `dec2_link.csv` | `pi_link.py --fixed-cycle 10` | link OK, phases follow |
| H7 security | `dec2_h7_results.csv` | `h7_test.py --rounds 10` | **30/30**: 10 valid emergencies accepted, 10 forged MACs and 10 replays rejected (reason 03). Round trip Pi -> STM32 -> Pi 8.8-16.2 ms, about 9 ms typical |
| H3 link loss | `dec2_h3.csv`, `dec2_h3_2.csv` ... `dec2_h3_5.csv` | `pi_link.py --fixed-cycle 10`, then Ctrl+C | **5/5**: STM32 switches to flashing red when frames stop, resumes normal phases when restarted |
| H3 wire pulled | `dec2_h3_wire.csv` | same, Pi pin 8 unplugged during the run | **1/1**: flashing red while unplugged (Pi shows LINK_ERROR from about 10 s to 40 s), recovers by itself when plugged back |
| H5 preemption from W | `dec2_h5_preempt.csv` | `preempt_test.py --trials 5` | **5/5**: from N-S green, E-W green after 3146 ms mean (max 3152). Always 2 -> 0 -> 3 (yellow 2 s, all red 1 s) |
| H5 preemption from N | `dec2_h5_preempt_N.csv` | `preempt_test.py --trials 5 --dir N` | **5/5**: from E-W green, N-S green after 3149 ms mean (max 3153). Always 4 -> 0 -> 1 |
| H5 from N, first try | `dec2_h5_preempt_N_bug.csv` | same | 0/5, see below |

The first H7 run in the session (20/30) is not a firmware failure: the test script sent only 5
normal frames before each round, but the STM32 needs 10 in a row to leave safe mode, so it refused
the valid requests too (reason 06). Fixed in `h7_test.py` (15 frames); the second run is the result.

About 3000 ms of the preemption time is the required yellow (2 s) and all red (1 s); the system
itself adds about 150 ms, with about 6 ms of variation.

### Issue found: emergency replay counter not reset after a Pi restart

`dec2_h5_preempt_N_bug.csv`: every emergency from N was refused as a replay. The test restarts its
sequence numbers at 30000, below the last emergency of the W run (about 30400), and the STM32 keeps
`last_emergency_sequence` across link losses. Only rejected frames arrived, so after 300 ms the STM32
fell back to safe mode (flashing red, phase 0), which is the `3 -> 0 -> 3` seen. No yellow was
skipped: entering safe mode is the designed fallback. The same would happen to `pi_link.py` after a
restart. After a RESET of the Nucleo the N run passed 5/5.

Fix (Ahmed's `main.c`, `CheckLinkTimeout`): also set `emergency_sequence_initialized = 0` when the
link is lost, like the normal sequence counter. Trade-off: replay protection restarts after a link
loss, but the STM32 must first go through safe mode and 10 good frames.
