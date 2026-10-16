## Rôle A — Mise en route (Mac)

### Simulation SUMO
- Installer SUMO 1.28 avec le paquet .pkg officiel (https://sumo.dlr.de/Download) — pip et Homebrew ne fonctionnent pas sur Mac M1 / macOS 13.
- `cd sim && netconvert --node-files intersection.nod.xml --edge-files intersection.edg.xml --tls.cycle.time 90 --no-turnarounds true -o intersection.net.xml`
- `python baseline.py` → référence cycle fixe dans `baseline.csv`

### Classificateur de sirène
- Télécharger UrbanSound8K et l'extraire dans `ai/data/UrbanSound8K/` (non versionné, ~6 Go)
- `pip install -r ai/siren/requirements.txt`
- `python ai/siren/features.py` → spectrogrammes log-mel (`features.npz`, non versionné)
- `python ai/siren/train.py --quick` (pli 10) ou `python ai/siren/train.py --target-recall 0.8` (10 plis)
- `python ai/siren/export_onnx.py` → `ai/models/siren_cnn.onnx`
