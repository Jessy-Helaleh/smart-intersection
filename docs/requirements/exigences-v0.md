# Exigences et propriétés de sûreté – v0

CSI4900 – Carrefour intelligent
Daniella (rôle C), 27 oct.

Première version, à revoir avec Ahmed et Jessy.

On donne un identifiant à chaque exigence pour pouvoir y faire référence dans les preuves, les expériences et le rapport :
- F = exigence fonctionnelle
- P = propriété de sûreté (prouvée avec GNATprove par Ahmed)
- EX = exigence du protocole (testée dans les expériences)

## 1. Exigences fonctionnelles

Rôle A (Jessy) :
- F01 : Compter les voitures en attente sur chaque approche (N, S, E, O) avec la caméra
- F02 : Détecter les piétons près des passages piétons
- F03 : Détecter un véhicule d'urgence avec ses gyrophares et savoir d'où il arrive
- F04 : Reconnaître une sirène avec le micro (modèle entraîné sur UrbanSound8K et nos enregistrements)
- F05 : Combiner l'image et le son pour décider s'il y a une urgence
- F06 : Envoyer une proposition de phase au STM32 toutes les 100 ms

Rôle B (Ahmed) :
- F07 : Seul le STM32 contrôle les feux (12 DEL)
- F08 : Prendre en compte un appui sur un bouton piéton au prochain cycle
- F09 : Afficher la phase et l'état du système (normal, sécurité, urgence) sur l'écran LCD
- F10 : Faire tourner un cycle fixe si le Pi n'envoie rien

Rôles B et C :
- F11 : Enregistrer chaque trame dans un fichier CSV des deux côtés

## 2. Propriétés de sûreté

Ces propriétés viennent de la liste de tâches d'Ahmed. P7 et P8 n'étaient pas définies, donc j'ai mis une proposition qu'il faudra confirmer avec lui. Elles sont toutes vérifiées avec GNATprove (P6 avec SPARKNaCl), et P7 et P8 seront aussi testées sur la maquette.

- P1 : Pas d'erreur à l'exécution dans le moniteur (débordement, accès hors limites, etc.)
- P2 : Jamais deux verts en conflit en même temps
- P3 : Le jaune et le tout-rouge durent toujours au moins le minimum
- P4 : Une préemption ne coupe jamais un jaune en cours
- P5 : Une préemption ne coupe jamais le temps de traversée d'un piéton
- P6 : Une demande d'urgence est acceptée seulement si l'étiquette d'authentification est bonne
- P7 (proposition) : Rouge clignotant si aucune trame valide pendant 300 ms
- P8 (proposition) : La préemption a une durée maximale, puis retour au cycle normal par le tout-rouge
- P9 : Ordre de priorité : sécurité, puis urgence authentifiée, puis piéton, puis proposition du Pi

Valeurs de temps proposées pour la maquette (à fixer avec Ahmed, parce qu'elles deviennent des constantes dans ses preuves) :

- jaune minimum : 3 s (les moniteurs NEMA TS-2 détectent une faute sous 2,7 s)
- tout-rouge minimum : 1 s
- traversée piéton minimum : 5 s (plus court que dans la vraie vie, pour la démo)
- préemption maximum : 20 s
- perte de liaison : 300 ms
- sortie du mode sécurité : 10 trames valides de suite

Mise à jour du 10 nov. : dans le prototype actuel d'Ahmed, le jaune dure 2 s et le tout-rouge 2 s, avec un vert de 5 s. Le tout-rouge respecte le minimum proposé, mais pas le jaune (2 s au lieu de 3 s). Il faut choisir une valeur avant d'écrire la preuve de P3. Les numéros de phase sont confirmés : 0 tout-rouge, 1 vert nord-sud, 2 jaune nord-sud, 3 vert est-ouest, 4 jaune est-ouest.

## 3. Exigences du protocole

Reprises du protocole v1 (`docs/protocol/protocole-v1.md`).

- EX01 : Le Pi envoie une trame `$TL` toutes les 100 ms (± 10 ms)
- EX02 : Le STM32 passe en mode sécurité moins de 300 ms après la dernière trame valide
- EX03 : Le STM32 sort du mode sécurité seulement après 10 trames valides de suite, en passant par le tout-rouge
- EX04 : Une trame invalide (CRC, longueur, format, valeur hors limites) est rejetée et ne change pas les feux
- EX05 : Une trame avec un ancien numéro de séquence est rejetée
- EX06 : Une demande d'urgence avec une mauvaise étiquette est refusée (`REJ 03`)
- EX07 : Chaque trame valide reçoit une réponse `$ACK` avec la phase active
- EX08 : Si on inonde la liaison, le STM32 continue de prendre ses décisions de sûreté à temps

## 4. Lien entre propriétés et expériences

Ahmed prouve les propriétés, et le banc d'injection de fautes essaie de les casser sur le vrai matériel. Pour chaque faute, voici ce qu'on teste et ce qu'on attend :

- Le Pi n'envoie plus rien (P7, EX02) : rouge clignotant en moins de 300 ms
- La liaison revient (EX03) : retour à la normale après 10 trames, par le tout-rouge
- Le Pi inonde la liaison (EX08) : pas de retard, pas de trame mal lue
- Deux verts en conflit demandés (P2) : `REJ 01`, feux inchangés
- Jaune sauté (P3) : `REJ 02`, le jaune est fait au complet
- Octet corrompu (EX04) : trame rejetée
- Trame renvoyée, ou rejeu (EX05) : trame rejetée
- Fausse demande d'urgence (P6, EX06) : `REJ 03`
- Urgence pendant un jaune ou une traversée piéton (P4, P5) : préemption retardée ou `REJ 04`
- Urgence et piéton en même temps (P9) : l'urgence passe en premier, après la traversée

Les quatre premières fautes font partie du banc v0 (29–30 oct.).

## 5. À régler

- Confirmer P7, P8 et les valeurs de temps avec Ahmed.
- Les détections F01 à F05 n'ont pas encore d'objectif de performance (précision, délai). À voir avec Jessy.
- Le moniteur vérifie les commandes avant de les envoyer aux feux, mais il ne vérifie pas si les DEL sont vraiment allumées. Une DEL brûlée ou un fil débranché passerait inaperçu. C'est une limite à mentionner dans le rapport (voir le résumé NEMA TS-2).
