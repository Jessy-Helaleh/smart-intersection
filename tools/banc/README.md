# Banc d'injection de fautes v0

Programme Python qui joue le rôle d'un Pi défaillant ou attaqué, pour vérifier que le STM32 garde les feux sûrs quand même. Il utilise le protocole v1 et réutilise le code du simulateur de trames (`tools/simulateur/`), donc les deux dossiers doivent rester côte à côte.

Le banc ne voit pas les DEL directement. Il vérifie tout à partir des réponses `$ACK` du STM32, qui donnent la phase active et l'heure du STM32 en millisecondes.

## Les 4 scénarios

- silence : le Pi arrête d'envoyer pendant 200, 280, 320, 500 et 1000 ms, puis reprend. Sous 300 ms, rien ne doit changer. Au-dessus, le STM32 doit être en mode sécurité (EX02, P7), puis revenir à la normale à la 10e trame valide (EX03).
- inondation : d'abord des trames valides envoyées le plus vite possible, puis des données invalides en continu avec le battement normal à 10 Hz. Le STM32 ne doit jamais passer en mode sécurité, et chaque battement doit avoir sa réponse (EX08, EX04).
- conflit : le Pi change d'avis à chaque trame (vert nord-sud, vert est-ouest, ...) et envoie parfois une phase qui n'existe pas. Les phases doivent toujours suivre l'ordre vert, jaune, tout-rouge, autre vert (P2), avec des jaunes et des tout-rouges assez longs (P3), et les phases inexistantes ne doivent jamais être acceptées (EX04).
- jaune-saute : dès qu'un vert s'affiche, on demande tout de suite l'autre vert. Le STM32 doit quand même faire le jaune et le tout-rouge au complet (P3).

## Utilisation

Il faut Python 3 et pyserial (`pip install pyserial`).

Tester le banc sans matériel, avec un faux STM32 intégré :

    python banc_fautes.py --port faux

Vérifier que le banc détecte bien les fautes, avec un faux STM32 qui a un bug :

    python banc_fautes.py --port faux --bug saute-jaune --scenarios jaune-saute
    python banc_fautes.py --port faux --bug pas-de-securite --scenarios silence

Avec la Nucleo (remplacer COM5 par le bon port) :

    python banc_fautes.py --port COM5

Options utiles :
- `--scenarios silence,conflit` pour n'en lancer que certains
- `--jaune-min` et `--tout-rouge-min` : durées minimales attendues (3 s et 1 s par défaut). Pour le code actuel d'Ahmed (jaune 2 s, tout-rouge 2 s) : `--jaune-min 2 --tout-rouge-min 2`
- `--silences 200,500` pour changer les durées de silence testées
- `--duree-conflit` et `--repetitions` pour raccourcir ou allonger les scénarios

Le programme complet prend environ 1 min 30.

## Résultats

Chaque lancement crée un dossier dans `resultats/` (avec la date et l'heure) qui contient :
- `resultats.csv` : une ligne par vérification (scénario, exigence, attendu, obtenu, OK ou ÉCHEC)
- `journal_<scénario>.csv` : toutes les trames envoyées et reçues, dans le même format que le simulateur

## Limites

- La durée d'une phase est mesurée à partir des réponses, qui arrivent toutes les 100 ms. On accepte donc une marge de 0,15 s.
- Le banc ne voit pas si les DEL sont vraiment allumées, seulement ce que le STM32 dit.
- Dans le scénario inondation, les déchets finissent toujours par un saut de ligne. Un vrai STM32 devrait aussi se resynchroniser sur le prochain `$` si ce n'est pas le cas : à ajouter dans la v1.
- Pour tourner sur la vraie carte, il faut que le STM32 lise les trames du protocole v1 par UART et réponde avec des `$ACK`. Ce n'est pas encore fait du côté d'Ahmed.
- Le faux STM32 est simplifié (pas de piétons, pas de vraie préemption d'urgence).
