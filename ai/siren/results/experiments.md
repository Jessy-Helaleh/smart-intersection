# Journal des expériences — classificateur de sirène

Tâche : sirène vs reste sur UrbanSound8K (929 sirènes / 8 732 clips).
Entrée : spectrogramme log-mel 64 × 126 (4 s à 16 kHz). Modèle : petit CNN (~25 k paramètres).
Évaluation : plis officiels. Pli de test 10, validation = pli 1, entraînement = plis 2 à 9.
Matériel : Mac M1 (macOS 13.1), entraînement sur CPU.

| # | Date | Normalisation | Sélection du modèle | Seuil | Optim. | Époques | Précision | Rappel | F1 | AUC |
|---|------|---------------|---------------------|-------|--------|---------|-----------|--------|----|-----|
| 1 | 2026-10-14 | moyenne/écart-type globaux (dB absolus) | meilleur F1 val | 0,5 fixe | Adam, lr 1e-3 | 20 | 1,00 | 0,17 | 0,29 | 0,85 |
| 2 | 2026-10-14 | chaque clip centré sur sa moyenne | meilleure AUC val | max F1 val (0,91) | AdamW, lr 3e-4, cosinus | 30 | 0,70 | 0,40 | 0,51 | 0,89 |

## Exécution 1
- Exactitude 0,918. L'entraînement est instable : le F1 de validation oscille entre 0,34 et 0,78.
- Le modèle ne prédit « sirène » que lorsqu'il est presque certain. Il rate 83 % des sirènes.
- L'export ONNX a planté : la bibliothèque onnx demande macOS ≥ 13.3. Le modèle n'a pas été sauvegardé.

## Exécution 2 — changements et effets
- Normalisation par clip, pour que le volume de l'enregistrement n'influence plus la décision.
- Augmentation : décalage temporel + masques fréquence/temps (SpecAugment).
- Taux d'apprentissage plus bas avec décroissance cosinus. L'AUC de validation reste stable (0,95–0,97).
- Seuil choisi sur la validation au lieu de 0,5.
- Matrice de confusion (pli 10, seuil 0,91) : 740 VN, 14 FP, 50 FN, 33 VP.
- Écart entre validation (AUC 0,96) et test (AUC 0,89) : le pli 10 est plus difficile, et le seuil choisi sur le pli 1 ne se transfère pas bien → on le choisit désormais selon un rappel cible (`--target-recall`).
- Modèle sauvegardé : `ai/models/siren_cnn.pt` + `siren_cnn.json`.

## Exécution 3 — validation croisée complète (2026-10-16)
Commande : `python -u ai/siren/train.py --target-recall 0.8 | tee ai/siren/results/run3_10plis.log`
Même entraînement que l'exécution 2. Seule différence : le seuil est le plus haut qui garde un rappel ≥ 0,8 sur la validation.
Durée : environ 96 min (10 × ~9,6 min, CPU).

| Pli test | Seuil | Exactitude | Précision | Rappel | F1 | AUC |
|----------|-------|------------|-----------|--------|----|-----|
| 1  | 0,86 | 0,963 | 0,776 | 0,884 | 0,826 | 0,973 |
| 2  | 0,85 | 0,917 | 0,575 | 0,714 | 0,637 | 0,940 |
| 3  | 0,80 | 0,962 | 0,904 | 0,790 | 0,843 | 0,981 |
| 4  | 0,52 | 0,946 | 0,918 | 0,741 | 0,820 | 0,989 |
| 5  | 0,53 | 0,973 | 0,803 | 0,859 | 0,830 | 0,983 |
| 6  | 0,16 | 0,944 | 0,632 | 0,905 | 0,744 | 0,980 |
| 7  | 0,81 | 0,922 | 0,555 | 0,792 | 0,652 | 0,925 |
| 8  | 0,80 | 0,919 | 0,647 | 0,413 | 0,504 | 0,877 |
| 9  | 0,62 | 0,896 | 0,491 | 1,000 | 0,659 | 0,995 |
| 10 | 0,92 | 0,924 | 0,711 | 0,386 | 0,500 | 0,894 |
| **Moyenne ± é.-t.** | | **0,937 ± 0,024** | **0,701 ± 0,139** | **0,748 ± 0,192** | **0,702 ± 0,125** | **0,954 ± 0,040** |

Matrice de confusion cumulée (8 732 clips) : 7 493 VN, 310 FP, 235 FN, 694 VP
→ rappel global 74,7 %, précision globale 69,1 %, taux de fausses alertes 4,0 %.

Observations :
- Le modèle classe bien (AUC moyenne 0,95). La faiblesse vient du **seuil** : choisi sur un seul pli de validation, il se transfère mal. Il varie de 0,16 à 0,92 selon le pli. Les plis 8 et 10 tombent sous 0,45 de rappel malgré la cible de 0,8.
- Forte variance entre plis (rappel ± 0,19), connue pour UrbanSound8K : les plis viennent d'enregistrements différents.
- Le pli 10 a exactement la même courbe d'apprentissage que l'exécution 2 → l'entraînement est reproductible (même graine, CPU). Le modèle sauvegardé est donc celui de l'exécution 2, avec le seuil 0,92.

Conséquences pour le système :
- Le seuil de déploiement ne doit pas être 0,92. Il sera recalibré sur le Pi, avec le vrai microphone et des sons de sirène joués sur la maquette (le domaine change de toute façon).
- Les fausses alertes (4 %) seront filtrées par la fusion avec la détection des gyrophares, et par un vote sur plusieurs fenêtres audio consécutives.
