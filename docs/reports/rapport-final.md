# Carrefour intelligent : une IA qui propose, un moniteur prouvé qui décide

CSI4900 – Projet de fin d'études
Jessy Helaleh, Ahmed, Daniella Phemba Disonama
Brouillon du 6 décembre (résultats des séances du 25 novembre et du 2 décembre ajoutés ; H2 et H6 encore à compléter)

C'est la version à remettre (la présentation est en français). `final-report.md` en est la traduction anglaise.

Rapport final : 12 à 15 pages. Les sections marquées « À rédiger » seront écrites après les campagnes d'expériences, ou par le rôle concerné.

## Plan du rapport

1. Introduction (rédigée)
2. Travaux connexes (rédigés)
3. Architecture du système (brouillon rédigé, 3.2 et 3.3 à relire par Jessy et Ahmed)
4. Vérification formelle du moniteur avec SPARK (Ahmed, environ 2 pages)
5. Méthode expérimentale : séances d'essais, outils et journaux (version courte rédigée)
6. Résultats : une sous-section par hypothèse, H1 à H7 (rédigés pour H3, H4, H5 et H7 ; H2 et H6 à compléter)
7. Menaces à la validité (rédigées)
8. Limites et travail futur (environ 0,5 page)
9. Conclusion (environ 0,5 page)
Références

## 1. Introduction

Les feux de circulation à cycle fixe donnent le vert à chaque direction pendant un temps prévu d'avance, même quand une direction est vide et que l'autre est bloquée. Une commande adaptative, qui regarde les files d'attente en temps réel, peut faire beaucoup mieux. Dans nos simulations SUMO, une commande « max-pressure » réduit le temps d'attente moyen d'environ 60 % par rapport au cycle fixe (de 14,9 s à 5,9 s).

Le problème, c'est que les parties qui rendent la commande intelligente sont aussi les plus difficiles à vérifier. Un détecteur de véhicules à base de réseau de neurones, un classificateur de sirènes ou un système d'exploitation complet peuvent se tromper, planter ou être attaqués, et on ne peut pas prouver qu'ils ne le feront jamais. Or une erreur aux feux peut causer un accident : deux verts en conflit, un jaune trop court ou un vert donné à une fausse ambulance.

Notre approche sépare les deux rôles. Un Raspberry Pi sous QNX fait le travail intelligent : il compte les voitures et détecte les piétons avec une caméra, reconnaît les sirènes avec un micro, et propose une phase de feux. Une carte STM32 reçoit cette proposition et décide si elle est sûre avant de l'appliquer. La partie qui décide, le moniteur, est petite et écrite en SPARK, et ses propriétés de sûreté sont prouvées avec GNATprove : jamais de verts en conflit, des jaunes et des tout-rouges toujours assez longs, une préemption d'urgence acceptée seulement si elle est authentifiée, et le rouge clignotant si le Pi se tait.

Une preuve porte sur un modèle. Pour vérifier que la vraie carte, avec la vraie liaison série, respecte bien ces propriétés, nous avons aussi construit un banc d'injection de fautes qui joue le rôle d'un Pi défaillant ou malveillant : il se tait, inonde la liaison, envoie des commandes contradictoires, saute des jaunes, et falsifie ou rejoue des demandes d'urgence.

Nos contributions sont :
- une architecture à deux niveaux pour un carrefour, où une IA non vérifiée propose et un moniteur prouvé décide ;
- un protocole série entre le Pi et le STM32, conçu pour que son analyseur soit facile à prouver (trames de longueur fixe, CRC-16, battement à 10 Hz, mode sécurité après 300 ms) et une authentification des demandes d'urgence par HMAC ;
- une faille de rejeu dans la première version de ce protocole, trouvée par le banc de fautes, et sa correction ;
- un banc d'injection de fautes et une maquette physique, avec une campagne d'expériences reliée à chaque propriété prouvée.

## 2. Travaux connexes

### 2.1 L'architecture Simplex

Notre système suit l'idée de l'architecture Simplex, proposée par Lui Sha [1, 2]. Le système de commande est séparé en deux : un contrôleur de haute performance, qui peut utiliser des techniques avancées mais difficiles à vérifier (comme des réseaux de neurones), et un contrôleur de haute assurance, assez simple pour être vérifié rigoureusement. Une logique de décision surveille l'état du système et donne le contrôle au contrôleur sûr dès que l'état risque de sortir d'une zone où il peut encore être récupéré. L'idée centrale est d'utiliser la simplicité pour contrôler la complexité : on profite de la performance du composant complexe sans avoir à le prouver.

Dans notre cas, le Pi et ses modèles d'IA jouent le rôle du contrôleur de haute performance, et le moniteur SPARK sur le STM32 joue à la fois le rôle de la logique de décision et du contrôleur sûr. La différence principale avec le Simplex classique est que nous ne surveillons pas un système physique continu (comme un drone) avec une zone de récupération calculée, mais un système à états discrets : les phases des feux. La « zone sûre » est donc définie directement par des règles sur les phases et leurs durées, ce qui la rend plus facile à prouver.

