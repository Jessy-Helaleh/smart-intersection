"""Exporte ai/models/siren_cnn.pt en ONNX (ai/models/siren_cnn.onnx).

Séparé de l'entraînement : si la bibliothèque onnx pose problème sur une
machine, le modèle entraîné n'est pas perdu. Peut aussi tourner sur l'Asus.

Usage (depuis la racine du dépôt) :
    python ai/siren/export_onnx.py
"""
import os
import sys
import warnings

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from train import MODELS, SirenCNN  # noqa: E402


def main():
    model = SirenCNN()
    model.load_state_dict(torch.load(os.path.join(MODELS, "siren_cnn.pt")))
    model.eval()

    path = os.path.join(MODELS, "siren_cnn.onnx")
    dummy = torch.zeros(1, 1, 64, 126)
    kwargs = dict(input_names=["logmel"], output_names=["logit"], opset_version=17)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            torch.onnx.export(model, dummy, path, dynamo=False, **kwargs)
        except TypeError:          # anciennes versions de PyTorch
            torch.onnx.export(model, dummy, path, **kwargs)
    print("Modèle exporté :", path)

    # Vérifie que l'ONNX donne la même chose que PyTorch
    try:
        import onnxruntime as ort
    except ImportError:
        print("onnxruntime absent : vérification sautée")
        return
    x = np.random.randn(1, 1, 64, 126).astype(np.float32)
    ref = model(torch.from_numpy(x)).detach().numpy()
    got = ort.InferenceSession(path).run(None, {"logmel": x})[0]
    print(f"ONNX vérifié (écart max avec PyTorch : {np.abs(ref - got).max():.2e})")


if __name__ == "__main__":
    main()
