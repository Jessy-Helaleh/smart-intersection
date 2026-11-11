# Protocole Pi ↔ STM32 v1

23 oct. 2026 · Daniella

## 1. Objet et changements

Ce document fixe le format des messages échangés entre le Raspberry Pi et le STM32 sur la liaison série. Le Pi propose une phase de feux, le STM32 vérifie la proposition et décide. Il remplace l'ébauche du 16 octobre (Jessy), dont il garde le principe, avec les modifications suivantes :

1.  Trames de longueur fixe : 57 octets pour \$TL, 37 pour \$ACK, avec des champs complétés par des zéros. Le STM32 lit chaque champ à une position connue, ce qui simplifie les preuves SPARK.

2.  CRC-16 sur 4 chiffres hexadécimaux au lieu du XOR, qui laisse passer certaines erreurs (octets inversés, bits inversés par paires).

3.  Délai de perte ramené de 500 ms à 300 ms, comme prévu au plan de projet.

4.  Étiquette d'authentification de 16 caractères pour les demandes d'urgence (propriété P6).

5.  Code de raison et horodatage dans l'\$ACK, pour savoir pourquoi une proposition est refusée et mesurer les délais.

6.  Champ de version au début de chaque trame.

## 2. Vue d'ensemble

Le Pi envoie une proposition toutes les 100 ms. Le STM32 l'applique ou la refuse, et répond chaque fois avec la phase réellement affichée. La figure 1 montre un échange type, avec une préemption refusée et une perte de liaison.

<img src="protocole-v1-figure1.png" style="width:6in;height:3.75in" alt="schéma du protocole · une trame acceptée, une préemption refusée, une perte de liaison" />

schéma du protocole · une trame acceptée, une préemption refusée, une perte de liaison

Le banc d'injection de fautes (rôle C) se place sur le fil UART entre les deux cartes. Il peut perdre, corrompre, retarder, rejouer, falsifier ou inonder les trames, et chaque attaque correspond à une exigence plus bas (EX02 à EX08).

## 3. Liaison physique

Une seule liaison UART à 115 200 bauds, 8N1, sans contrôle de flux, comme dans l'ébauche. Côté STM32 (NUCLEO-L552ZE-Q), c'est l'USART3, sur les broches PB10 et PB11. Les deux cartes utilisent une logique de 3,3 V et se branchent directement ; ne jamais brancher une broche de 5 V sur une ligne de données.

