# Plan d'expériences

CSI4900 – Carrefour intelligent
Daniella (rôle C), 10 nov., mis à jour le 24 nov.

Ce plan dit ce qu'on va mesurer pendant la séance d'intégration du mercredi 25 novembre, ce qu'on fait varier, et combien de fois on répète chaque essai. Les données seront figées le vendredi 27 novembre (jalon J4).

Mise à jour du 24 nov. : la numérotation des hypothèses suit maintenant celle du plan de projet (liste de Jessy du 23 nov.). L'ancienne version avait sa propre numérotation (H1 à H8). On a aussi ajouté les 3 profils de trafic et la détection des urgences par la caméra.

## 1. Ce qu'on veut montrer

L'idée du projet : même si le Pi se trompe, plante ou est attaqué, les feux restent sûrs parce que le STM32 vérifie tout. Et quand tout marche, la commande intelligente fait mieux qu'un cycle fixe.

H1 – Sûreté face aux fautes. Quand le Pi se tait, inonde la liaison, change d'avis sans arrêt ou demande l'autre vert trop tôt, le STM32 n'affiche jamais de verts en conflit, et le jaune et le tout-rouge durent toujours au moins le minimum (P2, P3, EX04, EX08).

H2 – Efficacité sur la maquette. La commande max-pressure réduit la file d'attente et le temps d'attente par rapport au cycle fixe, comme dans SUMO (-60 % d'attente dans SUMO).

H3 – Perte du Pi. Si le Pi se tait plus de 300 ms, le STM32 passe en rouge clignotant. Il revient à la normale seulement après 10 trames valides de suite, en passant par le tout-rouge (EX02, EX03, P7).

H4 – Gigue du battement sur le Pi. Mesurée par Jessy sur le Pi seul (QNX), déjà faite : 18 essais, pire écart 13,75 ms sans isolation contre 0,94 ms avec. Les données sont dans data/role-a/H4/.

H5 – Délai de bout en bout. On mesure le temps entre un événement côté Pi (trame envoyée, urgence détectée) et le changement des feux, avec la synchronisation d'horloge.

H6 – Détection des urgences par la caméra. Une auto de police avec gyrophares obtient le vert pour sa direction. Une fausse ambulance (autocollant, sans lumières) et les autos normales ne déclenchent rien.

H7 – Préemption falsifiée ou rejouée. Une fausse demande d'urgence (étiquette au hasard, autre clé, trame modifiée, rejeu) est toujours refusée par le STM32 (P6, EX05, EX06). On mesure aussi combien de microsecondes prend la vérification du MAC sur le STM32.

## 2. Facteurs et niveaux

H1 :
- type de faute : silence (scénario silence), inondation (inondation), phase en conflit (conflit), jaune sauté (jaune-saute)
- durée du silence : 100, 200, 280, 320, 500, 1000 et 5000 ms (280 et 320 ms servent à vérifier que la limite est bien à 300 ms)
- charge de la liaison pour les déchets : 50 % par défaut

H2 :
- commande : cycle fixe (42 s de vert par axe), max-pressure (vert minimum 10 s, maximum 60 s), réglages choisis pour comparer avec SUMO
- profil de trafic : A équilibré, B nord-sud chargé, C changeant (voir la section 3)

H3 :
- façon de couper : le Pi débranché par Ahmed et Jessy, et le silence envoyé par le banc

H6 :
- scénario : gyrophares seulement, sirène seulement, les deux, fausse ambulance, auto normale
- route : N, E, S, O à tour de rôle
- (la sirène dépend du modèle de Jessy, en cours cette semaine)

H7 :
- type d'attaque : étiquette au hasard, autre clé, direction modifiée, rejeu après 1 s, rejeu après un tour des numéros de séquence
- (en v1, le rejeu après un tour devrait être accepté : c'est une limite connue, voir protocole-v2.md)

## 3. Les profils de trafic (H2)

Limites de la maquette : 4 autos au maximum par route et environ 12 autos en tout. Une auto arrive toutes les 5 secondes. Toutes les 3 secondes, on enlève l'auto de devant de chaque route qui a le vert (pas le jaune). Les autos enlevées reviennent dans la main et servent pour les arrivées suivantes. Si la route appelée a déjà 4 autos, on ne place rien et on fait un trait « route pleine » sur la feuille de comptage.

Profil A, équilibré : au départ 2 autos par route. Les arrivées suivent l'ordre N, E, S, O, en boucle. Chaque route reçoit 3 autos par minute.

Profil B, nord-sud chargé : au départ 3 autos sur N et S, 1 sur E et O. Les arrivées suivent l'ordre N, S, E, N, S, O, en boucle. N et S reçoivent 4 autos par minute, E et O 2. C'est à peu près le rapport de SUMO (520 contre 280 véhicules par heure).

Profil C, changeant : même départ que B. De 0:00 à 2:30, comme B. De 2:30 à 5:00, c'est l'inverse : E, O, N, E, O, S.

Chaque essai dure 5 minutes. Une répétition, c'est les 6 essais (3 profils, 2 commandes). On alterne la commande qui passe en premier d'une répétition à l'autre, pour ne pas en avantager une. Les essais s'appellent h2_profil_commande_rrépétition, par exemple h2_B_mp_r2.

## 4. Répétitions

Pour les hypothèses de sûreté (H1, H3, H7), on attend zéro échec. On ne peut pas prouver « jamais » avec des essais, mais on peut borner le risque. Avec la règle de trois, si on fait n essais sans aucun échec, le taux d'échec réel est très probablement (à 95 %) sous 3/n.

- H1 : le banc avec --tours 3, plus la vérification des 18 essais H2 (aucune combinaison interdite pendant 90 minutes de trafic)
- H2 : 3 répétitions, donc 18 essais de 5 minutes
- H3 : 10 coupures du Pi, plus les silences du banc
- H6 : 10 essais par scénario
- H7 : le scénario urgence avec --tours 10

On a moins de répétitions que prévu au départ (30 par niveau), parce qu'on a une seule longue séance avec la vraie carte. On le dit dans les menaces à la validité.

Les vraies garanties viennent des preuves SPARK d'Ahmed. Les essais montrent que la carte réelle se comporte comme le modèle prouvé, avec le vrai matériel et la vraie liaison.

## 5. Mesures

- verdict de chaque vérification (OK ou ÉCHEC), dans resultats.csv du banc
- transitions de phase et durée de chaque jaune et tout-rouge, avec l'heure du STM32 dans les réponses $ACK
- journal d'audit CSV du STM32 (Ahmed), pour compter les combinaisons interdites
- pour H2 : h2_*_counts.csv du Pi (une ligne par seconde) et h2_summary.csv (file moyenne, attente en auto-secondes, file maximale, nombre de changements de feux), plus la feuille de comptage (arrivées manquées)
- pour H3 et H5 : les journaux des deux cartes et la feuille de chronométrage
- pour H6 : le journal du Pi et la feuille d'essais (préemptions fausses ou manquées)
- pour H7 : accepté ou refusé pour chaque demande, et le coût du MAC en microsecondes

## 6. Déroulement

1. Jessy et Ahmed font d'abord J3 (environ 1 h). Pendant ce temps, on prépare les profils H2 sur la maquette.
2. Synchroniser les horloges au début des mesures.
3. Ne rien changer au code du STM32 ni du Pi pendant les mesures. Noter le numéro du commit utilisé.
4. Garder chaque dossier de résultats tel quel (pas de modification à la main).
5. Avant de partir, copier tous les journaux dans data/role-a/H2/, data/role-b/ et data/role-c/, puis commit et push.
6. Avant le gel du 27 nov., un autre membre de l'équipe relance une partie des essais pour vérifier qu'on obtient les mêmes résultats.

Exemple pour H1 :

    python banc_fautes.py --port COM5 --scenarios silence,inondation,conflit,jaune-saute --silences 100,200,280,320,500,1000,5000 --tours 3 --graine 42

Exemple pour H7 :

    python banc_fautes.py --port COM5 --scenarios urgence,rejeu-tour --tours 10 --graine 7

## 7. Qui fait quoi

- Daniella : profils H2 et déplacement des autos, banc de fautes (H1, H7), chronométrage (H3, H5), essais H6, archivage, puis analyse et figures
- Ahmed : STM32 (réponses $ACK, journal CSV, mode sécurité, MAC), coupures du Pi pour H3
- Jessy : Pi (caméra, max-pressure, journaux), H4, sirène pour H6

## 8. Ce qui dépend des autres

- Tout ce qui tourne sur la vraie carte demande que le STM32 réponde avec de vraies trames $ACK de 37 octets (pour l'instant il répond « STM32_RECEIVED »).
- Le banc se branche sur l'USART3 du STM32 (PB10 et PB11) avec un adaptateur USB-série 3,3 V, à la place du fil TX du Pi. Sinon, Ahmed peut faire lire les trames sur le port USB du ST-LINK.
- H7 demande que le STM32 vérifie le MAC avec la clé de démonstration de Jessy.
- La partie sirène de H6 demande le modèle de sirène de Jessy.
