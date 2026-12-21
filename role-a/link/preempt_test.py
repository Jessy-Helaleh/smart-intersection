"""Role A, H5: preemption test without the camera. Run on the Pi (QNX), with pi_link.py and
mac_key.txt in the same folder, and NO other program using the serial port.

Usage:  python3 preempt_test.py --port /dev/ser1 [--dir W] [--trials 5] [--out preempt.csv]
Each trial, at 10 frames per second:
  1. normal frames asking for N-S green (phase 1) until the STM32 shows phase 1 (max 15 s),
  2. signed emergency frames from --dir for --hold seconds (default 6 s),
  3. normal frames again for --after seconds (default 5 s).
An emergency from E or W must bring phase 3 (E-W green); from N or S, phase 1 (so start from
phase 3 instead). For each trial it prints the time from the first emergency frame to the
STM32 reporting the emergency's green, and logs every frame and $ACK to the CSV.
"""
import argparse
import csv
import os
import select
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pi_link  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", required=True)
    ap.add_argument("--dir", default="W", choices=["N", "S", "E", "W"])
    ap.add_argument("--trials", type=int, default=5)
    ap.add_argument("--hold", type=float, default=6.0)
    ap.add_argument("--after", type=float, default=5.0)
    ap.add_argument("--out", default="preempt.csv")
    args = ap.parse_args()

    key_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mac_key.txt")
    pi_link.MAC_KEY = bytes.fromhex(open(key_file).read().strip())
    target = 3 if args.dir in ("E", "W") else 1      # green phase the emergency should get
    start_phase = 1 if target == 3 else 3            # start from the other axis

    fd = pi_link.open_serial(args.port)
    out = open(args.out, "w", newline="")
    w = csv.writer(out)
    w.writerow(["trial", "t_ms", "stage", "seq", "sent_phase", "emergency", "ack_seq", "ack_phase",
                "decision", "reason", "stm_ms"])
    seq, rx = 30000, ""
    results = []

    def step(trial, t0, stage, phase, emergency):
        nonlocal seq, rx
        frame = pi_link.build_tl(seq, 0, 0, 0, 0, phase, emergency=emergency,
                                 direction=args.dir, confidence=90)
        os.write(fd, frame.encode("ascii"))
        sent_seq = seq
        seq += 1
        end = time.monotonic() + 0.1
        acks = []
        while time.monotonic() < end:
            r, _, _ = select.select([fd], [], [], max(0.0, end - time.monotonic()))
            if r:
                try:
                    rx += os.read(fd, 512).decode("ascii", "replace")
                except BlockingIOError:
                    pass
            while "\n" in rx:
                line, rx = rx.split("\n", 1)
                s = line.find("$ACK")
                if s >= 0:
                    a = pi_link.parse_ack(line[s:])
                    if a:
                        acks.append(a)
        t_ms = (time.monotonic() - t0) * 1000.0
        for a in acks or [None]:
            w.writerow([trial, "%.0f" % t_ms, stage, sent_seq, phase, int(emergency),
                        a["seq"] if a else "", a["phase"] if a else "", a["decision"] if a else "NO_ACK",
                        a["reason"] if a else "", a["stm_ms"] if a else ""])
        return acks[-1] if acks else None, t_ms

    for trial in range(1, args.trials + 1):
        t0 = time.monotonic()
        # 1. settle on the other axis
        settle_end = time.monotonic() + 15
        a = None
        while time.monotonic() < settle_end:
            a, _ = step(trial, t0, "before", start_phase, False)
            if a and a["phase"] == start_phase and a["decision"] == "ACC":
                break
        if not (a and a["phase"] == start_phase):
            print("trial %d: STM32 never showed phase %d before the emergency (last ACK: %s)"
                  % (trial, start_phase, a))
            continue
        # 2. emergency
        t_emerg = time.monotonic()
        reached, phases = None, []
        while time.monotonic() - t_emerg < args.hold:
            a, _ = step(trial, t0, "emergency", target, True)
            if a:
                if not phases or phases[-1] != a["phase"]:
                    phases.append(a["phase"])
                if reached is None and a["phase"] == target:
                    reached = (time.monotonic() - t_emerg) * 1000.0
        # 3. back to normal
        after = time.monotonic()
        while time.monotonic() - after < args.after:
            a, _ = step(trial, t0, "after", start_phase, False)
            if a and (not phases or phases[-1] != a["phase"]):
                phases.append(a["phase"])
        seqtxt = " -> ".join("%d" % p for p in phases)
        if reached is None:
            print("trial %d  emergency from %s: phase %d NOT reached in %.0f s   phases: %s"
                  % (trial, args.dir, target, args.hold, seqtxt))
        else:
            print("trial %d  emergency from %s: green (phase %d) after %.0f ms   phases: %s"
                  % (trial, args.dir, target, reached, seqtxt))
        results.append(reached)
    out.close()
    got = [r for r in results if r is not None]
    if got:
        print("\n%d / %d trials reached the emergency green; mean %.0f ms, max %.0f ms. Log: %s"
              % (len(got), args.trials, sum(got) / len(got), max(got), args.out))
    else:
        print("\nNo trial reached the emergency green. Log: %s" % args.out)


if __name__ == "__main__":
    main()
