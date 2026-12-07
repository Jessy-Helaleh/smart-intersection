# Protocole Pi ↔ STM32 – v2 (authentification des urgences)

CSI4900 – Carrefour intelligent
Daniella (rôle C), 10 nov., version finale du 6 déc.

Version finale, après les essais du 2 décembre. Le schéma de l'étiquette est celui proposé par Jessy le 24 novembre, déjà codé sur le Pi et sur le STM32. Les codes de raison ont été confirmés avec Ahmed le 1er décembre.

La v2 garde tout le protocole v1 (`protocole-v1.md`) : mêmes trames de 57 et 37 octets, mêmes champs, même CRC. Elle précise seulement comment l'étiquette d'authentification est calculée et vérifiée, pour qu'Ahmed puisse prouver P6 avec SPARKNaCl, et ce que le STM32 répond quand une urgence est refusée.

## 1. Ce qui est protégé

Seules les demandes d'urgence (champ 7 = 1) sont vérifiées. Une fausse demande d'urgence pourrait donner un vert à la mauvaise direction, donc c'est ce qu'il faut empêcher.

Les trames normales ne sont pas authentifiées. Quelqu'un pourrait envoyer une fausse proposition de phase, mais le moniteur la vérifie quand même (pas de verts en conflit, jaune et tout-rouge complets), donc les feux restent sûrs. Les authentifier aussi coûterait un calcul de HMAC toutes les 100 ms pour peu de gain.

## 2. Algorithme choisi

HMAC-SHA-256 (`SPARKNaCl.MAC` sur le STM32, la bibliothèque `hmac` de Python sur le Pi), tronqué à 64 bits.

Pourquoi pas les autres outils de SPARKNaCl : une signature (`Sign`) fait 64 octets, soit 128 caractères, et il aurait fallu changer la taille des trames, avec une vérification beaucoup plus lente sur le microcontrôleur. Poly1305 (`SecretBox`) demande un nonce différent à chaque message, ce qui complique le protocole pour rien dans notre cas.

Avec 64 bits, une étiquette au hasard a une chance sur 2^64 d'être bonne. Même en essayant à chaque trame (10 par seconde), il faudrait des milliards d'années pour en deviner une.

## 3. Calcul de l'étiquette

- clé : 32 octets, la même sur le Pi et sur le STM32
- message signé : les octets 1 à 34 de la trame `$TL`, donc de `TL` jusqu'à la virgule qui suit la phase proposée, virgule comprise : `TL,1,SSSSS,NN,SS,EE,WW,1,D,CCC,PP,`
- étiquette : les 8 premiers octets du HMAC-SHA-256, écrits en 16 chiffres hexadécimaux majuscules, aux octets 35 à 50
- sans urgence : seize `0`, pas vérifiés

Attention à la virgule finale : notre première version du simulateur signait sans elle, et toutes ses urgences auraient été refusées par le STM32. Le simulateur et le banc ont été alignés sur le Pi le 24 novembre.

Clé de démonstration, seulement pour les tests et la démo (elle n'est pas secrète puisqu'elle est écrite ici) :

    39958AF6DEFFFF981D32508F4F8FB2071C44F7A62F956F7C60C60F683B211CC2

Vecteurs de test avec cette clé (vérifiés avec le simulateur, `python simulateur_trames.py --test`) :

    $TL,1,00042,03,02,00,01,1,W,085,03,4E9FA6E3150D427F*B828
    $TL,1,00043,03,02,00,01,1,W,085,03,A79A4F6AEB5654E0*0101
    $TL,1,01000,00,00,04,04,1,N,100,01,3690D7E7DCE8653D*0509

Et une trame falsifiée, avec un bon CRC mais une mauvaise étiquette, qui doit être refusée :

    $TL,1,00042,03,02,00,01,1,W,085,03,0123456789ABCDEF*CC8F

Les vecteurs doivent être copiés dans un bloc de code : dans le chat de l'équipe, le formatage a fait disparaître les `*` devant le CRC.

## 4. Vérification sur le STM32

Le STM32 vérifie d'abord la trame comme en v1 (longueur, caractères fixes, CRC, plages de valeurs, cohérence des champs d'urgence, phase proposée, numéro de séquence). Pour une demande d'urgence, il ajoute :

1. Il recalcule l'étiquette et la compare à celle de la trame en temps constant (il compare tous les octets, sans s'arrêter au premier différent), pour ne rien laisser deviner par le temps de réponse.
2. Il vérifie que la demande n'est pas un rejeu : son numéro de séquence doit être plus grand que celui de la dernière urgence acceptée.
3. Il ne garde le nouveau numéro qu'après ces deux vérifications. Sinon, une fausse demande avec un numéro très en avance décalerait le compteur.

Réponses :

