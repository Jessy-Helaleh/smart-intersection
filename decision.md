# Decision Log

Every dated decision the project plan calls for, plus any other team decision worth recording, goes here — one entry per decision, most recent first.

## Format

```
### [Date] — [Short title]
**Decision:** what was decided
**Why:** the reason / context
**Made by:** who was involved
```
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
**Decision:** La liaison Pi ↔ STM32 est en série (UART), pas en Ethernet.
**Why:** À compléter.
**Made by:** À compléter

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


