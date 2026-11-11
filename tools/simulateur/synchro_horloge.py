"""
Synchronisation d'horloge entre le PC (ou le Pi) et le STM32

Chaque réponse $ACK contient l'heure du STM32 en millisecondes. En comparant
l'heure d'envoi et de réception côté PC avec l'heure du STM32, on estime :
- le décalage entre les deux horloges (offset)
- la dérive (l'écart qui grandit avec le temps, en ppm)
- l'incertitude de la mesure (moitié du plus petit aller-retour)

C'est la méthode de Cristian : on garde les échanges avec l'aller-retour le
plus court, parce que ce sont les plus précis.

Une fois le décalage connu, on peut placer les événements du STM32 sur
l'horloge du PC et mesurer des délais de bout en bout (par exemple, entre
la détection d'une urgence par le Pi et le changement des feux).

Exemples :
    python synchro_horloge.py --port faux
    python synchro_horloge.py --port COM5 --echanges 100

Daniella (rôle C), CSI4900
"""

import argparse
import csv
import time

from simulateur_trames import FauxSTM32, lire_ack, trame_tl

try:
    import serial
except ImportError:
    serial = None


def estimer(echantillons, part=0.2):
    """echantillons : liste de (t_envoi_ms, t_reception_ms, t_stm32_ms).
    Garde la part des échanges les plus rapides, puis calcule le décalage
    et la dérive par une droite des moindres carrés.
    Retourne (decalage_ms, derive_ppm, incertitude_ms, n_gardes)."""
    if not echantillons:
        raise ValueError("aucun échange")
    tries = sorted(echantillons, key=lambda e: e[1] - e[0])
    gardes = tries[:max(2, int(len(tries) * part))]
    xs = [(a + b) / 2 for a, b, _ in gardes]          # milieu de l'échange (heure PC)
    ys = [s - x for (_, _, s), x in zip(gardes, xs)]   # décalage mesuré
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    var = sum((x - mx) ** 2 for x in xs)
    pente = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / var if var else 0.0
    decalage = my - pente * mx                          # décalage au temps 0 du PC
    incertitude = (tries[0][1] - tries[0][0]) / 2
    return decalage, pente * 1e6, incertitude, len(gardes)


def vers_pc(t_stm32_ms, decalage, derive_ppm):
    """Convertit une heure du STM32 en heure du PC (ms)."""
    return (t_stm32_ms - decalage) / (1 + derive_ppm / 1e6)


def mesurer(port, n=50, periode=0.1):
    """Envoie n trames et retourne les échantillons (envoi, réception, STM32)."""
    t0 = time.monotonic()
    envoi, echantillons, tampon = {}, [], ""
    fin = time.monotonic() + n * periode + 0.5
    prochain, seq = time.monotonic(), 0
    while time.monotonic() < fin:
        if seq < n and time.monotonic() >= prochain:
            prochain += periode
            port.write(trame_tl(seq, 0, 0, 0, 0, 1).encode("ascii"))
            envoi[seq] = (time.monotonic() - t0) * 1000
            seq += 1
        if port.in_waiting:
            tampon += port.read(port.in_waiting).decode("ascii", "replace")
        while "\n" in tampon:
            ligne, tampon = tampon.split("\n", 1)
            recu = (time.monotonic() - t0) * 1000
            ack = lire_ack(ligne + "\n")
            if ack and int(ack["seq"]) in envoi:
                echantillons.append((envoi[int(ack["seq"])], recu, int(ack["temps"])))
        time.sleep(0.001)
    return echantillons


def main():
    p = argparse.ArgumentParser(description="Synchronisation d'horloge PC - STM32")
    p.add_argument("--port", required=True, help="port série (ex. COM5) ou faux")
    p.add_argument("--echanges", type=int, default=50)
    p.add_argument("--csv", default="synchro.csv", help="fichier des échanges")
    a = p.parse_args()

    if a.port == "faux":
        port = FauxSTM32()
        time.sleep(0.25)  # le faux STM32 démarre un peu avant le PC : décalage connu d'environ 250 ms
    else:
        if serial is None:
            raise SystemExit("pyserial manquant : pip install pyserial")
        port = serial.serial_for_url(a.port, baudrate=115200, timeout=0)

    echantillons = mesurer(port, a.echanges)
    port.close()
    with open(a.csv, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["envoi_pc_ms", "reception_pc_ms", "stm32_ms", "aller_retour_ms"])
        for e in echantillons:
            w.writerow(["%.2f" % e[0], "%.2f" % e[1], e[2], "%.2f" % (e[1] - e[0])])

    decalage, derive, incertitude, n = estimer(echantillons)
    print("%d échanges, %d gardés" % (len(echantillons), n))
    print("Décalage : %.1f ms (heure STM32 = heure PC + décalage)" % decalage)
    print("Dérive : %.0f ppm" % derive)
    print("Incertitude : ± %.1f ms" % incertitude)


if __name__ == "__main__":
    main()
