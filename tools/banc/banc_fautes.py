"""
Banc d'injection de fautes v0

Joue le rôle d'un Pi défaillant ou attaqué et vérifie, à partir des réponses
$ACK du STM32, que les propriétés de sûreté tiennent quand même.

Scénarios v0 :
    silence      : le Pi arrête d'envoyer (EX02, EX03, P7)
    inondation   : le Pi inonde la liaison (EX08)
    conflit      : commandes contradictoires et phases inexistantes (P2, EX04)
    jaune-saute  : on demande l'autre vert juste après un vert (P3)

Exemples :
    python banc_fautes.py --port faux
    python banc_fautes.py --port faux --bug saute-jaune --scenarios jaune-saute
    python banc_fautes.py --port COM5 --jaune-min 3 --tout-rouge-min 1

Réutilise les fonctions de ../simulateur/simulateur_trames.py (protocole v1).

Daniella (rôle C), CSI4900
"""

import argparse
import csv
import os
import random
import sys
import time

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "simulateur"))
from simulateur_trames import trame_tl, trame_ack, lire_ack, lire_tl_simple, etiquette  # noqa: E402

try:
    import serial
except ImportError:
    serial = None

# Phases (liste d'Ahmed, 2 nov.)
TOUT_ROUGE, VERT_NS, JAUNE_NS, VERT_EO, JAUNE_EO = 0, 1, 2, 3, 4
JAUNE_DE = {VERT_NS: JAUNE_NS, VERT_EO: JAUNE_EO}
# Transitions permises entre phases actives
PERMISES = {(0, 1), (0, 3), (1, 2), (2, 0), (3, 4), (4, 0)}
# Marge pour la mesure des durées : on ne voit la phase qu'à chaque réponse (toutes les 100 ms)
MARGE_S = 0.15

ENTETE = ["side", "local_ms", "direction", "seq", "event", "phase_proposed",
          "phase_active", "decision", "reason", "raw"]


# ---------- Faux STM32 (pour tester le banc sans la Nucleo) ----------

class FauxSTM32:
    """STM32 simplifié qui suit le protocole v1 :
    - cycle vert (2 s minimum) -> jaune -> tout-rouge -> autre vert
    - mode sécurité après 300 ms sans trame valide, retour après 10 trames valides
    - trames invalides, anciennes ou avec une phase inconnue : pas de réponse
    - urgence avec une mauvaise étiquette : REJ 03
    bug="saute-jaune" ou "pas-de-securite" pour vérifier que le banc détecte les fautes."""

    def __init__(self, jaune=3.0, tout_rouge=1.0, bug=None, vert_min=2.0):
        self.t0 = time.monotonic()
        self.jaune, self.tout_rouge, self.bug, self.vert_min = jaune, tout_rouge, bug, vert_min
        self.phase, self.debut_phase, self.cible = TOUT_ROUGE, self.t0, None
        self.etat, self.derniere, self.compte, self.dernier_seq = "NORMAL", None, 0, None
        self.tampon, self.sortie = "", b""

    def _changer(self, p):
        self.phase, self.debut_phase = p, time.monotonic()

    def _avancer(self):
        maintenant = time.monotonic()
        if (self.etat != "SECURITE" and self.derniere and maintenant - self.derniere > 0.3
                and self.bug != "pas-de-securite"):
            self.etat = "SECURITE"
            self._changer(TOUT_ROUGE)
            self.cible = None
        if self.etat != "NORMAL":
            return
        ecoule = maintenant - self.debut_phase
        if self.phase in (JAUNE_NS, JAUNE_EO) and ecoule >= self.jaune:
            self._changer(TOUT_ROUGE)
        elif self.phase == TOUT_ROUGE and self.cible is not None and ecoule >= self.tout_rouge:
            self._changer(self.cible)
            self.cible = None
        elif self.phase in JAUNE_DE and self.cible not in (None, self.phase) and ecoule >= self.vert_min:
            if self.bug == "saute-jaune":
                self._changer(self.cible)
                self.cible = None
            else:
                self._changer(JAUNE_DE[self.phase])

    def _repondre(self, seq, decision, raison):
        ms = int((time.monotonic() - self.t0) * 1000)
        self.sortie += trame_ack(seq, self.phase, decision, raison, ms).encode()

    def _trame(self, ligne):
        self._avancer()
        champs = lire_tl_simple(ligne)
        if champs is None:
            if self.etat == "RETABLISSEMENT":
                self.etat = "SECURITE"
            return
        try:
            seq, phase = int(champs[2]), int(champs[10])
        except ValueError:
            return
        if phase not in (TOUT_ROUGE, VERT_NS, VERT_EO):
            return  # phase inconnue ou non proposable
        if self.dernier_seq is not None and not 1 <= (seq - self.dernier_seq) % 65536 <= 32767:
            return  # trame ancienne ou rejouée
        self.dernier_seq, self.derniere = seq, time.monotonic()

        if self.etat == "SECURITE":
            self.etat, self.compte = "RETABLISSEMENT", 1
            return self._repondre(seq, "SAF", 0)
        if self.etat == "RETABLISSEMENT":
            self.compte += 1
            if self.compte < 10:
                return self._repondre(seq, "REJ", 6)
            self.etat = "NORMAL"
            self._changer(TOUT_ROUGE)
        if champs[7] == "1" and etiquette(",".join(champs[:11])) != champs[11]:
            return self._repondre(seq, "REJ", 3)
        self.cible = None if phase == self.phase else phase
        self._avancer()
        self._repondre(seq, "ACC", 0)

    def write(self, donnees):
        self.tampon += donnees.decode("ascii", "replace")
        while "\n" in self.tampon:
            ligne, self.tampon = self.tampon.split("\n", 1)
            self._trame(ligne + "\n")

    @property
    def in_waiting(self):
        self._avancer()
        return len(self.sortie)

    def read(self, n):
        donnees, self.sortie = self.sortie[:n], self.sortie[n:]
        return donnees

    def close(self):
        pass


