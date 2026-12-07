"""Analyse des essais du 2 décembre (H3, H5, H7) et figures du rapport final.

Utilisation :
    python analyse_dec2.py <dossier data/role-a/link> <dossier de sortie>

Lit les CSV de Jessy (pi_link.py, preempt_test.py, h7_test.py), affiche les chiffres
utilisés dans la section 6 du rapport et produit trois figures PNG.
Ajouter --en pour avoir les figures en anglais (en français par défaut).
"""
import csv
import glob
import os
import statistics as st
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLEU, ORANGE, VERMILLON, GRIS = "#0072B2", "#E69F00", "#D55E00", "#6B6B6B"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRIS, "axes.labelcolor": "#222", "xtick.color": "#444",
                     "ytick.color": "#444", "grid.color": "#e3e3e3", "figure.dpi": 150})


FR = True


def T(en, fr):
    return fr if FR else en


def lire(chemin):
    with open(chemin, newline="") as f:
        return list(csv.DictReader(f))


def reponses(lignes):
    return [l for l in lignes if l["direction"] == "RX"]


# ---------- H3 : perte du Pi et reprise ----------

def h3(dossier):
    print("== H3")
    fichiers = sorted(f for f in glob.glob(os.path.join(dossier, "dec2_h3*.csv")) if "counts" not in f)
    fichiers.append(os.path.join(dossier, "dec2_link.csv"))
    for f in fichiers:
        acks = reponses(lire(f))
        n = next(i for i, a in enumerate(acks) if a["decision"] == "ACC")
        print("%-20s REJ 06 avant le premier ACC : %d, dernière phase vue : %s"
              % (os.path.basename(f), n, acks[-1]["phase_active"]))

    acks = reponses(lire(os.path.join(dossier, "dec2_h3_wire.csv")))
    t = [int(a["local_ms"]) / 1000 for a in acks]
    trou = max(range(1, len(t)), key=lambda i: t[i] - t[i - 1])
    debut, fin = t[trou - 1], t[trou]
    apres = acks[trou:]
    n = next(i for i, a in enumerate(apres) if a["decision"] == "ACC")
    vert = next(i for i, a in enumerate(apres) if a["phase_active"] in ("01", "03"))
    tout_rouge = (int(apres[vert]["local_ms"]) - int(apres[n]["local_ms"])) / 1000
    print("fil débranché : pas de réponse de %.1f s à %.1f s ; reprise : %d REJ 06 puis ACC, "
          "tout-rouge de %.1f s avant le vert" % (debut, fin, n, tout_rouge))

    fig, ax = plt.subplots(figsize=(6.4, 2.4))
    ax.axvspan(debut, fin, color="#f1f1f1", lw=0)
    ax.text((debut + fin) / 2, 2.0, T("wire unplugged:\nno replies", "fil débranché :\naucune réponse"), ha="center", va="center",
            color=GRIS, fontsize=8)
    ph = [int(a["phase_active"]) for a in acks]
    ok = [(x, y) for x, y, a in zip(t, ph, acks) if a["decision"] == "ACC"]
    rej = [(x, y) for x, y, a in zip(t, ph, acks) if a["decision"] == "REJ"]
    ax.scatter([p[0] for p in ok], [p[1] for p in ok], s=6, color=BLEU, label="ACC", zorder=3)
    ax.scatter([p[0] for p in rej], [p[1] for p in rej], s=10, color=VERMILLON, marker="x",
               label=T("REJ 06 (safe mode)", "REJ 06 (mode sécurité)"), zorder=3)
    ax.set_yticks(range(5))
    ax.set_yticklabels(T(["0 all-red / safe", "1 N-S green", "2 N-S yellow", "3 E-W green",
                          "4 E-W yellow"],
                         ["0 tout-rouge / sécurité", "1 vert N-S", "2 jaune N-S", "3 vert E-O",
                          "4 jaune E-O"]))
    ax.set_ylim(-0.5, 4.7)
    ax.set_xlabel(T("time since start of run (s)", "temps depuis le début de l'essai (s)"))
    ax.grid(axis="x")
    ax.legend(loc="upper left", frameon=False, fontsize=8, ncol=2)
    ax.set_title(T("H3: phase reported by the STM32, wire pulled and replugged",
                   "H3 : phase indiquée par le STM32, fil débranché puis rebranché"), loc="left",
                 fontsize=9)
    fig.tight_layout()
    return fig


# ---------- H5 : préemption ----------

def changements(lignes):
    ch = []
    for l in lignes:
        if l["ack_phase"] == "":
            continue
        if not ch or ch[-1][1] != l["ack_phase"]:
            ch.append((int(l["stm_ms"]), l["ack_phase"]))
    return ch


