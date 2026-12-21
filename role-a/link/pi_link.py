"""Rôle A — Liaison Pi → STM32 (protocole v1 de Daniella) + décision par pression maximale.

Runs on the Raspberry Pi under QNX with plain Python 3 (standard library only).

Every 100 ms (10 Hz, EX01) it:
  1. reads the latest car counts sent by car_counter over UDP (127.0.0.1:6000),
  2. chooses the phase to propose with the max-pressure rule (plan, section 7.1),
  3. sends one $TL frame (57 bytes, CRC-16/CCITT-FALSE) on the serial port,
  4. reads the $ACK replies, checks their CRC, and tracks the phase really shown,
  5. logs every frame in the shared CSV format (protocol v1, section 10).

Phases (Ahmed's list, Nov 2): 0 all-red, 1 green N-S, 2 yellow N-S, 3 green E-W, 4 yellow E-W.
The Pi only ever proposes 0, 1 or 3. Yellow and all-red are handled by the STM32 monitor.

Every second it also writes the counts and the light to <log>_counts.csv (H2 analysis).

Usage on the Pi:
  python3 pi_link.py --port /dev/ser1                 # real link, counts from car_counter
  python3 pi_link.py --port /dev/ser1 --fixed-phase 1 # wiring test: always propose green N-S
  python3 pi_link.py --dry-run                        # no serial port: show decisions only
  python3 pi_link.py --dry-run --show-frames          # ... and print every $TL frame
  python3 pi_link.py --port /dev/ser1 --fixed-cycle 30  # H2 baseline: switch every 30 s, ignore counts

Emergency preemption: when car_counter reports a flashing light on a road, the Pi proposes
green for that road's axis at once and sets the emergency fields of $TL (field 7 = 1, direction,
confidence) and the authentication tag (P6, H7):
  tag = first 8 bytes of HMAC-SHA-256(key, signed), as 16 uppercase hex characters, where
  signed = the ASCII characters between '$' and the tag, i.e. "TL,1,SSSSS,NN,SS,EE,WW,1,D,CCC,PP,"
  (sequence number included, so a replayed frame is caught by the STM32's increasing-seq check).
  HMAC-SHA-256 is what SPARKNaCl.MAC provides on the STM32 side. Demo key: --mac-key (64 hex chars)
  or the file mac_key.txt next to this script. Frames without an emergency keep a zero tag.
"""
import argparse
import binascii
import hashlib
import hmac
import csv
import json
import os
import select
import signal
import socket
import sys
import time

# ---------- Protocol v1 ----------

ALL_RED, GREEN_NS, YELLOW_NS, GREEN_EW, YELLOW_EW = 0, 1, 2, 3, 4
TL_LEN, ACK_LEN = 57, 37
ZERO_TAG = "0" * 16


def crc16(text):
    """CRC-16/CCITT-FALSE over the characters between '$' and '*' (check value 29B1)."""
    return "%04X" % binascii.crc_hqx(text.encode("ascii"), 0xFFFF)


MAC_KEY = None    # bytes, set in main() from --mac-key or mac_key.txt


def mac_tag(signed, key):
    """First 8 bytes of HMAC-SHA-256(key, signed) as 16 uppercase hex characters."""
    return hmac.new(key, signed.encode("ascii"), hashlib.sha256).hexdigest()[:16].upper()


def build_tl(seq, n, s, e, w, phase, emergency=False, direction="-", confidence=0, tag=None):
    """Build one 57-byte $TL frame, newline included. Note the order: N, S, E, W."""
    clamp = lambda v: max(0, min(99, int(v)))
    if not emergency:
        direction, confidence, tag = "-", 0, ZERO_TAG
    signed = "TL,1,%05d,%02d,%02d,%02d,%02d,%d,%s,%03d,%02d," % (
        seq % 65536, clamp(n), clamp(s), clamp(e), clamp(w), 1 if emergency else 0, direction,
        confidence, phase)
    if tag is None:
        tag = mac_tag(signed, MAC_KEY) if (emergency and MAC_KEY) else ZERO_TAG
    body = signed + tag
    frame = "$%s*%s\n" % (body, crc16(body))
    assert len(frame) == TL_LEN, len(frame)
    return frame