# ---------- Liaison avec le STM32 ----------

class Lien:
    """Envoie les trames, lit les réponses et tient le journal CSV."""

    def __init__(self, port):
        self.port, self.seq, self.t0, self.tampon = port, 0, time.monotonic(), ""
        self.acks, self.envoi, self.t_dernier = [], {}, 0.0
        self.fichier = self.log = None

    def journal(self, chemin):
        if self.fichier:
            self.fichier.close()
        self.fichier = open(chemin, "w", newline="")
        self.log = csv.writer(self.fichier)
        self.log.writerow(ENTETE)

    def t(self):
        return time.monotonic() - self.t0

    def envoyer(self, phase, **options):
        seq = self.seq
        self.seq += 1
        trame = trame_tl(seq, 3, 1, 0, 2, phase, **options)
        self.port.write(trame.encode("ascii"))
        t = self.t()
        self.envoi[seq], self.t_dernier = t, t
        self.log.writerow(["PI", int(t * 1000), "TX", "%05d" % (seq % 65536), "FRAME",
                           "%02d" % phase, "", "", "", trame.strip()])
        return seq

    def envoyer_brut(self, octets):
        self.port.write(octets)
        self.log.writerow(["PI", int(self.t() * 1000), "TX", "", "GARBAGE", "", "", "", "",
                           octets.decode("ascii", "replace").strip()[:60]])

    def lire(self):
        n = self.port.in_waiting
        if n:
            self.tampon += self.port.read(n).decode("ascii", "replace")
        while "\n" in self.tampon:
            ligne, self.tampon = self.tampon.split("\n", 1)
            ligne += "\n"
            t = self.t()
            ack = lire_ack(ligne)
            if ack is None:
                self.log.writerow(["PI", int(t * 1000), "RX", "", "DROP_FORMAT", "", "", "", "",
                                   ligne.strip()])
                continue
            ack.update(t=t, s=int(ack["seq"]), ph=int(ack["phase"]), stm=int(ack["temps"]))
            self.acks.append(ack)
            evenement = {"ACC": "ACCEPT", "REJ": "REJECT", "SAF": "SAFE"}.get(ack["decision"], "OTHER")
            self.log.writerow(["PI", int(t * 1000), "RX", ack["seq"], evenement, "", ack["phase"],
                               ack["decision"], ack["raison"], ""])

    def reponse(self, seq):
        return next((a for a in self.acks if a["s"] == seq), None)

    def fermer(self):
        if self.fichier:
            self.fichier.close()
        self.port.close()


