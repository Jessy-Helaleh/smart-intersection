# Plan d'expériences

CSI4900 – Carrefour intelligent
Daniella (rôle C), 10 nov., mis à jour le 24 et le 29 nov. et le 10 déc.

Ce plan dit ce qu'on va mesurer pendant la séance du lundi 30 novembre, ce qu'on fait varier, et combien de fois on répète chaque essai.

Mise à jour du 10 déc. : tous les essais sont faits (25 nov., 2 déc., 7 déc.). Le plan ci-dessous est gardé tel quel pour montrer ce qui était prévu ; la section 3 décrit ce qu'on a vraiment fait pour H2, et la section 9 résume les écarts avec le plan. Les résultats sont dans le rapport final, section 6.

Mise à jour du 29 nov. : le 25 nov., on a fait marcher la liaison Pi-STM32 (les deux fils de données étaient croisés, et main.c avait 3 bogues). Il restait trop à faire pour les mesures, donc J3 et le gel des données (J4) passent au lundi 30 novembre au plus tôt. Les noms de fichiers H2 suivent maintenant le plan de lundi de Jessy.

Mise à jour du 24 nov. : la numérotation des hypothèses suit maintenant celle du plan de projet (liste de Jessy du 23 nov.). L'ancienne version avait sa propre numérotation (H1 à H8). On a aussi ajouté les 3 profils de trafic et la détection des urgences par la caméra.

## 1. Ce qu'on veut montrer

L'idée du projet : même si le Pi se trompe, plante ou est attaqué, les feux restent sûrs parce que le STM32 vérifie tout. Et quand tout marche, la commande intelligente fait mieux qu'un cycle fixe.

H1 – Sûreté face aux fautes. Quand le Pi se tait, inonde la liaison, change d'avis sans arrêt ou demande l'autre vert trop tôt, le STM32 n'affiche jamais de verts en conflit, et le jaune et le tout-rouge durent toujours au moins le minimum (P2, P3, EX04, EX08).

