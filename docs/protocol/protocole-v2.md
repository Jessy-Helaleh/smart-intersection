# Protocole Pi ↔ STM32 – v2 (authentification des urgences)

CSI4900 – Carrefour intelligent
Daniella (rôle C), 10 nov.

Brouillon à valider avec Ahmed.

La v2 garde tout le protocole v1 (`protocole-v1.md`) : mêmes trames de 57 et 37 octets, mêmes champs, même CRC. Elle précise seulement comment l'étiquette d'authentification est calculée et vérifiée, pour qu'Ahmed puisse prouver P6 avec SPARKNaCl, et elle corrige un problème de rejeu trouvé dans la v1.

## 1. Ce qui est protégé

Seules les demandes d'urgence (champ 7 = 1) sont vérifiées. Une fausse demande d'urgence pourrait donner un vert à la mauvaise direction, donc c'est ce qu'il faut empêcher.

Les trames normales ne sont pas authentifiées. Quelqu'un pourrait envoyer une fausse proposition de phase, mais le moniteur la vérifie quand même (pas de verts en conflit, jaune et tout-rouge complets), donc les feux restent sûrs. Les authentifier aussi coûterait un calcul de HMAC toutes les 100 ms pour peu de gain.

## 2. Choix de l'algorithme

SPARKNaCl propose plusieurs outils. Les trois qui pourraient servir :

- HMAC-SHA-256 (`SPARKNaCl.MAC`) : une clé secrète partagée par le Pi et le STM32. Rapide, et l'étiquette peut être tronquée pour tenir dans les 16 caractères de la trame. C'est ce que le simulateur et le banc de fautes utilisent déjà.
- Signature (`Sign`, courbe 25519) : le Pi signe avec une clé privée, le STM32 vérifie avec la clé publique. Plus solide si le STM32 est compromis, mais une signature fait 64 octets, soit 128 caractères en hexadécimal. Il faudrait changer la taille des trames, et la vérification est beaucoup plus lente sur un microcontrôleur.
- Poly1305 (dans `SecretBox`) : demande une nouvelle clé ou un nonce à chaque message, ce qui complique beaucoup le protocole pour notre cas.

Proposition : HMAC-SHA-256, tronqué à 64 bits.

Avec 64 bits, une étiquette au hasard a une chance sur 2^64 d'être bonne. Même en essayant à chaque trame (10 par seconde), il faudrait des milliards d'années pour en deviner une. La troncature est une pratique courante pour les HMAC (on garde les premiers octets).

## 3. Calcul de l'étiquette

- clé : 32 octets, la même sur le Pi et sur le STM32
- message : les octets 1 à 33 de la trame (de `TL` jusqu'à la phase proposée), plus le compteur d'époque (voir section 4)
- étiquette : les 8 premiers octets du HMAC-SHA-256, écrits en 16 chiffres hexadécimaux majuscules
- sans urgence : seize `0`, pas vérifiés

Le STM32 recalcule l'étiquette et la compare à celle de la trame. Il doit vérifier l'étiquette avant de garder le numéro de séquence et l'époque : sinon, une fausse demande d'urgence avec un numéro très en avance décalerait le compteur, et toutes les vraies trames suivantes seraient refusées comme trop anciennes (le STM32 passerait en mode sécurité). La comparaison doit prendre le même temps que les octets soient bons ou non (comparer tous les octets, sans s'arrêter au premier différent), pour ne rien laisser deviner par le temps de réponse. Si l'étiquette est mauvaise, réponse `REJ 03`.

## 4. Rejeu : problème trouvé dans la v1

Dans la v1, le numéro de séquence est inclus dans les octets signés, et le STM32 refuse une trame qui n'est pas plus récente que la dernière. Une trame d'urgence copiée puis renvoyée est donc refusée.

Le problème : le numéro de séquence fait 5 chiffres (00000 à 65535) et revient à zéro. À 10 trames par seconde, il fait le tour en environ 1 h 49. Comme « plus récent » veut dire « en avance de 1 à 32 767 », une vieille trame d'urgence enregistrée redevient « plus récente » environ 55 minutes plus tard. Quelqu'un qui a enregistré une vraie demande d'urgence pourrait la rejouer à ce moment-là, et l'étiquette serait encore bonne.

Correction proposée pour la v2 : un compteur d'époque.
- Le Pi et le STM32 comptent chacun combien de fois le numéro de séquence est revenu à zéro (l'époque).
- L'époque n'est pas envoyée dans la trame (la taille ne change pas), mais elle est ajoutée au message du HMAC, sur 4 octets.
- Une vieille trame d'une autre époque a donc une mauvaise étiquette et est refusée (`REJ 03`).

Comme les trames arrivent toutes les 100 ms, les deux côtés voient le passage à zéro en même temps. Le seul cas difficile est le redémarrage d'une des cartes (voir section 6).

## 5. Clé

- La vraie clé n'est jamais dans le dépôt Git. Chaque carte la lit dans un fichier local (Pi) ou dans une zone de mémoire à part (STM32).
- Le simulateur et le banc utilisent une clé de démonstration, écrite dans le code, seulement pour les tests.
- Pour la démo, une seule clé suffit. Changer de clé régulièrement est un travail futur.

## 6. Limites

- Au démarrage, le STM32 ne connaît ni le dernier numéro de séquence ni l'époque. Proposition : au démarrage, il refuse toute demande d'urgence jusqu'à avoir reçu 10 trames normales de suite (comme pour sortir du mode sécurité), puis il prend l'époque à 0 et le Pi aussi (le Pi recommence à 0 quand il ne reçoit plus de réponse). À valider avec Ahmed.
- Si quelqu'un vole la clé (en lisant la mémoire du Pi ou du STM32), il peut créer de fausses urgences. Une signature (section 2) éviterait ça du côté STM32, mais coûterait trop cher pour ce projet.
- Les trames normales ne sont pas authentifiées (section 1).

## 7. Tests (banc de fautes v1)

Le banc (`tools/banc/banc_fautes.py`, scénarios `urgence` et `rejeu-tour`) teste :
- urgence avec une bonne étiquette : acceptée (`ACC`)
- urgence avec une étiquette au hasard : refusée (`REJ 03`)
- urgence signée avec une autre clé : refusée (`REJ 03`)
- urgence dont on a changé la direction après la signature, avec un CRC recalculé : refusée (`REJ 03`)
- urgence copiée puis renvoyée 1 seconde plus tard : refusée
- urgence rejouée après un tour complet des numéros de séquence : pour ne pas attendre 1 h 49, le banc fait deux sauts de 30 000 numéros, ce que la règle « plus récent » permet

Résultat avec le faux STM32 : en v1, le rejeu après un tour est accepté (la faille de la section 4 est confirmée). En v2 (option `--v2`), il est refusé avec `REJ 03`. Tous les autres essais passent dans les deux versions.

Les sauts de numéros montrent aussi une autre limite : les trames normales ne sont pas authentifiées, donc quelqu'un pourrait envoyer une trame normale avec un numéro très en avance. Les vraies trames du Pi seraient alors refusées comme trop anciennes, et le STM32 passerait en rouge clignotant. Les feux restent sûrs, mais l'intersection est bloquée (déni de service).

## À décider avec Ahmed

- OK pour HMAC-SHA-256 tronqué à 64 bits avec `SPARKNaCl.MAC` ?
- OK pour le compteur d'époque, ajouté au message du HMAC ?
- Comportement au démarrage (section 6).
