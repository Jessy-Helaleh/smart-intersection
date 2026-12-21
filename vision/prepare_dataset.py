"""
Prépare le jeu de données YOLO à partir de vision/images et vision/labels.

- Sépare les photos en 80 % entraînement / 20 % validation (plan, section 7.2),
  avec une graine fixe pour que la séparation soit reproductible.
- Les photos sans fichier d'étiquettes (carrefour vide) sont gardées :
  YOLO les traite comme « aucun objet ».
- Écrit vision/dataset/ et vision/data.yaml.

Usage (depuis le dossier smart-intersection) :
    python vision/prepare_dataset.py
"""
import random
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMAGES = ROOT / "images"
LABELS = ROOT / "labels"
OUT = ROOT / "dataset"
CLASSES = ["car", "pedestrian", "ambulance"]   # même ordre que dans makesense
VAL_FRACTION = 0.2
SEED = 42


def main():
    images = sorted(IMAGES.glob("*.jpg"))
    if not images:
        raise SystemExit(f"Aucune image trouvée dans {IMAGES}")

    # Séparer à part les photos vides et les photos avec véhicules,
    # pour en avoir dans les deux ensembles.
    with_obj = [p for p in images if (LABELS / f"{p.stem}.txt").exists()]
    empty = [p for p in images if not (LABELS / f"{p.stem}.txt").exists()]
    rng = random.Random(SEED)
    rng.shuffle(with_obj)
    rng.shuffle(empty)

    def split(lst):
        n_val = max(1, round(len(lst) * VAL_FRACTION)) if lst else 0
        return lst[n_val:], lst[:n_val]

    tr1, va1 = split(with_obj)
    tr2, va2 = split(empty)
    sets = {"train": tr1 + tr2, "val": va1 + va2}

    if OUT.exists():
        shutil.rmtree(OUT)
    for name, files in sets.items():
        (OUT / "images" / name).mkdir(parents=True)
        (OUT / "labels" / name).mkdir(parents=True)
        for img in files:
            shutil.copy2(img, OUT / "images" / name / img.name)
            lbl = LABELS / f"{img.stem}.txt"
            if lbl.exists():
                shutil.copy2(lbl, OUT / "labels" / name / lbl.name)

    yaml = ROOT / "data.yaml"
    yaml.write_text(
        f"path: {OUT}\n"
        "train: images/train\n"
        "val: images/val\n"
        "names:\n" + "".join(f"  {i}: {c}\n" for i, c in enumerate(CLASSES))
    )

    for name, files in sets.items():
        n_boxes = sum(len((LABELS / f"{p.stem}.txt").read_text().split())
                      // 5 for p in files if (LABELS / f"{p.stem}.txt").exists())
        n_empty = sum(1 for p in files if not (LABELS / f"{p.stem}.txt").exists())
        print(f"{name}: {len(files)} photos ({n_empty} vides), {n_boxes} boîtes")
    print(f"Écrit : {yaml}")


if __name__ == "__main__":
    main()
