"""Étape 1 — Spectrogrammes log-mel pour UrbanSound8K.

Lit metadata/UrbanSound8K.csv, charge chaque clip, le ramène à 4 s à 16 kHz,
calcule un spectrogramme log-mel (64 bandes) et sauvegarde tout dans
ai/siren/features.npz (X, y_siren, fold, class_id).

Usage (depuis la racine du dépôt) :
    python ai/siren/features.py
"""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor

import librosa
import numpy as np
import pandas as pd

# Paramètres audio — à garder identiques sur QNX pour l'inférence
SR = 16000          # fréquence d'échantillonnage (Hz)
DURATION = 4.0      # durée fixe d'un clip (s)
N_MELS = 64         # bandes mel
N_FFT = 1024        # taille de la FFT
HOP = 512           # pas entre deux trames
N_SAMPLES = int(SR * DURATION)

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DATA = os.path.join(HERE, "..", "data", "UrbanSound8K")


def logmel(path: str) -> np.ndarray:
    y, _ = librosa.load(path, sr=SR, mono=True)
    if len(y) < N_SAMPLES:
        y = np.pad(y, (0, N_SAMPLES - len(y)))
    else:
        y = y[:N_SAMPLES]
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=N_FFT,
                                       hop_length=HOP, n_mels=N_MELS)
    return librosa.power_to_db(m, ref=1.0).astype(np.float32)   # (64, 126)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DEFAULT_DATA, help="dossier UrbanSound8K")
    ap.add_argument("--out", default=os.path.join(HERE, "features.npz"))
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    args = ap.parse_args()

    meta = pd.read_csv(os.path.join(args.data, "metadata", "UrbanSound8K.csv"))
    paths = [os.path.join(args.data, "audio", f"fold{f}", n)
             for f, n in zip(meta["fold"], meta["slice_file_name"])]
    print(f"{len(paths)} clips, dont {int((meta['class'] == 'siren').sum())} sirènes")

    feats = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for i, f in enumerate(pool.map(logmel, paths, chunksize=32), 1):
            feats.append(f)
            if i % 500 == 0 or i == len(paths):
                print(f"  {i}/{len(paths)}")

    np.savez_compressed(
        args.out,
        X=np.stack(feats).astype(np.float16),
        y_siren=(meta["class"] == "siren").to_numpy().astype(np.int64),
        fold=meta["fold"].to_numpy().astype(np.int64),
        class_id=meta["classID"].to_numpy().astype(np.int64),
    )
    print("Sauvegardé :", args.out)


if __name__ == "__main__":
    main()
