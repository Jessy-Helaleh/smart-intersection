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

## 2026-11-21 — Caméra au-dessus de la maquette, comptage des voitures, test du son

### Caméra : image noire
1. `./car_counter -s snap.bmp` donnait une image entièrement noire (tous les pixels à 0).
   Première cause : le programme sauvegardait la toute première image, avant que
   l'exposition automatique se règle.
2. Après le montage de la caméra, `camera_example1_callback -u 3` donnait une luminance
   moyenne de **0,27** (contre ~109 le 9 nov.), même avec une lampe de poche dans l'objectif.
   **Cause : la nappe s'était desserrée en manipulant la caméra.** Pi éteint
   (`su root -c sync`, puis débranché), nappe réinsérée aux deux bouts + petit connecteur
   du capteur pressé → moyenne **93,8**.
3. `car_counter -s` restait noir alors que l'exemple QNX voyait 93. Nouvelle version de
   `car_counter.c` : n'impose plus le format (prend celui de la caméra, comme l'exemple),
   attend au moins 60 images **et** une image non noire, copie l'image avant de l'écrire,
   et affiche la luminosité toutes les 10 images. Résultat : luminosité stable à 94 dès
   l'image 30, instantané correct.
- À retenir : manipuler la nappe doucement, la scotcher en courbe sans tirer sur les
  connecteurs. Tester d'abord avec `camera_example1_callback -u 3` (luminance ≈ 90-110 = OK).
