# Rapport d'avancement

CSI4900 – Carrefour intelligent
Équipe : Jessy Helaleh (rôle A), Ahmed (rôle B), Daniella Phemba Disonama (rôle C)
Novembre 2026

## 1. Rappel du projet

On construit une intersection intelligente à petite échelle. Un Raspberry Pi sous QNX analyse ce que voit une caméra et ce qu'entend un micro (voitures en attente, piétons, véhicules d'urgence et sirènes), puis propose une phase de feux. Une carte Nucleo STM32 reçoit cette proposition et décide si elle est sûre avant de l'appliquer aux feux. La partie qui décide est écrite en SPARK, et ses propriétés de sûreté sont prouvées avec GNATprove.

L'idée principale : le Pi peut se tromper, planter ou être attaqué, mais les feux restent sûrs, parce que c'est le STM32 qui a le dernier mot.

Le travail est divisé en trois rôles :
- Rôle A (Jessy) : QNX et IA sur le Raspberry Pi
- Rôle B (Ahmed) : FreeRTOS et moniteur SPARK sur la Nucleo
- Rôle C (Daniella) : protocole entre les deux cartes, maquette, banc d'injection de fautes et expériences

## 2. Avancement par rôle

### 2.1 Rôle A – QNX et IA (Jessy)

Trois parties ont déjà des premiers résultats. Tout est sur la branche `role-a-jessy`.

Classificateur de sirène (`ai/siren/results/experiments.md`). Le modèle qui reconnaît une sirène à partir du son obtient une AUC de 0,95 et un rappel de 0,75. Autrement dit, il sépare bien les sirènes des autres sons, mais il en manque encore environ une sur quatre.

Commande des feux dans SUMO (`sim/results/experiment.md`). On a comparé une commande « max-pressure », qui donne le vert aux files les plus chargées, avec un cycle fixe. Le temps d'attente moyen passe de 14,9 s à 5,9 s, soit environ 60 % de moins.

Détecteur de véhicules (`vision/results/experiments.md`). Un premier essai donne une précision de 0,999 et un rappel de 1,000. Ces chiffres sont trop optimistes, parce que les images d'entraînement et de test viennent de la même séance d'enregistrement. Il faudra tester sur des images d'une autre séance.

Prochaines étapes : faire marcher la caméra et le micro sur le Pi sous QNX, et combiner l'image et le son pour décider s'il y a une urgence.

### 2.2 Rôle B – FreeRTOS et SPARK (Ahmed)

La carte STM32 NUCLEO-L552ZE-Q est installée et programmée en C avec STM32CubeIDE. Ce qui est fait et testé sur la carte :
- une séquence de feux qui fonctionne avec les DEL de la carte ;
- une minuterie non bloquante avec `HAL_GetTick()` ;
- une machine à états pour une intersection à quatre branches, avec une phase nord-sud et une phase est-ouest ;
- un tout-rouge de 2 secondes entre les deux directions.

Le code compile et tourne sur la carte, et il est sur la branche `role-b-ahmed`.

La liste de phases actuelle est : tout-rouge (2 s), vert nord-sud (5 s), jaune nord-sud (2 s), tout-rouge (2 s), vert est-ouest (5 s), jaune est-ouest (2 s), puis on recommence. Ces durées sont temporaires et seront comparées aux exigences (`docs/requirements/exigences-v0.md`), dont P7 et P8.

En cours : les vérifications de sûreté. Prochaines étapes : brancher les 12 DEL externes de la maquette (les broches ne sont pas encore fixées), ajouter les capteurs, la communication UART avec le Pi, puis le moniteur en Ada/SPARK et ses preuves avec GNATprove.

### 2.3 Rôle C – Protocole, maquette et expériences (Daniella)

