# Liaison Pi → STM32 (protocole v1) et décision par pression maximale

`pi_link.py` tourne sur le Pi sous QNX, en Python standard (sans numpy).

Toutes les 100 ms (EX01) :
1. lit les derniers comptes envoyés par `car_counter` (UDP `127.0.0.1:6000`) ;
2. choisit la phase par la règle de pression maximale (plan 7.1) : vert à l'axe le plus chargé
   (N+S contre E+O), vert minimal 5 s, vert maximal 30 s ;
3. envoie une trame `$TL` de 57 octets (CRC-16/CCITT-FALSE), qui sert aussi de battement de cœur ;
4. lit les `$ACK`, vérifie leur CRC, suit la phase réellement affichée, journalise `LINK_ERROR`
   après 300 ms sans réponse ;
5. écrit le journal CSV commun (protocole v1, section 10) dans `pi_link_log.csv`.

Phases (liste d'Ahmed, 2 nov.) : 0 tout-rouge, 1 vert N-S, 2 jaune N-S, 3 vert E-O, 4 jaune E-O.
Le Pi ne propose que 0, 1 ou 3 ; le moniteur STM32 gère les jaunes et le tout-rouge.

## Câblage (3,3 V des deux côtés, sans convertisseur)
| Pi | | STM32 |
|---|---|---|
| TX, GPIO14, broche 8 | → | RX (UART choisi par Ahmed) |
| RX, GPIO15, broche 10 | ← | TX |
| GND, broche 6 | ↔ | GND |

## Lancer
```
python3 pi_link.py --dry-run                         # sans STM32 : affiche les trames
python3 pi_link.py --port /dev/ser1 --fixed-phase 1  # test du câblage : toujours vert N-S
python3 pi_link.py --port /dev/ser1                  # boucle complète avec car_counter
```

## Vérifié
- Les 5 trames d'exemple du protocole v1 (longueurs et CRC) sont reproduites à l'identique.
- Test de bout en bout avec un faux STM32 sur port série virtuel : 41 trames en 4 s
  (intervalle moyen 0,100 s), toutes les réponses lues, bascule N-S → E-O quand la charge change.

## Pas encore fait
Préemption d'urgence (champ 7 = 0, étiquette = seize 0) : il faut la sirène, les gyrophares
et le MAC SPARKNaCl d'Ahmed.
