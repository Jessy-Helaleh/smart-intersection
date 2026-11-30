# Données du rôle C

Daniella. Séance du lundi 30 novembre 2026.

Ce dossier garde les résultats du banc de fautes (H1, H7), la feuille de chronométrage (H3, H5) et la feuille d'essais H6. Les essais de trafic H2 sont dans data/role-a/H2/, parce que c'est le Pi qui produit ces fichiers.

## Montage

Maquette avec les 12 DEL (PE2 à PE13), carte NUCLEO-L552ZE-Q, protocole v1 avec le MAC proposé par Jessy (HMAC-SHA-256 tronqué à 8 octets, clé de démonstration). Le portable est branché sur les mêmes broches que le Pi (PD6 = RX du STM32, PD5 = TX du STM32, GND) avec un adaptateur USB-série 3,3 V, en débranchant le fil de la broche 8 du Pi. Jaune de 2 s et tout-rouge de 1 s dans le STM32 (main.c v2 ou plus récent).

Commit du STM32 utilisé : à remplir
Commit du banc utilisé : à remplir

## Commandes

H1 :

    python banc_fautes.py --port COM5 --jaune-min 2 --scenarios silence,inondation,conflit,jaune-saute --silences 100,200,280,320,500,1000,5000 --tours 3 --graine 42

H7 :

    python banc_fautes.py --port COM5 --jaune-min 2 --scenarios urgence,rejeu-tour --tours 10 --graine 7

## Ce qu'il y a ici

- un dossier par lancement du banc (resultats/AAAAMMJJ-HHMMSS), à ne pas modifier à la main
- le journal d'audit CSV du STM32 (Ahmed)
- les photos des feuilles remplies (comptage H2, essais H6, chronométrage H3 et H5)
- notes.md : ce qui a mal marché pendant la séance STM32 (Ahmed)
- les photos des feuilles remplies (comptage H2, essais H6, chronométrage H3 et H5)
- notes.md : ce qui a mal marché pendant la séance
