# Carrefour intelligent en temps réel piloté par l'IA, à sûreté formellement vérifiée

Une IA qui propose les feux, un moniteur séparé qui décide

CSI4900 – Projet de fin d'études, Université d'Ottawa, automne 2026
Jessy Helaleh, Ahmed Omar, Daniella Phemba Disonama
Superviseur : Mohamed Ali Ibrahim
Version finale du 17 décembre

C'est la version à remettre (la présentation est en français). `final-report.md` en est la traduction anglaise.

Rapport final : 12 à 15 pages.

## Plan du rapport

1. Introduction (rédigée)
2. Travaux connexes (rédigés)
3. Architecture du système (rédigée)
4. Le moniteur et ce qui est vérifié (rédigé)
5. Méthode expérimentale (rédigée)
6. Résultats : une sous-section par hypothèse, H1 à H7 (rédigés)
7. Menaces à la validité (rédigées)
8. Limites et travail futur (rédigés)
9. Conclusion (rédigée)
Références

## 1. Introduction

Les feux de circulation à cycle fixe donnent le vert à chaque direction pendant un temps prévu d'avance, même quand une direction est vide et que l'autre est bloquée. Une commande adaptative, qui regarde les files d'attente en temps réel, peut faire beaucoup mieux. Dans nos simulations SUMO, une commande « max-pressure » réduit le temps d'attente moyen d'environ 60 % par rapport au cycle fixe (de 14,9 s à 5,9 s).

Le problème, c'est que les parties qui rendent la commande intelligente sont aussi les plus difficiles à vérifier. Un détecteur de véhicules à base de réseau de neurones, un classificateur de sirènes ou un système d'exploitation complet peuvent se tromper, planter ou être attaqués, et on ne peut pas prouver qu'ils ne le feront jamais. Or une erreur aux feux peut causer un accident : deux verts en conflit, un jaune trop court ou un vert donné à une fausse ambulance.

Notre approche sépare les deux rôles. Un Raspberry Pi sous QNX fait le travail intelligent : il compte les voitures et détecte les piétons avec une caméra, reconnaît les sirènes avec un micro, et propose une phase de feux. Une carte STM32 reçoit cette proposition et décide si elle est sûre avant de l'appliquer. La partie qui décide, le moniteur, est petite et simple. Elle est écrite en C sous FreeRTOS et impose ses règles par sa construction : jamais de verts en conflit, des jaunes et des tout-rouges toujours assez longs, une préemption d'urgence acceptée seulement si elle est authentifiée, et le rouge clignotant si le Pi se tait. La vérification de l'authentification utilise SPARKNaCl, une bibliothèque cryptographique écrite en SPARK et prouvée avec GNATprove. Le reste du moniteur n'a pas de preuve formelle (section 4).

Comme la logique du moniteur n'est pas prouvée, ce sont les essais qui montrent si elle tient ses règles. Pour vérifier que la vraie carte, avec la vraie liaison série, respecte bien ces propriétés, nous avons aussi construit un banc d'injection de fautes qui joue le rôle d'un Pi défaillant ou malveillant : il se tait, inonde la liaison, envoie des commandes contradictoires, saute des jaunes, et falsifie ou rejoue des demandes d'urgence.

Nos contributions sont :
- une architecture à deux niveaux pour un carrefour, où une IA non vérifiée propose et un moniteur simple et séparé décide ;
- un protocole série entre le Pi et le STM32, conçu pour que son analyseur soit simple à vérifier (trames de longueur fixe, CRC-16, battement à 10 Hz, mode sécurité après 300 ms) et une authentification des demandes d'urgence par HMAC ;
- une faille de rejeu dans la première version de ce protocole, trouvée par le banc de fautes, et sa correction ;
- un banc d'injection de fautes et une maquette physique, avec une campagne d'expériences reliée à chaque propriété du moniteur.

## 2. Travaux connexes

### 2.1 L'architecture Simplex

Notre système suit l'idée de l'architecture Simplex, proposée par Lui Sha [1, 2]. Le système de commande est séparé en deux : un contrôleur de haute performance, qui peut utiliser des techniques avancées mais difficiles à vérifier (comme des réseaux de neurones), et un contrôleur de haute assurance, assez simple pour être vérifié rigoureusement. Une logique de décision surveille l'état du système et donne le contrôle au contrôleur sûr dès que l'état risque de sortir d'une zone où il peut encore être récupéré. L'idée centrale est d'utiliser la simplicité pour contrôler la complexité : on profite de la performance du composant complexe sans avoir à le prouver.

Dans notre cas, le Pi et ses modèles d'IA jouent le rôle du contrôleur de haute performance, et le moniteur sur le STM32 joue à la fois le rôle de la logique de décision et du contrôleur sûr. La différence principale avec le Simplex classique est que nous ne surveillons pas un système physique continu (comme un drone) avec une zone de récupération calculée, mais un système à états discrets : les phases des feux. La « zone sûre » est donc définie directement par des règles sur les phases et leurs durées, ce qui la rend plus facile à vérifier.

### 2.2 Les moniteurs de conflits NEMA TS-2

Les vrais carrefours appliquent déjà une idée semblable. La norme NEMA TS-2, utilisée en Amérique du Nord, impose dans l'armoire des feux un appareil séparé du contrôleur : le MMU (Malfunction Management Unit) [3]. Le MMU mesure la tension réelle sur chaque sortie de feu et compare l'état des feux à une liste de combinaisons permises. Il détecte les verts en conflit, les feux sans aucune couleur allumée, les jaunes trop courts (moins de 2,7 s) et la perte de communication avec le contrôleur. En cas de faute, il met l'intersection en clignotant, et les fautes graves restent bloquées jusqu'à une intervention sur place.

Ghena et al. [4] ont analysé la sécurité d'un vrai réseau de feux aux États-Unis. Ils ont pris le contrôle des contrôleurs à distance, mais ont montré que le MMU empêchait quand même les attaques les plus dangereuses : toute tentative de verts ou de jaunes en conflit faisait passer l'intersection en clignotant, puisque le MMU est un circuit séparé que le logiciel du contrôleur ne peut pas contourner. Par contre, les attaques qui restent dans des combinaisons « sûres » restaient possibles : tout-rouge partout, verts très courts pour créer de la congestion, ou fautes répétées pour garder l'intersection en clignotant (déni de service).

Notre moniteur joue le même rôle que le MMU, avec trois différences. D'abord, sa vérification des demandes d'urgence s'appuie sur une bibliothèque prouvée, mais le reste de sa logique est, comme le MMU, vérifié par des essais. Ensuite, il vérifie les commandes avant de les appliquer, alors que le MMU mesure ce qui est vraiment allumé : il ne détecterait donc pas une DEL brûlée ou un relais collé. Enfin, il tourne sur la même carte que le reste du logiciel, alors que le MMU est un appareil séparé. Comme Ghena et al., nous observons que la sûreté ne garantit pas la disponibilité : un attaquant qui contrôle la liaison peut garder le carrefour en rouge clignotant (section 7).

### 2.3 Le détournement de la préemption d'urgence

La préemption permet aux véhicules d'urgence d'obtenir le vert en approchant d'une intersection. Les systèmes optiques répandus (par exemple Opticom) utilisent un émetteur infrarouge sur le véhicule, le MIRT (Mobile Infrared Transmitter), qui clignote à une fréquence donnée : environ 10 Hz pour une priorité basse (autobus) et environ 14 Hz pour une priorité haute (urgence) [5]. Un récepteur sur le poteau détecte ce signal et change les feux.

