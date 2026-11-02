# Profils de trafic de référence

CSI4900 – Carrefour intelligent
Daniella (rôle C), 2 nov.

On définit 3 profils de trafic qu'on va réutiliser dans toutes les expériences, pour pouvoir comparer les résultats d'un essai à l'autre. Chaque profil existe en deux versions :

- une version SUMO, avec des débits réalistes (véhicules par heure), pour tester le système avec beaucoup de trafic ;
- une version maquette, plus simple, parce qu'on ne peut mettre que 2 voitures en attente par branche.

Les valeurs ont été choisies par nous pour représenter des situations typiques. Elles ne viennent pas de comptages réels.

## Profil 1 – Trafic léger

Situation : une intersection tranquille, la nuit ou en milieu de journée. Le trafic est faible et égal dans toutes les directions.

Version SUMO :
- 150 véhicules/h sur chaque approche (N, S, E, O)
- 1 appel piéton toutes les 2 minutes en moyenne, au hasard sur les 4 passages
- aucun véhicule d'urgence
- durée d'un essai : 10 minutes

Version maquette :
- 0 ou 1 voiture par branche, changée à la main toutes les 20 secondes environ
- 1 appui sur un bouton piéton par minute
- durée : 3 minutes

Ce qu'on vérifie :
- le cycle de base fonctionne sans erreur sur une longue durée
- aucun refus (`REJ`) alors que le Pi ne demande que des phases normales
- délai entre l'envoi d'une trame et la réponse `$ACK`, quand le système n'est pas chargé
- sert de référence pour comparer les deux autres profils

## Profil 2 – Heure de pointe

Situation : l'axe nord-sud est très chargé (comme une rue principale à 17 h), l'axe est-ouest beaucoup moins.

Version SUMO :
- 800 véhicules/h au nord et au sud
- 250 véhicules/h à l'est et à l'ouest
- 1 appel piéton par minute en moyenne
- aucun véhicule d'urgence
- durée d'un essai : 10 minutes

Version maquette :
- 2 voitures en permanence au nord et au sud (on remet une voiture dès qu'une part)
- 0 ou 1 voiture à l'est et à l'ouest
- 2 appuis sur un bouton piéton par minute
- durée : 3 minutes

Ce qu'on vérifie :
- le Pi propose plus souvent le vert nord-sud (la file la plus longue)
- même quand le Pi pousse pour garder le vert nord-sud, le jaune et le tout-rouge ne sont jamais raccourcis (P3)
- l'axe est-ouest et les piétons finissent quand même par passer
- longueur des files et temps d'attente moyen par direction (dans SUMO)

## Profil 3 – Véhicule d'urgence

Situation : trafic moyen, puis une ambulance arrive avec sa sirène et ses gyrophares. C'est le profil qui teste la préemption.

Version SUMO :
- 400 véhicules/h sur chaque approche
- 1 appel piéton par minute en moyenne
- un véhicule d'urgence arrive 3 fois par essai : à 2 min par l'est, à 5 min par le nord, à 8 min par l'ouest
- au moins une arrivée doit tomber pendant un jaune, et une pendant une traversée piéton (on ajuste le moment si besoin)
- durée d'un essai : 10 minutes

Version maquette :
- 1 voiture par branche
- la voiture d'urgence (avec ses DEL clignotantes) arrive par l'est après 1 minute, pendant qu'on joue une sirène avec le haut-parleur
- une deuxième arrivée par le nord, juste après un appui sur un bouton piéton
- durée : 3 minutes

Ce qu'on vérifie :
- la préemption donne le vert à la bonne direction (P9)
- elle ne coupe jamais un jaune (P4) ni une traversée piéton (P5)
- elle dure au maximum le temps prévu, puis le cycle normal reprend par le tout-rouge (P8)
- délai entre l'arrivée du véhicule d'urgence et son vert
- la détection d'urgence de Jessy (image + son) sur la maquette

## Utilisation dans les expériences

Pour chaque profil, on garde les mêmes réglages d'un essai à l'autre, et on fait plusieurs répétitions (le nombre sera fixé dans le plan d'expériences).

Les fautes du banc d'injection (IA silencieuse, IA qui inonde la liaison, commandes en conflit, jaune sauté, fausses urgences) seront ajoutées par-dessus ces profils. Par exemple : profil 2 avec une coupure de la liaison à 4 minutes. Comme ça, on sait si le système reste sûr même quand il est chargé.

Sans la partie A, on peut déjà rejouer les profils avec le simulateur de trames : il envoie au STM32 le nombre de voitures par direction et les demandes d'urgence, comme le ferait le Pi.
