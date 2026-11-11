# Table des broches – maquette et liaison série

CSI4900 – Carrefour intelligent
Daniella (rôle C), 4 nov., mise à jour le 10 nov.

Broches choisies par Ahmed sur la NUCLEO-L552ZE-Q. Les 12 broches des DEL sont configurées en sorties GPIO dans STM32CubeIDE, et le code compile.

## Les 12 DEL

Nord :
- rouge : PE2
- jaune : PE3
- vert : PE4

Sud :
- rouge : PE5
- jaune : PE6
- vert : PE7

Est :
- rouge : PE8
- jaune : PE9
- vert : PE10

Ouest :
- rouge : PE11
- jaune : PE12
- vert : PE13

Toutes les broches sont sur le port E, de PE2 à PE13, dans l'ordre nord, sud, est, ouest, et rouge, jaune, vert pour chaque direction.

## Câblage

Chaque DEL est branchée de la même façon :

broche PEx → résistance de 220 à 330 Ω → patte longue de la DEL (anode) → patte courte (cathode) → GND de la carte

Toutes les cathodes vont au même GND. La broche à 1 allume la DEL, la broche à 0 l'éteint.

## Liaison série avec le Pi

Le STM32 utilise l'USART3, à 115 200 bauds, 8N1, sans contrôle de flux (protocole v1) :
- PB10 : TX du STM32 (envoie les réponses `$ACK`)
- PB11 : RX du STM32 (reçoit les trames `$TL`)

Branchement avec le Pi (TX et RX croisés, masse commune) :
- Pi TX (GPIO14, broche 8) → PB11
- Pi RX (GPIO15, broche 10) ← PB10
- Pi GND (broche 6) ↔ GND de la Nucleo

Tout est en 3,3 V. Il ne faut jamais brancher une broche 5 V du Pi sur la Nucleo.

L'emplacement exact de PB10 et PB11 sur les connecteurs de la Nucleo est à vérifier par Ahmed avant de brancher.

Comme prévu dans le croquis, les 3 fils passent par un petit connecteur sur la platine d'essai. On peut ainsi brancher à la place du Pi un portable avec un adaptateur USB-série 3,3 V (même branchement : TX de l'adaptateur vers PB11, RX vers PB10, GND commun), pour utiliser le simulateur de trames ou le banc de fautes.

## Lien avec le croquis

Dans le croquis (`docs/maquette/croquis-maquette.md`), chaque feu est au coin en face, à droite de la voie qu'il contrôle. Si « Nord » veut dire le feu pour les voitures qui arrivent du nord, ça donne :
- Nord (PE2 à PE4) : feu L2, coin sud-ouest
- Sud (PE5 à PE7) : feu L1, coin nord-est
- Est (PE8 à PE10) : feu L4, coin nord-ouest
- Ouest (PE11 à PE13) : feu L3, coin sud-est

À confirmer avec Ahmed : est-ce que « Nord » veut dire la voie qui arrive du nord, ou le feu placé du côté nord ?

## Phases

Liste de phases confirmée par Ahmed le 10 nov. (le Pi ne propose que 00, 01 ou 03) :
- tout-rouge (00) : PE2, PE5, PE8, PE11 allumées
- vert nord-sud (01) : PE4 et PE7 allumées, PE8 et PE11 allumées (rouge est-ouest)
- jaune nord-sud (02) : PE3 et PE6 allumées, PE8 et PE11 allumées
- vert est-ouest (03) : PE10 et PE13 allumées, PE2 et PE5 allumées (rouge nord-sud)
- jaune est-ouest (04) : PE9 et PE12 allumées, PE2 et PE5 allumées
- mode sécurité : PE2, PE5, PE8 et PE11 qui clignotent ensemble

## Test

1. Brancher les 12 DEL sur ces broches.
2. Avant de lancer le cycle, allumer chaque broche une par une pour vérifier que la bonne DEL s'allume (bon feu, bonne couleur).
3. Lancer le cycle fixe d'Ahmed et vérifier que les phases suivent l'ordre ci-dessus.
4. Prendre une photo pour le dépôt (`docs/maquette/photos/`).
