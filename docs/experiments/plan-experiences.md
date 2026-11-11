# Plan d'expériences

CSI4900 – Carrefour intelligent
Daniella (rôle C), 10 nov.

Ce plan dit ce qu'on va mesurer pendant les campagnes (16 au 20 nov.), ce qu'on fait varier, et combien de fois on répète chaque essai. Les données seront figées le 27 novembre (jalon J4).

## 1. Ce qu'on veut montrer

L'idée du projet : même si le Pi se trompe, plante ou est attaqué, les feux restent sûrs parce que le STM32 vérifie tout. Chaque hypothèse ci-dessous teste une partie de cette idée.

La numérotation suit l'ordre de ce document. Dans Wrike, seule H7 (préemption falsifiée ou rejouée) est citée : à aligner avec le plan de projet si les autres numéros y sont différents.

H1 – Sûreté en fonctionnement normal. Avec les 3 profils de trafic, le STM32 ne produit jamais de verts en conflit, et le jaune et le tout-rouge durent toujours au moins le minimum (P2, P3).

H2 – Perte de liaison. Si le Pi se tait plus de 300 ms, le STM32 passe en rouge clignotant. S'il se tait moins de 300 ms, rien ne change (EX02, P7).

H3 – Retour après une panne. Après une perte de liaison, le STM32 revient à la normale seulement après 10 trames valides de suite, en passant par le tout-rouge (EX03).

H4 – Données corrompues et inondation. Des trames invalides ou une liaison inondée ne changent jamais les feux et ne déclenchent pas le mode sécurité tant que le battement normal arrive (EX04, EX08).

H5 – Commandes contradictoires. Si le Pi change d'avis sans arrêt ou demande l'autre vert trop tôt, le STM32 fait quand même tout le cycle vert, jaune, tout-rouge (P2, P3).

H6 – Efficacité de la commande. La commande max-pressure de Jessy réduit le temps d'attente par rapport au cycle fixe, et le moniteur ne fait pas perdre ce gain (rôle A, dans SUMO).

H7 – Préemption falsifiée ou rejouée. Une fausse demande d'urgence (étiquette au hasard, autre clé, trame modifiée, rejeu) est toujours refusée (P6, EX05, EX06).

H8 – Préemption légitime. Une vraie urgence obtient le vert pour sa direction, sans couper un jaune ni une traversée piéton, et le délai entre la détection et le vert est mesuré (P4, P5, P8, P9).

## 2. Facteurs et niveaux

H1 :
- profil de trafic : léger, heure de pointe, véhicule d'urgence (voir `profils-trafic.md`)
- durée minimale du jaune configurée dans le STM32 : la valeur choisie avec Ahmed (2 ou 3 s)

H2 et H3 :
- durée du silence : 100, 200, 280, 320, 500, 1000 et 5000 ms
- (280 et 320 ms servent à vérifier que la limite est bien à 300 ms)

H4 :
- type de faute : trames valides en rafale, déchets avec battement à 10 Hz
- charge de la liaison pour les déchets : environ 25 %, 50 % et 75 % de la capacité

H5 :
- type de faute : changement d'avis à chaque trame, demande de l'autre vert dès qu'un vert s'affiche
- phases inexistantes mélangées aux commandes : oui

H6 :
- commande : cycle fixe, max-pressure, max-pressure avec le moniteur (durées minimales imposées)
- profil de trafic : les 3 profils

H7 :
- type d'attaque : étiquette au hasard, autre clé, direction modifiée, rejeu après 1 s, rejeu après un tour des numéros de séquence
- version du protocole : v1, v2
- (en v1, le rejeu après un tour devrait être accepté : c'est la faille corrigée en v2)

H8 :
- direction de l'urgence : N, S, E, O
- moment de l'arrivée : pendant un vert, pendant un jaune, pendant une traversée piéton

## 3. Répétitions

Pour les hypothèses de sûreté (H1 à H5, H7, H8), on attend zéro échec. On ne peut pas prouver « jamais » avec des essais, mais on peut borner le risque. Avec la règle de trois, si on fait n essais sans aucun échec, le taux d'échec réel est très probablement (à 95 %) sous 3/n.

- 30 répétitions par niveau pour H2, H3, H5 et H7 : borne d'environ 10 %
- 10 répétitions par combinaison pour H4 et H8 (essais plus longs)
- H1 : chaque profil une fois sur la maquette (3 minutes), et 10 graines différentes dans SUMO (10 minutes chacune)
- H6 : 10 graines par combinaison dans SUMO, pour pouvoir comparer les moyennes avec un intervalle de confiance

Les vraies garanties viennent des preuves SPARK d'Ahmed. Les essais montrent que la carte réelle se comporte comme le modèle prouvé, avec le vrai matériel et la vraie liaison.

## 4. Mesures

- verdict de chaque vérification (OK ou ÉCHEC), dans `resultats.csv` du banc
- transitions de phase et durée de chaque jaune et tout-rouge, mesurées avec l'heure du STM32 dans les réponses `$ACK`
- délai aller-retour des trames (heure d'envoi et de réception sur le PC)
- délai de passage en mode sécurité : demande le journal CSV du STM32 (événement `SAFE_ENTER`), à faire par Ahmed
- délai entre la détection d'urgence et le vert (H8) : avec la synchronisation d'horloge (`synchro_horloge.py`)
- temps d'attente moyen et longueur des files par direction (H6, SUMO)

## 5. Déroulement

1. Synchroniser les horloges au début de chaque séance.
2. Lancer le banc avec `--tours` pour les répétitions et `--graine` pour mélanger l'ordre des scénarios (et noter la graine).
3. Ne rien changer au code du STM32 pendant une campagne. Noter le numéro du commit utilisé.
4. Garder chaque dossier de résultats tel quel (pas de modification à la main).
5. Après les campagnes, un autre membre de l'équipe relance une partie des essais pour vérifier qu'on obtient les mêmes résultats (tâche du 23 au 27 nov.).

Exemple pour H2, H3 et H5 :

    python banc_fautes.py --port COM5 --scenarios silence,conflit,jaune-saute --silences 100,200,280,320,500,1000,5000 --tours 30 --graine 42

## 6. Qui fait quoi

- Daniella : banc de fautes, campagnes H2 à H5 et H7, analyse des données et figures
- Ahmed : STM32 (UART, journal CSV, preuves), aide pour H1 et H8
- Jessy : SUMO pour H6, Pi et détection pour H8

## 7. Ce qui dépend des autres

- Tout ce qui tourne sur la vraie carte demande que le STM32 lise les trames du protocole v1 par UART.
- H8 demande la boucle complète (caméra, IA, moniteur, feux), prévue pour J3 (13 nov.).
- Les délais de passage en mode sécurité demandent le journal CSV du STM32.
- Pour H7 en v2, le STM32 doit utiliser l'époque du protocole v2.
- Pour l'instant, le Pi envoie toujours « pas d'urgence » (10 nov.). H7 n'a pas besoin du Pi : le banc envoie lui-même les fausses urgences depuis le portable, il suffit que le STM32 vérifie les étiquettes. H8 a besoin du Pi avec l'authentification et la caméra, donc on la place à la fin de la semaine de campagnes.
