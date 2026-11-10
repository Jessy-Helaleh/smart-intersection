# Notes de progression — Rôle A (QNX / Raspberry Pi 4)

## 2026-11-09 — Réseau Ethernet et Camera Module 3

### Problème
Après réception de la Camera Module 3, impossible de se connecter au Pi en SSH
(`ssh: Could not resolve hostname qnxpi.local`), même après avoir re-flashé la carte SD.

### Diagnostic
1. **Carte SD.** Un premier re-flash avait utilisé le mauvais fichier (archive `.tar.gz`
   au lieu de l'image). Le bon fichier est
   `C:\Users\jessy\qnx800\images\rpi4\rpi4\rpi4.img` (~12 Go). Re-flashé avec
   Raspberry Pi Imager, option *Use custom*. La gestion des disques Windows confirme
   ensuite les partitions : boot FAT de 800 Mo, puis les partitions QNX.
2. **Matériel.** Test avec Raspberry Pi OS sur la même carte : le Pi démarre
   normalement et répond en Wi-Fi. Le Pi, l'alimentation et le câble fonctionnent.
3. **Cause réelle.** Sous Raspberry Pi OS, `ip addr show eth0` montre le lien actif
   (`LOWER_UP`) mais aucune adresse IPv4, et `nmcli` renvoie
   « IP configuration could not be reserved ». **Le partage de connexion Internet
   de Windows (ICS) ne distribue plus d'adresses DHCP** sur le câble, même s'il
   apparaît activé (Ethernet 2 = 192.168.137.1, service ICS et pare-feu actifs).
   QNX dépendait de ce même DHCP, d'où l'échec de connexion.

### Solution : adresse IP fixe sur le câble
Le Pi n'attend plus d'adresse de Windows. Ajouté à la fin de
`/system/etc/dhcpcd/dhcpcd.conf` (une copie de l'original est conservée dans
`dhcpcd.conf.bak`) :
```
interface genet0
static ip_address=192.168.137.50/24
```
Vérifié après redémarrage : `ping 192.168.137.50` répond (< 1 ms).

**Connexion :** `ssh -m hmac-sha2-256 qnxuser@192.168.137.50` (mot de passe `qnxuser`)

Fonctionne partout (université, maison) sans Wi-Fi. Côté laptop, Ethernet 2 doit
avoir l'adresse 192.168.137.1 (fournie par le partage ICS sur Wi-Fi 2).

En secours, le Wi-Fi est configuré dans `wpa_supplicant.conf` sur la partition boot
de la carte (réseau maison). On peut alors se connecter avec `qnxpi.local`.

### Camera Module 3 sous QNX : fonctionnelle ✅
- Config : `/etc/config/sensor/sensor_rpi4.conf`. **SENSOR_UNIT_3 = imx708**
  (Camera Module 3), avec ISP activé et format nv12.
- Test sans écran : `camera_example1_callback -u 3` affiche les moyennes des
  canaux par image (ex. `109.5, 127.3, 124.9`, ~11 ms par image). Le flux vidéo est
  bien reçu.
- Avec un écran HDMI : `camera_mux -n 1 -u 3`.
- Également confirmée sous Raspberry Pi OS : `rpicam-hello --list-cameras` →
  `imx708 [4608x2592]`.
- Branchement : port **CAMERA** (entre micro-HDMI et prise audio), contacts
  métalliques côté HDMI.

### À retenir
- Ne jamais débrancher le Pi sans précaution. Faire `su root -c sync`, attendre
  quelques secondes, puis débrancher. Sous QNX, `shutdown` **redémarre** le Pi.
- Après un re-flash, l'empreinte SSH change. Utiliser `ssh-keygen -R <hôte>` pour
  effacer l'ancienne.
- Mot de passe root du QSTI : `root`.
