# H4 — résultats de la campagne (21-22 nov. 2026)

**Hypothèse H4** (reformulée pour QNX 8, voir `decision.md`, 21 nov.) : l'isolation de
l'ordonnancement de QNX 8 (priorité, budget sporadique, affinité de cœur) borne la gigue du
battement de cœur (trames `$TL` à 10 Hz) sous charge d'inférence.

**Montage.** Raspberry Pi 4, QNX 8.0. `pi_link.py --dry-run` envoie le battement de cœur toutes
les 100 ms ; `car_counter` traite la caméra en continu (charge d'inférence réelle) ; `cpu_load`
ajoute 0, 2 ou 4 fils occupés. Mode `none` : tout à priorité 10, tout cœur. Mode `iso` :
battement de cœur à priorité 40 FIFO sur le cœur 0 ; `car_counter` sur le cœur 1 et la charge sur
les cœurs 2 et 3, en ordonnancement sporadique (60 ms de CPU par 100 ms, priorité 10 puis 5).
2 modes × 3 charges × 3 répétitions × 5 min = 18 exécutions, plateau vide, éclairage fixe.
Scripts : `role-a/h4/` ; journaux bruts : ce dossier.

## Résultats (3 répétitions par case)

| Charge | Mode | Écart-type (ms) | p99 (ms) | Écart max à 100 ms (ms) | Dans 100 ± 10 ms |
|---|---|---|---|---|---|
| `car_counter` seul | sans isolation | 0,075 | 100,33 | 0,96 | 100 % |
| | isolation | 0,043 | 100,10 | 1,20 | 100 % |
| + 2 fils occupés | sans isolation | 0,161 | 100,56 | 2,01 | 100 % |
| | isolation | 0,290 | 100,39 | 1,23 | 100 % |
| **+ 4 fils (CPU saturé)** | **sans isolation** | **2,645** | **107,02** | **13,75** | **99,78 %** |
| | **isolation** | **0,085** | **100,33** | **0,94** | **100 %** |

Écart max par exécution à charge saturante : sans isolation 11,97 / 13,75 / 13,08 ms ;
avec isolation 0,35 / 0,27 / 0,94 ms.

![H4](h4_jitter.png)

## Lecture
- **CPU saturé : H4 est vérifiée.** Écart-type divisé par 31 (2,65 → 0,085 ms), écart maximal
  divisé par 15 (13,75 → 0,94 ms). Sans isolation, EX01 (100 ms ± 10 ms) est violée dans les 3
  répétitions ; avec isolation, jamais. Sans isolation, `pi_link` a aussi démarré avec
  quelques secondes de retard (294 s de trames sur 300 s).
- **Charge légère ou moyenne : pas de différence mesurable.** Avec 4 cœurs, tant qu'un cœur
  reste libre, le battement de cœur n'est pas perturbé ; les deux modes restent sous ~2 ms.
- **Isolation, 2 fils, répétition 2 :** écart-type 0,80 ms mais écart max 1,09 ms. Les intervalles
  alternent entre 99,1 et 100,9 ms (972 fois chacun), moyenne exacte de 100 ms : un rythme de
  l'horloge sur le cœur 0, pas une interférence. L'écart maximal et le p99 sont donc les mesures
  à retenir, plus que l'écart-type.

## Limites
- Battement de cœur en Python, sans écriture série (`--dry-run`) ; la liaison série réelle
  ajoutera son propre délai.
- QNX 8 n'a plus le partitionnement adaptatif prévu par le plan ; `on -p ...s:...` refuse tout
  budget sporadique valide sur cette image, d'où l'appel `pthread_setschedparam` dans les
  programmes ; l'affinité n'accepte qu'un cœur par option `-C` et demande les droits root.
- `h4_summary.csv` contient aussi les lignes d'une campagne d'essai de 20 s lancée avant (mêmes
  noms) ; `h4_table.py` ne garde que la dernière ligne de chaque exécution.
