# Analyse des résultats

Script Python qui lit les dossiers de résultats du banc de fautes (`tools/banc/resultats/...`) et produit un résumé et une figure par hypothèse du plan d'expériences (`docs/experiments/plan-experiences.md`).

## Installation

Il faut Python 3 et matplotlib :

    pip install matplotlib

## Utilisation

On donne un ou plusieurs dossiers de résultats (par exemple une séance en v1 et une en v2) :

    python analyse.py ../banc/resultats/20261116-140000 ../banc/resultats/20261116-150000 --sortie figures

## Ce qui est produit

Dans le dossier `--sortie` :
- `resume.csv` : pour chaque vérification et chaque version du protocole, le nombre d'essais, d'échecs, le taux d'échec et, s'il n'y a aucun échec, une borne à 95 % avec la règle de trois (3 / nombre d'essais)
- `fig_h2_silence.png` : part des essais où le STM32 passe en mode sécurité, selon la durée du silence du Pi
- `fig_h3h5_durees.png` : durée mesurée de chaque jaune et de chaque tout-rouge, avec le minimum exigé et la marge de mesure
- `fig_h4_delais.png` : délai aller-retour des trames pendant l'inondation
- `fig_h7_attaques.png` : part des demandes d'urgence acceptées par type d'attaque, en v1 et en v2

Une figure n'est faite que si les données existent (par exemple, pas de `fig_h4` si le scénario inondation n'a pas été lancé).

## À savoir

- La version du protocole (v1 ou v2) et les durées minimales viennent du fichier `config.json` de chaque dossier.
- Les durées des phases sont calculées avec l'heure du PC à la réception des réponses, qui arrivent toutes les 100 ms. Une durée peut donc être décalée d'environ 0,1 s, ce que montre la bande grise de la figure H5.
- Les couleurs ont été vérifiées pour être lisibles par les personnes daltoniennes.
- Les figures pour H1, H6 et H8 seront ajoutées quand on aura les données de SUMO et de la boucle complète.
