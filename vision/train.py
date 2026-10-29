"""
Entraîne le premier détecteur (YOLOv8 nano) sur les photos de jouets.

Apprentissage par transfert (plan, section 7.2) : on part d'un modèle déjà
entraîné sur COCO, qui connaît déjà les voitures, et on l'ajuste à nos jouets.

Usage (depuis le dossier smart-intersection, après prepare_dataset.py) :
    python vision/train.py                 (50 époques)
    python vision/train.py --epochs 100
    python vision/train.py --device cpu    (si le GPU du Mac donne une erreur)

Résultats : vision/runs/<nom>/  (courbes, matrice de confusion, exemples)
Modèle    : vision/runs/<nom>/weights/best.pt  et  best.onnx
"""
import argparse
from pathlib import Path

import torch
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epochs", type=int, default=50)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--name", default="run1_cars")
    ap.add_argument("--device", default=None, help="mps, cpu... (auto par défaut)")
    args = ap.parse_args()

    if args.device:
        device = args.device
    elif torch.backends.mps.is_available():
        device = "mps"          # GPU du Mac M1
    elif torch.cuda.is_available():
        device = 0
    else:
        device = "cpu"
    print("Appareil :", device)

    model = YOLO("yolov8n.pt")  # modèle pré-entraîné, téléchargé au premier lancement
    model.train(
        data=str(ROOT / "data.yaml"),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=8,
        device=device,
        project=str(ROOT / "runs"),
        name=args.name,
        exist_ok=True,
        seed=42,
        patience=20,            # arrêt si plus de progrès pendant 20 époques
        plots=True,
    )

    best = ROOT / "runs" / args.name / "weights" / "best.pt"
    model = YOLO(str(best))
    metrics = model.val(data=str(ROOT / "data.yaml"), imgsz=args.imgsz,
                        device=device, plots=True,
                        project=str(ROOT / "runs"), name=args.name + "_val",
                        exist_ok=True)
    p, r = metrics.box.mp, metrics.box.mr
    print("\n=== Résultats sur la validation (20 % des photos) ===")
    print(f"Précision : {p:.3f}")
    print(f"Rappel    : {r:.3f}")
    print(f"mAP50     : {metrics.box.map50:.3f}")
    print(f"mAP50-95  : {metrics.box.map:.3f}")

    onnx_path = model.export(format="onnx", imgsz=args.imgsz)
    print("\nModèle exporté :", onnx_path)


if __name__ == "__main__":
    main()