### 2.2 Les moniteurs de conflits NEMA TS-2

Les vrais carrefours appliquent déjà une idée semblable. La norme NEMA TS-2, utilisée en Amérique du Nord, impose dans l'armoire des feux un appareil séparé du contrôleur : le MMU (Malfunction Management Unit) [3]. Le MMU mesure la tension réelle sur chaque sortie de feu et compare l'état des feux à une liste de combinaisons permises. Il détecte les verts en conflit, les feux sans aucune couleur allumée, les jaunes trop courts (moins de 2,7 s) et la perte de communication avec le contrôleur. En cas de faute, il met l'intersection en clignotant, et les fautes graves restent bloquées jusqu'à une intervention sur place.

Ghena et al. [4] ont analysé la sécurité d'un vrai réseau de feux aux États-Unis. Ils ont pris le contrôle des contrôleurs à distance, mais ont montré que le MMU empêchait quand même les attaques les plus dangereuses : toute tentative de verts ou de jaunes en conflit faisait passer l'intersection en clignotant, puisque le MMU est un circuit séparé que le logiciel du contrôleur ne peut pas contourner. Par contre, les attaques qui restent dans des combinaisons « sûres » restaient possibles : tout-rouge partout, verts très courts pour créer de la congestion, ou fautes répétées pour garder l'intersection en clignotant (déni de service).

Notre moniteur joue le même rôle que le MMU, avec trois différences. D'abord, il est prouvé mathématiquement au lieu d'être seulement testé. Ensuite, il vérifie les commandes avant de les appliquer, alors que le MMU mesure ce qui est vraiment allumé : il ne détecterait donc pas une DEL brûlée ou un relais collé. Enfin, il tourne sur la même carte que le reste du logiciel, alors que le MMU est un appareil séparé. Comme Ghena et al., nous observons que la sûreté ne garantit pas la disponibilité : un attaquant qui contrôle la liaison peut garder le carrefour en rouge clignotant (section 7).

### 2.3 Le détournement de la préemption d'urgence

La préemption permet aux véhicules d'urgence d'obtenir le vert en approchant d'une intersection. Les systèmes optiques répandus (par exemple Opticom) utilisent un émetteur infrarouge sur le véhicule, le MIRT (Mobile Infrared Transmitter), qui clignote à une fréquence donnée : environ 10 Hz pour une priorité basse (autobus) et environ 14 Hz pour une priorité haute (urgence) [5]. Un récepteur sur le poteau détecte ce signal et change les feux.

Comme le signal n'est pas authentifié dans beaucoup de systèmes, n'importe qui capable de reproduire ce clignotement peut changer les feux. Aux États-Unis, la loi SAFETEA de 2005 a interdit la vente et l'usage non autorisé de ces émetteurs [5], et certaines villes utilisent des impulsions codées pour bloquer les émetteurs faits maison. En 2023, un appareil Flipper Zero reprogrammé pour imiter des émetteurs Opticom a été rapporté, ce qui montre que ces attaques sont à la portée d'un amateur [6]. Un rapport de Trend Micro sur la sécurité des systèmes de transport intelligents cite aussi ce type de détournement [5].

Notre système ne reçoit pas de signal infrarouge : la préemption est demandée par le Pi après une détection par la caméra (gyrophares) et par le micro (sirène). Mais le même risque existe sur la liaison entre le Pi et le STM32, puisque quelqu'un qui la contrôle pourrait envoyer de fausses demandes d'urgence. C'est pourquoi chaque demande d'urgence porte une étiquette HMAC que le STM32 vérifie (propriété P6), et notre banc de fautes teste les attaques par falsification et par rejeu.

## 3. Architecture du système

Brouillon (rôle C). Les parties 3.2 et 3.3 sont à relire par Jessy et Ahmed.

### 3.1 Vue d'ensemble

Le système a deux cartes reliées par une liaison série (figure 1). Le Raspberry Pi fait le travail « intelligent » : il observe l'intersection avec une caméra et un micro, et toutes les 100 ms il envoie au STM32 une proposition de phase, avec le nombre de voitures en attente dans chaque direction et, s'il y a lieu, une demande d'urgence. Le STM32 vérifie chaque proposition et décide. C'est la seule carte branchée sur les feux. Il répond à chaque trame en disant quelle phase est vraiment affichée, et si la proposition a été appliquée ou refusée (et pourquoi).

Si le Pi se tait, se trompe ou envoie des données invalides, le STM32 ne le suit pas : il garde un cycle sûr, ou passe en rouge clignotant si plus rien de valide n'arrive.

Figure 1 : schéma d'ensemble (à insérer, reprendre la figure 1 du protocole v1, `docs/protocol/protocole-v1.md`).

### 3.2 Raspberry Pi et IA (rôle A)

