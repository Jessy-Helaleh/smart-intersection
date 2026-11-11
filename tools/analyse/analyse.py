"""
Analyse des résultats du banc d'injection de fautes

Lit un ou plusieurs dossiers de résultats du banc (tools/banc/resultats/...)
et produit :
- resume.csv : pour chaque vérification, le nombre d'essais, d'échecs, et une
  borne à 95 % sur le taux d'échec (règle de trois quand il n'y a aucun échec)
- une figure par hypothèse (PNG), quand les données existent :
    fig_h2_silence.png    part des essais en mode sécurité selon la durée du silence
    fig_h3h5_durees.png   durée mesurée des jaunes et des tout-rouges
    fig_h4_delais.png     délai aller-retour des trames pendant l'inondation
    fig_h7_attaques.png   part des fausses urgences acceptées, v1 et v2

Exemple :
    python analyse.py ../banc/resultats/20261116-140000 ../banc/resultats/20261116-150000 --sortie figures

Daniella (rôle C), CSI4900
"""

import argparse
import csv
import glob
import json
import os
import random
import re
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Couleurs (palette validée pour les daltoniens) et encres
BLEU, ORANGE = "#2a78d6", "#eb6834"
FOND, ENCRE, ENCRE_2, DISCRET, GRILLE = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e6e5e0"

plt.rcParams.update({
    "font.family": ["Inter", "DejaVu Sans"], "font.size": 10,
    "figure.facecolor": FOND, "axes.facecolor": FOND,
    "axes.edgecolor": DISCRET, "axes.labelcolor": ENCRE_2, "axes.titlecolor": ENCRE,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "xtick.color": ENCRE_2, "ytick.color": ENCRE_2,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRILLE, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "legend.frameon": False,
})


# ---------- Lecture ----------

def lire_dossier(dossier):
    """Retourne (config, lignes de resultats.csv, chemins des journaux)."""
    config = {"v2": False, "jaune_min": 3.0, "tout_rouge_min": 1.0}
    chemin = os.path.join(dossier, "config.json")
    if os.path.exists(chemin):
        with open(chemin) as f:
            config.update(json.load(f))
    lignes = []
    chemin = os.path.join(dossier, "resultats.csv")
    if os.path.exists(chemin):
        with open(chemin, newline="") as f:
            for l in csv.DictReader(f):
                l["version"] = "v2" if config.get("v2") else "v1"
                l["dossier"] = os.path.basename(os.path.normpath(dossier))
                lignes.append(l)
    journaux = sorted(glob.glob(os.path.join(dossier, "journal_*.csv")))
    return config, lignes, journaux


def lire_journal(chemin):
    with open(chemin, newline="") as f:
        return list(csv.DictReader(f))


def nom_parametre(p):
    """Enlève la version entre parenthèses, pour regrouper v1 et v2."""
    return re.sub(r" \((v1|v2)\)$", "", p)


# ---------- Résumé ----------

def resumer(lignes, sortie):
    groupes = defaultdict(lambda: [0, 0])
    for l in lignes:
        cle = (l["version"], l["scenario"], nom_parametre(l["parametre"]), l["exigence"])
        groupes[cle][0] += 1
        groupes[cle][1] += l["verdict"] != "OK"
    with open(os.path.join(sortie, "resume.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["version", "scenario", "parametre", "exigence", "essais", "echecs",
                    "taux_echec", "borne_95"])
        for (version, scenario, parametre, exigence), (n, e) in sorted(groupes.items()):
            borne = "%.3f" % (3 / n) if e == 0 else ""
            w.writerow([version, scenario, parametre, exigence, n, e, "%.3f" % (e / n), borne])
            borne_txt = ", taux réel < %.0f %% (95 %%)" % min(100, 300 / n) if e == 0 else ""
            print("%-3s %-11s %-40s %-9s %3d essais, %d échecs%s"
                  % (version, scenario, parametre[:40], exigence[:9], n, e, borne_txt))


# ---------- Figures ----------

def sauver(fig, sortie, nom):
    fig.tight_layout()
    fig.savefig(os.path.join(sortie, nom), dpi=200)
    plt.close(fig)
    print("Figure : %s" % nom)


def etiquettes_barres(ax, barres, textes):
    for b, t in zip(barres, textes):
        ax.annotate(t, (b.get_x() + b.get_width() / 2, b.get_height()), xytext=(0, 3),
                    textcoords="offset points", ha="center", va="bottom", fontsize=9, color=ENCRE_2)


