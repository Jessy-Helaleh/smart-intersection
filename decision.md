# Decision Log

Every dated decision the project plan calls for, plus any other team decision worth recording, goes here — one entry per decision, most recent first.

## Format

```
### [Date] — [Short title]
**Decision:** what was decided
**Why:** the reason / context
**Made by:** who was involved
```
> **Note du 19 déc. 2026.** Les entrées du 24 nov. au 10 déc. ont été ajoutées le 19 déc. à partir
> des commits, des fichiers de données et des README de `data/role-a/`. Elles n'avaient pas été
> écrites ici au moment des faits. Le journal complet de l'équipe est dans `decision.md` sur `main`.

### 2026-12-10 — Vidéo de la démonstration (plan B)
**Decision:** La démonstration (trafic adaptatif, ambulance, demande forgée refusée, Pi débranché,
boutons piétons) est filmée et montrée pendant la présentation. Journaux des prises dans
`data/role-a/demo/`.
**Why:** Plan, semaine 12 : plan B en vidéo si le direct échoue.
**Made by:** équipe *(reconstitué — commit `d73c40d`)*

---

### 2026-12-07 — H2 sur la maquette : pilote seulement
**Decision:** H2 sur la maquette est présentée comme un pilote (une répétition par profil). Le
résultat quantitatif de H2 reste SUMO (−60 %). Détails et écarts avec le plan :
`data/role-a/H2/README.md` sur `role-c-daniella`.
**Why:** 2 voitures par route au plus sur la maquette, et le temps manquait pour les répétitions.
**Made by:** équipe *(reconstitué — commit `86a78c4`)*

---

### 2026-12-07 — H6 : essais vision seulement
**Decision:** H6 est rapportée avec les essais de vision du 7 déc. (gyrophare, fausses alertes) et
l'évaluation hors ligne de la sirène (AUC 0,95). La fusion vision + audio sur la maquette n'est
pas terminée.
**Why:** Pas de micro sous QNX (9 nov.); le son du portable n'a pas été intégré à la boucle à temps.
**Made by:** Jessy *(reconstitué — commits `86a78c4`, `1c218e4`)*

---

### 2026-12-02 — Compteur anti-rejeu après redémarrage du Pi
**Decision:** Avant chaque série d'essais et la démo, on fait RESET sur la Nucleo avant de lancer
`pi_link`. Correction proposée dans `main.c` (`CheckLinkTimeout`) : remettre à zéro le compteur
des urgences à la perte du lien.
**Why:** Le STM32 garde le dernier numéro d'urgence après une perte du lien; après un redémarrage
du Pi, toutes les urgences sont refusées comme rejeu. Détails : `data/role-a/link/README.md`.
Le problème est revenu le 7 déc. (les 4 urgences de la deuxième séance H6 refusées). L'équipe
indique l'avoir corrigé après le 7 déc., mais le code corrigé n'est pas encore dans le dépôt
(rapport final, section 6.11).
**Made by:** Jessy et Ahmed

---

### 2026-11-24 — Étiquette d'authentification des urgences
**Decision:** HMAC-SHA-256 tronqué à 64 bits sur les octets 1 à 34 de `$TL` (virgule comprise),
clé de 32 octets partagée (`mac_key.txt`, hors Git). Vérifié par SPARKNaCl sur le STM32.
**Why:** Une signature ne rentre pas dans la trame de 57 octets; Poly1305 demande un nonce par
message. Repris dans le protocole v2 de Daniella.
**Made by:** Jessy (schéma), Ahmed (STM32), Daniella (protocole v2)

---

### 2026-11-21 — H4 : pas de partitionnement adaptatif sous QNX 8.0
**Decision:** H4 est mesurée avec les mécanismes d'isolation de QNX 8 au lieu du partitionnement
adaptatif : battement de cœur (`pi_link.py`) à priorité 40 FIFO sur le cœur 0 ; inférence
(`car_counter` et charge artificielle) en ordonnancement sporadique, au plus 60 ms de CPU par
100 ms, sur les cœurs 1 à 3. Comparaison sans isolation / avec isolation, 3 charges,
3 répétitions (`role-a/h4/`). Formulation proposée : « l'isolation de l'ordonnancement de QNX 8
(priorité, budget sporadique, affinité de cœur) borne la gigue du battement de cœur sous charge
d'inférence ».
**Why:** `aps` n'existe pas sur le Pi, et la documentation de QNX 8.0 indique que le
partitionnement adaptatif n'est pas pris en charge dans cette version (le nouvel ordonnanceur
ne le permet pas ; QNX recommande l'ordonnancement sporadique et les horloges de temps CPU par
fil). Le plan supposait une version antérieure. La question mesurée reste la même. À confirmer
avec le superviseur.
**Made by:** Jessy

---

