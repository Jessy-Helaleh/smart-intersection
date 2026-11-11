# Journal de décisions

Projet CSI4900 – Carrefour intelligent
Tenu par Daniella (rôle C)

On note ici les décisions importantes du projet, avec la raison derrière chaque choix.

### 18 sept. – Répartition des rôles

On a séparé le projet en trois parties :

- Rôle A (Jessy) : QNX et IA sur le Raspberry Pi. Détection des véhicules, des piétons et des véhicules d'urgence avec la caméra, détection de sirène avec le micro, puis choix de la phase à demander.
- Rôle B (Ahmed) : FreeRTOS et SPARK sur la Nucleo-H563ZI. Le moniteur de conflits, prouvé avec GNATprove.
- Rôle C (Daniella) : protocole entre le Pi et le STM32, maquette, banc d'injection de fautes, expériences et une bonne partie du rapport.

Chacun a pris la partie qui lui convenait le mieux. Jusqu'à la semaine 6, on peut avancer chacun de son côté.

### 16 oct. – Première version du protocole (Jessy)

Jessy a proposé une liaison série UART à 115 200 bauds, avec des messages en texte qu'on peut lire dans un terminal. Somme de contrôle XOR, mode sécurité après 500 ms sans message, réponses OK / REJ / SAFE.

L'idée principale qu'on garde : le Pi propose une phase, et c'est le STM32 qui décide. Le Pi ne contrôle jamais les feux directement.

### Semaine du 21 oct. – Matériel et dépôt

Jessy a commandé le matériel et créé le dépôt GitHub. Chacun travaille sur sa branche (`role-c-daniella` pour moi), avec un commit par tâche et au moins un commit par jour.

### 23 oct. – Protocole v1

J'ai repris l'ébauche de Jessy pour faire la v1 (`docs/protocol/protocole-v1.md`). Ce qui a changé :

1. Les trames ont maintenant une longueur fixe (57 octets pour `$TL`, 37 pour `$ACK`). Ahmed doit prouver le code qui lit les trames en SPARK, et c'est beaucoup plus simple quand chaque champ est toujours à la même position.
2. CRC-16 au lieu du XOR. Le XOR laisse passer certaines erreurs, par exemple deux octets inversés. En plus, le plan demande un CRC.
3. Délai de perte de 300 ms au lieu de 500 ms, comme dans le plan (ça fait 3 trames manquées à 10 Hz).
4. Ajout d'une étiquette d'authentification pour les demandes d'urgence (propriété P6). J'ai réservé la place tout de suite pour ne pas changer la taille des trames plus tard.
5. Ajout d'un code de raison et d'un horodatage dans la réponse, pour savoir pourquoi une demande est refusée et pour mesurer les délais dans les expériences.
6. Ajout d'un numéro de version au début de la trame.

