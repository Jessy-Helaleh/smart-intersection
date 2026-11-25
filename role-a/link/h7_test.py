"""Role A, H7 (and P6): send valid, forged and replayed emergency frames to the STM32 and
show its $ACK for each. Run on the Pi (QNX), with pi_link.py and mac_key.txt in the same folder,
and NO other program using the serial port.

Usage:  python3 h7_test.py --port /dev/ser1 [--rounds 10]
Each round sends, in order (fresh sequence numbers each round):
  1. a valid emergency request (right tag)            -> expected ACC
  2. the same with a forged tag (CRC still correct)   -> expected REJ (bad MAC)
  3. a replay of request 1 (old seq, valid tag)       -> expected REJ (replay)
Results go to h7_results.csv: round, kind, seq, sent frame, ACK line, decision, reason, round-trip ms.
Before each round it sends --warmup normal heartbeat frames (default 15). The STM32 obeys only
after 10 good frames in a row, and a rejected frame restarts that count while it is in safe mode,
so fewer than 10 would leave it in safe mode and every request would be refused (reason 06).
"""
import argparse
import csv
import os
import sys
import termios
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_link  # noqa: E402  (build_tl, parse_ack, crc16, MAC key loading)


def open_port(path):
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY)
    a = termios.tcgetattr(fd)
    a[0] = a[1] = a[3] = 0
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[4] = a[5] = termios.B115200
    a[6][termios.VMIN] = 0
    a[6][termios.VTIME] = 1
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIOFLUSH)
    return fd


def send_and_wait(fd, frame, timeout=0.3):
    """Send one frame; return (ack_line or '', round-trip ms)."""
    t0 = time.monotonic()
    os.write(fd, frame.encode("ascii"))
    buf = b""
    while time.monotonic() - t0 < timeout:
        buf += os.read(fd, 128)
        if b"\n" in buf:
            line = buf.split(b"\n")[0].decode("ascii", "replace") + "\n"
            return line, (time.monotonic() - t0) * 1000.0
    return buf.decode("ascii", "replace"), (time.monotonic() - t0) * 1000.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--rounds", type=int, default=10)
    ap.add_argument("--start-seq", type=int, default=20000)
    ap.add_argument("--out", default="h7_results.csv")
    ap.add_argument("--warmup", type=int, default=15, help="heartbeat frames before each round (>= 10)")
    args = ap.parse_args()

    key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mac_key.txt")
    pi_link.MAC_KEY = bytes.fromhex(open(key_file).read().strip())

    fd = open_port(args.port)
    out = open(args.out, "w", newline="")
    w = csv.writer(out)
    w.writerow(["round", "kind", "seq", "sent", "ack", "decision", "reason", "rtt_ms"])
    seq = args.start_seq
    ok = 0
    total = 0
    for r in range(1, args.rounds + 1):
        for _ in range(args.warmup):                         # heartbeats, no emergency: leave safe mode
            pi_link.build_tl  # keep import used
            send_and_wait(fd, pi_link.build_tl(seq, 1, 1, 0, 0, 1), 0.1)
            seq += 1
            time.sleep(0.1)
        valid = pi_link.build_tl(seq, 2, 1, 0, 1, 3, emergency=True, direction="W", confidence=90)
        seq += 1
        body = valid[1:valid.index("*")]
        forged_body = body[:-16] + "0123456789ABCDEF"
        forged = "$%s*%s\n" % (forged_body, pi_link.crc16(forged_body))
        forged_seq_frame = forged.replace("TL,1,%05d" % (seq - 1), "TL,1,%05d" % seq)
        fb = forged_seq_frame[1:forged_seq_frame.index("*")]
        forged = "$%s*%s\n" % (fb, pi_link.crc16(fb))
        seq += 1
        for kind, frame, expect in (("valid", valid, "ACC"), ("forged", forged, "REJ"), ("replay", valid, "REJ")):
            ack, rtt = send_and_wait(fd, frame)
            p = pi_link.parse_ack(ack) if ack.startswith("$ACK") else None
            dec = p["decision"] if p else "NO_VALID_ACK"
            reason = p["reason"] if p else ""
            total += 1
            ok += dec == expect
            w.writerow([r, kind, frame[6:11], frame.strip(), ack.strip(), dec, reason, "%.2f" % rtt])
            print("round %2d  %-6s  expected %s  got %-12s reason %-2s  %.1f ms" % (r, kind, expect, dec, reason, rtt))
            time.sleep(0.1)
    out.close()
    print("\n%d / %d as expected. Results in %s" % (ok, total, args.out))


if __name__ == "__main__":
    main()