Le Pi tourne sous QNX SDP 8. La caméra sert à compter les voitures en attente sur chaque approche, à détecter les piétons et à reconnaître les véhicules d'urgence par leurs gyrophares. Le micro sert à reconnaître les sirènes, avec un classificateur entraîné sur UrbanSound8K et sur nos propres enregistrements. La vision et le son sont combinés pour décider s'il y a une urgence.

Pour choisir la phase à proposer, nous avons testé dans SUMO une commande « max-pressure », qui donne le vert aux files les plus chargées. Elle réduit le temps d'attente moyen d'environ 60 % par rapport au cycle fixe.

État actuel (6 décembre) : la caméra fonctionne sous QNX et compte les voitures sur chaque branche (section 6.9). Le Pi fait tourner un cycle fixe ou la commande max-pressure, envoie des demandes d'urgence authentifiées, et note chaque trame et chaque réponse. Le classificateur de sirènes est entraîné (rappel moyen de 0,75 sur UrbanSound8K), mais il n'a pas encore servi dans les essais sur la maquette.

### 3.3 STM32 et moniteur (rôle B)

Le STM32 est une carte NUCLEO-L552ZE-Q, programmée en C avec STM32CubeIDE. (Le plan de départ prévoyait une Nucleo-H563ZI.) Il gère cinq phases :
- 0 : tout-rouge
- 1 : vert nord-sud
- 2 : jaune nord-sud
- 3 : vert est-ouest
- 4 : jaune est-ouest

Le Pi ne peut proposer que 0, 1 ou 3. Les jaunes et les tout-rouges sont des transitions que le STM32 fait toujours lui-même, avec une durée minimale, ce qui empêche le Pi de les raccourcir. Dans le micrologiciel utilisé pour les essais, le jaune dure 2 s et le tout-rouge 1 s.

Les 12 DEL de la maquette sont branchées sur les broches PE2 à PE13 (nord, sud, est, ouest ; rouge, jaune, vert pour chacune). La liaison avec le Pi utilise l'USART2 (PD5 pour TX, PD6 pour RX), à 115 200 bauds.

La décision de sûreté est confiée à un moniteur écrit en SPARK, dont les propriétés sont prouvées avec GNATprove (section 4). Les propriétés visées sont : aucune erreur à l'exécution (P1), jamais de verts en conflit (P2), des jaunes et des tout-rouges toujours assez longs (P3), une préemption qui ne coupe ni un jaune (P4) ni une traversée piétonne (P5), une urgence acceptée seulement si elle est authentifiée (P6), le rouge clignotant après la perte du Pi (P7), une préemption de durée limitée (P8), et un ordre de priorité fixe (P9).

### 3.4 Protocole entre le Pi et le STM32 (rôle C)

Le protocole est conçu pour que la partie du STM32 qui lit les trames soit simple à prouver. Les principaux choix :

- Liaison série UART à 115 200 bauds, en texte ASCII, pour pouvoir lire les trames dans un terminal pendant le débogage.
- Trames de longueur fixe : 57 octets du Pi vers le STM32 (`$TL`), 37 octets pour la réponse (`$ACK`). Chaque champ est complété par des zéros et se trouve toujours à la même position, ce qui évite de chercher les virgules.
- Un CRC-16 (CCITT-FALSE) sur chaque trame, plutôt qu'un simple XOR, qui laisse passer certaines erreurs.
- Un numéro de séquence dans chaque trame : le STM32 refuse les trames anciennes ou rejouées.
- Un battement : la trame du Pi arrive toutes les 100 ms. Sans trame valide pendant 300 ms, le STM32 passe en rouge clignotant. Pour revenir à la normale, il faut 10 trames valides de suite, puis une phase tout-rouge.
- Une réponse à chaque trame valide, avec la phase vraiment affichée, une décision (appliquée, refusée ou mode sécurité), un code de raison en cas de refus, et l'heure du STM32. Ces réponses servent à la fois au Pi et à nos expériences.
- Une étiquette d'authentification (HMAC-SHA-256 tronqué à 64 bits, avec SPARKNaCl) sur chaque demande d'urgence.

Une trame invalide est ignorée sans réponse. Le STM32 vérifie dans l'ordre : la longueur, les caractères fixes, le CRC, les plages de valeurs, la cohérence des champs d'urgence, la phase proposée, puis le numéro de séquence. Après des données invalides, il se resynchronise sur le prochain `$`.

L'étiquette est calculée sur les 34 premiers caractères de la trame (`TL,...,PP,`) avec une clé de démonstration commune, et le STM32 la compare en temps constant. Une urgence rejouée est refusée avec le code 03, le même que pour une mauvaise étiquette. Le STM32 n'accepte une urgence que si son numéro de séquence est plus grand que celui de la dernière urgence acceptée.

