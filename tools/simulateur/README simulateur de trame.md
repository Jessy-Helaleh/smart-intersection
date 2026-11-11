# Simulateur de trames (Pi -> STM32)

Petit programme Python qui remplace le Raspberry Pi pour tester le STM32 sans la partie A. Il suit le protocole v1 (`docs/protocol/protocole-v1.md`).

Il envoie une trame `$TL` toutes les 100 ms, lit les réponses `$ACK` du STM32 et enregistre tout dans un fichier CSV (même format que dans le protocole).

## Installation

Il faut Python 3 et pyserial :

    pip install pyserial

## Utilisation

Vérifier que le code marche, sans matériel :

    python simulateur_trames.py --test
    python simulateur_trames.py --port faux --duree 3

`--port faux` utilise un faux STM32 intégré au programme, pratique pour essayer les modes.

Avec la Nucleo branchée (remplacer COM5 par le bon port, ou /dev/ttyACM0 sur Linux/Mac) :

    python simulateur_trames.py --port COM5

Les modes :

- `normal` : trames normales, la phase proposée change toutes les 5 secondes
- `silence` : arrête d'envoyer après quelques secondes (`--apres 5`), le STM32 doit passer en rouge clignotant en moins de 300 ms
- `urgence` : demande d'urgence avec une bonne étiquette, le STM32 doit accepter
- `fausse-urgence` : demande d'urgence avec une mauvaise étiquette, le STM32 doit répondre `REJ 03`
- `mauvais-crc` : trames avec un mauvais CRC, le STM32 ne doit pas répondre

Exemple pour le test du mode dégradé :

    python simulateur_trames.py --port COM5 --mode silence --apres 5 --duree 10

Autres options : `--duree` (secondes, 0 = jusqu'à Ctrl+C), `--csv` (nom du fichier), `--direction` (N, S, E ou W), `--verbeux` (affiche chaque refus).

## Synchronisation d'horloge

`synchro_horloge.py` estime l'écart entre l'horloge du PC (ou du Pi) et celle du STM32, pour pouvoir mesurer des délais de bout en bout.

    python synchro_horloge.py --port faux
    python synchro_horloge.py --port COM5 --echanges 100

Il envoie des trames, et pour chaque réponse `$ACK` il compare l'heure d'envoi et de réception sur le PC avec l'heure du STM32 écrite dans la réponse. Il garde les 20 % d'échanges avec l'aller-retour le plus court (les plus précis), puis calcule :
- le décalage entre les deux horloges, en ms
- la dérive, en ppm (de combien l'écart grandit avec le temps)
- l'incertitude, qui vaut la moitié du plus petit aller-retour

Les échanges sont enregistrés dans `synchro.csv`. La fonction `vers_pc()` convertit ensuite une heure du STM32 en heure du PC.

## À savoir

- Les phases (`CYCLE_PHASES` en haut du fichier) suivent la liste d'Ahmed : le simulateur propose seulement 01 (vert nord-sud) et 03 (vert est-ouest).
- L'étiquette d'authentification utilise un HMAC-SHA256 avec une clé de démonstration. Ce sera changé quand Ahmed aura choisi l'algorithme pour P6.
- Le faux STM32 est très simplifié. Il ne vérifie pas les numéros de séquence et ne fait pas de vrai cycle de feux.
- Ce code servira de base pour le banc d'injection de fautes (29-30 oct.).
