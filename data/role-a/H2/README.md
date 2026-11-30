# H2 : essais de trafic sur la maquette

Séance du lundi 30 novembre 2026. Jessy lance le Pi, Daniella déplace les autos.

## Montage

Caméra au-dessus de la maquette (zones dans zones.txt), Pi sous QNX relié au STM32 (broche 8 du Pi vers PD6, broche 10 vers PD5, broche 6 vers GND). Jaune de 2 s et tout-rouge de 1 s dans le STM32.

Deux commandes : cycle fixe avec 42 s de vert par axe, et max-pressure avec un vert de 10 s minimum et 60 s maximum, pour pouvoir comparer avec SUMO.

Trois profils de trafic (détails dans docs/plan-experiences.md) : p1 équilibré, p2 nord-sud chargé, p3 changeant. Chaque essai dure 5 minutes.

## Commandes

Cycle fixe :

    python3 pi_link.py --port /dev/ser1 --fixed-cycle 42 --log h2_fixed_p1_r1.csv --counts-log h2_fixed_p1_r1_counts.csv

Max-pressure :

    python3 pi_link.py --port /dev/ser1 --min-green 10 --max-green 60 --log h2_mp_p1_r1.csv --counts-log h2_mp_p1_r1_counts.csv

Après chaque essai :

    python3 h2_metrics.py h2_mp_p1_r1_counts.csv h2_mp_p1_r1

## Ce qu'il y a ici

- h2_commande_pprofil_rrépétition.csv : chaque $TL envoyée, chaque $ACK reçue, chaque décision
- h2_commande_pprofil_rrépétition_counts.csv : une ligne par seconde (comptes par route, files, phase proposée et active)
- h2_summary.csv : une ligne par essai (file moyenne, attente en auto-secondes, file maximale, nombre de changements de feux)
- la photo de la feuille de comptage (arrivées manquées et erreurs de manipulation)