En testant la version 1 contre un faux STM32, notre banc de fautes a montré une faille de rejeu : comme le numéro de séquence revient à zéro environ toutes les 1 h 49 (à 10 Hz), une vraie demande d'urgence enregistrée par un attaquant pouvait être rejouée après un tour et être acceptée. Nous avons proposé une version 2 qui ajoute un compteur d'époque au calcul de l'étiquette. La version utilisée pour les essais ne l'a pas encore, donc cette faille reste une limite connue (section 7.5). Les essais ont trouvé un problème voisin avec le même compteur après un redémarrage du Pi (section 6.10).

### 3.5 Maquette (rôle C)

La maquette est une planche de 50 × 50 cm avec une intersection à quatre branches. Chaque branche a une voie d'approche et une voie de sortie de 5 cm, assez pour deux petites voitures (1:64) en attente. Il y a un feu de trois DEL à chaque coin, placé en face, à droite de la voie qu'il contrôle. La caméra est fixée au-dessus du centre, pointée vers le bas : à 45 cm avec la Camera Module 3 Wide (champ de 120°), ou environ 70 cm avec le modèle standard. Une vue de dessus évite que les voitures se cachent entre elles et montre bien les gyrophares.

La maquette prévoit aussi quatre boutons piétons, un capteur PIR, un écran LCD, le micro, un petit haut-parleur pour jouer des sirènes de test, et une petite voiture d'urgence avec deux DEL clignotantes. Les trois fils de la liaison série passent par un connecteur sur la platine d'essai, pour pouvoir brancher le Pi ou, à sa place, un portable avec un adaptateur USB-série.

Comme les DEL rouges des feux sont dans le champ de la caméra, le modèle pourrait les prendre pour des gyrophares. Leur position est connue, donc on peut masquer ces zones dans l'image.

### 3.6 Outils de test (rôle C)

Pour tester le STM32 sans dépendre du Pi, nous avons écrit quatre outils en Python (détails à la section 5) :
- un simulateur de trames, qui joue le rôle du Pi ;
- un banc d'injection de fautes, qui joue le rôle d'un Pi défaillant ou attaqué et vérifie automatiquement les propriétés à partir des réponses du STM32 ;
- un outil de synchronisation d'horloge, qui estime le décalage et la dérive entre l'horloge du PC et celle du STM32 pour mesurer des délais de bout en bout ;
- des scripts d'analyse, qui produisent le résumé des essais et les figures.

Pour le développement, le banc a été testé contre un faux STM32 en Python. Nous y avons ajouté des bugs exprès (jaune sauté, pas de mode sécurité, pas de resynchronisation) pour vérifier que le banc les détecte bien.

## 4. Vérification formelle du moniteur

À rédiger par Ahmed : modèle des phases, matrice de conflits, contrats SPARK, propriétés P1 à P9, résultats de GNATprove, contre-exemples trouvés et corrigés.

## 5. Méthode expérimentale

Les hypothèses H1 à H7 et les facteurs, niveaux et répétitions prévus sont dans `docs/plan-experiences.md`. Les essais sur la vraie carte ont eu lieu en deux séances :

- 25 novembre : première liaison qui marche entre le Pi et le STM32 (`data/role-a/link/link_cycle_ok.csv`).
- 2 décembre : H7, H3 et H5 (`data/role-a/link/`, avec toute la sortie du terminal dans `dec2_session.txt`).

H4 a été mesurée par Jessy sur le Pi seul les 21 et 22 novembre (`data/role-a/H4/`), et le test de comptage des voitures a été fait le 21 novembre.

Dans chaque essai sur la carte, le Pi (ou un script de test qui tourne sur le Pi) envoie une trame toutes les 100 ms et note chaque réponse. Chaque `$ACK` contient la phase vraiment affichée, la décision, le code de raison et l'horloge du STM32 en millisecondes. Les durées des phases sont donc mesurées avec l'horloge du STM32 elle-même, avec une résolution d'une trame (100 ms entre deux réponses, mais le changement lui-même est daté à la milliseconde). Les figures de la section 6 sont produites par `tools/analyse/analyse_dec2.py` à partir de ces journaux. Un essai H3 a aussi été filmé avec un téléphone (30 images par seconde), ce qui montre ce que font les DEL quand le Pi s'arrête et qu'aucune réponse ne peut être notée.

