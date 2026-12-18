# H6 : détection des urgences par la caméra

Séance du 7 décembre 2026. Jessy au Pi, Ahmed avec les véhicules, Daniella au chronomètre.

## Montage

Caméra au-dessus de la maquette, `car_counter` avec l'option `-C` (gyrophare rouge ou bleu qui clignote au moins 3 fois en 3 s, alerte gardée 2,5 s), Pi relié au STM32, max-pressure avec un vert de 10 s minimum et 60 s maximum. Les demandes d'urgence sont signées avec le HMAC (clé de démonstration).

## Ce qu'il y a ici

- `dec7_h6_loop.csv` et `dec7_h6_loop_counts.csv` : la séance avec l'auto de police, gyrophares allumés (environ 4 minutes, 18 alertes)
- `dec7_h6_vision.log` : le journal de la caméra (alertes avec la route et la couleur)
- `h6_false_alarms_dec7.csv` : la session prévue pour les objets qui ne doivent rien déclencher (environ 3 minutes, 4 alertes)

## Résultats (détails dans le rapport final, section 6.7)

- 18 alertes, 17 demandes acceptées par le STM32 (la 18e pendant le démarrage, en mode sécurité).
- Quand la route de l'auto de police était au rouge (7 fois), le vert est arrivé 3,1 s après l'alerte, toujours après un jaune de 2,1 s et un tout-rouge de 1,0 s.
- Session des fausses alertes : 4 alertes (E, E, S, E), toutes refusées avec REJ 03, parce que le programme du Pi avait été relancé et que le STM32 les a prises pour des rejeux. Après chaque refus, mode sécurité d'environ 6 s, trois fois directement depuis un vert.

La feuille d'essais n'a pas été gardée : les détections manquées ne peuvent pas être comptées.

Analyse et figure : `python tools/analyse/analyse_dec7.py data/role-a docs/figures`