On a pensé à des trames binaires, mais on ne peut pas les lire dans un terminal, ce qui complique le débogage. Pour Ethernet, ce n'est pas nécessaire pour l'instant (10 petites trames par seconde, c'est environ 5 % de la liaison série). Le choix final série / Ethernet est prévu pour la semaine 7.

### 23 oct. – Mode sécurité

Si le STM32 ne reçoit aucune trame valide pendant 300 ms, tous les feux passent au rouge clignotant et il ignore le Pi. Pour revenir à la normale, il faut 10 trames valides de suite (1 seconde), puis une phase tout-rouge.

Le but, c'est d'éviter que les feux changent sans arrêt si la liaison revient et coupe plusieurs fois. Le tout-rouge évite aussi de donner un vert directement après une panne.

À confirmer avec Ahmed.

### 23 oct. – Codes dans les trames

Les codes dans les trames restent en anglais (`ACC`, `REJ`, `SAF`, noms des colonnes du CSV), même dans la version française du protocole, parce qu'ils sont utilisés tels quels dans le code. L'Ouest est noté `W`, parce qu'un `O` pourrait être confondu avec un zéro.

### 23 oct. – Maquette

Planche de 50 × 50 cm en carton-mousse avec une intersection à quatre branches, un feu à chaque coin, et la caméra à 45 cm au-dessus du centre, pointée vers le bas (voir `docs/maquette/croquis-maquette.md`).

Pourquoi ces choix :
- 50 × 50 cm, c'est facile à transporter, et on peut quand même mettre 2 voitures en attente par branche.
- Avec la caméra au-dessus, les voitures ne se cachent pas entre elles et on voit bien les gyrophares.
- À 45 cm, la Camera Module 3 Wide voit toute la planche. Avec la caméra standard, il faudrait monter à environ 70 cm.

Une planche plus grande obligerait à monter la caméra beaucoup plus haut. Une caméra inclinée serait plus réaliste, mais les voitures du fond seraient trop petites dans l'image. Pour les scénarios avec beaucoup de trafic, on utilisera plutôt SUMO.

### 26 oct. – Rencontre d'équipe

À compléter.

### 2 nov. – Carte STM32 et liste des phases (Ahmed)

Ahmed utilise une NUCLEO-L552ZE-Q, alors que le plan parlait d'une Nucleo-H563ZI. À confirmer avec l'équipe que c'est bien la carte qu'on garde.

Liste de phases actuelle (prototype en C) : tout-rouge 2 s, vert nord-sud 5 s, jaune nord-sud 2 s, tout-rouge 2 s, vert est-ouest 5 s, jaune est-ouest 2 s, puis on recommence.

Numéros proposés pour le champ « phase » du protocole : 00 tout-rouge, 01 vert nord-sud, 02 jaune nord-sud, 03 vert est-ouest, 04 jaune est-ouest. Le Pi ne propose que 00, 01 ou 03 : les jaunes et les tout-rouges sont des transitions gérées par le STM32. Il faudra ajouter des numéros pour la phase piétonne et les phases d'urgence.

Le jaune de 2 s est plus court que le minimum proposé dans les exigences (3 s). À régler avec Ahmed.

### 4 nov. – Broches des feux (Ahmed)

Ahmed a choisi les broches PE2 à PE13 de la NUCLEO-L552ZE-Q pour les 12 DEL : nord PE2 à PE4, sud PE5 à PE7, est PE8 à PE10, ouest PE11 à PE13 (rouge, jaune, vert dans cet ordre). Elles sont configurées en sorties GPIO et le code compile. Détails dans `docs/maquette/table-broches.md`.

On a pris un seul port (E) et des broches qui se suivent, ce qui rend le câblage et le code plus simples.

### 10 nov. – On reste sur la liaison série

Le plan disait de choisir entre la liaison série et Ethernet (UDP avec FreeRTOS-Plus-TCP) le 6 novembre, avec une règle simple : si aucune trame n'est passée par Ethernet à cette date, on reste sur la liaison série et Ethernet devient un travail futur. Aucune trame n'est passée par Ethernet, donc on garde la liaison série (UART à 115 200 bauds, protocole v1).

Ça a aussi du sens techniquement : 10 trames de 57 octets par seconde, c'est environ 5 % de la liaison série. Ethernet n'apporterait rien pour le débit, et ajouterait une pile réseau à vérifier sur le STM32.

Pour mesurer les délais de bout en bout, on synchronise les horloges avec les réponses `$ACK`, qui contiennent l'heure du STM32 (`tools/simulateur/synchro_horloge.py`). On garde les échanges avec l'aller-retour le plus court et on calcule le décalage et la dérive entre les deux horloges.

### 10 nov. – UART et phases confirmées

Ahmed utilise l'USART3 de la NUCLEO-L552ZE-Q à 115 200 bauds : PB10 pour TX et PB11 pour RX. Le Pi se branche en croisé (GPIO14 vers PB11, GPIO15 vers PB10, masse commune). Détails dans `docs/maquette/table-broches.md`.

Ahmed a confirmé les numéros de phase proposés le 2 novembre : 0 tout-rouge, 1 vert nord-sud, 2 jaune nord-sud, 3 vert est-ouest, 4 jaune est-ouest. Le Pi ne propose que 0, 1 ou 3. Le simulateur et le banc utilisent déjà ces numéros.

Jessy a terminé l'envoi des trames `$TL` côté Pi. Pour l'instant, le Pi envoie toujours « pas d'urgence » avec une étiquette à zéro. Les essais avec de vraies demandes d'urgence (H7 et H8) attendent donc le choix de l'algorithme d'authentification, prévu pour le 11 novembre.

Petit problème trouvé : en recopiant les exemples de trames dans le chat d'équipe, les `*` ont disparu, parce que le chat les prend pour de l'italique. Le `*` avant le CRC est obligatoire (octet 51 de `$TL`, octet 31 de `$ACK`). À l'avenir, on met toujours les trames dans un bloc de code dans le chat.

Le premier test de la liaison entre le Pi et le STM32 est prévu le 11 novembre (plan dans `docs/experiments/test-liaison-11nov.md`).

### Encore à décider

- Phases piéton et urgence (Ahmed)
- Durée du jaune : 2 s (prototype) ou 3 s (exigences) (Ahmed)
- Broches de la Nucleo pour les boutons, le PIR et l'écran LCD (Ahmed et moi)
- Algorithme d'authentification avec SPARKNaCl pour P6 (Ahmed, réunion du 11 nov., proposition dans `docs/protocol/protocole-v2.md`)
- Modèle de caméra, Wide ou standard, ce qui change la hauteur du mât (Jessy)
- Format du CSV pour les journaux du STM32 (Ahmed et moi, 29–30 oct.)