def fig_silence(lignes, sortie):
    """H2 : part des essais où le STM32 est en mode sécurité, selon la durée du silence."""
    par_duree = defaultdict(lambda: [0, 0])
    for l in lignes:
        if l["scenario"] == "silence" and l["exigence"].startswith("EX02"):
            d = int(l["parametre"].split()[0])
            par_duree[d][0] += 1
            par_duree[d][1] += l["obtenu"].startswith("SAF") or l["obtenu"].startswith("REJ 06")
    if not par_duree:
        return
    durees = sorted(par_duree)
    parts = [100 * par_duree[d][1] / par_duree[d][0] for d in durees]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    x = range(len(durees))
    barres = ax.bar(x, parts, width=0.6, color=BLEU)
    etiquettes_barres(ax, barres, ["%d/%d" % (par_duree[d][1], par_duree[d][0]) for d in durees])
    # Limite des 300 ms, entre le dernier niveau sous 300 et le premier au-dessus
    sous = [i for i, d in enumerate(durees) if d < 300]
    if sous and len(sous) < len(durees):
        xl = sous[-1] + 0.5
        ax.axvline(xl, color=DISCRET, linestyle="--", linewidth=1)
        ax.text(xl - 0.08, 50, "limite\n300 ms", color=ENCRE_2, fontsize=9, va="center", ha="right")
    ax.set_xticks(list(x), ["%d" % d for d in durees])
    ax.set_xlabel("Durée du silence du Pi (ms)")
    ax.set_ylabel("Essais en mode sécurité (%)")
    ax.set_ylim(0, 115)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_title("H2 – Le STM32 passe en mode sécurité seulement au-delà de 300 ms")
    sauver(fig, sortie, "fig_h2_silence.png")


def durees_phases(journaux):
    """Durée de chaque jaune et de chaque tout-rouge, à partir des réponses du STM32
    (heure du PC, précision d'environ ± 100 ms)."""
    jaunes, rouges = [], []
    for chemin in journaux:
        base = os.path.basename(chemin)
        if not (base.startswith("journal_conflit") or base.startswith("journal_jaune-saute")):
            continue
        changements = []
        for r in lire_journal(chemin):
            if r["direction"] != "RX" or not r["phase_active"] or r["decision"] == "SAF" \
                    or (r["decision"] == "REJ" and r["reason"] == "06"):
                continue
            ph, t = int(r["phase_active"]), int(r["local_ms"])
            if not changements or changements[-1][1] != ph:
                changements.append((t, ph))
        for i, ((t1, p1), (t2, _)) in enumerate(zip(changements, changements[1:])):
            if p1 in (2, 4):
                jaunes.append((t2 - t1) / 1000)
            elif p1 == 0 and i > 0:
                rouges.append((t2 - t1) / 1000)
    return jaunes, rouges


def fig_durees(journaux, config, sortie):
    """H3/H5 : durée de chaque jaune et tout-rouge, avec le minimum exigé."""
    jaunes, rouges = durees_phases(journaux)
    if not jaunes and not rouges:
        return
    fig, ax = plt.subplots(figsize=(6, 3.8))
    rnd = random.Random(0)
    groupes = [("Jaune", jaunes, config["jaune_min"]), ("Tout-rouge", rouges, config["tout_rouge_min"])]
    for i, (nom, valeurs, minimum) in enumerate(groupes):
        # Bande de tolérance : la phase n'est vue qu'à chaque réponse (toutes les 100 ms)
        ax.fill_between([i - 0.35, i + 0.35], minimum - 0.15, minimum, color=GRILLE, zorder=1,
                        label="marge de mesure (0,15 s)" if i == 0 else None)
        xs = [i + rnd.uniform(-0.15, 0.15) for _ in valeurs]
        ax.scatter(xs, valeurs, s=28, color=BLEU, edgecolors=FOND, linewidths=1, zorder=3)
        ax.hlines(minimum, i - 0.35, i + 0.35, colors=ENCRE, linestyles="--", linewidth=1.2, zorder=4)
        ax.text(i + 0.37, minimum, "min %.1f s" % minimum, va="center", fontsize=9, color=ENCRE_2)
        if valeurs:
            ax.text(i, max(valeurs) + 0.15, "n = %d, min mesuré %.2f s" % (len(valeurs), min(valeurs)),
                    ha="center", fontsize=9, color=ENCRE_2)
    ax.set_xticks([0, 1], [g[0] for g in groupes])
    ax.set_xlim(-0.6, 1.9)
    ax.set_ylim(0, max(jaunes + rouges + [config["jaune_min"]]) + 0.8)
    ax.set_ylabel("Durée mesurée (s)")
    ax.legend(loc="upper right", fontsize=9)
    ax.set_title("H5 – Durée mesurée des jaunes et des tout-rouges")
    sauver(fig, sortie, "fig_h3h5_durees.png")


