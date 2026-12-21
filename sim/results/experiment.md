# Journal d'expériences — Simulation SUMO (rôle A)

Hypothèse visée : **H2** — la régulation adaptative réduit l'attente moyenne par rapport à un cycle fixe, malgré les interventions du moniteur.

## Montage commun
- Carrefour à quatre approches (`N2C`, `S2C`, `E2C`, `W2C`), une voie par approche.
- Trafic : 400 véh/h par approche pendant 1 h, soit **1 600 véhicules** par exécution.
- 5 graines (1 à 5) ; mêmes mesures pour toutes les politiques :
  - `avg_wait_s` : temps d'attente moyen par véhicule (tripinfo SUMO) ;
  - `avg_queue_veh` : nombre moyen de véhicules arrêtés sur les voies d'entrée ;
  - `max_queue_veh` : file maximale observée.

## Exécution 1 — Référence à cycle fixe
- Script : `sim/baseline.py` ; résultats : `sim/baseline.csv`.
- Programme généré par `netconvert` (`--tls.cycle.time 90`) : deux phases vertes de 42 s, jaune de 3 s, **sans tout-rouge**.

| Mesure | Moyenne (5 graines) |
|---|---|
| Attente moyenne | 14,91 s |
| File moyenne | 6,18 véh. |
| File maximale | 16,00 véh. |

## Exécution 2 — Pression maximale (2026-10-21)
- Script : `sim/max_pressure.py` ; résultats : `sim/max_pressure.csv`.
- Règle (plan, section 7.1) : à chaque seconde, la phase servie est celle de plus forte pression,
  pression = somme des (véhicules entrants − véhicules sortants) sur ses mouvements verts.
- Contraintes : vert minimal 10 s, vert maximal 60 s, jaune 3 s, **tout-rouge 2 s**, hystérésis de 2 véhicules.
- Code : commit 9727505

| Graine | Attente moy. (s) | File moy. (véh.) | File max (véh.) | Changements de phase |
|---|---|---|---|---|
| 1 | 5,97 | 2,59 | 10 | 200 |
| 2 | 5,79 | 2,55 | 11 | 200 |
| 3 | 6,01 | 2,60 | 11 | 202 |
| 4 | 5,94 | 2,60 | 11 | 200 |
| 5 | 5,73 | 2,52 | 9 | 200 |
| **Moyenne** | **5,89** | **2,57** | **10,40** | 200,4 |

### Comparaison avec le cycle fixe
| Mesure | Cycle fixe | Pression maximale | Écart |
|---|---|---|---|
| Attente moyenne | 14,91 s | 5,89 s | **−60,5 %** |
| File moyenne | 6,18 véh. | 2,57 véh. | **−58,4 %** |
| File maximale | 16,00 véh. | 10,40 véh. | **−35,0 %** |

### Observations
- Gain net sur les trois mesures, avec très peu de variance entre graines.
- Comparaison prudente : la politique adaptative respecte un tout-rouge de 2 s à chaque changement, que le cycle fixe n'a pas.
- Environ 200 changements de phase par heure (cycles courts) : à surveiller, car chaque changement passera par le moniteur SPARK (jaune et tout-rouge minimaux).
- Décision du 23 oct. (plan, section 7.4) : la règle de pression maximale devient la politique du projet ; l'agent DQN reste optionnel.

### Limites
- Trafic symétrique et constant, sans virages : cas favorable à une comparaison simple.
- Les arrivées sont régulièrement espacées, d'où la faible variance entre graines.

## À venir
- Campagne H2 (semaine 9) : trois profils de trafic (léger, chargé, déséquilibré) × cycle fixe et pression maximale.
- Arrivées aléatoires (`probability` au lieu de `vehsPerHour`) pour obtenir une vraie variance entre graines.