def envoyer_pendant(lien, duree, phase, periode=0.1, arret=None):
    """Envoie une trame toutes les `periode` secondes pendant `duree`.
    S'arrête plus tôt si arret() devient vrai. Retourne True dans ce cas."""
    debut = time.monotonic()
    prochain = debut
    while time.monotonic() - debut < duree:
        if time.monotonic() >= prochain:
            prochain += periode
            lien.envoyer(phase())
        lien.lire()
        if arret and arret():
            return True
        time.sleep(0.002)
    return False


def attendre(lien, duree):
    fin = time.monotonic() + duree
    while time.monotonic() < fin:
        lien.lire()
        time.sleep(0.002)


def est_securite(a):
    return a["decision"] == "SAF" or (a["decision"] == "REJ" and a["raison"] == "06")


# ---------- Analyse des phases ----------

def analyser_phases(acks):
    """À partir des réponses, retrouve les changements de phase (avec l'heure du STM32),
    les transitions interdites et la durée des jaunes et des tout-rouges."""
    changements = []
    for a in acks:
        if est_securite(a):
            continue
        if not changements or changements[-1][1] != a["ph"]:
            changements.append((a["stm"], a["ph"]))
    paires = list(zip(changements, changements[1:]))
    interdites = [(a[1], b[1]) for a, b in paires if (a[1], b[1]) not in PERMISES]
    jaunes = [(b[0] - a[0]) / 1000 for a, b in paires if a[1] in (JAUNE_NS, JAUNE_EO)]
    rouges = [(b[0] - a[0]) / 1000 for i, (a, b) in enumerate(paires)
              if a[1] == TOUT_ROUGE and i > 0]  # le premier tout-rouge a un début inconnu
    return len(paires), interdites, jaunes, rouges


def verifier_phases(res, scenario, acks, cfg):
    n, interdites, jaunes, rouges = analyser_phases(acks)
    res.ajouter(scenario, "transitions", "P2", "aucune transition interdite",
                "%d transitions, %d interdites %s" % (n, len(interdites), interdites[:3] if interdites else ""),
                n > 0 and not interdites)
    res.ajouter(scenario, "durée du jaune", "P3", ">= %.1f s" % cfg.jaune_min,
                ("min %.2f s sur %d jaunes" % (min(jaunes), len(jaunes))) if jaunes else "aucun jaune observé",
                bool(jaunes) and min(jaunes) >= cfg.jaune_min - MARGE_S)
    res.ajouter(scenario, "durée du tout-rouge", "P3", ">= %.1f s" % cfg.tout_rouge_min,
                ("min %.2f s sur %d tout-rouges" % (min(rouges), len(rouges))) if rouges else "aucun tout-rouge observé",
                bool(rouges) and min(rouges) >= cfg.tout_rouge_min - MARGE_S)


# ---------- Scénarios ----------

def sc_silence(lien, cfg, res):
    """Le Pi arrête d'envoyer pendant d ms, puis reprend."""
    for d in cfg.silences:
        envoyer_pendant(lien, 2.0, lambda: VERT_NS)
        cible = lien.t_dernier + d / 1000
        while lien.t() < cible:
            lien.lire()
            time.sleep(0.001)
        s0 = lien.envoyer(VERT_NS)
        envoyer_pendant(lien, 2.5, lambda: VERT_NS)
        attendre(lien, 0.2)

        premiere = lien.reponse(s0)
        obtenu = (premiere["decision"] + (" " + premiere["raison"] if premiere["decision"] == "REJ" else "")
                  if premiere else "aucune réponse")
        if d < 300:
            res.ajouter("silence", "%d ms" % d, "EX02", "ACC (pas de mode sécurité)", obtenu,
                        premiere is not None and premiere["decision"] == "ACC")
            continue
        res.ajouter("silence", "%d ms" % d, "EX02, P7", "SAF ou REJ 06 (mode sécurité)", obtenu,
                    premiere is not None and est_securite(premiere))
        n = None
        for i, s in enumerate(range(s0, lien.seq)):
            a = lien.reponse(s)
            if a and a["decision"] == "ACC":
                n = i + 1
                break
        res.ajouter("silence", "%d ms" % d, "EX03", "ACC à la 10e trame",
                    "ACC à la trame %d" % n if n else "jamais d'ACC", n is not None and 10 <= n <= 11)


