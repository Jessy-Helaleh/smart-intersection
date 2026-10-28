# Résumé – Le moniteur de conflits dans NEMA TS-2

Daniella (rôle C), 27 oct.

## C'est quoi

NEMA TS-2 est la norme utilisée en Amérique du Nord pour les armoires qui contrôlent les feux de circulation. En plus du contrôleur qui gère les phases, la norme demande un deuxième appareil qui surveille les feux : le MMU (Malfunction Management Unit). L'ancienne norme, TS-1, utilisait un appareil plus simple appelé CMU (Conflict Monitor Unit).

C'est la même idée que dans notre projet : le contrôleur décide, un autre appareil vérifie, et s'il y a un problème, l'intersection passe en clignotant.

## Ce que le MMU vérifie

Le MMU mesure la tension sur chaque sortie de feu (rouge, jaune, vert), pour 16 canaux. Une carte de programmation indique quels canaux ont le droit d'être verts en même temps. Tout le reste est considéré comme un conflit.

Les principales vérifications :

- **Conflit** : deux canaux qui n'ont pas le droit d'être actifs en même temps. Le MMU réagit en moins de 450 ms, souvent autour de 150 à 200 ms.
- **Rouge absent** : aucune couleur allumée sur un canal (ampoule brûlée, fil coupé). Environ 500 ms.
- **Double indication** : deux couleurs allumées en même temps sur le même feu.
- **Jaune trop court** : faute si le jaune dure moins de 2,7 s.
- **Jaune + rouge trop court** : le temps de dégagement avant le vert opposé n'est pas respecté.
- **Contrôleur silencieux** : le contrôleur envoie des messages au MMU environ toutes les 100 ms. S'ils s'arrêtent, c'est une faute.
- **Alimentation** : tension 24 V trop basse, etc.

## Ce qui se passe en cas de faute

Le MMU coupe des relais et l'intersection passe en clignotant. Pour les fautes graves (conflit, jaune trop court), le MMU reste bloqué en faute jusqu'à ce qu'un technicien le remette à zéro. Il garde aussi un historique des dernières fautes.

## Comparaison avec notre projet

Ce qui correspond entre NEMA TS-2 et notre projet :

- Le contrôleur, c'est notre Raspberry Pi (Jessy), qui propose les phases.
- Le MMU, c'est le moniteur SPARK sur le STM32 (Ahmed).
- La carte des canaux permis correspond à la matrice de conflits (P2).
- Le jaune minimum et le jaune + rouge correspondent aux durées minimales de jaune et de tout-rouge (P3).
- Les messages toutes les 100 ms correspondent à notre trame `$TL` à 10 Hz, avec perte après 300 ms (EX02).
- Le passage en clignotant correspond à notre mode sécurité en rouge clignotant.
- L'historique des fautes correspond au journal CSV (F11).

Ce qui est différent :

1. Le MMU regarde ce qui est vraiment allumé. Notre moniteur, lui, vérifie les commandes avant de les envoyer. Si une DEL brûle ou si un fil se débranche, on ne le verrait pas. On pourrait relire l'état des sorties du STM32 pour corriger ça.
2. Le MMU est un appareil à part. Chez nous, le moniteur et le reste du code FreeRTOS sont sur la même carte, donc si le STM32 plante, rien ne le surveille.
3. Notre moniteur est prouvé mathématiquement avec SPARK, alors qu'un MMU est seulement testé. C'est le gros avantage de notre approche, à mettre en avant dans le rapport.
4. On n'a pas de propriété pour le rouge absent ni pour la double indication. On pourrait en ajouter si on relit les sorties.

## Sources

- Manuel du MMU-16LE d'Eberle Design : https://manualmachine.com/eberledesign/mmu16le/17901724-operations-manual
- IMSA Traffic Signal I, CMU et MMU : https://open-exam-prep.com/study-guides/imsa-traffic-signal-i/cabinet-wiring-and-components/cmu-and-mmu
- IMSA Traffic Signal III, surveillance MMU/CMU : https://open-exam-prep.com/study-guides/imsa-traffic-signal-iii/nema-atc-cabinet-architecture/mmu-cmu-monitoring

Note : les délais viennent de manuels de fabricants et d'un guide d'étude. Je n'ai pas eu accès à la norme NEMA TS-2 elle-même (elle est payante).
