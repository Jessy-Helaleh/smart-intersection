# Decision Log

Every dated decision the project plan calls for, plus any other team decision worth recording, goes here — one entry per decision, most recent first.

## Format

```
### [Date] — [Short title]
**Decision:** what was decided
**Why:** the reason / context
**Made by:** who was involved
```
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


