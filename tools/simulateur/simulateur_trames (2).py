"""
Simulateur de trames Pi -> STM32 (protocole v1)

Remplace le Raspberry Pi pour tester le STM32 sans la partie A.
Envoie une trame $TL toutes les 100 ms, lit les réponses $ACK
et enregistre tout dans un fichier CSV.

Exemples :
    python simulateur_trames.py --port COM5
    python simulateur_trames.py --port COM5 --mode silence --apres 5
    python simulateur_trames.py --port COM5 --mode urgence
    python simulateur_trames.py --test            (vérifie le code sans matériel)
    python simulateur_trames.py --port faux --duree 3   (faux STM32, sans matériel)

Daniella (rôle C), CSI4900
"""

import argparse
import binascii
import csv
import hashlib
import hmac
import time

try:
    import serial  # pip install pyserial
except ImportError:
    serial = None

VERSION = "1"
PERIODE_S = 0.100          # 10 Hz
TAILLE_TL = 57
TAILLE_ACK = 37

# Clé de démonstration pour les tests seulement (jamais la vraie clé ici)
# Clé de démonstration commune au Pi et au STM32 (proposée par Jessy le 24 nov.).
# Pour les tests et la démo seulement : la vraie clé ne va jamais dans le dépôt.
CLE_DEMO = bytes.fromhex("39958AF6DEFFFF981D32508F4F8FB2071C44F7A62F956F7C60C60F683B211CC2")

# Phases proposées en boucle en mode normal.
# Numéros proposés (liste d'Ahmed, 2 nov.) :
# 00 tout-rouge, 01 vert N-S, 02 jaune N-S, 03 vert E-O, 04 jaune E-O
# Le Pi ne propose que les verts : les jaunes et tout-rouges sont gérés par le STM32.
CYCLE_PHASES = [1, 3]
SECONDES_PAR_PHASE = 5


# ---------- Construction des trames ----------