Comme le signal n'est pas authentifié dans beaucoup de systèmes, n'importe qui capable de reproduire ce clignotement peut changer les feux. Aux États-Unis, la loi SAFETEA de 2005 a interdit la vente et l'usage non autorisé de ces émetteurs [5], et certaines villes utilisent des impulsions codées pour bloquer les émetteurs faits maison. En 2023, un appareil Flipper Zero reprogrammé pour imiter des émetteurs Opticom a été rapporté, ce qui montre que ces attaques sont à la portée d'un amateur [6]. Un rapport de Trend Micro sur la sécurité des systèmes de transport intelligents cite aussi ce type de détournement [5].

Notre système ne reçoit pas de signal infrarouge : la préemption est demandée par le Pi après une détection par la caméra (gyrophares) et par le micro (sirène). Mais le même risque existe sur la liaison entre le Pi et le STM32, puisque quelqu'un qui la contrôle pourrait envoyer de fausses demandes d'urgence. C'est pourquoi chaque demande d'urgence porte une étiquette HMAC que le STM32 vérifie (propriété P6), et notre banc de fautes teste les attaques par falsification et par rejeu.

## 3. Architecture du système

Brouillon (rôle C). Les parties 3.2 et 3.3 sont à relire par Jessy et Ahmed.

### 3.1 Vue d'ensemble

Le système a deux cartes reliées par une liaison série (figure 1). Le Raspberry Pi fait le travail « intelligent » : il observe l'intersection avec une caméra et un micro, et toutes les 100 ms il envoie au STM32 une proposition de phase, avec le nombre de voitures en attente dans chaque direction et, s'il y a lieu, une demande d'urgence. Le STM32 vérifie chaque proposition et décide. C'est la seule carte branchée sur les feux. Il répond à chaque trame en disant quelle phase est vraiment affichée, et si la proposition a été appliquée ou refusée (et pourquoi).

Si le Pi se tait, se trompe ou envoie des données invalides, le STM32 ne le suit pas : il garde un cycle sûr, ou passe en rouge clignotant si plus rien de valide n'arrive.

Figure 1 : schéma d'ensemble (à insérer, reprendre la figure 1 du protocole v1, `docs/protocol/protocole-v1.md`).

### 3.2 Raspberry Pi et IA (rôle A)

Le Pi tourne sous QNX SDP 8. La caméra sert à compter les voitures en attente sur chaque approche, à détecter les piétons et à reconnaître les véhicules d'urgence par leurs gyrophares. Le micro sert à reconnaître les sirènes, avec un classificateur entraîné sur UrbanSound8K et sur nos propres enregistrements. La vision et le son sont combinés pour décider s'il y a une urgence.

Pour choisir la phase à proposer, nous avons testé dans SUMO une commande « max-pressure », qui donne le vert aux files les plus chargées. Elle réduit le temps d'attente moyen d'environ 60 % par rapport au cycle fixe.

État actuel (6 décembre) : la caméra fonctionne sous QNX et compte les voitures sur chaque branche (section 6.9). Le Pi fait tourner un cycle fixe ou la commande max-pressure, envoie des demandes d'urgence authentifiées, et note chaque trame et chaque réponse. Le classificateur de sirènes est entraîné (rappel moyen de 0,75 sur UrbanSound8K), mais il n'a pas encore servi dans les essais sur la maquette.

