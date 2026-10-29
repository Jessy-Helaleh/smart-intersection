# Journal d'expériences — Détecteur de véhicules (rôle A)

Plan, section 7.2 : apprentissage par transfert à partir d'un détecteur léger pré-entraîné (YOLO nano),
20 % des images réservées à la validation, précision et rappel par classe.

## Jeu de données v1 (2026-10-28)
- 87 photos prises au téléphone (iPhone), en attendant la Camera Module 3.
- Carrefour peint sur carton noir (deux voies par approche), posé au sol.
- Téléphone fixe à un coin, environ 40–50 cm de haut, incliné vers le centre (environ 80 % des photos) ;
  quelques photos avec hauteur ou angle légèrement différents.
- 12 voitures jouets, de 0 à 12 par photo ; files, virages, véhicules qui se touchent, éclairage varié.
- Conversion HEIC → JPG (1280 px max) avec pillow-heif ; noms `img_001.jpg` à `img_087.jpg`.
- Étiquetage dans makesense.ai, format YOLO. Classes : `0 car`, `1 pedestrian`, `2 ambulance`
  (seule `car` est utilisée pour l'instant).
- **528 boîtes `car`** ; 10 photos sans véhicule (`img_001` à `img_010`), gardées comme exemples négatifs.
- Séparation (graine 42, `vision/prepare_dataset.py`) :

| Ensemble | Photos | Dont vides | Boîtes |
|---|---|---|---|
| Entraînement | 70 | 8 | 402 |
| Validation | 17 | 2 | 126 |

## Exécution 1 — YOLOv8n, voitures seulement (2026-10-29)
- Script : `vision/train.py` ; dossier : `vision/runs/run1_cars/`.
- Modèle de départ : `yolov8n.pt` (pré-entraîné sur COCO), 50 époques max, image 640, lot 8, arrêt anticipé après 20 époques sans progrès.
- Entraînement sur le Mac M1 (processeur).
- Code : commit `<à compléter>`

| Mesure (validation, 17 photos, 126 voitures) | Valeur |
|---|---|
| Précision | 0,999 |
| Rappel | 1,000 |
| mAP50 | 0,995 |
| mAP50-95 | 0,809 |

- Export ONNX : `vision/runs/run1_cars/weights/best.onnx` (12,2 Mo), entrée 640 × 640.
- Inférence sur le Mac : environ 36 ms par image (processeur).

### Observations
- Le modèle trouve toutes les voitures de la validation, presque sans fausse détection.
- mAP50-95 plus faible (0,81) : les boîtes sont un peu moins précises au pixel près, ce qui suffit pour compter les véhicules par approche.

### Limites (à mentionner dans le rapport)
- **Résultat optimiste** : validation petite (17 photos), même séance, même carton, même éclairage et caméra fixe,
  donc les photos de validation ressemblent beaucoup à celles d'entraînement.
- Téléphone au lieu de la caméra du Pi (netteté, couleurs, grand angle différents).
- Une seule classe : piétons et ambulance pas encore présents.

## À venir
- Ajouter piétons et ambulance (avec DEL clignotantes) ; reprendre 300 à 500 photos avec la Camera Module 3 sur la maquette, sous l'éclairage réel.
- Tester le modèle sur des photos d'une nouvelle séance (autre jour, autre éclairage) pour une mesure plus honnête.
- Mesurer le temps d'inférence sur le Pi sous QNX (ONNX Runtime ou repli Python).