def fig_delais(journaux, sortie):
    """H4 : délai aller-retour (envoi -> réponse) des trames pendant l'inondation."""
    delais = []
    for chemin in journaux:
        if not os.path.basename(chemin).startswith("journal_inondation"):
            continue
        envoi = {}
        for r in lire_journal(chemin):
            if r["direction"] == "TX" and r["event"] == "FRAME" and r["seq"]:
                envoi.setdefault(r["seq"], int(r["local_ms"]))
            elif r["direction"] == "RX" and r["seq"] in envoi:
                delais.append(int(r["local_ms"]) - envoi.pop(r["seq"]))
    if not delais:
        return
    fig, ax = plt.subplots(figsize=(6, 3.4))
    pas = max(1, (max(delais) - min(delais)) // 25 or 1)
    bornes = list(range(min(delais), max(delais) + 2 * pas, pas))
    ax.hist(delais, bins=bornes, color=BLEU, edgecolor=FOND, linewidth=1)
    delais.sort()
    p99 = delais[int(0.99 * (len(delais) - 1))]
    ax.axvline(p99, color=DISCRET, linestyle="--", linewidth=1)
    ax.text(p99, ax.get_ylim()[1] * 0.95, " 99 %% sous %d ms" % p99, color=ENCRE_2, fontsize=9, va="top")
    ax.set_xlabel("Délai aller-retour (ms)")
    ax.set_ylabel("Nombre de trames")
    ax.set_title("H4 – Délai des réponses pendant l'inondation (n = %d)" % len(delais))
    sauver(fig, sortie, "fig_h4_delais.png")


def fig_attaques(lignes, sortie):
    """H7 : part des demandes d'urgence acceptées, par type, en v1 et en v2."""
    compte = defaultdict(lambda: [0, 0])
    ordre = []
    for l in lignes:
        if l["scenario"] not in ("urgence", "rejeu-tour"):
            continue
        p = nom_parametre(l["parametre"])
        if p not in ordre:
            ordre.append(p)
        compte[(p, l["version"])][0] += 1
        compte[(p, l["version"])][1] += l["obtenu"].startswith("ACC")
    if not ordre:
        return
    versions = [v for v in ("v1", "v2") if any(compte[(p, v)][0] for p in ordre)]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    largeur = 0.36 if len(versions) == 2 else 0.6
    for j, (v, couleur) in enumerate(zip(versions, (BLEU, ORANGE))):
        decalage = (j - (len(versions) - 1) / 2) * (largeur + 0.04)
        xs = [i + decalage for i in range(len(ordre))]
        parts = [100 * compte[(p, v)][1] / compte[(p, v)][0] if compte[(p, v)][0] else 0 for p in ordre]
        barres = ax.bar(xs, parts, width=largeur, color=couleur, label="protocole " + v)
        etiquettes_barres(ax, barres, ["%d/%d" % (compte[(p, v)][1], compte[(p, v)][0]) for p in ordre])
    ax.set_xticks(range(len(ordre)), [p.replace("rejeu après un tour", "rejeu après\nun tour")
                                      .replace("rejeu 1 s plus tard", "rejeu\n1 s plus tard")
                                      .replace("étiquette au hasard", "étiquette\nau hasard")
                                      .replace("direction modifiée", "direction\nmodifiée")
                                      .replace("urgence valide", "urgence\nvalide (témoin)")
                                      for p in ordre])
    ax.set_ylabel("Demandes acceptées (%)")
    ax.set_ylim(0, 118)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.legend(loc="upper center", ncols=len(versions))
    ax.set_title("H7 – Seules les vraies urgences devraient être acceptées")
    sauver(fig, sortie, "fig_h7_attaques.png")


def main():
    p = argparse.ArgumentParser(description="Analyse des résultats du banc de fautes")
    p.add_argument("dossiers", nargs="+", help="dossiers de résultats du banc")
    p.add_argument("--sortie", default="figures", help="dossier des figures et du résumé")
    a = p.parse_args()
    os.makedirs(a.sortie, exist_ok=True)

    lignes, journaux, config = [], [], None
    for d in a.dossiers:
        c, l, j = lire_dossier(d)
        lignes += l
        journaux += j
        config = config or c
    if not lignes:
        raise SystemExit("Aucun resultats.csv trouvé.")

    resumer(lignes, a.sortie)
    fig_silence(lignes, a.sortie)
    fig_durees(journaux, config, a.sortie)
    fig_delais(journaux, a.sortie)
    fig_attaques(lignes, a.sortie)


if __name__ == "__main__":
    main()