Nous avons aussi essayé une version apprise du détecteur de voitures. Le 29 octobre, un YOLOv8n pré-entraîné a été réentraîné sur 87 photos de la maquette prises au téléphone (528 voitures, classe voiture seulement ; 70 photos pour l'entraînement et 17 pour la validation). Sur la validation, il obtient une précision de 0,999, un rappel de 1,000 et un mAP50 de 0,995 (`vision/results/experiments.md`). Ces valeurs sont trop optimistes : les photos de validation viennent de la même séance que celles d'entraînement et se ressemblent beaucoup, et elles ne viennent pas de la caméra du Pi. Ce détecteur n'a pas pu tourner sur le Pi, parce que Python sous QNX n'a ni numpy ni onnxruntime (`decision.md`). Le comptage sur la maquette utilise donc un traitement d'image simple : une image de référence de la maquette vide, comparée dans une zone par branche.

### 3.3 STM32 et moniteur (rôle B)

Le STM32 est une carte NUCLEO-L552ZE-Q, programmée en C avec STM32CubeIDE. (Le plan de départ prévoyait une Nucleo-H563ZI.) Il gère cinq phases :
- 0 : tout-rouge
- 1 : vert nord-sud
- 2 : jaune nord-sud
- 3 : vert est-ouest
- 4 : jaune est-ouest

Le Pi ne peut proposer que 0, 1 ou 3. Les jaunes et les tout-rouges sont des transitions que le STM32 fait toujours lui-même, avec une durée minimale, ce qui empêche le Pi de les raccourcir. Dans le micrologiciel utilisé pour les essais, le jaune dure 2 s et le tout-rouge 1 s.

Les 12 DEL de la maquette sont branchées sur les broches PE2 à PE13 (nord, sud, est, ouest ; rouge, jaune, vert pour chacune). La liaison avec le Pi utilise l'USART2 (PD5 pour TX, PD6 pour RX), à 115 200 bauds.

La décision de sûreté est confiée à un moniteur écrit en C sous FreeRTOS (section 4). Les propriétés visées sont : aucune erreur à l'exécution (P1), jamais de verts en conflit (P2), des jaunes et des tout-rouges toujours assez longs (P3), une préemption qui ne coupe ni un jaune (P4) ni une traversée piétonne (P5), une urgence acceptée seulement si elle est authentifiée (P6), le rouge clignotant après la perte du Pi (P7), une préemption de durée limitée (P8), et un ordre de priorité fixe (P9).

### 3.4 Protocole entre le Pi et le STM32 (rôle C)

Le protocole est conçu pour que la partie du STM32 qui lit les trames soit simple à vérifier. Les principaux choix :

- Liaison série UART à 115 200 bauds, en texte ASCII, pour pouvoir lire les trames dans un terminal pendant le débogage.
- Trames de longueur fixe : 57 octets du Pi vers le STM32 (`$TL`), 37 octets pour la réponse (`$ACK`). Chaque champ est complété par des zéros et se trouve toujours à la même position, ce qui évite de chercher les virgules.
- Un CRC-16 (CCITT-FALSE) sur chaque trame, plutôt qu'un simple XOR, qui laisse passer certaines erreurs.
- Un numéro de séquence dans chaque trame : le STM32 refuse les trames anciennes ou rejouées.
- Un battement : la trame du Pi arrive toutes les 100 ms. Sans trame valide pendant 300 ms, le STM32 passe en rouge clignotant. Pour revenir à la normale, il faut 10 trames valides de suite, puis une phase tout-rouge.
- Une réponse à chaque trame valide, avec la phase vraiment affichée, une décision (appliquée, refusée ou mode sécurité), un code de raison en cas de refus, et l'heure du STM32. Ces réponses servent à la fois au Pi et à nos expériences.
- Une étiquette d'authentification (HMAC-SHA-256 tronqué à 64 bits, avec SPARKNaCl) sur chaque demande d'urgence.

Une trame invalide est ignorée sans réponse. Le STM32 vérifie dans l'ordre : la longueur, les caractères fixes, le CRC, les plages de valeurs, la cohérence des champs d'urgence, la phase proposée, puis le numéro de séquence. Après des données invalides, il se resynchronise sur le prochain `$`.

L'étiquette est calculée sur les 34 premiers caractères de la trame (`TL,...,PP,`) avec une clé de démonstration commune, et le STM32 la compare en temps constant. Une urgence rejouée est refusée avec le code 03, le même que pour une mauvaise étiquette. Le STM32 n'accepte une urgence que si son numéro de séquence est plus grand que celui de la dernière urgence acceptée.

En testant la version 1 contre un faux STM32, notre banc de fautes a montré une faille de rejeu : comme le numéro de séquence revient à zéro environ toutes les 1 h 49 (à 10 Hz), une vraie demande d'urgence enregistrée par un attaquant pouvait être rejouée après un tour et être acceptée. Nous avons proposé une version 2 qui ajoute un compteur d'époque au calcul de l'étiquette. La version utilisée pour les essais ne l'a pas encore, donc cette faille reste une limite connue (section 7.5). Les essais ont trouvé un problème voisin avec le même compteur après un redémarrage du Pi (section 6.11).

### 3.5 Maquette (rôle C)

La maquette est une planche de 50 × 50 cm avec une intersection à quatre branches. Chaque branche a une voie d'approche et une voie de sortie de 5 cm, assez pour deux petites voitures (1:64) en attente. Il y a un feu de trois DEL à chaque coin, placé en face, à droite de la voie qu'il contrôle. La caméra est fixée au-dessus du centre, pointée vers le bas : à 45 cm avec la Camera Module 3 Wide (champ de 120°), ou environ 70 cm avec le modèle standard. Une vue de dessus évite que les voitures se cachent entre elles et montre bien les gyrophares.

Deux boutons poussoirs piétons ont été ajoutés, un par axe, branchés sur le STM32 (PC6 pour l'axe nord-sud, PD11 pour l'axe est-ouest). Le plan de départ prévoyait aussi un capteur PIR, un écran LCD, le micro, un petit haut-parleur pour jouer des sirènes de test, et une petite voiture d'urgence avec deux DEL clignotantes. Les trois fils de la liaison série passent par un connecteur sur la platine d'essai, pour pouvoir brancher le Pi ou, à sa place, un portable avec un adaptateur USB-série.

Comme les DEL rouges des feux sont dans le champ de la caméra, le modèle pourrait les prendre pour des gyrophares. Leur position est connue, donc on peut masquer ces zones dans l'image.

### 3.6 Outils de test (rôle C)

Pour tester le STM32 sans dépendre du Pi, nous avons écrit quatre outils en Python (détails à la section 5) :
- un simulateur de trames, qui joue le rôle du Pi ;
- un banc d'injection de fautes, qui joue le rôle d'un Pi défaillant ou attaqué et vérifie automatiquement les propriétés à partir des réponses du STM32 ;
- un outil de synchronisation d'horloge, qui estime le décalage et la dérive entre l'horloge du PC et celle du STM32 pour mesurer des délais de bout en bout ;
- des scripts d'analyse, qui produisent le résumé des essais et les figures.

Pour le développement, le banc a été testé contre un faux STM32 en Python. Nous y avons ajouté des bugs exprès (jaune sauté, pas de mode sécurité, pas de resynchronisation) pour vérifier que le banc les détecte bien.

## 4. Le moniteur et ce qui est vérifié

Cette section décrit le moniteur tel qu'il tourne sur la carte pendant nos essais. Le plan de départ était d'écrire le moniteur en SPARK et de prouver ses propriétés avec GNATprove. Le moniteur final est écrit en C sous FreeRTOS, et seule la vérification de l'étiquette des urgences utilise du code prouvé : la bibliothèque SPARKNaCl.

### 4.1 Ce que fait le moniteur

Le moniteur tourne sur la NUCLEO-L552ZE-Q, dans une tâche FreeRTOS qui fait un tour de boucle toutes les millisecondes. La réception sur l'USART2 se fait par interruption, un octet à la fois : une trame commence à `$`, doit faire exactement 57 octets et finir par `\n`, sinon elle est jetée.

À chaque trame complète, le moniteur fait les vérifications suivantes, dans cet ordre :

1. La forme de la trame : caractères fixes, virgules aux bonnes places, CRC-16 sur les octets 1 à 50, et plages de valeurs (compteurs, confiance de 0 à 100, direction seulement s'il y a une urgence, phase proposée 0, 1 ou 3, étiquette à zéro s'il n'y a pas d'urgence). Une trame mal formée est jetée sans réponse.
2. Pour une demande d'urgence, l'étiquette HMAC (section 4.2). Une mauvaise étiquette donne `REJ 03`.
3. Pour une demande d'urgence, le rejeu : si son numéro de séquence n'est pas plus grand que celui de la dernière urgence acceptée, elle est refusée avec `REJ 03`. Dans la version utilisée pour les essais, ce numéro n'était pas remis à zéro après une perte de liaison (section 6.11).
4. Le numéro de séquence de toutes les trames : il doit avancer de 1 à 32 767 par rapport à la trame précédente (comparaison modulo 65 536). Après une perte de liaison, le moniteur accepte n'importe quel numéro pour se resynchroniser, ce qui permet au Pi de redémarrer à 0.

Une trame qui passe tout ça est valide. Si le moniteur est en mode sécurité, il répond `REJ 06` et compte les trames valides ; à la 10e de suite, il sort du mode sécurité par le tout-rouge. Sinon, il répond `ACC 00` et prend en compte la phase demandée.

Les feux suivent une machine à cinq états (0 tout-rouge, 1 vert nord-sud, 2 jaune nord-sud, 3 vert est-ouest, 4 jaune est-ouest). Un vert ne peut aller qu'au jaune de son axe, un jaune qu'au tout-rouge, et le tout-rouge qu'à un vert. Le jaune dure au moins 2 s et le tout-rouge au moins 1 s. Un vert dure au moins 10 s (minimum ajouté au STM32 après le 7 décembre, section 6.10), sauf pendant une urgence : le vert en cours passe alors tout de suite au jaune, mais le jaune et le tout-rouge sont gardés. Les douze DEL sont commandées à partir de cette seule variable de phase, ce qui empêche par construction d'allumer deux verts en conflit.

Si aucune trame valide n'arrive pendant 300 ms, le moniteur passe en mode sécurité : les quatre rouges clignotent (500 ms allumés, 500 ms éteints) et tout le reste est éteint. Le moniteur gère aussi deux boutons piétons, un par axe, avec un anti-rebond de 30 ms : un appui est servi à la fin du vert minimal : jaune, tout-rouge d'1 s, 5 s de traversée avec tous les feux au rouge, puis encore 1 s de tout-rouge avant le vert suivant. Un appui est ignoré en mode sécurité, et il attend tant qu'une urgence est en cours. Chaque décision est notée dans un journal d'audit de 32 entrées en mémoire.

### 4.2 Vérification de l'étiquette avec SPARKNaCl

La vérification du HMAC-SHA-256 utilise SPARKNaCl, une bibliothèque cryptographique écrite en SPARK. Elle est compilée pour le Cortex-M33 avec la bibliothèque d'exécution GNAT, et appelée depuis le C par une petite passerelle en Ada (`mac_bridgeinit`, `verify_mac`). Les auteurs de SPARKNaCl ont prouvé avec GNATprove l'absence d'erreurs à l'exécution dans la bibliothèque.

Au démarrage, le moniteur teste la passerelle avant de faire confiance à une urgence. Il vérifie un vecteur de test avec une clé connue (étiquette `2A3B60DC6B1C15A3`, que nous avons recalculée de notre côté), puis trois trames de test du Pi (deux valides et une falsifiée). Si un de ces tests échoue, toutes les demandes d'urgence sont refusées : le moniteur échoue du côté sûr.

Ahmed a mesuré le temps d'une vérification avec le compteur de cycles DWT, lu au débogueur : 26 697 cycles à 110 MHz, soit 242 µs. C'est bien en dessous des 100 ms entre deux trames.

### 4.3 Les propriétés P1 à P9 dans le code

- P1 (aucune erreur à l'exécution) : le code C utilise des tableaux de taille fixe et des écritures bornées, mais il n'est pas prouvé. Seule la bibliothèque SPARKNaCl l'est.
- P2 (jamais de verts en conflit) : garantie par la construction, puisqu'une seule variable de phase commande les DEL. Jamais observée en défaut dans les essais.
- P3 (jaune et tout-rouge assez longs) : respectée en fonctionnement normal et pendant les urgences, mais pas à l'entrée du mode sécurité, qui met la phase à 0 tout de suite (section 6.11).
- P4 (la préemption ne coupe pas un jaune) : respectée, testée avec H5 (20 jaunes et 20 tout-rouges complets).
- P5 (la préemption ne coupe pas une traversée piétonne) : les traversées sont codées, mais aucun essai n'a combiné une urgence et une traversée.
- P6 (urgence acceptée seulement si elle est authentifiée) : codée avec SPARKNaCl et l'auto-test du démarrage, testée avec H7 (30 sur 30).
- P7 (rouge clignotant après la perte du Pi) : codée (300 ms), testée avec H3.
- P8 (préemption de durée limitée) : pas codée. Le vert d'urgence reste tant que le Pi envoie l'urgence.
- P9 (ordre de priorité fixe) : codé. Le mode sécurité passe avant l'urgence, puis le piéton, puis la demande de l'IA. L'arrêt manuel n'est pas codé.

Le journal d'audit a aussi une limite : il garde 32 entrées, la plus ancienne est écrasée sans signal, et il n'est pas envoyé hors de la carte.

### 4.4 Ce qui n'est pas prouvé

La logique du moniteur (lecture des trames, machine des phases, mode sécurité, boutons piétons) est écrite en C et n'a pas de preuve GNATprove. La seule partie prouvée est la bibliothèque SPARKNaCl, et sa preuve ne couvre pas la passerelle qui l'appelle. Les garanties sur les feux viennent donc de la simplicité du moniteur, de sa construction (une seule variable de phase, une machine à cinq états) et des essais sur la vraie carte (section 6), pas d'une preuve. La section 7.4 revient sur cette limite.

## 5. Méthode expérimentale

Les hypothèses H1 à H7 et les facteurs, niveaux et répétitions prévus sont dans `docs/plan-experiences.md`. Les essais sur la vraie carte ont eu lieu en deux séances :

- 25 novembre : première liaison qui marche entre le Pi et le STM32 (`data/role-a/link/link_cycle_ok.csv`).
- 2 décembre : H7, H3 et H5 (`data/role-a/link/`, avec toute la sortie du terminal dans `dec2_session.txt`).
- 7 décembre : H2 (`data/role-a/H2/`) et H6 (`data/role-a/H6/`), avec des voitures sur la maquette. Le même jour, la boucle complète du jalon J3 a tourné de bout en bout pendant environ 3 minutes : la caméra compte les voitures, le Pi propose les phases par max-pressure et le STM32 commande les feux (`data/role-a/j3/dec7_j3.csv`).
- Tournage de la vidéo de démonstration (données déposées le 10 décembre, `data/role-a/demo/`) : six séances avec le programme normal du Pi, dont deux avec l'auto de police (`demo_urgence.csv`, `demo_urgence2.csv`) et deux avec les boutons piétons (`demo_pietons.csv`, `ped_fix.csv`). Dans ces journaux, l'heure vient de l'horloge du Pi, pas de celle du STM32 ; elle est précise à environ 10 ms.

H4 a été mesurée par Jessy sur le Pi seul les 21 et 22 novembre (`data/role-a/H4/`), et le test de comptage des voitures a été fait le 21 novembre.

Dans chaque essai sur la carte, le Pi (ou un script de test qui tourne sur le Pi) envoie une trame toutes les 100 ms et note chaque réponse. Chaque `$ACK` contient la phase vraiment affichée, la décision, le code de raison et l'horloge du STM32 en millisecondes. Les durées des phases sont donc mesurées avec l'horloge du STM32 elle-même, avec une résolution d'une trame (100 ms entre deux réponses, mais le changement lui-même est daté à la milliseconde). Les figures de la section 6 sont produites par `tools/analyse/analyse_dec2.py` (H3, H5, H7) et `tools/analyse/analyse_dec7.py` (H2, H6) à partir de ces journaux. Un essai H3 a aussi été filmé avec un téléphone (30 images par seconde), ce qui montre ce que font les DEL quand le Pi s'arrête et qu'aucune réponse ne peut être notée.

Pour H2, nous avons simplifié le plan de départ, parce que la maquette ne tient que 2 voitures par branche. Au lieu de faire arriver des voitures pendant 5 minutes, on pose un même groupe de voitures au départ, on lance les feux, et on enlève toutes les 3 secondes la voiture de tête de chaque branche au vert, jusqu'à ce que la maquette soit vide. Trois dispositions de départ : p1 équilibrée (2 voitures sur chaque branche), p2 plus chargée au nord et au sud (2, 2, 1, 1), et p3 plus chargée sur l'axe est-ouest. Chaque disposition est faite avec le cycle fixe (42 s de vert par axe) puis avec max-pressure (vert de 10 s minimum, 60 s maximum). La caméra compte les voitures chaque seconde, et le script `h2_metrics.py` de Jessy calcule l'attente totale en auto-secondes (la somme, seconde par seconde, des voitures qui attendent).

Pour H6, une seule exécution du programme du Pi a servi pour toute la séance. L'auto de police, gyrophares allumés, est posée sur une branche, et on regarde si la caméra donne la bonne route et si le STM32 donne le vert à cet axe.

Les essais ont utilisé trois scripts écrits par Jessy : `h7_test.py` (demandes d'urgence valides, falsifiées et rejouées), `preempt_test.py` (une demande d'urgence authentifiée envoyée pendant un vert, puis on suit les phases jusqu'au vert demandé) et `pi_link.py` (le programme normal du Pi, arrêté avec Ctrl+C ou en débranchant un fil pour couper la liaison).

## 6. Résultats

### 6.1 Résumé

- H1 (sûreté face aux fautes) : pas faite sur la vraie carte. Le banc de fautes a seulement tourné contre le faux STM32.
- H2 (efficacité sur la maquette) : confirmée sur un petit essai. Avec les mêmes voitures, max-pressure a réduit l'attente totale de 39 % (de 866 à 524 auto-secondes sur les trois dispositions), avec une seule répétition.
- H3 (perte du Pi) : confirmée. Le STM32 est passé en rouge clignotant dans les 6 coupures sur 6, et il est revenu par le tout-rouge à la 10e trame valide dans les 8 cas sur 8. Mais l'entrée en mode sécurité n'attend pas la fin du jaune (section 6.11).
- H4 (gigue du battement sur le Pi) : confirmée sous charge saturante. Le pire écart passe de 13,75 ms à 0,94 ms avec l'isolation.
- H5 (préemption) : confirmée. Les 10 demandes d'urgence sur 10 ont obtenu leur vert en environ 3,1 s, avec le jaune et le tout-rouge complets à chaque fois.
- H6 (détection des urgences par la caméra) : confirmée en partie. 18 alertes de l'auto de police, 17 acceptées par le STM32, et le vert sur le bon axe en 3,1 s à chaque fois que la route était au rouge. Pendant le tournage de la démo, 26 autres alertes, toutes acceptées. Mais une session du 7 décembre a produit 4 alertes que nous ne pouvons pas expliquer, toutes refusées par le STM32 à cause du compteur des urgences (section 6.11).
- H7 (préemption falsifiée ou rejouée) : confirmée. Les 30 demandes sur 30 ont reçu la décision attendue.
- Vert minimal (hors des hypothèses de départ) : sur la carte, aucun vert de moins de 10 s pendant le tournage de la démo (section 6.10).
- Boutons piétons (hors des hypothèses de départ) : 4 traversées pendant le tournage de la démo, chacune avec un jaune de 2 s et 7 s de tout-rouge, dont 5 s de traversée (section 6.10).

### 6.2 H1 : sûreté face aux fautes

H1 n'a pas été testée sur la vraie carte. Le banc de fautes (`tools/banc/banc_fautes.py`) a besoin d'une deuxième connexion série au STM32, à la place du Pi, et nous n'avions ni adaptateur USB-série ni le temps de le lancer depuis le Pi. Le banc a tourné contre le faux STM32 avec les mêmes réglages que la vraie carte (jaune de 2 s, tout-rouge de 1 s, code 06 en mode sécurité) : toutes ses vérifications passent, et il détecte les bugs que nous avons ajoutés exprès. Ça montre que le banc fonctionne, mais pas que la vraie carte résiste aux fautes. Pour la vraie carte, les arguments pour H1 sont la construction du moniteur (section 4) et les résultats indirects de H3, H5 et H7 : dans les journaux de l'essai du 25 novembre et de tous les essais du 2 décembre, nous avons vérifié 153 changements de phase. Les 43 jaunes ont tous duré au moins 2 s, et les seuls changements hors de la séquence permise sont 6 entrées directes en mode sécurité depuis un vert (section 6.11).

### 6.3 H2 : efficacité sur la maquette

Avec les mêmes voitures au départ, max-pressure a vidé la maquette plus vite et avec moins d'attente dans les trois dispositions (figure 2) :

- p1 (2 voitures sur chaque branche) : de 455 à 275 auto-secondes (−40 %), et un essai de 66 s au lieu de 135 s ;
- p2 (plus chargée au nord et au sud) : de 157 à 124 auto-secondes (−21 %), 38 s au lieu de 55 s ;
- p3 (plus chargée à l'est et à l'ouest) : de 254 à 125 auto-secondes (−51 %), 31 s au lieu de 63 s.

Au total, l'attente passe de 866 à 524 auto-secondes, soit 39 % de moins. C'est le même sens que dans SUMO (−60 % d'attente), avec un écart plus petit, ce qui est attendu avec seulement 2 voitures par branche.

Figure 2 : attente totale et durée de chaque essai, cycle fixe contre max-pressure (`docs/figures/fig-h2-commandes.png`).

L'explication se voit dans les journaux. Le Pi commence toujours par le vert nord-sud. Avec le cycle fixe, ce vert dure 42 s même quand le nord et le sud sont déjà vides, et les voitures de l'est et de l'ouest attendent pour rien. Max-pressure passe à l'autre axe dès la fin du vert minimal de 10 s, parce qu'il voit plus de voitures de l'autre côté. Nous comparons l'attente totale (auto-secondes) plutôt que la file moyenne, parce que la file moyenne est divisée par la durée de l'essai : un essai plus court peut avoir une file moyenne plus haute tout en faisant attendre les voitures beaucoup moins longtemps.

Ces chiffres viennent d'une seule répétition, et trois choses les rendent moins solides. D'abord, la caméra a parfois vu une voiture qui n'était plus là : dans l'essai p1 à cycle fixe, elle a compté une voiture à l'est et à l'ouest pendant environ 70 s, ce qui a prolongé cet essai jusqu'au vert est-ouest suivant. Ensuite, la paire p3 a été refaite et le deuxième essai a écrasé les fichiers du premier ; les chiffres de p3 ci-dessus viennent du résumé du premier essai. Enfin, le deuxième essai p3 avec max-pressure s'est mal passé (300 s, 2105 auto-secondes, 20 changements de feux, et jusqu'à 12 voitures comptées alors qu'il y en avait au plus 8 sur la maquette) : la caméra ou la manipulation a clairement fait une erreur, et nous l'avons écarté. Tous les chiffres restent dans `h2_summary_pilot_dec7.csv`.

### 6.4 H3 : perte du Pi

Nous avons coupé la liaison six fois : cinq fois en arrêtant `pi_link.py` avec Ctrl+C à différents moments du cycle (le Pi était dans un jaune trois fois, dans un vert une fois et dans un tout-rouge une fois), et une fois en débranchant le fil TX du Pi pendant environ 30 s. Dans les six cas, les feux sont passés en rouge clignotant (observé sur la maquette, et filmé pour un essai). Dans l'essai du fil débranché (figure 3), le Pi n'a reçu aucune réponse entre 15,8 s et 46,3 s.

La sortie du mode sécurité s'est passée exactement comme prévu (EX03) à chaque fois qu'on pouvait l'observer dans les journaux : aux sept démarrages de `pi_link.py` et après avoir rebranché le fil, le STM32 a répondu `REJ 06` aux 9 premières trames et a accepté la 10e. Il a ensuite gardé le tout-rouge environ 1,1 s avant de donner le premier vert.

Figure 3 : phase indiquée par le STM32 pendant l'essai du fil débranché (`docs/figures/fig-h3-reprise.png`). Les points bleus sont les trames acceptées, les croix orange les trames refusées en mode sécurité.

La vidéo montre que seules les DEL rouges clignotent en mode sécurité. Mais elle montre aussi un problème quand la coupure arrive au début d'un jaune : le jaune ne dure qu'environ 0,4 s avant que le rouge clignotant commence (mesuré à 10 images par seconde autour de la coupure). La même chose apparaît dans les journaux de la section 6.11, où le STM32 est passé directement d'un vert au mode sécurité. Le mode sécurité commence dès que les 300 ms sont écoulées, sans finir le dégagement.

### 6.5 H4 : gigue du battement sur le Pi

Jessy a mesuré l'intervalle entre deux trames du battement sur le Pi sous trois charges (le compteur de voitures seul, plus 2 fils occupés, plus 4 fils occupés qui saturent le processeur), avec et sans isolation de l'ordonnancement de QNX (priorité, ordonnancement sporadique et affinité de cœur) : 18 essais de 5 minutes. Sous charge saturante, l'isolation divise l'écart-type par 31 (de 2,65 ms à 0,085 ms) et le pire écart à 100 ms par 15 (de 13,75 ms à 0,94 ms). Sans isolation, l'exigence de 100 ms ± 10 ms (EX01) a été violée dans les 3 essais (99,78 % des intervalles dans la limite) ; avec l'isolation, jamais. Sous charge légère ou moyenne, il n'y a pas de différence mesurable : les deux modes restent sous environ 2 ms. Dans ces essais, le battement n'écrivait pas sur le port série, donc la vraie liaison ajoute son propre délai.

Figure 4 : résultats de H4 (`data/role-a/H4/h4_jitter.png`, figure de Jessy, en anglais pour l'instant).

### 6.6 H5 : préemption

`preempt_test.py` a envoyé une demande d'urgence authentifiée pendant un vert, cinq fois depuis l'ouest (pendant le vert nord-sud) et cinq fois depuis le nord (pendant le vert est-ouest). Les 10 demandes ont été acceptées et le vert demandé a été atteint, toujours en passant par le jaune et le tout-rouge : 2 → 0 → 3 depuis l'ouest, 4 → 0 → 1 depuis le nord.

Mesuré sur le Pi, le vert est arrivé en moyenne 3146 ms après la demande depuis l'ouest et 3149 ms depuis le nord (maximum 3153 ms). Mesuré avec l'horloge du STM32, de la réponse qui accepte l'urgence à la première réponse qui montre le vert, le délai est de 3034 à 3046 ms. Presque tout ce temps est le dégagement lui-même. La figure 5 montre chaque jaune et chaque tout-rouge pendant ces essais : les 20 jaunes ont duré de 2019 à 2031 ms et les 20 tout-rouges de 1009 à 1023 ms, toujours au-dessus des minimums de 2000 ms et 1000 ms. L'urgence n'a jamais raccourci le dégagement (propriété P4).

Figure 5 : durée des jaunes et des tout-rouges pendant les essais de préemption (`docs/figures/fig-h5-degagement.png`).

Dans ces essais, les demandes d'urgence venaient du script de test, pas de la caméra. Le délai entre le moment où un vrai véhicule d'urgence est posé sur la maquette et le vert est donc ce délai plus le temps de détection, qui relève de H6.

### 6.7 H6 : détection des urgences par la caméra

Pendant la séance avec l'auto de police (environ 4 minutes), la caméra a donné 18 alertes, sur les quatre branches (figure 6). Le Pi a envoyé une demande d'urgence signée pour chacune, et le STM32 en a accepté 17. La 18e est arrivée pendant le démarrage, quand le STM32 était encore en mode sécurité (`REJ 06`).

- Dans 7 cas, la route de l'auto de police était au rouge. Le vert est arrivé sur le bon axe 3,1 s après l'alerte, à chaque fois, toujours après un jaune de 2,1 s et un tout-rouge de 1,0 s.
- Dans 10 cas, la route était déjà au vert, donc rien n'avait à changer, et rien n'a changé.

Figure 6 : alertes de l'auto de police (avec la route) et phase affichée par le STM32 pendant la séance H6 (`docs/figures/fig-h6-urgences.png`).

Ce qui manque. Les journaux montrent les alertes, pas les essais où l'auto a été posée sans être vue. Sans la feuille d'essais, nous ne pouvons pas compter les détections manquées ni dire si chaque alerte donnait bien la route où l'auto était posée. Le délai entre la pose de l'auto et l'alerte n'a pas été chronométré ; le 21 novembre, Jessy avait mesuré moins d'une seconde.

Les fausses alertes. Une deuxième session (`h6_false_alarms_dec7.csv`, environ 3 minutes), prévue pour les objets qui ne doivent rien déclencher, a produit 4 alertes (trois à l'est, une au sud). Nous ne savons pas quel objet était sur la maquette à ces moments. Si c'étaient des objets sans gyrophare, ce sont 4 fausses alertes en 3 minutes, ce qui est trop pour un vrai carrefour. Le STM32 a refusé les 4 avec `REJ 03`, mais pas pour une bonne raison : le programme du Pi avait été relancé et ses numéros de séquence étaient repartis de 0, donc le STM32 a pris ces demandes pour des rejeux (section 6.11). Après chaque refus, le carrefour est passé en mode sécurité pendant environ 6 s, trois fois directement depuis un vert, sans jaune.

Les séances de la démo. Pendant le tournage de la vidéo, la caméra a donné 26 autres alertes de gyrophare, sur les quatre branches (`demo_urgence.csv` et `demo_urgence2.csv`). Le STM32 a accepté les 26. Quand la route de l'alerte était déjà au vert, elle l'est restée ; sinon, le vert est arrivé en 3,1 s au plus, après le jaune et le tout-rouge. Deux fois, deux alertes sur deux axes en conflit sont arrivées à moins d'une seconde d'intervalle : le vert est allé à un des axes, et l'autre a attendu 18,1 s dans un cas et 24,7 s dans l'autre. Le protocole ne dit pas quelle urgence passe en premier dans ce cas ; c'est la dernière demande reçue qui l'emporte. Dans ces séances, les 59 jaunes ont duré au moins 2,0 s, et aucun changement de phase n'est sorti de la séquence permise.

La sirène n'a pas été testée sur la maquette : le micro n'est pas pris en charge par QNX sur le Pi. Le classificateur seul a un rappel moyen de 0,75, une AUC de 0,95 et 4 % de fausses alertes hors ligne.

### 6.8 H7 : préemption falsifiée ou rejouée

`h7_test.py` a envoyé 10 tours de trois demandes d'urgence depuis l'ouest : une demande valide, une demande avec une étiquette falsifiée, et le rejeu exact de la demande valide. Les 30 ont reçu la décision attendue (figure 7) : les 10 demandes valides ont été acceptées (`ACC`), les 10 falsifiées et les 10 rejouées ont été refusées avec le code 03. Avec la règle de trois, 10 demandes falsifiées sans échec bornent seulement le taux d'acceptation des fausses demandes sous environ 30 %. La garantie plus forte vient de la vérification de l'étiquette par SPARKNaCl, une bibliothèque prouvée, et de l'auto-test au démarrage (section 4.2).

L'aller-retour du Pi au STM32 et retour a pris de 8,8 à 16,2 ms, avec une médiane de 9,1 ms pour les demandes valides, 9,4 ms pour les falsifiées et 9,6 ms pour les rejouées. Envoyer 57 + 37 octets à 115 200 bauds prend déjà 8,2 ms, donc le STM32 répond en environ 1 ms, quel que soit le type de demande. Ahmed a mesuré la vérification du HMAC seule avec le débogueur : 26 697 cycles à 110 MHz, soit 242 µs. C'est environ le quart de cette milliseconde.

Figure 7 : aller-retour pour chaque demande d'urgence (`docs/figures/fig-h7-aller-retour.png`).

Un premier essai a donné 20 sur 30 : les demandes valides ont été refusées avec le code 06 (mode sécurité). Le script de test envoyait seulement 5 trames normales avant chaque tour, alors que le STM32 en a besoin de 10 pour sortir du mode sécurité. Le script a été corrigé pour envoyer 15 trames, et le deuxième essai donne le résultat ci-dessus. Ce premier essai est gardé dans le journal de la séance.

Un deuxième essai H7, fait pendant le tournage de la démo (`demo_h7.csv`, 3 tours), n'est pas valable. Les 3 demandes valides ont été refusées avec le code 06, parce que le STM32 était encore en mode sécurité ; nous n'en connaissons pas la cause, puisque le script corrigé envoie 15 trames normales avant chaque tour. Les demandes falsifiées et rejouées ont été refusées, la plupart avec le code 03, mais une demande rejouée a reçu le code 06 et une demande falsifiée n'a pas eu de réponse valide. Le résultat de H7 reste celui du 2 décembre (30 sur 30).

### 6.9 Comptage des voitures par la caméra

La commande max-pressure décide à partir du nombre de voitures, donc nous avons vérifié le comptage avant H2. Sur 13 dispositions fixes de la maquette (de la planche vide à 5 voitures), la caméra a compté juste sur toutes les branches dans 11 dispositions. Les deux erreurs étaient des surcomptages (3 voitures comptées comme 4, et 4 voitures comptées comme 9), parce qu'une voiture était vue en plusieurs morceaux. Après avoir regroupé les morceaux, les deux dispositions ratées ont été refaites et comptées juste, ainsi qu'une nouvelle disposition (3 sur 3 après la correction). Sur l'ensemble des branches, 48 comptes sur 52 étaient exacts. Les voitures ne bougeaient pas, le test a été fait en une seule séance avec le même éclairage, et seulement 3 dispositions ont été essayées après la correction.

### 6.10 Vert minimal et boutons piétons

Le vert minimal de 10 s. Dans la boucle complète J3 du 7 décembre, certains verts étaient très courts : 1,9 s et 6,9 s pour l'axe nord-sud, 2,0 s et 4,9 s pour l'axe est-ouest. Le STM32 n'imposait pas encore de vert minimal. Le minimum de 10 s a été ajouté ensuite, et vérifié pendant le tournage de la démo (`demo_vertmax.csv`, environ 3 minutes, avec max-pressure) : les 9 verts complets durent entre 10,0 et 24,8 s, les jaunes 2,0 à 2,1 s et les tout-rouges 1,0 s. Le STM32 a accepté 1 745 trames ; les 9 autres, au démarrage, ont été refusées avec le code 06.

Les boutons piétons. Les deux boutons ont été essayés pendant deux séances du tournage de la démo (`demo_pietons.csv`, environ 6 minutes, et `ped_fix.csv`, environ 1 minute). Le Pi ne voit pas les appuis : nous retrouvons les traversées dans les phases renvoyées par le STM32, comme un tout-rouge beaucoup plus long que d'habitude.

Il y a eu 4 traversées, deux depuis le vert nord-sud et deux depuis le vert est-ouest. À chaque fois, le vert avant la traversée a duré au moins 10 s, le minimum, puis il y a eu un jaune de 2,0 s et un tout-rouge de 7,0 s : 1 s de dégagement, 5 s de traversée et 1 s de plus avant de rendre le vert. Après la traversée, le vert est revenu au même axe, parce que la commande de l'IA demandait encore cet axe.

Ces essais montrent que la traversée respecte le dégagement, mais ils sont courts : 4 traversées, sans mesure du temps d'attente du piéton (l'heure de l'appui n'est pas notée), et sans urgence pendant une traversée (propriété P5, section 4.3).

### 6.11 Problèmes trouvés par les essais

Les essais ont trouvé trois problèmes que le document du protocole ne montrait pas. Les deux premiers sont réapparus le 7 décembre, ce qui montre qu'ils n'étaient pas encore corrigés.

Le mode sécurité n'attend pas la fin du dégagement. Quand la liaison est perdue pendant un vert ou un jaune, le STM32 passe en rouge clignotant dès que les 300 ms sont écoulées, sans finir le jaune et le tout-rouge. On l'a vu dans la vidéo (un jaune d'environ 0,4 s) et dans les journaux du premier essai de préemption depuis le nord, où le STM32 est passé du vert est-ouest au mode sécurité après 302 ms, cinq fois sur cinq, puis dans la deuxième session H6, trois fois. C'est ce que dit l'exigence telle qu'elle est écrite (rouge clignotant après 300 ms), mais ça va contre la règle qui veut qu'un jaune dure toujours au moins le minimum, et un conducteur aurait un jaune très court ou pas de jaune du tout avant le rouge. Une correction possible : finir le jaune et le tout-rouge avant de clignoter.

Le compteur des urgences n'est pas remis à zéro après un redémarrage. Dans ce même premier essai depuis le nord, toutes les demandes d'urgence ont été refusées comme des rejeux. Le test recommençait ses numéros de séquence à 30000, en dessous de la dernière urgence de l'essai depuis l'ouest (environ 30400), et le STM32 garde le numéro de la dernière urgence acceptée même après une perte de liaison. Les vraies urgences ont été refusées, et comme seules des trames refusées arrivaient, le STM32 est tombé en mode sécurité. Après une remise à zéro de la carte, le même essai a réussi 5 fois sur 5. Le 7 décembre, c'est exactement ce qui est arrivé après un redémarrage du programme du Pi : les 4 demandes d'urgence de la deuxième session H6 ont été refusées comme des rejeux. Jessy a proposé de remettre ce compteur à zéro quand la liaison est perdue : la protection contre le rejeu recommence alors, mais seulement après le mode sécurité et 10 trames valides. C'est la même faiblesse que la faille du tour complet de la section 3.4 : un compteur d'urgence comparé comme un simple nombre, sans époque. L'équipe indique avoir corrigé ce problème après le 7 décembre et l'avoir revérifié sur la carte. Le code corrigé n'est pas encore dans le dépôt : la branche du STM32, déposée le 10 décembre, garde encore le numéro de la dernière urgence après une perte de liaison. Nous ne pouvons donc pas décrire ce correctif ici.

Les scripts de test doivent respecter le réchauffement. Le premier essai H7 a échoué parce que le test envoyait moins de 10 trames avant ses demandes. Ce n'est pas une faute de la carte, mais ça montre que chaque test doit commencer par faire sortir le STM32 du mode sécurité, comme le fait notre banc avec 1,5 s de trames normales.

## 7. Menaces à la validité

### 7.1 Validité interne

Mesure à partir des réponses. Le banc ne voit pas les DEL : il déduit la phase active et sa durée des réponses `$ACK` du STM32, qui arrivent toutes les 100 ms. Une durée mesurée peut donc être décalée d'environ 100 ms, et nous acceptons une marge de 0,15 s. Une phase très courte (moins de 100 ms) pourrait passer entre deux réponses sans être vue. De plus, le banc vérifie ce que le STM32 dit faire, pas ce qui est vraiment allumé : un bug entre le moniteur et les sorties GPIO ne serait pas détecté.

Même auteure pour le protocole et le banc. Le protocole, le banc de fautes et le faux STM32 ont été écrits par la même personne. Une mauvaise compréhension du protocole pourrait donc se retrouver des deux côtés et passer inaperçue. Les tests sur la vraie carte, programmée par Ahmed à partir du document du protocole, réduisent ce risque.

Faux STM32. Le banc a été développé et vérifié contre un faux STM32 en Python. Pour montrer que le banc détecte vraiment les fautes, nous avons ajouté des bugs exprès au faux STM32 (jaune sauté, pas de mode sécurité, pas de resynchronisation), et le banc les a tous détectés. Mais seuls les résultats obtenus sur la vraie carte comptent pour les hypothèses.

Synchronisation des horloges. Les délais de bout en bout (H5) dépendent de la synchronisation entre l'horloge du Pi ou du PC et celle du STM32. Son incertitude vaut la moitié du plus court aller-retour mesuré, et elle est notée à chaque séance.

Peu de répétitions. Chaque hypothèse a été testée en une seule séance, par l'équipe qui a construit le système : 5 à 10 répétitions par cas pour H3, H5 et H7, une seule répétition pour H2, et une seule séance de 4 minutes pour H6. Les résultats de H2 en particulier sont un premier essai : avec une seule répétition, nous ne pouvons pas dire si l'écart entre les deux commandes serait le même d'une fois à l'autre.

Feuilles d'essais. Pour H2 et H6, les feuilles remplies pendant la séance n'ont pas été gardées. Nous ne connaissons donc ni les temps chronométrés de H2, ni les détections manquées de H6, ni l'objet posé sur la maquette pendant les 4 alertes inexpliquées.

Erreurs de comptage. Pendant H2, la caméra a parfois compté une voiture qui n'était plus là, ou trop de voitures (jusqu'à 12 pour 8). Ces erreurs changent directement l'attente mesurée et, pour max-pressure, les décisions elles-mêmes.

Observation des DEL. Quand le Pi s'arrête, aucune réponse ne peut être notée, donc ce que font les DEL après une coupure vient de l'observation et d'une vidéo. Le jaune de 0,4 s a été mesuré sur cette vidéo à 10 images par seconde, donc à environ 0,1 s près.

Ordre des essais. Pour éviter qu'un essai influence le suivant (par exemple, un STM32 encore en mode sécurité), chaque scénario commence par 1,5 s de battement normal, et l'ordre des scénarios est mélangé avec une graine notée.

### 7.2 Validité externe

Échelle de la maquette. La maquette fait 50 × 50 cm et ne tient que 2 voitures en attente par branche. Les scénarios chargés ne peuvent se faire que dans SUMO.

Profils de trafic. Sur la maquette, H2 compare deux commandes qui vident un même petit groupe de voitures, sans nouvelles arrivées. C'est une comparaison juste entre les deux commandes, mais c'est loin d'un vrai trafic. Les dispositions ont été choisies par nous, et l'écart mesuré dépend surtout du fait que le cycle fixe garde 42 s de vert sur un axe vide. Le résultat avec un vrai flux de voitures vient de SUMO.

Matériel. Tous les essais utilisent une seule carte (NUCLEO-L552ZE-Q), une seule liaison série et l'éclairage d'une seule salle. La détection de véhicules a d'abord été évaluée sur des images de la même séance que l'entraînement, et le classificateur de sirènes a un rappel de 0,75 : ces résultats pourraient changer sur la maquette ou dans un vrai carrefour.

Intersection simple. Nous ne modélisons qu'une intersection à quatre branches avec deux phases principales. Les vraies intersections ont des virages protégés, plus de phases et des contrôleurs coordonnés entre eux.

### 7.3 Validité de construit

Absence d'échec n'est pas une preuve. Un essai sans échec ne montre pas que le système est toujours sûr. Avec la règle de trois, n essais sans échec bornent le taux d'échec réel sous environ 3/n (avec 95 % de confiance), soit environ 10 % pour 30 essais. Comme la logique du moniteur n'est pas prouvée, ces essais et la construction du code sont nos principaux arguments de sûreté : ils montrent un comportement correct dans les cas testés, pas dans tous les cas.

Codes de réponse. Nous utilisons les décisions du STM32 (`ACC`, `REJ`, `SAF`) comme indicateurs de son comportement. Si le STM32 répondait `REJ` sans vraiment refuser la commande, le banc ne le verrait pas directement ; il le verrait seulement si la phase active change de façon interdite.

Rejeu après un tour. Pour tester le rejeu après un tour complet des numéros de séquence sans attendre 1 h 49, le banc saute deux fois 30 000 numéros, ce que la règle du protocole permet. Un vrai attaquant attendrait le tour naturel ; le résultat (trame acceptée ou refusée) devrait être le même, mais le chemin n'est pas identique.

### 7.4 Portée de la vérification formelle

La seule partie prouvée est la bibliothèque SPARKNaCl, utilisée pour vérifier l'étiquette des urgences. Sa preuve, faite par ses auteurs, montre l'absence d'erreurs à l'exécution dans la bibliothèque. Elle ne couvre ni la passerelle entre le C et l'Ada, ni la logique du moniteur (lecture des trames, machine des phases, mode sécurité), ni le pilote UART, les GPIO ou le matériel. Le titre du projet parle de sûreté formellement vérifiée : c'était l'objectif de départ, et nous ne l'avons atteint que pour l'authentification.

### 7.5 Ce qui reste possible pour un attaquant

Comme le montrent Ghena et al. pour les vrais carrefours [4], la sûreté ne garantit pas la disponibilité. Les trames normales ne sont pas authentifiées : quelqu'un qui contrôle la liaison peut envoyer des propositions valides mais mauvaises (par exemple, garder le vert d'un côté), ou une trame avec un numéro de séquence très en avance, ce qui fait refuser les vraies trames du Pi et met le carrefour en rouge clignotant. Les feux restent sûrs, mais l'intersection est bloquée. Enfin, si la clé du HMAC est volée, de fausses demandes d'urgence deviennent possibles. Dans la version utilisée pour les essais, une vraie demande d'urgence enregistrée par un attaquant pourrait aussi être rejouée après un tour complet des numéros de séquence, puisque l'étiquette n'a pas d'époque (section 3.4).

## 8. Limites et travail futur

Les essais montrent que la vraie carte se comporte comme prévu dans les cas que nous avons testés, mais plusieurs points restent ouverts.

Ce qui n'a pas été montré. H1, la sûreté face aux fautes injectées, n'a pas été testée sur la vraie carte : le banc de fautes n'a tourné que contre le faux STM32. Pour H2, nous n'avons qu'une seule répétition, sans nouvelles arrivées de voitures. Pour H6, nous n'avons ni le nombre de détections manquées, ni d'explication pour les 4 alertes de la deuxième session, et la sirène n'a pas été testée sur la maquette. Pour les boutons piétons, nous n'avons que 4 traversées, sans l'heure des appuis. 

Ce qu'il faut corriger. Deux problèmes ont été vus le 2 décembre puis revus le 7 décembre. D'abord, le mode sécurité doit finir le jaune et le tout-rouge avant de clignoter, au lieu de couper le dégagement. Ensuite, le numéro de la dernière urgence acceptée doit être remis à zéro, ou mieux, protégé par une époque, pour qu'un redémarrage du Pi ne fasse pas refuser les vraies urgences. L'équipe dit avoir corrigé ce deuxième problème, mais le correctif doit encore être déposé dans la branche du STM32. Après ces corrections, il faudrait refaire H3 et H5 pour vérifier qu'elles n'ont rien cassé.

Travail futur. Ajouter un compteur d'époque, tiré au hasard à chaque démarrage, dans le calcul de l'étiquette : ça fermerait à la fois le rejeu après un tour complet des numéros et le problème du redémarrage. Lancer le banc de fautes sur la vraie carte, depuis le Pi ou avec un adaptateur USB-série. Refaire H2 avec plusieurs répétitions et des voitures qui arrivent pendant l'essai, et H6 avec une feuille d'essais remplie, pour compter les détections manquées et les fausses alertes. Faire marcher la sirène sur le Pi pour tester la fusion de la caméra et du son. Enfin, réécrire la logique du moniteur en SPARK et la prouver avec GNATprove, comme prévu au départ : au moins l'absence d'erreurs à l'exécution (P1), les verts en conflit (P2) et les durées minimales (P3).

## 9. Conclusion

Notre question était la suivante : peut-on laisser une IA non vérifiée proposer les feux d'un carrefour, si un petit moniteur séparé a le dernier mot ? Sur notre maquette, la réponse est oui pour les cas que nous avons testés.

Quand l'IA marche, elle aide : avec les mêmes voitures, max-pressure a réduit l'attente de 39 % par rapport au cycle fixe, dans le même sens que les 60 % de SUMO. Quand l'IA s'arrête, le STM32 met le carrefour en rouge clignotant et ne revient qu'après 10 trames valides et un tout-rouge, à chaque fois. Les urgences reçoivent leur vert en environ 3 s, sans jamais raccourcir le jaune ni le tout-rouge, et aucune des 20 demandes d'urgence falsifiées ou rejouées n'a été acceptée.

Les essais ont aussi trouvé ce que le code et le protocole ne montraient pas : un mode sécurité qui coupe le jaune, et un compteur d'urgence qui fait refuser les vraies urgences après un redémarrage. Seule l'authentification des urgences repose sur une bibliothèque prouvée ; le reste de la sûreté repose sur la simplicité du moniteur et sur ces essais. La prochaine étape est de prouver le moniteur lui-même en SPARK, pour que ses garanties ne dépendent plus seulement des cas testés.

## Références

[1] L. Sha, « Using Simplicity to Control Complexity », IEEE Software, vol. 18, no 4, 2001.

[2] L. Sha, « Using Simplicity to Control Complexity » (présentation, University of Illinois at Urbana-Champaign). https://engineering.purdue.edu/dcsl/reading/2007/foob-using_simplicity_to_control_complexity.pdf

[3] Eberle Design, MMU-16LE SmartMonitor, manuel d'utilisation. https://manualmachine.com/eberledesign/mmu16le/17901724-operations-manual

[4] B. Ghena, W. Beyer, A. Hillaker, J. Pevarnek et J. A. Halderman, « Green Lights Forever: Analyzing the Security of Traffic Infrastructure », 8th USENIX Workshop on Offensive Technologies (WOOT 14), 2014. https://jhalderm.com/pub/papers/traffic-woot14.pdf

[5] « Mobile infrared transmitter », Wikipédia (cite N. Huq, R. Vosseler et M. Swimmer, Trend Micro, 2018). https://en.wikipedia.org/wiki/Mobile_infrared_transmitter

[6] B. Schneier, « A Device to Turn Traffic Lights Green », Schneier on Security, 22 février 2023. https://www.schneier.com/blog/archives/2023/02/a-device-to-turn-traffic-lights-green.html
