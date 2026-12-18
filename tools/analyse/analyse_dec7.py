"""Analyse des essais du 7 décembre (H2 et H6) et figures du rapport final.

Utilisation :
    python analyse_dec7.py <dossier data/role-a> <dossier de sortie> [--en]

Lit h2_summary_pilot_dec7.csv (H2) et les journaux de pi_link.py de la séance H6,
affiche les chiffres utilisés dans les sections 6.3 et 6.7 du rapport et produit
deux figures PNG (en français par défaut, --en pour l'anglais).

Pour H2, on garde le premier essai de chaque paire (les 6 premières lignes du résumé).
Le deuxième essai de p3 a écrasé les fichiers du premier ; il est affiché à part.
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BLEU, ORANGE, VERMILLON, GRIS = "#0072B2", "#E69F00", "#D55E00", "#6B6B6B"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRIS, "xtick.color": "#444", "ytick.color": "#444",
                     "grid.color": "#e3e3e3"})
FR = True


def T(en, fr):
    return fr if FR else en


def lire(chemin):
    with open(chemin, newline="") as f:
        return list(csv.DictReader(f))


def h2(dossier):
    print("== H2")
    lignes = lire(os.path.join(dossier, "H2", "h2_summary_pilot_dec7.csv"))
    premiers, seconds = lignes[:6], lignes[6:]
    res = {}
    for l in premiers:
        pol, prof = l["label"].split("_")[:2]
        res[(prof, pol)] = (float(l["car_seconds"]), float(l["duration_s"]))
    for prof in ("p1", "p2", "p3"):
        cf, df = res[(prof, "fixed")]
        cm, dm = res[(prof, "mp")]
        print("%s : car-secondes %d -> %d (%+.0f %%), durée %d s -> %d s"
              % (prof, cf, cm, (cm - cf) / cf * 100, df, dm))
    tf = sum(res[(p, "fixed")][0] for p in ("p1", "p2", "p3"))
    tm = sum(res[(p, "mp")][0] for p in ("p1", "p2", "p3"))
    print("total : %d -> %d car-secondes (%+.0f %%)" % (tf, tm, (tm - tf) / tf * 100))
    for l in seconds:
        print("deuxième essai (écarté) : %s, %s s, %s car-secondes, %s changements, file max %s"
              % (l["label"], l["duration_s"], l["car_seconds"], l["switches"], l["max_queue"]))

    fig, axes = plt.subplots(1, 2, figsize=(6.4, 2.6))
    profils = ["p1", "p2", "p3"]
    x = range(len(profils))
    w = 0.36
    for ax, idx, titre in ((axes[0], 0, T("Waiting (car-seconds)", "Attente (auto-secondes)")),
                           (axes[1], 1, T("Run length (s)", "Durée de l’essai (s)"))):
        vf = [res[(p, "fixed")][idx] for p in profils]
        vm = [res[(p, "mp")][idx] for p in profils]
        bf = ax.bar([i - w / 2 for i in x], vf, w, color="#9AA5B1", label=T("fixed cycle (42 s)", "cycle fixe (42 s)"))
        bm = ax.bar([i + w / 2 for i in x], vm, w, color=BLEU, label="max-pressure")
        for b, v in list(zip(bf, vf)) + list(zip(bm, vm)):
            ax.text(b.get_x() + b.get_width() / 2, v, "%d" % v, ha="center", va="bottom", fontsize=7.5, color="#333")
        ax.set_xticks(list(x))
        ax.set_xticklabels(profils)
        ax.set_title(titre, loc="left", fontsize=9)
        ax.grid(axis="y")
        ax.set_axisbelow(True)
    axes[0].legend(frameon=False, fontsize=7.5, loc="upper right")
    fig.suptitle(T("H2: same cars, two policies (Dec 7, one repetition)",
                   "H2 : mêmes voitures, deux commandes (7 déc., une répétition)"), x=0.01, ha="left", fontsize=9)
    fig.tight_layout()
    return fig


def h6(dossier):
    print("== H6")
    r = lire(os.path.join(dossier, "H6", "dec7_h6_loop.csv"))
    acks = [(int(x["local_ms"]), x["phase_active"]) for x in r if x["direction"] == "RX"]
    ch = []
    for t, p in acks:
        if not ch or ch[-1][1] != p:
            ch.append((t, p))
    urg = [(int(x["local_ms"]), x["raw"].split()[0][4:]) for x in r if x["event"] == "EMERGENCY"]
    emseq = set(x["seq"] for x in r if x["event"] == "EMERGENCY")
    rep = {}
    for x in r:
        if x["direction"] == "RX" and x["seq"] in emseq:
            k = x["decision"] + " " + x["reason"]
            rep[k] = rep.get(k, 0) + 1
    print("%d alertes ; réponses du STM32 : %s" % (len(urg), rep))
    axe = {"N": "01", "S": "01", "E": "03", "W": "03"}
    rouge, deja = [], 0
    for t, d in urg:
        avant = [p for tt, p in ch if tt <= t]
        actif = avant[-1] if avant else "00"
        if actif == axe[d]:
            deja += 1
            continue
        vert = next((tt for tt, p in ch if tt >= t and p == axe[d]), None)
        if vert is not None and actif != "00":
            rouge.append((vert - t) / 1000)
    print("route déjà verte : %d ; route rouge : %d, vert après %.2f à %.2f s"
          % (deja, len(rouge), min(rouge), max(rouge)))
    jaunes = [t1 - t0 for (t0, p), (t1, _) in zip(ch, ch[1:]) if p in ("02", "04")]
    rouges = [t1 - t0 for (t0, p), (t1, _) in zip(ch, ch[1:]) if p == "00" and t0 > 0]
    print("jaunes %d (%d à %d ms), tout-rouges %d (%d à %d ms)"
          % (len(jaunes), min(jaunes), max(jaunes), len(rouges), min(rouges), max(rouges)))

    f = lire(os.path.join(dossier, "H6", "h6_false_alarms_dec7.csv"))
    fa = [(int(x["local_ms"]), x["raw"].split()[0][4:]) for x in f if x["event"] == "EMERGENCY"]
    fseq = set(x["seq"] for x in f if x["event"] == "EMERGENCY")
    frep = {}
    for x in f:
        if x["direction"] == "RX" and x["seq"] in fseq:
            k = x["decision"] + " " + x["reason"]
            frep[k] = frep.get(k, 0) + 1
    print("deuxième session : %d alertes %s ; réponses %s" % (len(fa), [d for _, d in fa], frep))
    fch = []
    for x in f:
        if x["direction"] == "RX":
            k = x["phase_active"]
            if not fch or fch[-1][1] != k:
                fch.append((int(x["local_ms"]), k))
    for t, d in fa:
        apres = [p for tt, p in fch if t - 500 <= tt <= t + 1500]
        print("  alerte %.1f s (%s) : phases %s" % (t / 1000, d, " -> ".join(apres)))

    fig, ax = plt.subplots(figsize=(6.4, 2.5))
    ts = [t / 1000 for t, _ in ch] + [int(r[-1]["local_ms"]) / 1000]
    for (t0, p), t1 in zip(ch, ts[1:]):
        ax.plot([t0 / 1000, t1], [int(p), int(p)], color=BLEU, lw=2, solid_capstyle="butt")
    for (t0, p), (t1, q) in zip(ch, ch[1:]):
        ax.plot([t1 / 1000, t1 / 1000], [int(p), int(q)], color=BLEU, lw=0.8, alpha=0.5)
    for t, d in urg:
        ax.plot(t / 1000, 4.6, marker="v", color=VERMILLON, ms=6)
        ax.text(t / 1000, 4.95, T(d, d.replace("W", "O")), ha="center", fontsize=7, color=VERMILLON)
    ax.set_yticks(range(5))
    ax.set_yticklabels(T(["0 all-red", "1 N-S green", "2 N-S yellow", "3 E-W green", "4 E-W yellow"],
                         ["0 tout-rouge", "1 vert N-S", "2 jaune N-S", "3 vert E-O", "4 jaune E-O"]))
    ax.set_ylim(-0.4, 5.3)
    ax.set_xlabel(T("time (s)", "temps (s)"))
    ax.grid(axis="x")
    ax.set_title(T("H6: police car alerts (triangles, with the road) and the phase shown by the STM32",
                   "H6 : alertes de l’auto de police (triangles, avec la route) et phase affichée"),
                 loc="left", fontsize=9)
    fig.tight_layout()
    return fig


def main():
    global FR
    FR = "--en" not in sys.argv
    args = [a for a in sys.argv[1:] if a != "--en"]
    dossier, sortie = args[0], args[1]
    os.makedirs(sortie, exist_ok=True)
    noms = (("fig-h2-commandes.png", "fig-h6-urgences.png") if FR else ("fig-h2-policies.png", "fig-h6-emergencies.png"))
    for nom, f in zip(noms, (h2, h6)):
        fig = f(dossier)
        fig.savefig(os.path.join(sortie, nom), dpi=200)
        plt.close(fig)
    print("Figures dans", sortie)


if __name__ == "__main__":
    main()
