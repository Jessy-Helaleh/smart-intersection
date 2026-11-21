# Comptage des véhicules sous QNX (version simple, plan section 7.1)

`car_counter.c` lit la Camera Module 3 (unité 3) par libcamapi, apprend l'arrière-plan
du carrefour vide, puis compte les taches de premier plan dans quatre zones (N, E, S, O).
Les comptes sont affichés et envoyés en UDP à `127.0.0.1:6000` (JSON) pour la logique
de décision.

## Compiler

Sur le Pi (si `clang` est présent) :
```
clang car_counter.c -o car_counter -lcamapi -lsocket
```
Sur le portable (paquets `com.qnx.qnx800.target.sf.camapi` et `sf.base` requis) :
```
qcc -Vgcc_ntoaarch64le car_counter.c -o car_counter -lcamapi -lsocket
```
Test hors caméra (n'importe quel PC) : `gcc -DCC_TEST car_counter.c -o cc_test -lpthread && ./cc_test`

## Utiliser

1. Photo pour tracer les zones : `./car_counter -s snap.bmp`, puis copier `snap.bmp` sur le portable.
2. Ajuster `zones.txt` (fractions de l'image : x0 y0 x1 y1 par approche).
3. Lancer avec le carrefour **vide** : `./car_counter -z zones.txt`. L'arrière-plan est appris
   sur 30 images, puis on pose les voitures.
4. Réglages : `-T` seuil de différence (30), `-a` aire minimale d'une voiture (12 cases de la
   grille 160 × 90), `-m mask.bmp` pour enregistrer le masque de premier plan chaque seconde.

## Limites connues
- Deux voitures collées comptent pour une : le taux d'occupation (`occ`) sert alors d'estimation de file.
- L'arrière-plan est figé : un changement d'éclairage demande de relancer (plan : éclairage fixe).