Les essais ont utilisé trois scripts écrits par Jessy : `h7_test.py` (demandes d'urgence valides, falsifiées et rejouées), `preempt_test.py` (une demande d'urgence authentifiée envoyée pendant un vert, puis on suit les phases jusqu'au vert demandé) et `pi_link.py` (le programme normal du Pi, arrêté avec Ctrl+C ou en débranchant un fil pour couper la liaison).

## 6. Résultats

### 6.1 Résumé

- H1 (sûreté face aux fautes) : pas faite sur la vraie carte. Le banc de fautes a seulement tourné contre le faux STM32.
- H2 (efficacité sur la maquette) : à compléter.
- H3 (perte du Pi) : confirmée. Le STM32 est passé en rouge clignotant dans les 6 coupures sur 6, et il est revenu par le tout-rouge à la 10e trame valide dans les 8 cas sur 8. Mais l'entrée en mode sécurité n'attend pas la fin du jaune (section 6.10).
- H4 (gigue du battement sur le Pi) : confirmée sous charge saturante. Le pire écart passe de 13,75 ms à 0,94 ms avec l'isolation.
- H5 (préemption) : confirmée. Les 10 demandes d'urgence sur 10 ont obtenu leur vert en environ 3,1 s, avec le jaune et le tout-rouge complets à chaque fois.
- H6 (détection des urgences par la caméra) : à compléter.
- H7 (préemption falsifiée ou rejouée) : confirmée. Les 30 demandes sur 30 ont reçu la décision attendue.

### 6.2 H1 : sûreté face aux fautes

H1 n'a pas été testée sur la vraie carte. Le banc de fautes (`tools/banc/banc_fautes.py`) a besoin d'une deuxième connexion série au STM32, à la place du Pi, et nous n'avions ni adaptateur USB-série ni le temps de le lancer depuis le Pi. Le banc a tourné contre le faux STM32 avec les mêmes réglages que la vraie carte (jaune de 2 s, tout-rouge de 1 s, code 06 en mode sécurité) : toutes ses vérifications passent, et il détecte les bugs que nous avons ajoutés exprès. Ça montre que le banc fonctionne, mais pas que la vraie carte résiste aux fautes. Pour la vraie carte, les arguments pour H1 sont les preuves SPARK (section 4) et les résultats indirects de H3, H5 et H7 : dans les journaux de l'essai du 25 novembre et de tous les essais du 2 décembre, nous avons vérifié 153 changements de phase. Les 43 jaunes ont tous duré au moins 2 s, et les seuls changements hors de la séquence permise sont 6 entrées directes en mode sécurité depuis un vert (section 6.10).

### 6.3 H2 : efficacité sur la maquette

**[À COMPLÉTER — essais de trafic H2 : cycle fixe (42 s) contre max-pressure (10 s / 60 s), profils p1, p2, p3, 5 min par essai. Fichiers : `data/role-a/H2/h2_summary.csv`. Donner la file moyenne, l'attente en auto-secondes, la file maximale et le nombre de changements de feux pour chaque essai, avec une figure qui compare les deux commandes pour chaque profil, et comparer avec SUMO (−60 % d'attente). Si les essais ne sont pas faits, le dire ici et garder seulement le résultat SUMO de la section 1.]**

### 6.4 H3 : perte du Pi

Nous avons coupé la liaison six fois : cinq fois en arrêtant `pi_link.py` avec Ctrl+C à différents moments du cycle (le Pi était dans un jaune trois fois, dans un vert une fois et dans un tout-rouge une fois), et une fois en débranchant le fil TX du Pi pendant environ 30 s. Dans les six cas, les feux sont passés en rouge clignotant (observé sur la maquette, et filmé pour un essai). Dans l'essai du fil débranché (figure 2), le Pi n'a reçu aucune réponse entre 15,8 s et 46,3 s.

La sortie du mode sécurité s'est passée exactement comme prévu (EX03) à chaque fois qu'on pouvait l'observer dans les journaux : aux sept démarrages de `pi_link.py` et après avoir rebranché le fil, le STM32 a répondu `REJ 06` aux 9 premières trames et a accepté la 10e. Il a ensuite gardé le tout-rouge environ 1,1 s avant de donner le premier vert.

Figure 2 : phase indiquée par le STM32 pendant l'essai du fil débranché (`docs/figures/fig-h3-reprise.png`). Les points bleus sont les trames acceptées, les croix orange les trames refusées en mode sécurité.

La vidéo montre que seules les DEL rouges clignotent en mode sécurité. Mais elle montre aussi un problème quand la coupure arrive au début d'un jaune : le jaune ne dure qu'environ 0,4 s avant que le rouge clignotant commence (mesuré à 10 images par seconde autour de la coupure). La même chose apparaît dans les journaux de la section 6.10, où le STM32 est passé directement d'un vert au mode sécurité. Le mode sécurité commence dès que les 300 ms sont écoulées, sans finir le dégagement.

### 6.5 H4 : gigue du battement sur le Pi

Jessy a mesuré l'intervalle entre deux trames du battement sur le Pi sous trois charges (le compteur de voitures seul, plus 2 fils occupés, plus 4 fils occupés qui saturent le processeur), avec et sans isolation de l'ordonnancement de QNX (priorité, ordonnancement sporadique et affinité de cœur) : 18 essais de 5 minutes. Sous charge saturante, l'isolation divise l'écart-type par 31 (de 2,65 ms à 0,085 ms) et le pire écart à 100 ms par 15 (de 13,75 ms à 0,94 ms). Sans isolation, l'exigence de 100 ms ± 10 ms (EX01) a été violée dans les 3 essais (99,78 % des intervalles dans la limite) ; avec l'isolation, jamais. Sous charge légère ou moyenne, il n'y a pas de différence mesurable : les deux modes restent sous environ 2 ms. Dans ces essais, le battement n'écrivait pas sur le port série, donc la vraie liaison ajoute son propre délai.