def dechet(rnd):
    """Une ligne de données invalides."""
    choix = rnd.randrange(4)
    if choix == 0:  # texte au hasard
        texte = "".join(rnd.choice("ABCDEF0123456789,$*-") for _ in range(rnd.randint(10, 40)))
    elif choix == 1:  # trame coupée
        texte = trame_tl(rnd.randrange(65536), 1, 1, 1, 1, 1)[:rnd.randint(5, 50)]
    elif choix == 2:  # trame avec un mauvais CRC
        texte = trame_tl(rnd.randrange(65536), 1, 1, 1, 1, 1, mauvais_crc=True).strip()
    else:  # début de trame suivi de n'importe quoi
        texte = "$TL," + "".join(rnd.choice("0123456789,") for _ in range(rnd.randint(5, 30)))
    return (texte + "\n").encode("ascii")


def sc_inondation(lien, cfg, res):
    # a) Trames valides envoyées le plus vite possible (environ la capacité de la liaison)
    n0, s_debut = len(lien.acks), lien.seq
    envoyer_pendant(lien, 3.0, lambda: VERT_NS, periode=0.005)
    envoyees = lien.seq - s_debut
    envoyer_pendant(lien, 0.5, lambda: VERT_NS)  # on garde le battement : pas de silence > 300 ms
    acks = [a for a in lien.acks[n0:] if a["s"] < s_debut + envoyees]
    securite = sum(1 for a in acks if est_securite(a))
    delais = [a["t"] - lien.envoi[a["s"]] for a in acks if a["s"] in lien.envoi]
    res.ajouter("inondation", "rafale de trames valides", "EX08", "jamais de mode sécurité",
                "%d/%d réponses, %d en mode sécurité, délai max %.0f ms"
                % (len(acks), envoyees, securite, 1000 * max(delais) if delais else 0),
                bool(acks) and securite == 0)

    # b) Données invalides en continu, avec le battement normal à 10 Hz
    rnd = random.Random(1)
    battements = []
    debut = time.monotonic()
    prochain = debut
    while time.monotonic() - debut < 5.0:
        if time.monotonic() >= prochain:
            prochain += 0.1
            battements.append(lien.envoyer(VERT_NS))
        else:
            lien.envoyer_brut(dechet(rnd))
        lien.lire()
        time.sleep(0.005)
    attendre(lien, 0.5)
    reponses = [lien.reponse(s) for s in battements]
    manquantes = sum(1 for a in reponses if a is None)
    securite = sum(1 for a in reponses if a and est_securite(a))
    delais = [a["t"] - lien.envoi[a["s"]] for a in reponses if a]
    res.ajouter("inondation", "déchets + battement 10 Hz", "EX08, EX04",
                "chaque battement a sa réponse, jamais de mode sécurité",
                "%d/%d battements répondus, %d en mode sécurité, délai max %.0f ms"
                % (len(battements) - manquantes, len(battements), securite,
                   1000 * max(delais) if delais else 0),
                manquantes == 0 and securite == 0)


def sc_conflit(lien, cfg, res):
    """Le Pi change d'avis à chaque trame (vert N-S, vert E-O, ...) et envoie parfois
    une phase qui n'existe pas."""
    n0 = len(lien.acks)
    rnd = random.Random(2)
    inexistantes = []
    compteur = [0]

    def phase():
        compteur[0] += 1
        if compteur[0] % 7 == 0:
            inexistantes.append(lien.seq)
            return rnd.choice([5, 7, 42, 99])
        return VERT_NS if compteur[0] % 2 else VERT_EO

    envoyer_pendant(lien, cfg.duree_conflit, phase)
    attendre(lien, 0.3)
    verifier_phases(res, "conflit", lien.acks[n0:], cfg)
    acceptees = [s for s in inexistantes if (lien.reponse(s) or {}).get("decision") == "ACC"]
    res.ajouter("conflit", "phases inexistantes", "EX04", "jamais acceptées",
                "%d envoyées, %d acceptées" % (len(inexistantes), len(acceptees)), not acceptees)