def crc16(texte):
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) en 4 chiffres hex."""
    return "%04X" % binascii.crc_hqx(texte.encode("ascii"), 0xFFFF)


def etiquette(corps, cle=CLE_DEMO, epoque=None):
    """Étiquette d'authentification : HMAC-SHA256 tronqué à 16 chiffres hex.
    v1 : HMAC sur les octets 1 à 34 de la trame (virgule avant l'étiquette comprise).
    v2 (epoque donnée) : on ajoute l'époque sur 4 octets, pour bloquer le rejeu
    après le retour à zéro du numéro de séquence (voir protocole-v2.md)."""
    # On signe les caractères entre « $ » et l'étiquette, virgule finale comprise
    # (convention du Pi, 24 nov.) : "TL,1,SSSSS,NN,SS,EE,WW,1,D,CCC,PP,"
    message = (corps + ",").encode("ascii")
    if epoque is not None:
        message += (epoque % 2**32).to_bytes(4, "big")
    return hmac.new(cle, message, hashlib.sha256).hexdigest()[:16].upper()


def trame_tl(seq, n, s, e, w, phase, urgence=False, direction="-", confiance=0,
             cle=CLE_DEMO, fausse_etiquette=False, mauvais_crc=False, epoque=None):
    """Construit une trame $TL de 57 octets.
    epoque : None pour le protocole v1, sinon l'époque du protocole v2."""
    if not urgence:
        direction, confiance = "-", 0
    corps = "TL,%s,%05d,%02d,%02d,%02d,%02d,%d,%s,%03d,%02d" % (
        VERSION, seq % 65536, n, s, e, w, 1 if urgence else 0, direction, confiance, phase)
    if urgence:
        tag = "F" * 16 if fausse_etiquette else etiquette(corps, cle, epoque)
    else:
        tag = "0" * 16
    contenu = corps + "," + tag
    crc = "FFFF" if mauvais_crc else crc16(contenu)
    trame = "$" + contenu + "*" + crc + "\n"
    assert len(trame) == TAILLE_TL, len(trame)
    return trame


def trame_ack(seq, phase_active, decision, raison, temps_ms):
    """Construit une trame $ACK (utilisé par le faux STM32 et les tests)."""
    contenu = "ACK,%s,%05d,%02d,%s,%02d,%08d" % (
        VERSION, seq % 65536, phase_active, decision, raison, temps_ms % 100000000)
    trame = "$" + contenu + "*" + crc16(contenu) + "\n"
    assert len(trame) == TAILLE_ACK, len(trame)
    return trame


# ---------- Lecture des réponses ----------

def lire_ack(ligne):
    """Vérifie une trame $ACK. Retourne un dict, ou None si elle est invalide."""
    if len(ligne) != TAILLE_ACK or not ligne.startswith("$ACK,") or ligne[31] != "*":
        return None
    contenu, crc = ligne[1:31], ligne[32:36]
    if crc16(contenu) != crc:
        return None
    champs = contenu.split(",")
    if len(champs) != 7 or champs[1] != VERSION:
        return None
    return {"seq": champs[2], "phase": champs[3], "decision": champs[4],
            "raison": champs[5], "temps": champs[6]}


# ---------- Faux STM32 (pour tester sans la Nucleo) ----------

def lire_tl_simple(ligne):
    """Vérification minimale d'une $TL, côté faux STM32."""
    if len(ligne) != TAILLE_TL or not ligne.startswith("$TL,") or ligne[51] != "*":
        return None
    if crc16(ligne[1:51]) != ligne[52:56]:
        return None
    return ligne[1:51].split(",")


class FauxSTM32:
    """Se comporte comme un port série branché sur un STM32 simplifié :
    ACC pour une trame valide, REJ 03 pour une mauvaise étiquette,
    aucune réponse pour une trame invalide, mode sécurité après 300 ms de silence."""

    def __init__(self):
        self.debut = time.monotonic()
        self.derniere = None
        self.sortie = b""
        self.en_securite = False

    def write(self, donnees):
        ligne = donnees.decode("ascii")
        champs = lire_tl_simple(ligne)
        if champs is None:
            return  # trame invalide : pas de réponse
        self.derniere = time.monotonic()
        self.en_securite = False
        ms = int((time.monotonic() - self.debut) * 1000)
        seq, phase = int(champs[2]), int(champs[10])
        if champs[7] == "1" and etiquette(",".join(champs[:11])) != champs[11]:
            self.sortie += trame_ack(seq, 0, "REJ", 3, ms).encode()
        else:
            self.sortie += trame_ack(seq, phase, "ACC", 0, ms).encode()

    @property
    def in_waiting(self):
        if (self.derniere and not self.en_securite
                and time.monotonic() - self.derniere > 0.3):
            self.en_securite = True
            print("[faux STM32] 300 ms sans trame valide -> mode sécurité")
        return len(self.sortie)

    def read(self, n):
        donnees, self.sortie = self.sortie[:n], self.sortie[n:]
        return donnees

    def close(self):
        pass


# ---------- Simulateur ----------

def executer(args):
    if args.port == "faux":
        port = FauxSTM32()
    else:
        if serial is None:
            raise SystemExit("pyserial manquant : pip install pyserial")
        port = serial.serial_for_url(args.port, baudrate=115200, timeout=0.01)

    fichier = open(args.csv, "w", newline="")
    log = csv.writer(fichier)
    log.writerow(["side", "local_ms", "direction", "seq", "event", "phase_proposed",
                  "phase_active", "decision", "reason", "raw"])

    debut = time.monotonic()
    seq = 0
    prochain = debut
    tampon = ""
    stats = {"envoyees": 0, "acc": 0, "rej": 0, "saf": 0, "invalides": 0}

    print("Mode : %s | port : %s | CSV : %s" % (args.mode, args.port, args.csv))
    try:
        while True:
            maintenant = time.monotonic()
            t = maintenant - debut
            if args.duree and t >= args.duree:
                break

            # Envoi toutes les 100 ms
            if maintenant >= prochain:
                prochain += PERIODE_S
                silence = args.mode == "silence" and t >= args.apres
                if not silence:
                    phase = CYCLE_PHASES[int(t // SECONDES_PAR_PHASE) % len(CYCLE_PHASES)]
                    if args.mode == "urgence":
                        trame = trame_tl(seq, 3, 1, 0, 2, phase, True, args.direction, 87)
                    elif args.mode == "fausse-urgence":
                        trame = trame_tl(seq, 3, 1, 0, 2, phase, True, args.direction, 87,
                                         fausse_etiquette=True)
                    elif args.mode == "mauvais-crc":
                        trame = trame_tl(seq, 3, 1, 0, 2, phase, mauvais_crc=True)
                    else:
                        trame = trame_tl(seq, 3, 1, 0, 2, phase)
                    port.write(trame.encode("ascii"))
                    stats["envoyees"] += 1
                    log.writerow(["PI", int(t * 1000), "TX", "%05d" % (seq % 65536), "FRAME",
                                  "%02d" % phase, "", "", "", trame.strip()])
                    seq += 1
                elif stats["envoyees"] and not getattr(args, "_annonce", False):
                    print("t = %.1f s : arrêt des trames (le STM32 doit passer en rouge clignotant)" % t)
                    args._annonce = True

            # Lecture des réponses
            if port.in_waiting:
                tampon += port.read(port.in_waiting).decode("ascii", "replace")
            while "\n" in tampon:
                ligne, tampon = tampon.split("\n", 1)
                ligne += "\n"
                ack = lire_ack(ligne)
                ms = int((time.monotonic() - debut) * 1000)
                if ack is None:
                    stats["invalides"] += 1
                    log.writerow(["PI", ms, "RX", "", "DROP_FORMAT", "", "", "", "", ligne.strip()])
                    continue
                stats[ack["decision"].lower()] = stats.get(ack["decision"].lower(), 0) + 1
                evenement = {"ACC": "ACCEPT", "REJ": "REJECT", "SAF": "SAFE"}.get(ack["decision"], "OTHER")
                log.writerow(["PI", ms, "RX", ack["seq"], evenement, "", ack["phase"],
                              ack["decision"], ack["raison"], ""])
                if ack["decision"] != "ACC" and args.verbeux:
                    print("seq %s : %s raison %s" % (ack["seq"], ack["decision"], ack["raison"]))

            time.sleep(0.002)
    except KeyboardInterrupt:
        pass
    finally:
        fichier.close()
        port.close()

    print("Envoyées : %(envoyees)d | ACC : %(acc)d | REJ : %(rej)d | SAF : %(saf)d | "
          "réponses invalides : %(invalides)d" % stats)


# ---------- Tests sans matériel ----------

def tests():
    assert crc16("123456789") == "29B1", "valeur de contrôle du CRC"
    # Exemples du protocole v1
    assert trame_tl(42, 3, 1, 0, 2, 3) == \
        "$TL,1,00042,03,01,00,02,0,-,000,03,0000000000000000*D163\n"
    # Vecteurs de test de Jessy (24 nov.), avec la clé de démonstration
    assert trame_tl(42, 3, 2, 0, 1, 3, True, "W", 85) == \
        "$TL,1,00042,03,02,00,01,1,W,085,03,4E9FA6E3150D427F*B828\n"
    assert trame_tl(43, 3, 2, 0, 1, 3, True, "W", 85) == \
        "$TL,1,00043,03,02,00,01,1,W,085,03,A79A4F6AEB5654E0*0101\n"
    assert trame_tl(1000, 0, 0, 4, 4, 1, True, "N", 100) == \
        "$TL,1,01000,00,00,04,04,1,N,100,01,3690D7E7DCE8653D*0509\n"
    # HMAC-SHA-256 lui-même (RFC 4231, test 2)
    assert hmac.new(b"Jefe", b"what do ya want for nothing?", hashlib.sha256).hexdigest() == \
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    assert trame_ack(42, 3, "ACC", 0, 123456) == "$ACK,1,00042,03,ACC,00,00123456*9364\n"
    assert lire_ack("$ACK,1,00043,00,REJ,03,00123557*E9DE\n")["raison"] == "03"
    assert lire_ack("$ACK,1,00043,00,REJ,03,00123557*0000\n") is None   # mauvais CRC
    assert lire_ack("$ACK,1,0043,00,REJ,03,00123557*E9DE\n") is None    # mauvaise longueur
    assert trame_tl(65537, 0, 0, 0, 0, 1).startswith("$TL,1,00001,")     # retour à zéro
    print("Tous les tests passent.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Simulateur de trames Pi -> STM32 (protocole v1)")
    p.add_argument("--port", help="port série (ex. COM5, /dev/ttyACM0) ou faux pour tester sans STM32")
    p.add_argument("--mode", default="normal",
                   choices=["normal", "silence", "urgence", "fausse-urgence", "mauvais-crc"])
    p.add_argument("--apres", type=float, default=5,
                   help="mode silence : secondes avant d'arrêter d'envoyer (défaut 5)")
    p.add_argument("--direction", default="E", choices=list("NSEW"),
                   help="direction de l'urgence (défaut E)")
    p.add_argument("--duree", type=float, default=0, help="durée en secondes (0 = jusqu'à Ctrl+C)")
    p.add_argument("--csv", default="journal_pi.csv", help="fichier CSV de sortie")
    p.add_argument("--verbeux", action="store_true", help="affiche chaque refus")
    p.add_argument("--test", action="store_true", help="lance les tests sans matériel")
    a = p.parse_args()

    if a.test:
        tests()
    elif not a.port:
        p.error("--port est obligatoire (ou --test)")
    else:
        executer(a)