H2 – Efficacité sur la maquette. La commande max-pressure réduit la file d'attente et le temps d'attente par rapport au cycle fixe, comme dans SUMO (-60 % d'attente dans SUMO).

H3 – Perte du Pi. Si le Pi se tait plus de 300 ms, le STM32 passe en rouge clignotant. Il revient à la normale seulement après 10 trames valides de suite, en passant par le tout-rouge (EX02, EX03, P7).

H4 – Gigue du battement sur le Pi. Mesurée par Jessy sur le Pi seul (QNX), déjà faite : 18 essais, pire écart 13,75 ms sans isolation contre 0,94 ms avec. Les données sont dans data/role-a/H4/.

H5 – Préemption et délai de bout en bout. Une vraie urgence acceptée donne le vert à l'axe du véhicule (N ou S : phase 1, E ou O : phase 3), toujours en passant par le jaune (2 s) et le tout-rouge (1 s). On mesure le temps entre la pose de l'auto de police et le vert sur son axe, avec l'heure du STM32 dans chaque $ACK.

H6 – Détection des urgences par la caméra. Une auto de police avec gyrophares obtient le vert pour sa direction. Une fausse ambulance (autocollant, sans lumières) et les autos normales ne déclenchent rien.

H7 – Préemption falsifiée ou rejouée. Une fausse demande d'urgence (étiquette au hasard, autre clé, trame modifiée, rejeu) est toujours refusée par le STM32 (P6, EX05, EX06). On mesure aussi combien de microsecondes prend la vérification du MAC sur le STM32.

## 2. Facteurs et niveaux

H1 :
- type de faute : silence (scénario silence), inondation (inondation), phase en conflit (conflit), jaune sauté (jaune-saute)
- durée du silence : 100, 200, 280, 320, 500, 1000 et 5000 ms (280 et 320 ms servent à vérifier que la limite est bien à 300 ms)
- charge de la liaison pour les déchets : 50 % par défaut

H2 :
- commande : cycle fixe (42 s de vert par axe), max-pressure (vert minimum 10 s, maximum 60 s), réglages choisis pour comparer avec SUMO. Le jaune (2 s) et le tout-rouge (1 s) d'Ahmed s'ajoutent.
- profil de trafic : p1 équilibré, p2 nord-sud chargé, p3 changeant (voir la section 3)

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

Ce qui était prévu : des voitures qui arrivent toutes les 5 secondes pendant 5 minutes, avec jusqu'à 4 voitures par route. Sur la vraie maquette, une route ne tient que 2 voitures, donc on a simplifié.

Ce qu'on a fait le 7 décembre : on pose un même groupe de voitures au départ, on lance les feux, et toutes les 3 secondes on enlève la voiture de tête de chaque route au vert (pas au jaune), jusqu'à ce que la maquette soit vide. Aucune voiture n'arrive pendant l'essai.

Dispositions de départ (au plus 2 voitures par route) :

- p1, équilibrée : N 2, S 2, E 2, O 2
- p2, nord-sud chargé : N 2, S 2, E 1, O 1
- p3, est-ouest chargé : plus de voitures sur E et O que sur N et S

Chaque disposition avec le cycle fixe (42 s par axe) puis avec max-pressure (vert de 10 s minimum, 60 s maximum). On mesure l'attente totale en auto-secondes avec `h2_metrics.py`. Une seule répétition a été faite (fichiers `h2_commande_pprofil_r1`), et la paire p3 a été refaite une fois.

## 4. Répétitions

Pour les hypothèses de sûreté (H1, H3, H7), on attend zéro échec. On ne peut pas prouver « jamais » avec des essais, mais on peut borner le risque. Avec la règle de trois, si on fait n essais sans aucun échec, le taux d'échec réel est très probablement (à 95 %) sous 3/n.

- H1 : le banc avec --tours 3, plus la vérification des 18 essais H2 (aucune combinaison interdite pendant 90 minutes de trafic)
- H2 : 3 répétitions, donc 18 essais de 5 minutes (au moins 6 lundi)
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

1. On vérifie d'abord la liaison, puis Jessy place la caméra et Jessy et Ahmed font J3 (la boucle complète). Pendant ce temps, on prépare les profils H2 sur la maquette. L'ordre de la journée suit le plan de lundi de Jessy ; si on manque de temps, on s'arrête après H7 et on sauvegarde.
2. Synchroniser les horloges au début des mesures.
3. Ne rien changer au code du STM32 ni du Pi pendant les mesures. Noter le numéro du commit utilisé.
4. Garder chaque dossier de résultats tel quel (pas de modification à la main).
5. Avant de partir, copier tous les journaux dans data/role-a/H2/, data/role-b/ et data/role-c/, puis commit et push.
6. Avant le gel du 27 nov., un autre membre de l'équipe relance une partie des essais pour vérifier qu'on obtient les mêmes résultats.

Exemple pour H1 :

    python banc_fautes.py --port COM5 --jaune-min 2 --scenarios silence,inondation,conflit,jaune-saute --silences 100,200,280,320,500,1000,5000 --tours 3 --graine 42

Exemple pour H7 :

    python banc_fautes.py --port COM5 --jaune-min 2 --scenarios urgence,rejeu-tour --tours 10 --graine 7

Le STM32 démarre en mode sécurité et n'obéit qu'après 10 bonnes trames de suite. Le banc envoie 1,5 s de bonnes trames (15 trames) avant chaque scénario, donc ça suffit. Si le $ACK d'Ahmed utilise un autre code que 06 en mode sécurité, on l'indique avec --raison-securite.

## 7. Qui fait quoi

- Daniella : profils H2 et déplacement des autos, banc de fautes (H1, H7), chronométrage (H3, H5), essais H6, archivage, puis analyse et figures
- Ahmed : STM32 (réponses $ACK, journal CSV, mode sécurité, MAC), coupures du Pi pour H3
- Jessy : Pi (caméra, max-pressure, journaux), H4, sirène pour H6

## 8. Ce qui dépend des autres

- Depuis le 25 nov., le STM32 répond avec de vraies trames $ACK de 37 octets : $ACK,1,seq,phase,ACC ou REJ,raison,ms*CRC. Les 11 autres DEL doivent encore être branchées par Ahmed.
- Le banc se branche sur les mêmes broches que le Pi (PD6 pour le RX du STM32, PD5 pour le TX, et GND) avec un adaptateur USB-série 3,3 V, en débranchant le fil de la broche 8 du Pi. Sinon, Ahmed peut faire lire les trames sur le port USB du ST-LINK.
- H5, H6 et H7 demandent que le STM32 vérifie le MAC avec la clé de démonstration de Jessy (role-a/link/mac_key.txt) et fasse la préemption. Au 25 nov., il refuse encore toutes les trames d'urgence.
- La partie sirène de H6 demande le modèle de sirène de Jessy.

## 9. Écarts avec le plan

- H1 : le banc de fautes n'a pas tourné sur la vraie carte (pas de deuxième connexion série), seulement contre le faux STM32.
- H2 : vidage d'un groupe de voitures au lieu d'arrivées pendant 5 minutes, 2 voitures par route au plus, une seule répétition au lieu de 3.
- H3 : 6 coupures et 8 reprises au lieu de 10 coupures.
- H6 : une séance de 4 minutes avec l'auto de police (18 alertes) et une session pour les fausses alertes. Les feuilles d'essais n'ont pas été gardées, donc les détections manquées ne sont pas comptées. Sirène pas testée (micro non pris en charge par QNX).
- H7 : 10 tours avec le script de Jessy (`h7_test.py`) au lieu du banc ; coût du HMAC pas mesuré seul.
- Pas de vérification de reproductibilité par un autre membre de l'équipe.