### 2026-11-21 — Préemption d'urgence par la vision, gyrophare par règle avec couleur
**Decision:** La demande de préemption est déclenchée par la vision seule pour l'instant : règle du
gyrophare (pixels très clairs qui clignotent dans une zone, au moins 3 montées en 3 s, alerte
maintenue 2,5 s) avec vérification de la couleur rouge ou bleue dans le halo (option `-C` de
`car_counter`). Le Pi propose tout de suite le vert pour l'axe de l'approche concernée et remplit
les champs d'urgence de `$TL` (direction, confiance). L'étiquette d'authentification reste à zéro
jusqu'au choix du MAC avec Ahmed (SPARKNaCl). La sirène et la fusion (H6) viennent ensuite.
**Why:** C'est la version simple prévue à la section 7.1 (« tache rouge ou bleue clignotant à
fréquence stable »), sans apprentissage, donc exécutable sous QNX sans bibliothèque de ML.
Testée sur la maquette le 21 nov. : bonne approche détectée (E, S, O), aucune fausse alerte avec
les voitures ordinaires, couleur « red+blue » reconnue sur la voiture de police.
**Made by:** Jessy

---

### 2026-11-21 — Zones de comptage à 4 coins et caméra inclinée
**Decision:** La caméra reste inclinée au-dessus de la maquette (pas parfaitement du dessus). Les
zones de comptage sont des quadrilatères (`zones.txt`, format `N x1 y1 ... x4 y4`) tracés du
passage piéton jusqu'au bord du plateau. Seuil `-T 20`, réunion des morceaux d'une voiture
(dilatation d'une case).
**Why:** Les 4 approches sont entièrement visibles dans cette position ; un montage exactement
vertical aurait demandé un support plus haut sans gain net. Résultat : 11 configurations sur 13
correctes, 3 sur 3 après correction (voir `role-a/NOTES.md`).
**Made by:** Jessy

---

### 2026-10-23 — Politique de régulation : pression maximale (pas de DQN)
**Decision:** La politique du projet est la règle de pression maximale (vert à l'axe le plus chargé,
vert minimal 5 s, vert maximal 30 s). L'agent par renforcement (DQN) n'est pas entraîné.
**Why:** Décision datée du 23 oct. prévue à la section 7.4 du plan : si l'agent n'a pas convergé, la
règle de pression maximale reste la politique et H2 demeure testable. Dans SUMO, la pression
maximale réduit déjà l'attente moyenne de 60 % (14,9 s → 5,9 s, 5 graines) par rapport au cycle
fixe ; le temps restant est mieux utilisé sur la boucle complète et les campagnes.
**Made by:** Jessy (consigné le 21 nov.)

---

### 2026-11-09 — Repli de l'inférence sous QNX (plan, section 6)
**Decision:** On ne porte pas ONNX Runtime sous QNX. On applique le repli prévu à la section 6 : les versions simples de la section 7.1 tournent sur le Pi sous QNX.
- Comptage des véhicules : soustraction d'arrière-plan dans quatre zones fixes (une par approche), en C, à partir de `camera_example1_callback` (Camera Module 3, unité 3).
- Gyrophare : règle (tache rouge ou bleue qui clignote sur plusieurs images).
- Décision des phases : règle de pression maximale, en Python.
- Sirène : modèle réduit en Python pur (sans numpy), fenêtres d'une seconde.
- Le YOLOv8n (exécution 1) reste la « version apprise », évaluée hors ligne ; son portage sous QNX va dans les travaux futurs.
**Why:** Python 3.14 sur le QSTI n'a ni numpy ni onnxruntime. `pip3 download numpy --only-binary=:all:` ne trouve aucune version pour QNX. Ces bibliothèques existent seulement en compilation croisée (qnx-ports), un travail trop long et trop risqué à ce stade. Garder l'inférence sur le Pi conserve la section 7 et rend H4 (gigue sous charge d'inférence) toujours testable. Décision prévue le 9 oct., retardée par les problèmes de matériel (caméra, micro, réseau).
**Made by:** Jessy

---

### 2026-11-09 — Microphone : capture sur le portable, inférence sur le Pi
**Decision:** Le microphone USB est branché sur le portable Asus. Le son est envoyé au Pi par Ethernet (16 kHz, mono, PCM 16 bits, TCP port 5000 ; `role-a/audio/send_audio.py` et `recv_audio.py`). La détection de sirène reste sur le Pi.
**Why:** Le pilote audio USB de QNX refuse ce microphone (erreur `BLOCK_TRANSFER mode` dans `slog2info`), même après correction de `pool_size` dans `io_snd.conf`. Le micro fonctionne sur le portable. Pas d'achat d'un nouveau micro. Limite à mentionner dans le rapport : le Pi dépend du portable pour l'audio.
**Made by:** Jessy

---

### 2026-11-09 — Adresse IP fixe sur le câble Ethernet du Pi
**Decision:** QNX utilise l'adresse fixe `192.168.137.50/24` sur `genet0` (ajout dans `/system/etc/dhcpcd/dhcpcd.conf`). Connexion : `ssh -m hmac-sha2-256 qnxuser@192.168.137.50`.
**Why:** Le partage de connexion Windows (ICS) ne distribue plus d'adresses DHCP sur le câble, même activé. Avec l'adresse fixe, la liaison fonctionne partout (université, maison) sans Wi-Fi. Détails dans `role-a/NOTES.md`.
**Made by:** Jessy

---

### 2026-11-09 — Jalon J3 partiel
**Decision:** J3 (13 nov.) vise la boucle caméra → IA → moniteur → feux, sans préemption. La sirène, le gyrophare, la fusion et la préemption suivent la semaine du 16 nov.
**Why:** La partie de l'IA sur le Pi a environ quatre semaines de retard à cause du matériel (Camera Module 2 sans pilote, micro USB refusé, réseau). La partie entraînement (SUMO, sirène, YOLO) est en avance.
**Made by:** Jessy (à confirmer avec le superviseur)

---

### 2026-11-04 — Liaison Pi ↔ STM32 en série (UART)
**Decision:** La liaison Pi ↔ STM32 est en série (UART, 115200 bauds, 8N1, 3 fils TX/RX/GND,
3,3 V des deux côtés). Ethernet devient un travail futur.
**Why:** Repli prévu à la section 6 du plan (décision du 6 nov.) : la pile FreeRTOS-Plus-TCP n'était
pas en service en semaine 7. La série suffit pour le battement de cœur à 10 Hz et les trames `$TL`
de 57 octets du protocole v1. Liaison vérifiée dans les deux sens le 11 nov. (Pi `/dev/ser1`,
Nucleo USART2 sur CN9).
**Made by:** Jessy et Ahmed

---

### 2026-10-28 — Camera Module 3 au lieu de la Camera Module 2
**Decision:** Achat d'une Camera Module 3 (capteur IMX708), reçue le 4 nov. et fonctionnelle sous QNX le 9 nov. (`camera_example1_callback -u 3`).
**Why:** Le QSTI QNX 8.0 n'a pas de pilote pour l'IMX219 de la Camera Module 2. Seule la Camera Module 3 est prise en charge en nappe.
**Made by:** Jessy

---

## 2026-10-14 , Rôle A

- **Simulation** : carrefour à 4 approches dans SUMO, 2 voies par sens, demande plus forte sur l'axe N-S. Référence cycle fixe 90 s : attente moyenne 14,9 s, file moyenne 6,2 véhicules (5 graines).
- **Jeu de données sirène** : UrbanSound8K, tâche binaire sirène / reste (929 sirènes sur 8 732 clips).
- **Évaluation** : les 10 plis officiels, sans mélange entre plis (sinon des extraits d'un même enregistrement fuient entre entraînement et test).
- **Modèle** : petit CNN (~25 k paramètres) sur spectrogrammes log-mel 64 bandes, 4 s à 16 kHz, pour rester exécutable sur le Pi.
- **Seuil** : choisi sur la validation pour privilégier le rappel, rater une ambulance coûte plus cher qu'une fausse alerte, que la détection des gyrophares filtrera ensuite.
- **Format d'export** : ONNX (inférence prévue via ONNX Runtime ou TFLite de qnx-ports). Repli Python : décision à prendre si le portage échoue.
- Premier résultat (pli 10) : AUC 0,89, rappel 0,40, précision 0,70,  à confirmer sur les 10 plis.

----

### Sept 18 — Role assignment
**Decision:** Jessy Helaleh → Role A, 
Daniella Phemba Disonama → Role C,
Ahmed Omar → Role B
**Why:** based on comfort/interest discussed as a team
**Made by:** whole team

---

### Sept 16 — Requirements, protocol, and safety properties v0
**Decision:** Added `requirements.md` (functional requirements + all nine safety properties from the plan) and `protocol.md` (rough Pi↔STM32 sketch: sequence numbers, CRC, target heartbeat) ahead of final role assignment.
**Why:** needed for the J0 milestone (Sept 18); doesn't require roles to be locked first since these are kickoff level drafts, not deep technical work.
**Made by:** Jessy protocol.md ownership transfers to whoever is assigned Role C, for refinement into v1 in week 2

---

### Sept 16 — Repository setup
**Decision:** Created GitHub repo `smart-intersection`. Used a custom multi-toolchain .gitignore instead of a GitHub template (Python, Ada/Alire/GNATprove, STM32CubeIDE/Eclipse, and SUMO artifacts all excluded, no single built-in template covers all three roles).
**Why:** the team spans three different toolchains from day one; a single-language template would miss two of them.
**Made by:** Jessy

---