- Compilation croisée sur le portable (le Pi n'a pas les en-têtes de la caméra) :
  ```
  %USERPROFILE%\qnx800\qnxsdp-env.bat
  qcc -Vgcc_ntoaarch64le car_counter.c -o car_counter -lcamapi -lsocket
  scp -o MACs=hmac-sha2-256 car_counter zones.txt qnxuser@192.168.137.50:~/
  ```

### Placement de la caméra
- Vue inclinée (pas parfaitement du dessus), mais les 4 approches sont entièrement visibles
  jusqu'au bord du plateau. Image 2304 × 1296.
- `car_counter.c` accepte maintenant des **zones à 4 coins** (quadrilatères) en plus des
  rectangles, pour une vue inclinée. Format de `zones.txt` : `N x1 y1 x2 y2 x3 y3 x4 y4`
  (fractions de l'image). Zones tracées de la ligne du passage piéton jusqu'au bord du
  plateau ; voir `vision_qnx/zones_overlay.jpg`. N = haut, E = droite, S = bas, O = gauche
  (N-S et E-O sont les deux axes).
- Premier tracé : les zones commençaient trop loin du passage piéton, et les voitures
  arrêtées au feu étaient en partie dehors → zones ramenées jusqu'au passage piéton.

### Comptage des voitures sur la maquette réelle
Commande : `./car_counter -z zones.txt -T 20` (plateau **vide** jusqu'à « Background learned »).
Résultats détaillés dans la feuille « Car counting test — Nov 21 ».
- **Version 1 : 8 configurations correctes sur 10.** Les deux erreurs comptent trop :
  - 3/1/0/0 compté 4/1/0/0 : une voiture coupée en deux (vitres ou bandes sombres,
    proches du noir du plateau) ;
  - 1/1/1/1 compté 2/3/3/1 : test fait vers 17 h 30, après le coucher du soleil. L'arrière-plan
    avait été appris à la lumière du jour, donc le changement d'éclairage crée de faux objets.
- **Correction :** les morceaux d'une même voiture sont réunis (dilatation de 1 case de la
  grille 160 × 90, option `-d`). Deux voitures doivent être séparées d'environ 1-2 cm pour
  compter comme deux. Auto-test ajouté : une voiture coupée par une bande compte 1 (2 sans
  la correction).
- **Version 2 : 3 configurations sur 3 correctes** (3/1/0/0, 1/1/1/1 et 1/1/2/1 avec 5 voitures),
  après avoir relancé l'apprentissage de l'arrière-plan. **Total : 11 / 13.**
- `-T 20` (au lieu de 30) pour détecter la voiture rouge foncé sur le plateau noir.
  Les voitures claires sont plus fiables.

### Éclairage
- L'arrière-plan est réappris à chaque lancement, donc un autre local (université) n'est
  pas un problème en soi. Ce qui compte : un éclairage **stable pendant** le fonctionnement.
- Relancer `car_counter` (plateau vide) dès que la lumière change.
- Pour la démo : apporter une lampe à LED fixée au support de la caméra, pour que
  l'éclairage soit le même partout. Ne pas placer les DEL des feux sur les routes (zones).

### Son : micro USB du portable → Pi
- Python installé sur le portable Asus (Python 3.15, gestionnaire d'installation de python.org),
  puis `py -m pip install sounddevice`.
- Pi : `python3 recv_audio.py --seconds 20 --out siren_test.wav`
  Portable : `py role-a\audio\send_audio.py --device 1` (1 = USB PnP Sound Device, par défaut).
- **Fonctionne de bout en bout** : le Pi reçoit le flux et la sirène est audible dans le
  fichier enregistré. Niveau faible (~30 sans son proche) : régler le volume d'entrée du
  micro à 100 % dans Windows et placer le haut-parleur à 20-50 cm du micro.
- L'erreur `ConnectionAbortedError` côté portable est normale quand on arrête le Pi.

### Décision des feux en direct (sans STM32)
`pi_link.py` affiche maintenant une ligne claire à chaque changement de feu
(`-> GREEN E-W (waiting N-S=0, E-W=5)`) et écrit un événement `DECISION` dans le journal CSV.
Nouveau mode `--fixed-cycle 30` : cycle fixe de 30 s par axe, sans tenir compte des comptes
(référence pour H2).

Test sur la maquette, deux fenêtres SSH : `./car_counter -z zones.txt -T 20` et
`python3 pi_link.py --dry-run`.
- Voitures ajoutées sur E-O alors que N-S est vide → passage au vert E-O (9,8 s).
- À 44,9 s, passage au vert N-S alors que E-O avait 3 voitures et N-S 1 : c'est le **vert
  maximal de 30 s** (E-O vert depuis 35 s), pour que personne n'attende indéfiniment.
  Pression maximale bornée par un vert minimal de 5 s et un vert maximal de 30 s.

### Détection du gyrophare (règle, sans apprentissage)
**Faisabilité.** 6 instantanés de la voiture de police, gyrophare allumé : la lumière sature
le capteur. Pixels très clairs sur le toit : 711 à 981 quand la lumière est allumée, 370 à 455
quand elle est éteinte (environ 2 fois plus). Les instantanés sont en niveaux de gris parce
que `car_counter -s` n'enregistre que la luminance ; la couleur reste disponible dans le plan
UV de chaque image. Au centre, la lumière apparaît blanche (saturée).

**Méthode** (dans `car_counter.c`) : pour chaque zone et chaque image, on compte les pixels
très clairs (luminance ≥ 245, un pixel sur 2 en x et en y). Un gyrophare fait monter et
descendre ce nombre de façon répétée ; une voiture blanche ou une lampe donne un nombre stable.
Une zone est signalée si, sur les 3 dernières secondes, le nombre varie d'au moins 30 pixels et
remonte au moins 3 fois (hystérésis autour du milieu). L'alerte est maintenue 2,5 s après la
dernière détection. Options : `-Y` (seuil de luminance), `-D` (variation minimale), `-L`
(affiche le nombre de pixels clairs par zone). Le résultat est envoyé à `pi_link.py` dans le
JSON : `"emergency":{"zone":"W","conf":85}`.

**Résultats sur la maquette**
- Voiture de police sur E, gyrophare allumé → `FLASHING LIGHT on E` en moins d'une seconde.
  Déplacée sur S → l'alerte passe sur S. Gyrophare éteint → `flashing light gone`.
  Voitures ordinaires seules : aucune fausse alerte.
- Première version : l'alerte s'allumait et s'éteignait toutes les quelques secondes, parce
  que le gyrophare du jouet clignote par salves avec des pauses. Correction : maintien de
  l'alerte 2,5 s. Ensuite, sur O : **une seule alerte** de 10,5 s à 20,0 s, terminée seulement
  quand le gyrophare a été éteint.
- Auto-test ajouté : un point clignotant à ~3 Hz dans E est trouvé ; un point clair fixe dans N
  ne l'est pas ; l'alerte disparaît après l'arrêt du clignotement.
- **Couleur (plan 7.1, « tache rouge ou bleue »).** Le centre de la DEL est saturé (blanc), donc
  la couleur est lue dans le halo autour : pixels assez clairs (luminance ≥ 120) dont la
  chrominance NV12 est nettement rouge (V) ou bleue (U). Le nombre de pixels colorés doit aussi
  clignoter, ce qui écarte les voitures peintes en rouge ou en rose (couleur fixe). Option `-C` :
  alerte seulement si le rouge ou le bleu clignotant est confirmé.
  Résultat sur la maquette : voiture de police sur O → `FLASHING LIGHT on W, colour red+blue`
  (confiance 100) ; deux voitures sans gyrophare sur S → aucune alerte. Auto-test : halo rouge
  reconnu comme rouge ; voiture rose fixe ignorée ; lumière blanche clignotante refusée avec `-C`.

### Préemption d'urgence
`pi_link.py` lit la zone du gyrophare. Si un véhicule d'urgence est détecté, le Pi propose
**tout de suite** le vert pour l'axe de cette approche (N ou S → vert N-S, E ou O → vert E-O),
sans attendre le vert minimal, et remplit les champs d'urgence de `$TL` (champ 7 = 1, direction,
confiance). Quand l'alerte se termine, la pression maximale reprend à partir de cette phase.
Exemple de trame : `$TL,1,00065,03,02,00,01,1,W,085,03,0000000000000000*C22D`.

Test de bout en bout sur la maquette (`car_counter` + `pi_link.py --dry-run`) :
- 0 à 17 s : pression maximale normale (le vert suit l'axe le plus chargé).
- 25,0 s : voiture de police sur O, gyrophare allumé → `EMERGENCY from W` → **vert E-O
  immédiat**, alors que N-S avait plus de voitures (3 contre 1).
- 37,0 s : gyrophare éteint → `emergency over` ; E-O reste vert le temps du vert minimal,
  puis retour au vert N-S à 41,9 s.

**Limite :** l'étiquette d'authentification est encore seize 0 en attendant le MAC convenu
avec Ahmed (SPARKNaCl). Son moniteur pourra rejeter ces demandes d'ici là.

### H4 : gigue du battement de cœur sous charge (campagne du 21-22 nov.)
QNX 8.0 n'a plus le partitionnement adaptatif (`aps` absent ; documentation QNX 8.0). Isolation
utilisée à la place : battement de cœur (`pi_link.py`) à priorité 40 FIFO sur le cœur 0 ;
`car_counter` (cœur 1) et la charge `cpu_load` (cœurs 2 et 3) en ordonnancement sporadique,
60 ms de CPU par 100 ms. Problèmes rencontrés et contournés :
- `on -p 10s:5:10:100:60` refuse tout budget valide (même 6 ms sur 100 ms) → les programmes
  appellent eux-mêmes `pthread_setschedparam(SCHED_SPORADIC)` (variable `SPORADIC`).
- `on -R 0xE` / `-R 14` refusé (« Invalid cluster runmask ») → un cœur par programme (`-C`).
- L'affinité demande les droits root (`su root -c "..."`).
- Les tâches lancées en arrière-plan par un script ignorent SIGINT → `pi_link.py` s'arrête
  maintenant proprement sur SIGTERM.
- `pi_link.py` attend l'instant exact de la trame suivante (avant : vérification toutes les 10 ms,
  qui ajoutait jusqu'à 10 ms de gigue) et enregistre un horodatage en µs (`t_us`).

Campagne : 2 modes × 3 charges × 3 répétitions × 5 min (`role-a/h4/h4_campaign.sh`), résultats
dans `data/role-a/H4/` (tableau, figure `h4_jitter.png`, lecture détaillée dans son README).
- **CPU saturé (4 fils + `car_counter`) :** écart maximal à 100 ms de **13,75 ms sans isolation**
  contre **0,94 ms avec** ; écart-type 2,65 → 0,085 ms ; EX01 (± 10 ms) violée sans isolation dans
  les 3 répétitions, jamais avec. **H4 vérifiée sous charge saturante.**
- **Charge légère ou moyenne :** pas de différence mesurable (moins de ~2 ms dans les deux modes) :
  avec 4 cœurs, un cœur libre suffit au battement de cœur.
- `h4_summary.csv` contient aussi une campagne d'essai de 20 s (mêmes noms) : `h4_table.py` ne
  garde plus que la dernière ligne de chaque exécution.

### Prochaine étape
Lundi 23 nov. avec Ahmed :
1. `$ACK` au bon format (37 octets, `\n` seul), puis boucle complète voitures →
   `car_counter` → `pi_link.py` → STM32 → DEL, et vidéo J3.
2. Test de préemption sur les vrais feux avec la voiture de police.
3. Choisir le MAC des demandes d'urgence (algorithme, clé de démonstration).

Ensuite : campagnes H2 (`--fixed-cycle 30` contre pression maximale), partitions QNX et gigue
(H4), sirène sur le Pi en option, rédaction.

## 2026-11-25 au 2026-12-17 — Résumé (ajouté le 19 déc.)

Après le 21 nov., le détail de chaque séance est dans les README des données plutôt qu'ici.
Ce résumé renvoie vers eux.

- **25 nov.** — Première liaison Pi ↔ STM32 qui marche, cycle complet des phases
  (`data/role-a/link/README.md`, `link_cycle_ok.csv`).
- **2 déc.** — H7 30/30 (10 urgences valides acceptées, 10 MAC forgés et 10 rejeux refusés,
  aller-retour ≈ 9 ms), H3 6/6 (5 arrêts du Pi + 1 fil débranché), H5 5/5 depuis O et 5/5 depuis N
  (≈ 3,15 s, dont 3 s de jaune et tout-rouge). Problème du compteur anti-rejeu après redémarrage
  du Pi (`data/role-a/link/README.md`).
- **7 déc.** — Boucle complète J3 (caméra → Pi → STM32 → feux), essais pilotes H2, essais de
  vision H6 et fausses alertes (`data/role-a/H2/`, `data/role-a/H6/`, `data/role-a/j3/`).
- **10 déc.** — Prises de la vidéo de démonstration (`data/role-a/demo/`).
- **17 déc.** — Présentation.

H4 (21-22 nov.) : voir `role-a/h4/README.md` et `data/role-a/H4/README.md`.

Pas testé : H1 sur le matériel (pas de campagne de fautes de l'IA sur la vraie carte), la fusion
vision + audio (H6), la sirène sur le Pi.