- urgence valide : `ACC 00`
- mauvaise étiquette : `REJ 03`
- rejeu : `REJ 03` aussi. Une urgence rejouée a pourtant une étiquette valide (c'est une vraie trame envoyée une deuxième fois). On a choisi de ne pas ajouter de nouveau code pour garder le protocole simple. Le code 03 veut donc dire « étiquette mauvaise ou déjà utilisée », et les journaux ne permettent pas de séparer les deux attaques.
- mode sécurité (pas encore 10 trames valides de suite) : `REJ 06`, même pour une urgence valide

## 5. Rejeu et numéros de séquence

Le numéro de séquence revient à zéro environ toutes les 1 h 49 (65 536 trames à 10 par seconde). En testant la v1 contre le faux STM32, le banc de fautes a montré qu'une vraie demande d'urgence enregistrée pouvait être rejouée après un tour complet et être acceptée.

Nous avions proposé un compteur d'époque (le nombre de tours), ajouté au message du HMAC sans changer la taille des trames. Il n'est pas dans la version utilisée pour les essais : faute de temps, l'équipe a gardé le schéma de Jessy tel quel. La faille du tour complet reste donc une limite connue, écrite dans le rapport.

Les essais du 2 décembre ont trouvé un problème voisin. Le STM32 garde le numéro de la dernière urgence acceptée, même après une perte de liaison. Quand le script de test a recommencé ses numéros à 30000, en dessous de la dernière urgence de l'essai précédent (environ 30400), toutes les vraies urgences ont été refusées comme des rejeux. La même chose arriverait au Pi après un redémarrage.

Jessy propose de remettre ce numéro à zéro quand la liaison est perdue. Ça règle le redémarrage, mais il faut savoir qu'après chaque perte de liaison, une vieille urgence enregistrée redevient acceptable une fois (son numéro est forcément plus grand que zéro). La protection ne repart qu'après le mode sécurité et 10 trames valides, ce qui limite le risque sans l'enlever. Le compteur d'époque, avec une époque tirée au hasard à chaque démarrage, réglerait les deux problèmes : c'est un travail futur.

## 6. Clé

- La vraie clé n'est jamais dans le dépôt Git. Sur le Pi, `pi_link.py` la lit dans le fichier `mac_key.txt` à côté du script, ou avec l'option `--mac-key`. Sur le STM32, elle est dans le code d'Ahmed.
- Le simulateur et le banc utilisent la clé de démonstration de la section 3.
- Pour la démo, une seule clé suffit. Changer de clé régulièrement est un travail futur.

## 7. Résultats des tests

Avec le faux STM32 (banc de fautes, scénarios `urgence` et `rejeu-tour`) :

- urgence avec une bonne étiquette : acceptée
- étiquette au hasard, autre clé, direction changée après la signature : refusées
- urgence renvoyée 1 seconde plus tard : refusée
- urgence rejouée après un tour complet : acceptée (la faille de la section 5)

Sur la vraie carte, le 2 décembre, avec `h7_test.py` (10 tours de trois demandes depuis l'ouest) : les 30 demandes ont reçu la décision attendue. Les 10 valides ont été acceptées, les 10 falsifiées et les 10 rejouées ont été refusées avec `REJ 03`. L'aller-retour était d'environ 9 ms dans les trois cas, dont 8,2 ms pour transmettre les deux trames. Le coût exact de la vérification du HMAC en microsecondes reste à mesurer par Ahmed.

Un premier essai avait donné 20 sur 30 : les urgences valides étaient refusées avec `REJ 06`, parce que le script envoyait seulement 5 trames avant chaque tour au lieu des 10 nécessaires pour sortir du mode sécurité.

## 8. Limites

- Pas de compteur d'époque : rejeu possible après un tour complet des numéros (section 5).
- Le numéro de la dernière urgence n'est pas remis à zéro après un redémarrage, ou alors il l'est à chaque perte de liaison, avec le risque décrit à la section 5.
- Le code 03 couvre à la fois les étiquettes falsifiées et les rejeux.
- Si quelqu'un vole la clé (en lisant la mémoire du Pi ou du STM32), il peut créer de fausses urgences. Une signature éviterait ça du côté STM32, mais coûterait trop cher pour ce projet.
- Les trames normales ne sont pas authentifiées : une trame normale avec un numéro très en avance ferait refuser les vraies trames du Pi et mettrait le carrefour en rouge clignotant. Les feux restent sûrs, mais l'intersection est bloquée.

## 9. Décisions

- 24 nov. : HMAC-SHA-256 tronqué à 64 bits, sur les octets 1 à 34 (virgule comprise), avec la clé de démonstration de Jessy.
- 1er déc. : `REJ 06` en mode sécurité, `REJ 03` pour un rejeu (confirmé par Ahmed).
- Compteur d'époque : proposé, pas mis en place, gardé comme travail futur.
- Remise à zéro du numéro de la dernière urgence : proposée par Jessy, à confirmer avec Ahmed.