def parse_ack(line):
    """Return a dict for a valid 37-byte $ACK line, else None (bad length, format or CRC)."""
    if not line.endswith("\n"):
        line += "\n"
    if len(line) != ACK_LEN or not line.startswith("$ACK,1,") or line[31] != "*":
        return None
    body, crc = line[1:31], line[32:36]
    if crc16(body) != crc:
        return None
    try:
        return {
            "seq": int(line[7:12]),
            "phase": int(line[13:15]),
            "decision": line[16:19],
            "reason": line[20:22],
            "stm_ms": int(line[23:31]),
        }
    except ValueError:
        return None


# ---------- Serial port (POSIX termios, works on QNX) ----------

def open_serial(path, baud=115200):
    import termios
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    attrs = termios.tcgetattr(fd)
    attrs[0] = 0                                                    # iflag: raw input
    attrs[1] = 0                                                    # oflag: raw output
    attrs[2] = termios.CS8 | termios.CREAD | termios.CLOCAL         # 8N1, no flow control
    attrs[3] = 0                                                    # lflag: no echo, not canonical
    speed = getattr(termios, "B%d" % baud)
    attrs[4] = attrs[5] = speed
    attrs[6][termios.VMIN] = 0
    attrs[6][termios.VTIME] = 0
    termios.tcsetattr(fd, termios.TCSANOW, attrs)
    termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


# ---------- Max-pressure decision (plan 7.1) ----------

class MaxPressure:
    """Green goes to the axis with more waiting cars, within min and max green times."""

    def __init__(self, min_green=5.0, max_green=30.0):
        self.min_green, self.max_green = min_green, max_green
        self.target = GREEN_NS
        self.since = time.monotonic()

    def decide(self, counts, now):
        ns = counts["N"] + counts["S"]
        ew = counts["E"] + counts["W"]
        held = now - self.since
        other = GREEN_EW if self.target == GREEN_NS else GREEN_NS
        mine, theirs = (ns, ew) if self.target == GREEN_NS else (ew, ns)
        switch = False
        if held >= self.min_green and theirs > mine:
            switch = True                                   # the other axis is more loaded
        elif held >= self.max_green and theirs > 0:
            switch = True                                   # nobody waits forever
        if switch:
            self.target, self.since = other, now
        return self.target


class FixedCycle:
    """H2 baseline: alternate N-S and E-W green every `period` seconds, whatever the counts."""

    def __init__(self, period=30.0):
        self.period = period
        self.target = GREEN_NS
        self.since = time.monotonic()

    def decide(self, counts, now):
        if now - self.since >= self.period:
            self.target = GREEN_EW if self.target == GREEN_NS else GREEN_NS
            self.since = now
        return self.target


PHASE_NAMES = {ALL_RED: "ALL RED", GREEN_NS: "GREEN N-S", GREEN_EW: "GREEN E-W"}


# ---------- Main loop ----------

def _stop_on_term(signum, frame):
    raise KeyboardInterrupt        # SIGTERM (e.g. from a script) stops cleanly, like Ctrl+C


