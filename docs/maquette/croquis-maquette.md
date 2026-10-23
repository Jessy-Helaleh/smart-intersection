Croquis de la maquette
Oct 23, 2026 · @Daniella
1. Dimensions et matériel
Proposition pour la maquette, à discuter à la rencontre de lundi.
Élément	Choix
Base	Carton-mousse 50 × 50 cm, 5 mm
Véhicules	Petites voitures 1:64 (env. 7,5 × 3 cm)
Véhicule d'urgence	Petite voiture 1:64 avec 2 DEL (rouge et bleue) clignotantes sur le toit, pile bouton
Routes	2 routes de 10 cm qui se croisent, 2 voies de 5 cm chacune
Branches	4 × 20 cm (N, S, E, O), une voie d'approche par direction
Passages piétons	3 cm, autour de l'intersection
Lignes d'arrêt	1 cm avant chaque passage piéton
Feux	4 feux (12 DEL de 5 mm), un par coin, poteaux de 10 cm
Résistances	220 à 330 Ω, une par DEL
Boutons piétons	4 boutons-poussoirs, un à chaque coin de l'intersection
Capteur PIR	1, sur le trottoir sud-ouest, orienté vers le passage piéton sud
Écran LCD	16 × 2 avec module I²C, dans le coin sud-ouest de la planche
Caméra	45 cm au-dessus du centre, vers le bas
Mât	Goujon de bois, coin NE
Micro	Sur le coin NE, près du mât, pour la détection de sirène
Haut-parleur	Petit haut-parleur au bord est, pour jouer les sirènes de test
Électronique	Platine d'essai, Nucleo et Pi à côté de la planche, côté est
Liaison UART	3 fils (TX, RX, GND) passant par un connecteur sur la platine, pour brancher le banc d'injection de fautes
Les DEL et les boutons passent à travers le carton-mousse et le câblage se fait en dessous. Deux voitures peuvent attendre par branche.
2. Vue de dessus
 
vue de dessus · planche de 50 × 50 cm, à l'échelle
Circulation à droite. Chaque feu est installé au coin en face, à droite de la voie qu'il contrôle, donc un feu par coin. Le bras de la caméra part du coin NE, avec le micro à côté. Le véhicule d'urgence est montré dans la voie d'approche est. L'écran LCD est dans le coin SO, hors des routes, et ne gêne pas la caméra.
3. Hauteur et angle de la caméra
Caméra au-dessus du centre, pointée vers le bas : 45 cm avec la Camera Module 3 Wide, environ 70 cm avec le modèle standard.
 
vue de côté · hauteur et angle de la caméra
Calcul : la caméra doit couvrir 25 cm de chaque côté du centre, donc h = 25 / tan(angle du petit côté / 2).
Caméra	Champ diagonal	Petit côté (estimé)	h calculée	h retenue
Camera Module 3 Wide	120°	≈ 65°	≈ 39 cm	45 cm
Camera Module 3	75°	≈ 41°	≈ 67 cm	70 cm
Angles diagonaux : Raspberry Pi. Le petit côté est estimé à partir du format 16:9 ; à vérifier avec une photo test.
La vue de dessus évite que les voitures se cachent entre elles et laisse bien voir les gyrophares. Si le mât apparaît au bord de l'image, on pourra masquer cette zone.
4. Risques
•	DEL rouges et gyrophare : les 4 feux sont dans le champ de la caméra, et le modèle pourrait prendre une DEL rouge allumée pour un gyrophare. On connaît la position des feux, donc on peut masquer ces 4 zones dans l'image avant la détection.
•	Files d'attente courtes : une branche de 20 cm ne tient que 2 voitures. Les scénarios de trafic dense se feront dans SUMO, et la maquette servira aux démonstrations et aux tests de fautes.
•	Bruit pour le micro : les sirènes du haut-parleur doivent être assez fortes par rapport au bruit de la salle pendant la démo. On fera un test du micro avec les enregistrements dès que la partie A sera prête.
