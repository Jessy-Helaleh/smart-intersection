# H4 — gigue du battement de cœur sous charge d'inférence (QNX 8)

QNX 8.0 n'a plus le partitionnement adaptatif (APS) prévu par le plan : la commande `aps`
n'existe pas et la documentation QNX 8.0 indique que l'APS n'est pas pris en charge. On utilise
ce que QNX 8 offre pour isoler les tâches (voir `decision.md`, 21 nov.) :

| Mode | Battement de cœur (`pi_link.py`) | Inférence (`car_counter` + `cpu_load`) |
|---|---|---|
| `none` | priorité 10, tourniquet, tout cœur | priorité 10, tourniquet, tout cœur |
| `iso`  | priorité 40 FIFO, cœur 0 (`on -p 40f -C 0`) | ordonnancement sporadique : au plus 60 ms de CPU par 100 ms à priorité 10, puis priorité 5 (variable `SPORADIC=10:5:100:60`, appliquée par les programmes eux-mêmes) ; `car_counter` sur le cœur 1, fils de charge répartis sur les cœurs 2 et 3 (`on -C 1`, `-C 2`, `-C 3`) |

`on -p 10s:...` refuse tout budget sporadique valide sur cette image (6 ms ou 60 ms sur 100 ms refusés), d'où l'appel `pthread_setschedparam(SCHED_SPORADIC)` dans `car_counter` et `cpu_load`.

Charges : 1 = `car_counter` seul ; 2 = + 2 fils occupés ; 3 = + 4 fils occupés (saturation).

## Préparer (une fois)
Sur le portable (cmd, dans `role-a\h4`) :
```
%USERPROFILE%\qnx800\qnxsdp-env.bat
qcc -Vgcc_ntoaarch64le cpu_load.c -o cpu_load
qcc -Vgcc_ntoaarch64le ..\vision_qnx\car_counter.c -o car_counter -lcamapi -lsocket
scp -o MACs=hmac-sha2-256 cpu_load car_counter h4_run.sh jitter.py ..\link\pi_link.py qnxuser@192.168.137.50:~/
```

## Mesurer (sur le Pi, plateau vide au démarrage)
L'affinité de cœur demande les droits root sous QNX 8. Un seul cœur par option `-C` est accepté ;
un ensemble de cœurs (`-R 14` = cœurs 1 à 3) est refusé (« Invalid cluster runmask »), même en root.
Penser à `chmod +x cpu_load car_counter` après la copie.
```
su root -c "sh h4_run.sh none 1 300 1"
su root -c "sh h4_run.sh iso  1 300 1"
...
```
Plan complet : 2 modes × 3 charges × 3 répétitions × 5 min = 90 min. Chaque mesure ajoute une
ligne à `h4_summary.csv` : intervalle moyen, écart-type, p99, écart maximal à 100 ms, et
pourcentage d'intervalles dans 100 ms ± 10 ms (EX01).

`pi_link.py` attend maintenant exactement l'instant de la trame suivante (au lieu de vérifier
toutes les 10 ms) et écrit un horodatage en microsecondes (`t_us`) pour chaque trame.
