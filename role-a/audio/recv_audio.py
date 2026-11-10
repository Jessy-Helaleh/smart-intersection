"""Pi side (QNX): receive the laptop's microphone stream over the cable.

Standard library only, so it runs on the QNX quick start image as-is.
Prints a live sound level and saves the first N seconds to a WAV file
so you can copy it back and listen to it.

Audio format matches ai/siren/features.py: 16 kHz, mono, 16-bit PCM.

Usage (on the Pi):
    python3 recv_audio.py                  # listen on port 5000, save 10 s to test.wav
    python3 recv_audio.py --seconds 20 --out mic.wav
"""
import argparse
import array
import math
import socket
import sys
import wave

SR = 16000
BYTES_PER_SEC = SR * 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--seconds", type=float, default=10.0, help="how much audio to save")
    ap.add_argument("--out", default="test.wav")
    args = ap.parse_args()

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", args.port))
    srv.listen(1)
    print(f"Waiting for the laptop on port {args.port} ...")
    conn, addr = srv.accept()
    print(f"Laptop connected from {addr[0]}. Receiving audio (Ctrl+C to stop).")

    to_save = int(args.seconds * BYTES_PER_SEC)
    wav = wave.open(args.out, "wb")
    wav.setnchannels(1)
    wav.setsampwidth(2)
    wav.setframerate(SR)
    saved = 0
    total = 0
    pending = b""

    try:
        while True:
            data = conn.recv(4096)
            if not data:
                print("\nLaptop disconnected.")
                break
            total += len(data)
            if saved < to_save:
                part = data[: to_save - saved]
                wav.writeframes(part)
                saved += len(part)
                if saved >= to_save:
                    wav.close()
                    print(f"\nSaved {args.seconds:.0f} s of audio to {args.out}")

            # live level every 0.1 s of audio
            pending += data
            step = SR // 10 * 2
            while len(pending) >= step:
                block, pending = pending[:step], pending[step:]
                s = array.array("h")
                s.frombytes(block)
                if sys.byteorder == "big":
                    s.byteswap()
                rms = math.sqrt(sum(x * x for x in s) / len(s))
                bar = "#" * min(50, int(rms / 300))
                print(f"\r{total / BYTES_PER_SEC:6.1f} s  level {int(rms):5d} {bar:<50}",
                      end="", flush=True)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        if saved < to_save:
            wav.close()
            print(f"Saved {saved / BYTES_PER_SEC:.1f} s of audio to {args.out}")
        conn.close()
        srv.close()


if __name__ == "__main__":
    main()