Protocole Pi – STM32. Le protocole v1 est écrit (`docs/protocol/protocole-v1.md`). Il part de la première version proposée par Jessy le 16 octobre, avec plusieurs changements. Les trames ont maintenant une longueur fixe (57 octets du Pi vers le STM32, 37 octets pour la réponse), pour que l'analyseur de trames soit plus facile à prouver en SPARK. Le XOR a été remplacé par un CRC-16, qui détecte plus d'erreurs. Le Pi envoie une trame toutes les 100 ms, et le STM32 passe en rouge clignotant s'il ne reçoit rien de valide pendant 300 ms. Chaque trame a aussi un numéro de séquence (contre les trames rejouées), une étiquette d'authentification pour les demandes d'urgence, et la réponse du STM32 donne un code qui explique pourquoi une demande est refusée.

Maquette. Le croquis est fait (`docs/maquette/croquis-maquette.md`) : planche de 50 × 50 cm, une intersection à quatre branches, un feu à chaque coin, la caméra à 45 cm au-dessus du centre, plus l'emplacement des boutons piétons, du capteur PIR, de l'écran LCD, du micro et du haut-parleur. Les 12 DEL des feux sont câblées. Il reste à faire tourner un cycle fixe avec le code d'Ahmed et à installer les autres éléments.

Exigences. Une première liste d'exigences et de propriétés de sûreté est écrite (`docs/requirements/exigences-v0.md`), avec un identifiant pour chaque élément (F pour les exigences fonctionnelles, P pour les propriétés prouvées, EX pour le protocole). Pour chaque propriété, on a aussi noté quelle faute on va injecter pour essayer de la casser.

Simulateur de trames. Un programme Python (`tools/simulateur/`) joue le rôle du Pi pour tester le STM32 sans la partie A. Il envoie les trames du protocole v1, lit les réponses et enregistre tout dans un fichier CSV. Il a plusieurs modes : normal, silence (pour tester le rouge clignotant), urgence, fausse urgence et mauvais CRC.

Autres documents. Un journal de décisions (`docs/journal.md`), un résumé de la norme NEMA TS-2 sur les moniteurs de conflits (`docs/research/nema-ts2-resume.md`) et trois profils de trafic de référence pour les expériences (`docs/experiments/profils-trafic.md`).

## 3. Résultats préliminaires

Pour l'instant, les seuls résultats viennent du simulateur de trames, testé avec un faux STM32 intégré au programme (pas encore avec la vraie Nucleo) :
- les trames produites correspondent exactement aux exemples du protocole v1, CRC compris ;
- en mode normal, 20 trames sur 20 ont été acceptées ;
- en mode silence, le faux STM32 passe en mode sécurité après 300 ms sans trame ;
- les 5 fausses demandes d'urgence ont été refusées ;
- les trames avec un mauvais CRC n'ont reçu aucune réponse.

Ces tests montrent surtout que le simulateur respecte le protocole. Les vrais résultats viendront des essais sur la Nucleo, puis avec le Pi.

Du côté du STM32, la machine à états des feux tourne sur la carte avec les DEL intégrées, et le tout-rouge de 2 secondes entre les directions est respecté.

Du côté de l'IA (rôle A) :
- classificateur de sirène : AUC 0,95, rappel 0,75 ;
- dans SUMO, la commande max-pressure réduit le temps d'attente moyen de 14,9 s à 5,9 s par rapport au cycle fixe (environ −60 %) ;
- détecteur de véhicules : précision 0,999 et rappel 1,000 sur un premier essai, mais avec des images d'entraînement et de test de la même séance, donc probablement trop optimiste.

## 4. Profils de trafic de référence

On a défini trois profils qu'on réutilisera dans toutes les expériences (détails dans `docs/experiments/profils-trafic.md`) :
- Trafic léger : 150 véhicules/h sur chaque approche. Sert de référence.
- Heure de pointe : 800 véhicules/h au nord et au sud, 250 à l'est et à l'ouest. Vérifie que le jaune et le tout-rouge ne sont jamais raccourcis même sous pression.
- Véhicule d'urgence : 400 véhicules/h partout, avec trois arrivées d'ambulance, dont une pendant un jaune et une pendant une traversée piéton. Vérifie la préemption.

