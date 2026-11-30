# Test de la liaison Pi-STM32

Séance du mercredi 25 novembre 2026. Jessy et Ahmed.

## Ce qui a été testé

Le Pi envoie des trames $TL à 10 Hz et le STM32 répond avec une trame $ACK pour chacune. Le Pi demande les phases à cycle fixe, et on vérifie que le STM32 suit tout le cycle : 00 → 01 → 02 → 00 → 03 → 04 → 00.

## Ce qui a réglé la liaison

- les deux fils de données étaient croisés. Le bon branchement : broche 8 du Pi vers PD6, broche 10 vers PD5, broche 6 vers GND
- trois bogues dans le main.c d'Ahmed : les anciens numéros de séquence étaient refusés après un redémarrage du Pi, la phase renvoyée était toujours 0, et l'horloge en millisecondes était figée. La version qui marche est main.c v2

## Commande

    python3 pi_link.py --port /dev/ser1 --fixed-cycle 10 --show-frames

## Ce qu'il y a ici

- link_cycle_ok.csv : les trames et les réponses du test
- link_cycle_summary.txt : le résumé du test