def main():
    signal.signal(signal.SIGTERM, _stop_on_term)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", default="/dev/ser1", help="serial device of the Pi UART")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--udp", type=int, default=6000, help="port where car_counter sends counts")
    ap.add_argument("--log", default="pi_link_log.csv")
    ap.add_argument("--counts-log", default=None,
                    help="CSV with the car counts and the light once per second (H2); "
                         "default: same name as --log with _counts")
    ap.add_argument("--fixed-phase", type=int, choices=[ALL_RED, GREEN_NS, GREEN_EW],
                    help="always propose this phase (wiring test)")
    ap.add_argument("--dry-run", action="store_true", help="no serial port: show decisions only")
    ap.add_argument("--mac-key", default=None, metavar="HEX64",
                    help="demo key for the emergency tag (32 bytes as 64 hex chars); default: mac_key.txt")
    ap.add_argument("--show-frames", action="store_true", help="print every $TL frame")
    ap.add_argument("--fixed-cycle", type=float, default=None, metavar="SECONDS",
                    help="H2 baseline: alternate N-S / E-W every SECONDS, ignoring the counts")
    ap.add_argument("--min-green", type=float, default=5.0)
    ap.add_argument("--max-green", type=float, default=30.0)
    args = ap.parse_args()
    global MAC_KEY
    key_hex = args.mac_key
    if key_hex is None:
        key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mac_key.txt")
        if os.path.exists(key_file):
            key_hex = open(key_file).read().strip()
    if key_hex:
        MAC_KEY = bytes.fromhex(key_hex)
        if len(MAC_KEY) != 32:
            raise SystemExit("--mac-key must be 32 bytes (64 hex characters)")
        print("Emergency tags: HMAC-SHA-256, first 8 bytes (key loaded)")
    else:
        print("Emergency tags: none (no key): the STM32 will reject emergency requests")

    fd = None if args.dry_run else open_serial(args.port, args.baud)

    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind(("127.0.0.1", args.udp))
    udp.setblocking(False)

    counts_path = args.counts_log or (os.path.splitext(args.log)[0] + "_counts.csv")
    counts_file = open(counts_path, "w", newline="")
    counts_log = csv.writer(counts_file)
    counts_log.writerow(["t_s", "N", "S", "E", "W", "waiting_NS", "waiting_EW", "phase_proposed",
                         "phase_active", "emergency", "policy"])
    log_file = open(args.log, "w", newline="")
    log = csv.writer(log_file)
    log.writerow(["side", "local_ms", "direction", "seq", "event", "phase_proposed",
                  "phase_active", "decision", "reason", "raw", "t_us"])
    us = lambda: "%d" % int((time.monotonic() - t0) * 1e6)

    policy_name = "fixed%g" % args.fixed_cycle if args.fixed_cycle is not None else "maxpressure"
    if args.fixed_cycle is not None:
        policy = FixedCycle(args.fixed_cycle)
        print("Policy: fixed cycle, %.0f s per axis (H2 baseline)" % args.fixed_cycle)
    else:
        policy = MaxPressure(args.min_green, args.max_green)
        print("Policy: max-pressure (min green %.0f s, max green %.0f s)" % (args.min_green, args.max_green))
    last_phase = None
    last_emergency = None
    counts = {"N": 0, "S": 0, "E": 0, "W": 0}
    counts_time = 0.0
    emergency = None            # (direction "N"/"E"/"S"/"W", confidence) or None
    seq, active, last_ack = 0, None, time.monotonic()
    link_error = False
    rx_buf = ""
    t0 = time.monotonic()
    next_send = t0
    ms = lambda: int((time.monotonic() - t0) * 1000)

    print("Sending $TL every 100 ms on %s. Ctrl+C to stop. Log: %s"
          % ("(dry run)" if fd is None else args.port, args.log))
    try:
        while True:
            now = time.monotonic()

            # 1. latest counts from car_counter (keep the newest datagram)
            while True:
                try:
                    data = udp.recv(1024)
                except (BlockingIOError, OSError):
                    break
                try:
                    msg = json.loads(data.decode())
                    if msg.get("ready"):
                        counts = {k: int(msg["counts"][k]) for k in "NSEW"}
                        counts_time = now
                        em = msg.get("emergency") or {}
                        zone = em.get("zone", "-")
                        emergency = (zone, int(em.get("conf", 0))) if zone in ("N", "E", "S", "W") else None
                except (ValueError, KeyError):
                    pass
            if now - counts_time > 2.0:
                counts = {"N": 0, "S": 0, "E": 0, "W": 0}     # stale vision: report nothing waiting
                emergency = None

            # 2-3. one frame every 100 ms
            if now >= next_send:
                next_send += 0.1
                if now - next_send > 0.1:                      # we fell behind: resynchronise
                    next_send = now + 0.1
                if args.fixed_phase is not None:
                    phase = args.fixed_phase
                elif emergency is not None:
                    # preemption: green for the emergency vehicle's axis, now
                    phase = GREEN_NS if emergency[0] in ("N", "S") else GREEN_EW
                    policy.target, policy.since = phase, now  # resume max-pressure from here afterwards
                else:
                    phase = policy.decide(counts, now)
                if emergency is not None and args.fixed_phase is None:
                    frame = build_tl(seq, counts["N"], counts["S"], counts["E"], counts["W"], phase,
                                     emergency=True, direction=emergency[0], confidence=emergency[1])
                else:
                    frame = build_tl(seq, counts["N"], counts["S"], counts["E"], counts["W"], phase)
                if fd is not None:
                    os.write(fd, frame.encode("ascii"))
                log.writerow(["PI", ms(), "TX", "%05d" % seq, "FRAME", "%02d" % phase, "", "", "", "", us()])
                em_now = emergency[0] if emergency is not None else None
                if em_now != last_emergency:                   # one line when an emergency starts/ends
                    if em_now is not None:
                        sys.stdout.write("\n%7.1fs  ** EMERGENCY from %s (confidence %d): preempting **\n"
                                         % (now - t0, em_now, emergency[1]))
                        log.writerow(["PI", ms(), "-", "%05d" % seq, "EMERGENCY", "%02d" % phase, "", "",
                                      "", "dir=%s conf=%d" % emergency])
                    else:
                        sys.stdout.write("\n%7.1fs  emergency over, back to normal control\n" % (now - t0))
                    last_emergency = em_now
                if phase != last_phase:                        # one clear line per light change
                    ns, ew = counts["N"] + counts["S"], counts["E"] + counts["W"]
                    sys.stdout.write("\n%7.1fs  -> %-9s  (waiting N-S=%d, E-W=%d)\n" % (
                        now - t0, PHASE_NAMES.get(phase, str(phase)), ns, ew))
                    log.writerow(["PI", ms(), "-", "%05d" % seq, "DECISION", "%02d" % phase, "", "",
                                  "", "NS=%d EW=%d" % (ns, ew)])
                    last_phase = phase
                if args.show_frames:
                    print(frame.strip())
                seq = (seq + 1) % 65536
                if seq % 10 == 0:                              # once per second: counts for H2
                    counts_log.writerow(["%.1f" % (now - t0), counts["N"], counts["S"], counts["E"], counts["W"],
                                         counts["N"] + counts["S"], counts["E"] + counts["W"], phase,
                                         "" if active is None else active,
                                         emergency[0] if emergency is not None else "-", policy_name])
                    counts_file.flush()
                if seq % 10 == 0:                              # status line once per second
                    sys.stdout.write("\rseq %05d  N=%d S=%d E=%d W=%d  proposed %d  active %s  %s   " % (
                        seq, counts["N"], counts["S"], counts["E"], counts["W"], phase,
                        "-" if active is None else active,
                        "LINK_ERROR" if link_error else ("link OK" if fd is not None else "")))
                    sys.stdout.flush()
                    log_file.flush()

            # 4. replies
            if fd is not None:
                wait = min(0.01, max(0.0, next_send - time.monotonic()))
                r, _, _ = select.select([fd], [], [], wait)
                if r:
                    try:
                        rx_buf += os.read(fd, 512).decode("ascii", "replace")
                    except BlockingIOError:
                        pass
                while "\n" in rx_buf:
                    line, rx_buf = rx_buf.split("\n", 1)
                    start = line.find("$ACK")
                    if start < 0:
                        continue
                    ack = parse_ack(line[start:])
                    if ack is None:
                        log.writerow(["PI", ms(), "RX", "", "DROP_FORMAT", "", "", "", "", line[start:]])
                        continue
                    active, last_ack = ack["phase"], time.monotonic()
                    link_error = False
                    event = {"ACC": "ACCEPT", "REJ": "REJECT", "SAF": "SAFE"}.get(ack["decision"], "OTHER")
                    log.writerow(["PI", ms(), "RX", "%05d" % ack["seq"], event, "", "%02d" % ack["phase"],
                                  ack["decision"], ack["reason"], ""])
                if time.monotonic() - last_ack > 0.3 and not link_error:
                    link_error = True
                    log.writerow(["PI", ms(), "-", "", "LINK_ERROR", "", "", "", "", ""])
            else:
                time.sleep(min(0.01, max(0.0, next_send - time.monotonic())))

    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        log_file.close()
        counts_file.close()
        if fd is not None:
            os.close(fd)


if __name__ == "__main__":
    main()