Figure 3 : résultats de H4 (`data/role-a/H4/h4_jitter.png`, figure de Jessy, en anglais pour l'instant).

### 6.6 H5 : préemption

`preempt_test.py` a envoyé une demande d'urgence authentifiée pendant un vert, cinq fois depuis l'ouest (pendant le vert nord-sud) et cinq fois depuis le nord (pendant le vert est-ouest). Les 10 demandes ont été acceptées et le vert demandé a été atteint, toujours en passant par le jaune et le tout-rouge : 2 → 0 → 3 depuis l'ouest, 4 → 0 → 1 depuis le nord.

Mesuré sur le Pi, le vert est arrivé en moyenne 3146 ms après la demande depuis l'ouest et 3149 ms depuis le nord (maximum 3153 ms). Mesuré avec l'horloge du STM32, de la réponse qui accepte l'urgence à la première réponse qui montre le vert, le délai est de 3034 à 3046 ms. Presque tout ce temps est le dégagement lui-même. La figure 4 montre chaque jaune et chaque tout-rouge pendant ces essais : les 20 jaunes ont duré de 2019 à 2031 ms et les 20 tout-rouges de 1009 à 1023 ms, toujours au-dessus des minimums de 2000 ms et 1000 ms. L'urgence n'a jamais raccourci le dégagement (propriété P4).

Figure 4 : durée des jaunes et des tout-rouges pendant les essais de préemption (`docs/figures/fig-h5-degagement.png`).

Dans ces essais, les demandes d'urgence venaient du script de test, pas de la caméra. Le délai entre le moment où un vrai véhicule d'urgence est posé sur la maquette et le vert est donc ce délai plus le temps de détection, qui relève de H6.

### 6.7 H6 : détection des urgences par la caméra

**[À COMPLÉTER — essais H6 sur la maquette : auto de police avec gyrophares, fausse ambulance (autocollant, sans lumières), auto normale, et sirène seulement / les deux si le modèle de sirène est prêt ; 10 essais par scénario, routes N, E, S, O à tour de rôle. Donner pour chaque scénario le nombre de préemptions, la route indiquée, les détections fausses ou manquées et le délai de détection. Feuille d'essais : `data/role-c/` (photo). Si les essais ne sont pas faits, le dire ici et à la section 8, et garder seulement les résultats hors ligne du classificateur de sirènes (rappel moyen de 0,75, AUC de 0,95, 4 % de fausses alertes).]**

### 6.8 H7 : préemption falsifiée ou rejouée

`h7_test.py` a envoyé 10 tours de trois demandes d'urgence depuis l'ouest : une demande valide, une demande avec une étiquette falsifiée, et le rejeu exact de la demande valide. Les 30 ont reçu la décision attendue (figure 5) : les 10 demandes valides ont été acceptées (`ACC`), les 10 falsifiées et les 10 rejouées ont été refusées avec le code 03. Avec la règle de trois, 10 demandes falsifiées sans échec bornent seulement le taux d'acceptation des fausses demandes sous environ 30 % ; la garantie forte vient des preuves sur la vérification de l'étiquette (P6).

L'aller-retour du Pi au STM32 et retour a pris de 8,8 à 16,2 ms, avec une médiane de 9,1 ms pour les demandes valides, 9,4 ms pour les falsifiées et 9,6 ms pour les rejouées. Envoyer 57 + 37 octets à 115 200 bauds prend déjà 8,2 ms, donc le STM32 répond en environ 1 ms, quel que soit le type de demande. Cet aller-retour ne permet pas d'isoler le coût de la vérification du HMAC. **[À COMPLÉTER — coût de la vérification du MAC sur le STM32 en microsecondes, mesuré par Ahmed avec le compteur de cycles DWT.]**

Figure 5 : aller-retour pour chaque demande d'urgence (`docs/figures/fig-h7-aller-retour.png`).

Un premier essai a donné 20 sur 30 : les demandes valides ont été refusées avec le code 06 (mode sécurité). Le script de test envoyait seulement 5 trames normales avant chaque tour, alors que le STM32 en a besoin de 10 pour sortir du mode sécurité. Le script a été corrigé pour envoyer 15 trames, et le deuxième essai donne le résultat ci-dessus. Ce premier essai est gardé dans le journal de la séance.

### 6.9 Comptage des voitures par la caméra

La commande max-pressure décide à partir du nombre de voitures, donc nous avons vérifié le comptage avant H2. Sur 13 dispositions fixes de la maquette (de la planche vide à 5 voitures), la caméra a compté juste sur toutes les branches dans 11 dispositions. Les deux erreurs étaient des surcomptages (3 voitures comptées comme 4, et 4 voitures comptées comme 9), parce qu'une voiture était vue en plusieurs morceaux. Après avoir regroupé les morceaux, les deux dispositions ratées ont été refaites et comptées juste, ainsi qu'une nouvelle disposition (3 sur 3 après la correction). Sur l'ensemble des branches, 48 comptes sur 52 étaient exacts. Les voitures ne bougeaient pas, le test a été fait en une seule séance avec le même éclairage, et seulement 3 dispositions ont été essayées après la correction.

### 6.10 Problèmes trouvés par les essais

Les essais ont trouvé trois problèmes que le document du protocole et les preuves ne montraient pas.

Le mode sécurité n'attend pas la fin du dégagement. Quand la liaison est perdue pendant un vert ou un jaune, le STM32 passe en rouge clignotant dès que les 300 ms sont écoulées, sans finir le jaune et le tout-rouge. On l'a vu dans la vidéo (un jaune d'environ 0,4 s) et dans les journaux du premier essai de préemption depuis le nord, où le STM32 est passé du vert est-ouest au mode sécurité après 302 ms, cinq fois sur cinq. C'est ce que dit l'exigence telle qu'elle est écrite (rouge clignotant après 300 ms), mais ça va contre la règle qui veut qu'un jaune dure toujours au moins le minimum, et un conducteur aurait un jaune très court ou pas de jaune du tout avant le rouge. Une correction possible : finir le jaune et le tout-rouge avant de clignoter.

Le compteur des urgences n'est pas remis à zéro après un redémarrage. Dans ce même premier essai depuis le nord, toutes les demandes d'urgence ont été refusées comme des rejeux. Le test recommençait ses numéros de séquence à 30000, en dessous de la dernière urgence de l'essai depuis l'ouest (environ 30400), et le STM32 garde le numéro de la dernière urgence acceptée même après une perte de liaison. Les vraies urgences ont été refusées, et comme seules des trames refusées arrivaient, le STM32 est tombé en mode sécurité. Après une remise à zéro de la carte, le même essai a réussi 5 fois sur 5. La même chose arriverait au Pi après un redémarrage. Jessy a proposé de remettre ce compteur à zéro quand la liaison est perdue : la protection contre le rejeu recommence alors, mais seulement après le mode sécurité et 10 trames valides. C'est la même faiblesse que la faille du tour complet de la section 3.4 : un compteur d'urgence comparé comme un simple nombre, sans époque.

Les scripts de test doivent respecter le réchauffement. Le premier essai H7 a échoué parce que le test envoyait moins de 10 trames avant ses demandes. Ce n'est pas une faute de la carte, mais ça montre que chaque test doit commencer par faire sortir le STM32 du mode sécurité, comme le fait notre banc avec 1,5 s de trames normales.

## 7. Menaces à la validité

### 7.1 Validité interne

Mesure à partir des réponses. Le banc ne voit pas les DEL : il déduit la phase active et sa durée des réponses `$ACK` du STM32, qui arrivent toutes les 100 ms. Une durée mesurée peut donc être décalée d'environ 100 ms, et nous acceptons une marge de 0,15 s. Une phase très courte (moins de 100 ms) pourrait passer entre deux réponses sans être vue. De plus, le banc vérifie ce que le STM32 dit faire, pas ce qui est vraiment allumé : un bug entre le moniteur et les sorties GPIO ne serait pas détecté.

Même auteure pour le protocole et le banc. Le protocole, le banc de fautes et le faux STM32 ont été écrits par la même personne. Une mauvaise compréhension du protocole pourrait donc se retrouver des deux côtés et passer inaperçue. Les tests sur la vraie carte, programmée par Ahmed à partir du document du protocole, réduisent ce risque.

Faux STM32. Le banc a été développé et vérifié contre un faux STM32 en Python. Pour montrer que le banc détecte vraiment les fautes, nous avons ajouté des bugs exprès au faux STM32 (jaune sauté, pas de mode sécurité, pas de resynchronisation), et le banc les a tous détectés. Mais seuls les résultats obtenus sur la vraie carte comptent pour les hypothèses.

Synchronisation des horloges. Les délais de bout en bout (H5) dépendent de la synchronisation entre l'horloge du Pi ou du PC et celle du STM32. Son incertitude vaut la moitié du plus court aller-retour mesuré, et elle est notée à chaque séance.

Peu de répétitions et une seule séance. Les essais sur la vraie carte ont été faits en une seule séance, avec 5 à 10 répétitions par cas, par l'équipe qui a construit le système. Plusieurs résultats (H3, H5, H7) seraient plus solides avec plus de répétitions et une deuxième séance.

Observation des DEL. Quand le Pi s'arrête, aucune réponse ne peut être notée, donc ce que font les DEL après une coupure vient de l'observation et d'une vidéo. Le jaune de 0,4 s a été mesuré sur cette vidéo à 10 images par seconde, donc à environ 0,1 s près.

Ordre des essais. Pour éviter qu'un essai influence le suivant (par exemple, un STM32 encore en mode sécurité), chaque scénario commence par 1,5 s de battement normal, et l'ordre des scénarios est mélangé avec une graine notée.

### 7.2 Validité externe

Échelle de la maquette. La maquette fait 50 × 50 cm et ne tient que 2 voitures en attente par branche. Les scénarios chargés ne peuvent se faire que dans SUMO.

Profils de trafic. Les débits des profils ont été choisis par nous pour représenter des situations typiques ; ils ne viennent pas de comptages réels. Les résultats d'efficacité (H2) dépendent de ces choix.

Matériel. Tous les essais utilisent une seule carte (NUCLEO-L552ZE-Q), une seule liaison série et l'éclairage d'une seule salle. La détection de véhicules a d'abord été évaluée sur des images de la même séance que l'entraînement, et le classificateur de sirènes a un rappel de 0,75 : ces résultats pourraient changer sur la maquette ou dans un vrai carrefour.

Intersection simple. Nous ne modélisons qu'une intersection à quatre branches avec deux phases principales. Les vraies intersections ont des virages protégés, plus de phases et des contrôleurs coordonnés entre eux.

### 7.3 Validité de construit

Absence d'échec n'est pas une preuve. Un essai sans échec ne montre pas que le système est toujours sûr. Avec la règle de trois, n essais sans échec bornent le taux d'échec réel sous environ 3/n (avec 95 % de confiance), soit environ 10 % pour 30 essais. Les garanties fortes viennent des preuves SPARK ; les essais vérifient surtout que la carte réelle se comporte comme le modèle prouvé.

Codes de réponse. Nous utilisons les décisions du STM32 (`ACC`, `REJ`, `SAF`) comme indicateurs de son comportement. Si le STM32 répondait `REJ` sans vraiment refuser la commande, le banc ne le verrait pas directement ; il le verrait seulement si la phase active change de façon interdite.

Rejeu après un tour. Pour tester le rejeu après un tour complet des numéros de séquence sans attendre 1 h 49, le banc saute deux fois 30 000 numéros, ce que la règle du protocole permet. Un vrai attaquant attendrait le tour naturel ; le résultat (trame acceptée ou refusée) devrait être le même, mais le chemin n'est pas identique.

### 7.4 Portée des preuves

Les preuves SPARK portent sur le moniteur. Elles ne couvrent pas le code C autour, le pilote UART, les GPIO, ni le matériel. Une erreur dans ces parties pourrait contourner une propriété prouvée. C'est l'une des raisons pour lesquelles les essais sur la vraie carte restent nécessaires.

### 7.5 Ce qui reste possible pour un attaquant

Comme le montrent Ghena et al. pour les vrais carrefours [4], la sûreté ne garantit pas la disponibilité. Les trames normales ne sont pas authentifiées : quelqu'un qui contrôle la liaison peut envoyer des propositions valides mais mauvaises (par exemple, garder le vert d'un côté), ou une trame avec un numéro de séquence très en avance, ce qui fait refuser les vraies trames du Pi et met le carrefour en rouge clignotant. Les feux restent sûrs, mais l'intersection est bloquée. Enfin, si la clé du HMAC est volée, de fausses demandes d'urgence deviennent possibles. Dans la version utilisée pour les essais, une vraie demande d'urgence enregistrée par un attaquant pourrait aussi être rejouée après un tour complet des numéros de séquence, puisque l'étiquette n'a pas d'époque (section 3.4).

## Références

[1] L. Sha, « Using Simplicity to Control Complexity », IEEE Software, vol. 18, no 4, 2001.

[2] L. Sha, « Using Simplicity to Control Complexity » (présentation, University of Illinois at Urbana-Champaign). https://engineering.purdue.edu/dcsl/reading/2007/foob-using_simplicity_to_control_complexity.pdf

[3] Eberle Design, MMU-16LE SmartMonitor, manuel d'utilisation. https://manualmachine.com/eberledesign/mmu16le/17901724-operations-manual

[4] B. Ghena, W. Beyer, A. Hillaker, J. Pevarnek et J. A. Halderman, « Green Lights Forever: Analyzing the Security of Traffic Infrastructure », 8th USENIX Workshop on Offensive Technologies (WOOT 14), 2014. https://jhalderm.com/pub/papers/traffic-woot14.pdf

[5] « Mobile infrared transmitter », Wikipédia (cite N. Huq, R. Vosseler et M. Swimmer, Trend Micro, 2018). https://en.wikipedia.org/wiki/Mobile_infrared_transmitter

[6] B. Schneier, « A Device to Turn Traffic Lights Green », Schneier on Security, 22 février 2023. https://www.schneier.com/blog/archives/2023/02/a-device-to-turn-traffic-lights-green.html