Chaque profil existe en version SUMO (beaucoup de trafic) et en version maquette (2 voitures au maximum par branche).

## 5. Risques

Retard sur le calendrier. Certaines tâches des semaines 1 à 6 ont été rattrapées pendant la semaine de lecture. Le test de la boucle complète (jalon J3, 13 novembre) laisse peu de marge. Pour limiter le risque, le simulateur de trames permet de tester le STM32 sans attendre le Pi.

Intégration entre les trois parties. Les parties ont avancé chacune de leur côté, et la vraie connexion entre le Pi et le STM32 n'a pas encore été testée au complet. Le protocole à trames fixes et le simulateur devraient aider à trouver les problèmes avant le 13 novembre.

Confusion entre les feux et les gyrophares. Les DEL rouges des feux sont dans le champ de la caméra, et le modèle pourrait les prendre pour un gyrophare. Comme on connaît leur position, on prévoit de masquer ces zones dans l'image.

Limite du moniteur. Notre moniteur vérifie les commandes avant de les envoyer aux feux, mais il ne vérifie pas si les DEL sont vraiment allumées, contrairement aux moniteurs NEMA TS-2. Une DEL brûlée ou un fil débranché ne serait pas détecté. On le signalera dans le rapport final, ou on relira l'état des sorties si on a le temps.

Moniteur SPARK pas encore commencé. Pour l'instant, la logique des feux est écrite en C. Le moniteur en SPARK et ses preuves (P1 à P9) sont le cœur du projet, et il reste peu de temps avant le 13 novembre. La logique en C sert de base : la machine à états et les durées sont déjà définies, ce qui devrait accélérer l'écriture en SPARK.

Durée du jaune. Le jaune dure 2 s dans le prototype actuel, alors que les exigences proposent au moins 3 s (les moniteurs NEMA TS-2 signalent une faute sous 2,7 s). La valeur sera fixée avec Ahmed avant d'écrire les preuves de P3.

Taille de la maquette. Seulement 2 voitures peuvent attendre par branche. Les scénarios chargés se feront donc dans SUMO, et la maquette servira aux démonstrations et aux tests de fautes.

Caméra et micro sous QNX. Pour l'instant, la caméra et le micro ne sont pas pris en charge sous QNX sur le Pi, et on attend la Camera Module 3. Sans eux, la détection ne peut pas tourner sur le vrai système, ce qui bloque le test de la boucle complète du 13 novembre.

Rappel du classificateur de sirène. Avec un rappel de 0,75, environ une sirène sur quatre n'est pas reconnue. La fusion avec la détection des gyrophares par la caméra devrait aider, et nos propres enregistrements pourront servir à améliorer le modèle.

Résultats du détecteur trop optimistes. Les chiffres du détecteur de véhicules viennent d'images de la même séance. Ils pourraient baisser sur la maquette, avec un autre éclairage ou d'autres voitures.

## 6. Prochaines étapes

- Faire marcher la caméra et le micro sous QNX (dès que la Camera Module 3 arrive).
- Tester le détecteur de véhicules sur des images d'une autre séance, puis sur la maquette.
- Commencer le moniteur en SPARK et les preuves.
- Faire tourner le cycle fixe sur la maquette avec le code d'Ahmed.
- Tester la liaison série entre le Pi et le STM32, avec le passage en rouge clignotant.
- Fixer le format CSV des journaux avec Ahmed.
- Banc d'injection de fautes v0 : IA silencieuse, IA qui inonde la liaison, commandes en conflit, jaune sauté.
- Choisir l'algorithme d'authentification des urgences (protocole v2) avec Ahmed.
- Décider entre liaison série et Ethernet.
- Test de la boucle complète (caméra, IA, moniteur, feux) le 13 novembre.
