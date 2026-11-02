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

Nous avons parler de nos progres et des problemes que nous recontrons.

### 2 nov. – Carte STM32 et liste des phases (Ahmed)

Ahmed utilise une NUCLEO-L552ZE-Q, alors que le plan parlait d'une Nucleo-H563ZI. À confirmer avec l'équipe que c'est bien la carte qu'on garde.

Liste de phases actuelle (prototype en C) : tout-rouge 2 s, vert nord-sud 5 s, jaune nord-sud 2 s, tout-rouge 2 s, vert est-ouest 5 s, jaune est-ouest 2 s, puis on recommence.

Numéros proposés pour le champ « phase » du protocole : 00 tout-rouge, 01 vert nord-sud, 02 jaune nord-sud, 03 vert est-ouest, 04 jaune est-ouest. Le Pi ne propose que 00, 01 ou 03 : les jaunes et les tout-rouges sont des transitions gérées par le STM32. Il faudra ajouter des numéros pour la phase piétonne et les phases d'urgence.

Le jaune de 2 s est plus court que le minimum proposé dans les exigences (3 s). À régler avec Ahmed.

### Encore à décider

- Numéros des phases (proposition ci-dessus) et phases piéton / urgence (Ahmed)
- Durée du jaune : 2 s (prototype) ou 3 s (exigences) (Ahmed)
- Broches de la Nucleo pour l'UART, les 12 DEL, les boutons, le PIR et l'écran LCD (Ahmed et moi)
- Algorithme d'authentification avec SPARKNaCl pour P6 (Ahmed)
- Modèle de caméra, Wide ou standard, ce qui change la hauteur du mât (Jessy)
- Format du CSV pour les journaux du STM32 (Ahmed et moi, 29–30 oct.)
- Série ou Ethernet (toute l'équipe, semaine 7)
