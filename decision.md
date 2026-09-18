# Decision Log

Every dated decision the project plan calls for, plus any other team decision worth recording, goes here — one entry per decision, most recent first.

## Format

```
### [Date] — [Short title]
**Decision:** what was decided
**Why:** the reason / context
**Made by:** who was involved
```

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