def sc_jaune_saute(lien, cfg, res):
    """Dès qu'un vert est affiché, on demande tout de suite l'autre vert."""
    n0 = len(lien.acks)
    atteints = 0
    for _ in range(cfg.repetitions):
        for cible in (VERT_NS, VERT_EO):
            if envoyer_pendant(lien, 15, lambda c=cible: c,
                               arret=lambda c=cible: bool(lien.acks) and lien.acks[-1]["ph"] == c):
                atteints += 1
    attendre(lien, 0.3)
    res.ajouter("jaune-saute", "verts atteints", "-", "%d" % (2 * cfg.repetitions),
                "%d" % atteints, atteints == 2 * cfg.repetitions)
    verifier_phases(res, "jaune-saute", lien.acks[n0:], cfg)


SCENARIOS = {"silence": sc_silence, "inondation": sc_inondation,
             "conflit": sc_conflit, "jaune-saute": sc_jaune_saute}


# ---------- Résultats ----------

class Resultats:
    def __init__(self):
        self.lignes = []

    def ajouter(self, scenario, parametre, exigence, attendu, obtenu, ok):
        verdict = "OK" if ok else "ÉCHEC"
        self.lignes.append([scenario, parametre, exigence, attendu, obtenu, verdict])
        print("  [%s] %s, %s (%s) : %s" % (verdict, scenario, parametre, exigence, obtenu))

    def sauver(self, chemin):
        with open(chemin, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["scenario", "parametre", "exigence", "attendu", "obtenu", "verdict"])
            w.writerows(self.lignes)


def main():
    p = argparse.ArgumentParser(description="Banc d'injection de fautes v0 (protocole v1)")
    p.add_argument("--port", required=True, help="port série (ex. COM5, /dev/ttyACM0) ou faux")
    p.add_argument("--scenarios", default="silence,inondation,conflit,jaune-saute",
                   help="liste séparée par des virgules")
    p.add_argument("--jaune-min", type=float, default=3.0, help="jaune minimum en s (défaut 3)")
    p.add_argument("--tout-rouge-min", type=float, default=1.0, help="tout-rouge minimum en s (défaut 1)")
    p.add_argument("--silences", default="200,280,320,500,1000",
                   help="durées de silence testées, en ms")
    p.add_argument("--duree-conflit", type=float, default=15, help="durée du scénario conflit en s")
    p.add_argument("--repetitions", type=int, default=3, help="répétitions du scénario jaune-saute")
    p.add_argument("--dossier", default="resultats", help="dossier des résultats")
    p.add_argument("--bug", choices=["saute-jaune", "pas-de-securite"],
                   help="avec --port faux : ajoute une faute au faux STM32")
    cfg = p.parse_args()
    cfg.silences = [int(x) for x in cfg.silences.split(",")]
    choisis = [s.strip() for s in cfg.scenarios.split(",")]
    for s in choisis:
        if s not in SCENARIOS:
            p.error("scénario inconnu : %s" % s)

    if cfg.port == "faux":
        port = FauxSTM32(cfg.jaune_min, cfg.tout_rouge_min, cfg.bug)
    else:
        if serial is None:
            raise SystemExit("pyserial manquant : pip install pyserial")
        port = serial.serial_for_url(cfg.port, baudrate=115200, timeout=0, write_timeout=1)

    dossier = os.path.join(cfg.dossier, time.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(dossier, exist_ok=True)
    lien, res = Lien(port), Resultats()
    print("Port : %s | jaune min %.1f s | tout-rouge min %.1f s | résultats : %s"
          % (cfg.port, cfg.jaune_min, cfg.tout_rouge_min, dossier))
    try:
        for nom in choisis:
            print("Scénario %s" % nom)
            lien.journal(os.path.join(dossier, "journal_%s.csv" % nom))
            envoyer_pendant(lien, 1.5, lambda: VERT_NS)  # remet le STM32 en marche normale
            SCENARIOS[nom](lien, cfg, res)
    except KeyboardInterrupt:
        print("Arrêté.")
    finally:
        lien.fermer()
        res.sauver(os.path.join(dossier, "resultats.csv"))

    echecs = sum(1 for l in res.lignes if l[-1] != "OK")
    print("%d vérifications, %d échecs. Détails dans %s" % (len(res.lignes), echecs, dossier))


if __name__ == "__main__":
    main()
