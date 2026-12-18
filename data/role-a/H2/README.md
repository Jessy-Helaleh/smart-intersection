# H2 : essais de trafic sur la maquette

Séance du 7 décembre 2026. Jessy au Pi, Ahmed avec les voitures, Daniella au chronomètre.

## Ce qu'on a fait

La maquette ne tient que 2 voitures par route, donc chaque essai vide un même groupe de voitures, sans nouvelles arrivées. On pose les voitures, on lance les feux, et toutes les 3 secondes on enlève la voiture de tête de chaque route au vert, jusqu'à ce que la maquette soit vide.

- p1, équilibrée : N 2, S 2, E 2, O 2
- p2, nord-sud chargé : N 2, S 2, E 1, O 1
- p3, est-ouest chargé

Deux commandes : cycle fixe (42 s de vert par axe) et max-pressure (vert de 10 s minimum, 60 s maximum). Une seule répétition.

## Ce qu'il y a ici

- `h2_commande_pprofil_r1.csv` : chaque trame et chaque réponse du STM32
- `h2_commande_pprofil_r1_counts.csv` : une ligne par seconde (voitures par route, phase proposée et affichée)
- `h2_summary_pilot_dec7.csv` : une ligne par essai (durée, file moyenne, auto-secondes, file maximale, changements de feux). Les 6 premières lignes sont le premier essai de chaque paire ; les 2 dernières sont la paire p3 refaite, qui a écrasé les fichiers du premier essai p3.
- `h2_metrics.py` : le calcul des mesures (script de Jessy)

## Résultats (détails dans le rapport final, section 6.3)

Attente totale, cycle fixe contre max-pressure : p1 455 contre 275 auto-secondes, p2 157 contre 124, p3 254 contre 125. Au total, 866 contre 524 (−39 %).

Le deuxième essai p3 avec max-pressure (300 s, 2105 auto-secondes, jusqu'à 12 voitures comptées pour 8 au plus) a été écarté : la caméra ou la manipulation a fait une erreur.

Analyse et figure : `python tools/analyse/analyse_dec7.py data/role-a docs/figures`
