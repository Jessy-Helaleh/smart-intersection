"""Laptop side: capture the microphone and stream it to the Pi over the cable.

Audio format matches ai/siren/features.py: 16 kHz, mono, 16-bit PCM.

Usage (on the Asus, in the repo root):
    pip install sounddevice
    python role-a/audio/send_audio.py               # default host 192.168.137.50:5000
    python role-a/audio/send_audio.py --list        # list microphones
    python role-a/audio/send_audio.py --device 1    # pick a specific microphone
"""
import argparse
import math
import queue
import socket
import struct
import sys

import sounddevice as sd

SR = 16000        # must match the siren model
BLOCK = 1600      # 0.1 s of audio per packet


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="192.168.137.50")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--device", type=int, default=None, help="microphone index (see --list)")
    ap.add_argument("--list", action="store_true", help="list audio devices and exit")
    args = ap.parse_args()

    if args.list:
        print(sd.query_devices())
        return

    q = queue.Queue()

    def callback(indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        q.put(bytes(indata))

    print(f"Connecting to {args.host}:{args.port} ...")
    sock = socket.create_connection((args.host, args.port), timeout=5)
    sock.settimeout(None)
    print("Connected. Streaming microphone (Ctrl+C to stop).")

    with sd.RawInputStream(samplerate=SR, channels=1, dtype="int16",
                           blocksize=BLOCK, device=args.device, callback=callback):
        try:
            while True:
                chunk = q.get()
                sock.sendall(chunk)
                n = len(chunk) // 2
                samples = struct.unpack(f"<{n}h", chunk)
                rms = math.sqrt(sum(s * s for s in samples) / n) if n else 0
                bar = "#" * min(50, int(rms / 300))
                print(f"\rlevel {int(rms):5d} {bar:<50}", end="", flush=True)
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            sock.close()


if __name__ == "__main__":
    main()