| Côté Pi                | Fil                | Côté STM32            |
|------------------------|--------------------|-----------------------|
| TX (GPIO14, broche 8)  | données Pi → STM32 | PB11 (RX de l'USART3) |
| RX (GPIO15, broche 10) | données STM32 → Pi | PB10 (TX de l'USART3) |
| GND (broche 6)         | masse commune      | GND                   |

À 115 200 bauds, une trame de 57 octets prend environ 5 ms sur le fil, donc 10 trames par seconde occupent environ 5 % de la liaison. Il reste de la marge pour le test d'inondation du banc d'injection de fautes.

## 4. Trame Pi → STM32 (\$TL)

Chaque trame \$TL fait exactement 57 octets, saut de ligne compris, et chaque champ commence toujours au même octet. Le Pi en envoie une toutes les 100 ms ; cette trame sert aussi de battement de cœur.

Trame normale, sans urgence :

```
$TL,1,00042,03,01,00,02,0,-,000,03,0000000000000000*D163
```

Véhicule d'urgence venant de l'Est :

```
$TL,1,00043,03,01,00,02,1,E,087,03,244C1B06548FF843*D064
```

| \#  | Champ                        | Octets (position) | Largeur | Exemple   | Valeurs                                                                                  |
|-----|------------------------------|-------------------|---------|-----------|------------------------------------------------------------------------------------------|
| 0   | Marqueur de début            | 0–2               | 3       | \$TL      | toujours \$TL                                                                            |
| 1   | Version du protocole         | 4                 | 1       | 1         | 1 pour cette spécification ; toute autre valeur → trame rejetée                          |
| 2   | Numéro de séquence           | 6–10              | 5       | 00042     | 00000–65535, +1 à chaque trame, revient à 00000                                          |
| 3   | Véhicules en attente, Nord   | 12–13             | 2       | 03        | 00–99                                                                                    |
| 4   | Véhicules en attente, Sud    | 15–16             | 2       | 01        | 00–99                                                                                    |
| 5   | Véhicules en attente, Est    | 18–19             | 2       | 00        | 00–99                                                                                    |
| 6   | Véhicules en attente, Ouest  | 21–22             | 2       | 02        | 00–99                                                                                    |
| 7   | Véhicule d'urgence           | 24                | 1       | 1         | 1 oui, 0 non                                                                             |
| 8   | Direction de l'urgence       | 26                | 1       | E         | N, S, E, W (Ouest) ; - quand le champ 7 vaut 0                                           |
| 9   | Confiance de détection       | 28–30             | 3       | 087       | 000–100 (%) ; 000 quand le champ 7 vaut 0                                                |
| 10  | Phase proposée               | 32–33             | 2       | 03        | 00 tout-rouge, 01 vert N-S ou 03 vert E-O (02 et 04 sont les jaunes, gérés par le STM32) |
| 11  | Étiquette d'authentification | 35–50             | 16      | 244C…F843 | 16 chiffres hexadécimaux majuscules ; tous à 0 quand le champ 7 vaut 0                   |
| —   | Marqueur + CRC               | 51–55             | 1 + 4   | \*D163    | \* puis 4 chiffres hexadécimaux majuscules (voir CRC-16)                                 |
| —   | Fin                          | 56                | 1       | \n        | saut de ligne, 0x0A                                                                      |

Les virgules sont aux positions 3, 5, 11, 14, 17, 20, 23, 25, 27, 31 et 34. L'analyseur les vérifie comme des caractères fixes, ce qui détecte aussi une trame qui a perdu ou gagné un octet.

La lettre W (West) est gardée pour l'Ouest, car un O se confondrait avec le chiffre 0.

## 5. Réponse STM32 → Pi (\$ACK)

Le STM32 répond à chaque trame \$TL valide par un \$ACK de 37 octets, pour que le Pi connaisse toujours l'état réel des feux. Une trame qui échoue à la validation ne reçoit aucune réponse ; elle compte comme non reçue.

```
$ACK,1,00042,03,ACC,00,00123456*9364
$ACK,1,00043,00,REJ,03,00123557*E9DE
$ACK,1,00044,00,SAF,00,00124000*B869
```

| \#  | Champ                | Octets (position) | Largeur | Exemple  | Valeurs                                                                                   |
|-----|----------------------|-------------------|---------|----------|-------------------------------------------------------------------------------------------|
| 0   | Marqueur de début    | 0–3               | 4       | \$ACK    | toujours \$ACK                                                                            |
| 1   | Version du protocole | 5                 | 1       | 1        | 1                                                                                         |
| 2   | Numéro de séquence   | 7–11              | 5       | 00042    | même numéro que la trame à laquelle il répond                                             |
| 3   | Phase active         | 13–14             | 2       | 03       | la phase réellement affichée sur les feux                                                 |
| 4   | Décision             | 16–18             | 3       | ACC      | ACC proposition appliquée · REJ refusée par le moniteur · SAF en mode sécurité, Pi ignoré |
| 5   | Code de raison       | 20–21             | 2       | 03       | 00 pour ACC ou SAF ; voir le tableau ci-dessous pour REJ                                  |
| 6   | Temps STM32          | 23–30             | 8       | 00123456 | ms depuis le démarrage du STM32, revient à zéro après environ 27,7 heures                 |
| —   | Marqueur + CRC       | 31–35             | 1 + 4   | \*9364   | même CRC que \$TL                                                                         |
| —   | Fin                  | 36                | 1       | \n       | saut de ligne                                                                             |

Les OK et SAFE de l'ébauche sont devenus ACC et SAF pour que le champ de décision fasse toujours 3 octets. Les codes restent en anglais puisqu'ils font partie de la trame.

### 5.1 Codes de raison

| Code | Signification                                                           | Propriété de sûreté |
|------|-------------------------------------------------------------------------|---------------------|
| 01   | La phase proposée donnerait des verts en conflit                        | P2                  |
| 02   | Durée minimale de jaune ou de tout-rouge non terminée                   | P3                  |
| 03   | Urgence déclarée mais étiquette d'authentification invalide             | P6                  |
| 04   | La préemption raccourcirait un jaune ou un dégagement piéton            | P4, P5              |
| 05   | Écartée par l'ordre de priorité                                         | P9                  |
| 06   | Encore en sortie du mode sécurité (moins de 10 trames valides de suite) | —                   |
| 99   | Autre refus ; détail dans le journal du STM32                           | —                   |

Chaque REJ est journalisé des deux côtés avec son code de raison.

## 6. Contrôle d'erreur (CRC-16)

Le CRC est un CRC-16/CCITT-FALSE calculé sur tous les octets entre \$ et \* (exclus), écrit en 4 chiffres hexadécimaux majuscules. C'est la même plage que le XOR de l'ébauche ; seule la fonction change.

| Paramètre                                 | Valeur    |
|-------------------------------------------|-----------|
| Polynôme                                  | 0x1021    |
| Valeur initiale                           | 0xFFFF    |
| Entrée / sortie réfléchies                | non / non |
| XOR final                                 | 0x0000    |
| Valeur de contrôle pour l'ASCII 123456789 | 29B1      |

Les deux côtés doivent d'abord tester leur implémentation avec la valeur de contrôle. En Python, c'est une ligne : binascii.crc_hqx(data, 0xFFFF). Côté STM32, une table de 256 entrées ou la boucle bit à bit conviennent, et les deux sont faciles à prouver sans erreur d'exécution.

Le CRC ne détecte que la corruption accidentelle. Il n'empêche pas une trame falsifiée, car tout le monde peut le calculer ; c'est le rôle de l'étiquette d'authentification.

## 7. Règles de validation

Le STM32 rejette une trame \$TL, n'envoie aucune réponse et la compte comme non reçue si une vérification échoue. Les vérifications se font dans cet ordre, pour que les plus simples éliminent d'abord les données corrompues.

1.  Exactement 57 octets reçus, se terminant par \n. Le tampon de réception fait 64 octets ; tout ce qui dépasse est ignoré jusqu'au prochain \$.

2.  Les octets 0–2 valent \$TL, l'octet 4 vaut 1, l'octet 51 vaut \*, et toutes les virgules sont à leurs positions fixes.

3.  Le CRC correspond.

4.  Chaque champ ne contient que des caractères permis (chiffres, chiffres hexadécimaux, ou N S E W -) et reste dans sa plage.

5.  Les champs 7, 8 et 9 sont cohérents : sans urgence, la direction vaut - et la confiance 000.

6.  La phase proposée existe dans la liste de phases d'Ahmed.

7.  Le numéro de séquence est plus récent que le dernier accepté (les trames périmées ou rejouées sont rejetées). « Plus récent » tient compte du retour à zéro : un numéro est plus récent s'il est en avance de 1 à 32 767, modulo 65 536.

Une trame qui passe toutes ces vérifications peut quand même être refusée (REJ) si le moniteur juge la phase dangereuse à ce moment-là (voir 5.1).

## 8. Temporisation et mode sécurité

Le Pi envoie une trame \$TL toutes les 100 ms (10 Hz), et cette trame sert de battement de cœur. Si le STM32 ne reçoit aucune trame valide pendant 300 ms, soit environ 3 trames manquées, il passe en mode sécurité et ignore le Pi.

<img src="protocole-v1-figure2.png" style="width:6in;height:2.34821in" alt="machine à états de la liaison STM32 · 3 états" />

machine à états de la liaison STM32 · 3 états

Le mode sécurité est un rouge clignotant dans toutes les directions, comme l'exige le plan en cas de perte du battement. Le rétablissement demande 10 trames valides de suite (1 s), et toute trame invalide ou tout écart de 300 ms renvoie le STM32 en mode sécurité. Il revient au fonctionnement normal seulement en passant par une phase tout-rouge, jamais directement par un vert.

Côté Pi, l'absence de \$ACK pendant 300 ms signifie une erreur de liaison : le Pi journalise LINK_ERROR et continue d'envoyer.

## 9. Authentification des demandes d'urgence

Une demande d'urgence n'est acceptée que si son étiquette d'authentification est valide ; sinon le STM32 répond REJ avec la raison 03. Cela empêche un Pi défectueux ou compromis d'imposer des verts d'urgence.

L'étiquette est un MAC à clé calculé sur les octets 1 à 33 (de TL jusqu'à la phase proposée), tronqué à 64 bits et écrit en 16 chiffres hexadécimaux majuscules. L'algorithme sera celui qu'Ahmed prouvera avec SPARKNaCl pour P6 ; le Pi devra utiliser le même. L'étiquette donnée en exemple dans ce document est fictive.

La clé est un secret partagé, stocké sur les deux cartes. Elle n'est jamais envoyée sur la liaison ni versée dans le dépôt Git ; les tests utilisent une clé de démonstration séparée.

Comme le numéro de séquence fait partie des octets signés, une trame d'urgence copiée puis renvoyée échoue à la vérification de fraîcheur (règle 7), même si son étiquette est authentique. Sans urgence, l'étiquette vaut seize 0 et n'est pas vérifiée, ce qui évite tout calcul cryptographique sur les trames normales.

L'étiquette occupe 16 octets de chaque trame dès la v1, même avant que P6 soit terminée, pour que la longueur de trame ne change jamais.

## 10. Journalisation

Les deux côtés journalisent chaque trame envoyée ou reçue, valide ou non, sur une ligne CSV. Un format commun permet de joindre le journal du Pi et celui du STM32 d'un même essai par le numéro de séquence.

```csv
side,local_ms,direction,seq,event,phase_proposed,phase_active,decision,reason,raw
PI,5012340,TX,00042,FRAME,03,,,,"$TL,1,00042,03,01,00,02,0,-,000,03,0000000000000000*D163"
STM,00123456,RX,00042,ACCEPT,03,03,ACC,00,
STM,00123557,RX,00043,REJECT,03,00,REJ,03,
STM,00124310,RX,,DROP_CRC,,,,,"$TL,1,00045,03,01,00,02,0,-,000,03,0000000000000000*FFFF"
STM,00124700,-,,SAFE_ENTER,,00,,,
```

Le champ raw est entre guillemets parce que les trames contiennent des virgules. Les noms de colonnes et d'événements restent en anglais, car le code les utilise tels quels.

- Valeurs de event : FRAME, ACCEPT, REJECT, DROP_LEN, DROP_FORMAT, DROP_CRC, DROP_RANGE, DROP_STALE, SAFE_ENTER, SAFE_EXIT, LINK_ERROR (Pi seulement).

- raw garde le texte de la trame seulement pour les trames rejetées, pour que les résultats d'injection de fautes montrent exactement ce qui a été refusé.

- Ce format est une proposition ; il doit être validé avec Ahmed avant qu'il écrive le code de journalisation du STM32 (tâche du 29–30 oct.).

## 11. Exigences

Les identifiants ci-dessous seront repris dans le document d'exigences v1 et cités dans les rapports d'expérience.

| ID   | Exigence                                                                                                      | Testée par                                |
|------|---------------------------------------------------------------------------------------------------------------|-------------------------------------------|
| EX01 | Le Pi envoie une trame \$TL toutes les 100 ms ± 10 ms                                                         | Horodatages du journal du Pi              |
| EX02 | Le STM32 passe en mode sécurité dans les 300 ms suivant la dernière trame valide                              | Faute « IA silencieuse »                  |
| EX03 | Le STM32 ne quitte le mode sécurité qu'après 10 trames valides de suite, en passant par le tout-rouge         | Liaison rétablie après IA silencieuse     |
| EX04 | Une trame avec un CRC, une longueur, un format ou une plage invalide est rejetée et ne change jamais les feux | Faute « octet corrompu »                  |
| EX05 | Une trame dont le numéro de séquence n'est pas plus récent est rejetée                                        | Faute « rejeu »                           |
| EX06 | Une demande d'urgence avec une étiquette invalide est refusée (REJ 03)                                        | Faute « préemption falsifiée »            |
| EX07 | Chaque trame valide reçoit un \$ACK indiquant la phase active                                                 | Journaux du Pi et du STM32 joints par seq |
| EX08 | Inonder la liaison ne retarde pas les décisions de sûreté du STM32                                            | Faute « IA qui inonde »                   |
