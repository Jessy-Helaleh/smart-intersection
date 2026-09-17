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
