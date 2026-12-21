"""Étapes 2 et 3 — Petit CNN sirène / non-sirène + évaluation.

Protocole : validation croisée sur les 10 plis officiels d'UrbanSound8K
(jamais de mélange entre plis, sinon des extraits d'un même enregistrement
se retrouvent en entraînement ET en test). Pour le pli de test k :
validation = pli suivant, entraînement = les 8 autres.

Choix importants :
- chaque clip est centré sur sa propre moyenne (indépendant du volume) ;
- le meilleur modèle est choisi sur l'AUC de validation ;
- le seuil de décision est choisi sur la validation (pas fixé à 0.5) ;
- augmentation : décalage temporel + masques fréquence/temps (SpecAugment).

Le modèle du pli de test 10 est toujours sauvegardé (ai/models/siren_cnn.pt
+ siren_cnn.json). L'export ONNX se fait ensuite avec export_onnx.py.

Usage (depuis la racine du dépôt) :
    python ai/siren/train.py --quick        # pli 10 seulement
    python ai/siren/train.py                # 10 plis complets (pour le rapport)
"""
import argparse
import csv
import json
import os
import time

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import (confusion_matrix, precision_recall_fscore_support,
                             roc_auc_score)

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "models")
RESULTS = os.path.join(HERE, "results")


class SirenCNN(nn.Module):
    """~25 k paramètres : assez petit pour un Raspberry Pi sous QNX."""

    def __init__(self):
        super().__init__()

        def block(c_in, c_out):
            return nn.Sequential(nn.Conv2d(c_in, c_out, 3, padding=1),
                                 nn.BatchNorm2d(c_out), nn.ReLU(), nn.MaxPool2d(2))

        self.features = nn.Sequential(block(1, 16), block(16, 32), block(32, 64))
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(),
                                  nn.Dropout(0.3), nn.Linear(64, 1))

    def forward(self, x):                       # x : (B, 1, 64, 126)
        return self.head(self.features(x)).squeeze(1)   # logit


def normalize(X, std):
    """Centre chaque clip sur sa moyenne, puis divise par un écart-type global.
    Même opération à refaire sur QNX avant l'inférence."""
    return (X - X.mean(axis=(1, 2), keepdims=True)) / std


def pick_device():
    if torch.backends.mps.is_available():       # GPU du Mac M1
        return torch.device("mps")
    if torch.cuda.is_available():
        return torch.device("cuda")
    return torch.device("cpu")


def predict(model, X, device, bs=256):
    model.eval()
    out = []
    with torch.no_grad():
        for i in range(0, len(X), bs):
            xb = torch.from_numpy(X[i:i + bs]).unsqueeze(1).to(device)
            out.append(torch.sigmoid(model(xb)).cpu().numpy())
    return np.concatenate(out)


def metrics(y, p, thr=0.5):
    pred = (p >= thr).astype(int)
    prec, rec, f1, _ = precision_recall_fscore_support(y, pred, average="binary",
                                                       zero_division=0)
    auc = roc_auc_score(y, p) if len(set(y)) > 1 else float("nan")
    return {"accuracy": float((pred == y).mean()), "precision": float(prec),
            "recall": float(rec), "f1": float(f1), "auc": float(auc)}


def best_threshold(y, p, target_recall=None):
    """Seuil choisi sur la validation.
    - par défaut : celui qui maximise le F1 ;
    - avec target_recall : le plus haut seuil qui garde au moins ce rappel
      (rater une ambulance coûte plus cher qu'une fausse alerte)."""
    grid = np.linspace(0.01, 0.99, 99)
    if target_recall is not None:
        ok = [t for t in grid if metrics(y, p, t)["recall"] >= target_recall]
        return float(max(ok)) if ok else float(grid[0])
    f1s = [metrics(y, p, t)["f1"] for t in grid]
    return float(grid[int(np.argmax(f1s))])


def spec_augment(xb, rng):
    """Décalage temporel + un masque de fréquences + un masque de temps."""
    xb = torch.roll(xb, shifts=int(rng.integers(-20, 21)), dims=3)
    xb = xb.clone()
    f0, fw = int(rng.integers(0, 56)), int(rng.integers(0, 9))
    t0, tw = int(rng.integers(0, 110)), int(rng.integers(0, 17))
    xb[:, :, f0:f0 + fw, :] = 0
    xb[:, :, :, t0:t0 + tw] = 0
    return xb