def h5(dossier):
    print("== H5")
    jaunes, rouges, delais = [], [], []
    for nom, cible in (("dec2_h5_preempt.csv", "3"), ("dec2_h5_preempt_N.csv", "1")):
        lignes = lire(os.path.join(dossier, nom))
        for essai in sorted(set(l["trial"] for l in lignes), key=int):
            tr = [l for l in lignes if l["trial"] == essai]
            ch = changements(tr)
            for (t0, p), (t1, _) in zip(ch, ch[1:]):
                if p in ("2", "4"):
                    jaunes.append(t1 - t0)
                elif p == "0" and t0 != ch[0][0]:
                    rouges.append(t1 - t0)
            urg = next(int(l["stm_ms"]) for l in tr if l["emergency"] == "1")
            vert = next(t for t, p in ch if p == cible and t >= urg)
            delais.append(vert - urg)
    print("jaunes : %d, de %d à %d ms" % (len(jaunes), min(jaunes), max(jaunes)))
    print("tout-rouges : %d, de %d à %d ms" % (len(rouges), min(rouges), max(rouges)))
    print("délai urgence -> vert (horloge STM32) : moyenne %.0f ms, de %d à %d ms"
          % (st.mean(delais), min(delais), max(delais)))

    bug = lire(os.path.join(dossier, "dec2_h5_preempt_N_bug.csv"))
    for essai in sorted(set(l["trial"] for l in bug), key=int):
        ch = changements([l for l in bug if l["trial"] == essai])
        print("essai bogue %s : phases %s" % (essai, " -> ".join(p for _, p in ch)))

    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.4))
    for ax, val, mini, titre in ((axes[0], jaunes, 2000, T("Yellow", "Jaune")), (axes[1], rouges, 1000, T("All-red", "Tout-rouge"))):
        x = [1 + (i % 10 - 4.5) * 0.03 for i in range(len(val))]
        ax.scatter(x, val, s=14, color=BLEU, zorder=3)
        ax.axhline(mini, color=VERMILLON, lw=1.2, ls="--")
        ax.text(0.72, mini - 4, "minimum %d ms" % mini, color=VERMILLON, va="top", ha="left",
                fontsize=8)
        ax.set_xlim(0.7, 1.3)
        ax.set_xticks([])
        ax.set_ylim(mini - 60, mini + 60)
        ax.set_ylabel(T("duration (ms)", "durée (ms)"))
        ax.grid(axis="y")
        ax.set_title(T("%s: %d transitions, %d–%d ms", "%s : %d fois, de %d à %d ms")
                     % (titre, len(val), min(val), max(val)),
                     loc="left", fontsize=9)
    fig.suptitle(T("H5: clearance intervals during the 10 preemption trials (STM32 clock)",
                   "H5 : durée du dégagement pendant les 10 essais de préemption (horloge du STM32)"),
                 x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    return fig


# ---------- H7 : trames falsifiées et rejouées ----------

def h7(dossier):
    print("== H7")
    lignes = lire(os.path.join(dossier, "dec2_h7_results.csv"))
    attendu = {"valid": "ACC", "forged": "REJ", "replay": "REJ"}
    ok = sum(1 for l in lignes if l["decision"] == attendu[l["kind"]])
    print("%d / %d comme attendu" % (ok, len(lignes)))
    sortes = ("valid", "forged", "replay")
    rtt = {k: [float(l["rtt_ms"]) for l in lignes if l["kind"] == k] for k in sortes}
    for k in sortes:
        print("%-7s décisions %s, aller-retour médian %.1f ms (%.1f à %.1f)"
              % (k, sorted(set(l["decision"] + " " + l["reason"] for l in lignes if l["kind"] == k)),
                 st.median(rtt[k]), min(rtt[k]), max(rtt[k])))
    tx = (57 + 37) * 10 / 115200 * 1000
    print("temps de transmission seul (57 + 37 octets à 115200 bauds) : %.1f ms" % tx)

    fig, ax = plt.subplots(figsize=(6.4, 2.2))
    etiq = T(["valid → ACC", "forged MAC → REJ 03", "replay → REJ 03"],
             ["valide → ACC", "MAC falsifié → REJ 03", "rejeu → REJ 03"])
    for i, k in enumerate(sortes):
        y = [i + (j % 10 - 4.5) * 0.025 for j in range(len(rtt[k]))]
        ax.scatter(rtt[k], y, s=14, color=BLEU, zorder=3)
    ax.axvline(tx, color=GRIS, lw=1, ls=":")
    ax.text(tx + 0.1, 2.45, (T("UART transfer alone (%.1f ms)", "transfert UART seul (%.1f ms)") % tx).replace(".", "," if FR else "."), color=GRIS, fontsize=8)
    ax.set_yticks(range(3))
    ax.set_yticklabels(etiq)
    ax.set_ylim(-0.5, 2.7)
    ax.set_xlabel(T("round trip Pi → STM32 → Pi (ms)", "aller-retour Pi → STM32 → Pi (ms)"))
    ax.grid(axis="x")
    ax.set_title(T("H7: 30 emergency requests, all decided as expected (10 per kind)",
                   "H7 : 30 demandes d'urgence, toutes décidées comme prévu (10 par type)"), loc="left",
                 fontsize=9)
    fig.tight_layout()
    return fig


def main():
    global FR
    args = [a for a in sys.argv[1:] if a != "--en"]
    FR = "--en" not in sys.argv
    dossier, sortie = args[0], args[1]
    os.makedirs(sortie, exist_ok=True)
    noms = (("fig-h3-reprise.png", "fig-h5-degagement.png", "fig-h7-aller-retour.png") if FR
            else ("fig-h3-recovery.png", "fig-h5-clearance.png", "fig-h7-rtt.png"))
    for nom, f in zip(noms, (h3, h5, h7)):
        fig = f(dossier)
        fig.savefig(os.path.join(sortie, nom), dpi=200)
        plt.close(fig)
    print("Figures dans", sortie)


if __name__ == "__main__":
    main()
