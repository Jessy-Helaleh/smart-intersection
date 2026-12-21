# Pi ↔ STM32 Protocol — v0 Sketch

Rough draft at project launch. Refine into v1 during week 2 (owned by Role C, used by A and B).

## Transport (TBD — decide by Nov 6 at the latest)

- Default: serial (UART) link, Pi ↔ Nucleo.
- Stretch goal: Ethernet UDP via FreeRTOS-Plus-TCP, if time and setup allow. Fall back to serial if not working by week 7.

## Frame format (draft)

Fixed-length frames, containing at minimum:

| Field | Purpose |
|---|---|
| Sequence number | Detect dropped/out-of-order frames |
| Payload (phase request / status) | The actual command or data |
| CRC checksum | Detect corrupted frames |

## Heartbeat

- Pi sends a heartbeat frame at a regular rate (target: 10 Hz, confirm/adjust in v1).
- STM32 side (Role B's monitor) treats heartbeat loss beyond a timeout (target: 300 ms , confirm/adjust in v1) as a trigger for degraded mode (flashing red), per safety property P7.

## Preemption requests

- Must include an authentication tag (HMAC/signature via SPARKNaCl)  unauthenticated requests are rejected per P6.
- Vision+audio fusion decision happens on the Pi side (Role A) before a preemption request is even sent.

## Open questions for v1 (week 2)

- Exact frame length and field byte layout.
- Final heartbeat rate and timeout value.
- Ethernet vs. serial final decision and fallback plan.
- Error-handling behavior on a single corrupted frame vs. sustained frame loss.

---
*v0 — sketched at project launch (J0). Owner: Role C, in coordination with A (sender) and B (receiver/validator).*

---

## Final version — where to find it (updated Dec 19, 2026)

The v0 sketch above is kept unchanged. The protocol actually used is on the `role-c-daniella` branch:

- **v1** — `docs/protocol/protocole-v1.md` (Oct 23): fixed-length ASCII frames, CRC-16, sequence numbers, reason codes.
- **v2** — `docs/protocol/protocole-v2.md` (Nov 10, final version Dec 6): how the emergency authentication tag is computed and checked.

### Answers to the open questions above

| Open question (v0) | Final answer | Date |
|---|---|---|
| Frame length and layout | `$TL` (Pi → STM32) 57 bytes, `$ACK` (STM32 → Pi) 37 bytes, readable ASCII | Oct 23 (v1) |
| Checksum | CRC-16 instead of XOR | Oct 23 (v1) |
| Heartbeat rate and timeout | 10 Hz; flashing red after 300 ms with no valid frame; back to normal after 10 valid frames in a row, then all-red | Oct 23 (v1) |
| Ethernet vs. serial | Serial UART, 115200 baud 8N1, 3 wires; Ethernet left as future work (no Ethernet frame received by week 7) | Nov 4–10 |
| Phase numbers | 0 all-red, 1 green N-S, 2 yellow N-S, 3 green E-W, 4 yellow E-W; the Pi only proposes 0, 1 or 3 | Nov 10 |
| Emergency authentication | HMAC-SHA-256 truncated to 64 bits (16 hex digits) over bytes 1–34 of `$TL`, checked with SPARKNaCl on the STM32; normal frames not authenticated | Nov 24 (tag scheme), Dec 1 (reason codes), Dec 6 (v2 final) |
| Replay | An emergency is accepted only if its sequence number is higher than the last accepted one. Two known issues: (1) the sequence number wraps after about 1 h 49, so a recorded emergency could be replayed after a full turn — the epoch counter of v2 is not implemented; (2) the counter is kept after a Pi restart, so real emergencies are refused (found Dec 2, seen again Dec 7). The team reports a fix after Dec 7, but the fixed code is not in the repository; workaround used: reset the Nucleo before starting `pi_link` | Dec 2, Dec 7 |

Physical link verified in both directions on Nov 11 (Pi `/dev/ser1` ↔ Nucleo USART2, PD5/PD6 on CN9). An earlier note (Nov 10) used USART3 (PB10/PB11); USART2 is what was used from Nov 11 on.