def run_fold(test_fold, data, args, device):
    X, y, fold = data["X"].astype(np.float32), data["y_siren"], data["fold"]
    val_fold = test_fold % 10 + 1
    tr = (fold != test_fold) & (fold != val_fold)
    va, te = fold == val_fold, fold == test_fold

    # Écart-type calculé sur l'entraînement seulement
    centered = X[tr] - X[tr].mean(axis=(1, 2), keepdims=True)
    std = float(centered.std())
    Xn = normalize(X, std).astype(np.float32)

    torch.manual_seed(args.seed)
    model = SirenCNN().to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.epochs)
    pos_weight = torch.tensor((y[tr] == 0).sum() / max((y[tr] == 1).sum(), 1),
                              dtype=torch.float32, device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)   # classes déséquilibrées

    Xtr = torch.from_numpy(Xn[tr]).unsqueeze(1)
    ytr = torch.from_numpy(y[tr].astype(np.float32))
    rng = np.random.default_rng(args.seed)

    best_auc, best_state = -1.0, None
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = rng.permutation(len(Xtr))
        losses = []
        for i in range(0, len(order), args.batch):
            idx = order[i:i + args.batch]
            xb = spec_augment(Xtr[idx], rng).to(device)
            yb = ytr[idx].to(device)
            opt.zero_grad()
            loss = loss_fn(model(xb), yb)
            loss.backward()
            opt.step()
            losses.append(loss.item())
        sched.step()

        val = metrics(y[va], predict(model, Xn[va], device))
        if val["auc"] > best_auc:
            best_auc = val["auc"]
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
        print(f"  pli {test_fold} | époque {epoch:2d} | perte {np.mean(losses):.3f} "
              f"| AUC val {val['auc']:.3f}")

    model.load_state_dict(best_state)
    thr = best_threshold(y[va], predict(model, Xn[va], device), args.target_recall)
    p_te = predict(model, Xn[te], device)
    res = metrics(y[te], p_te, thr)
    res["threshold"] = thr
    cm = confusion_matrix(y[te], (p_te >= thr).astype(int), labels=[0, 1])
    return model, res, cm, std, thr


def save_model(model, std, thr):
    os.makedirs(MODELS, exist_ok=True)
    torch.save(model.cpu().state_dict(), os.path.join(MODELS, "siren_cnn.pt"))
    with open(os.path.join(MODELS, "siren_cnn.json"), "w") as f:
        json.dump({"sr": 16000, "duration_s": 4.0, "n_mels": 64, "n_fft": 1024,
                   "hop": 512, "input_shape": [1, 1, 64, 126],
                   "normalization": "x = (logmel_db - mean(logmel_db)) / norm_std",
                   "norm_std": std, "threshold": thr,
                   "output": "logit -> sigmoid = P(sirène)"}, f, indent=2)
    print("Modèle sauvegardé : ai/models/siren_cnn.pt (+ siren_cnn.json)")
    print("Export ONNX : python ai/siren/export_onnx.py")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default=os.path.join(HERE, "features.npz"))
    ap.add_argument("--quick", action="store_true", help="pli de test 10 seulement")
    ap.add_argument("--folds", type=int, nargs="*", help="plis de test à évaluer")
    ap.add_argument("--epochs", type=int, default=30)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--target-recall", type=float, default=None,
                    help="ex. 0.9 : seuil choisi pour garder ce rappel sur la validation")
    args = ap.parse_args()

    folds = args.folds or ([10] if args.quick else list(range(1, 11)))
    device = pick_device()
    print("Appareil :", device)
    data = np.load(args.features)

    os.makedirs(RESULTS, exist_ok=True)
    rows, cm_total = [], np.zeros((2, 2), dtype=int)
    for k in folds:
        t0 = time.time()
        model, res, cm, std, thr = run_fold(k, data, args, device)
        res = {"test_fold": k, **{m: round(v, 4) for m, v in res.items()},
               "seconds": round(time.time() - t0)}
        rows.append(res)
        cm_total += cm
        print("  =>", res)
        if k == 10:
            save_model(model, std, thr)

    with open(os.path.join(RESULTS, "cv_results.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    print(f"\n=== Sirène vs reste — {len(rows)} pli(s) de test ===")
    for m in ("accuracy", "precision", "recall", "f1", "auc"):
        v = [r[m] for r in rows]
        print(f"{m:9s}: {np.mean(v):.3f} ± {np.std(v):.3f}")
    print("Matrice de confusion (lignes = vrai, colonnes = prédit ; 0 = autre, 1 = sirène)")
    print(cm_total)


if __name__ == "__main__":
    main()