# Test de la liaison série Pi – STM32 (11 nov.)

CSI4900 – Carrefour intelligent
Daniella (rôle C)

Séance avec Jessy (Pi) et Ahmed (Nucleo). Objectifs : faire marcher la liaison série avec le battement à 10 Hz, tester le mode sécurité, faire tourner un premier scénario sur la maquette, et finir le test de la maquette.

## À apporter

- des fils de connexion femelle-mâle et mâle-mâle
- le portable avec Python, pyserial, le simulateur (`tools/simulateur/`) et le banc (`tools/banc/`)
- l'adaptateur USB-série 3,3 V, si on en a un (pour tester sans le Pi)
- un téléphone pour les photos et une vidéo
- la maquette avec les 12 DEL, le Pi, son alimentation, le programme qui envoie les trames `$TL`.
- la Nucleo, son câble USB, le firmware qui lit les trames.

## Branchements

Tout est en 3,3 V. Ne jamais brancher une broche 5 V du Pi sur la Nucleo.

- Pi TX (GPIO14, broche 8) → PB11 (RX de l'USART3)
- Pi RX (GPIO15, broche 10) ← PB10 (TX de l'USART3)
- Pi GND (broche 6) ↔ GND de la Nucleo
- 12 DEL : PE2 à PE13 (voir `docs/maquette/table-broches.md`), toutes les cathodes au GND

Vérifier l'emplacement de PB10 et PB11 sur les connecteurs de la Nucleo avant de brancher (Ahmed).

## Étapes

Les étapes vont du plus simple au plus complet. Si une étape ne marche pas, on s'arrête et on règle le problème avant de continuer.

1. DEL une par une. Ahmed allume chaque broche de PE2 à PE13. On vérifie que la bonne DEL s'allume (bon feu, bonne couleur). On vérifie aussi ce que veut dire « Nord » : la voie qui arrive du nord, ou le feu placé du côté nord.

2. Cycle fixe sur la maquette. Le STM32 fait son cycle sans le Pi (tout-rouge, vert N-S, jaune N-S, tout-rouge, vert E-O, jaune E-O). On vérifie l'ordre et les durées. Photo et courte vidéo. Ça termine la tâche « Maquette finished + tested ».

3. Test du câblage. Le Pi envoie ses trames, et le STM32 allume une DEL (ou la fait clignoter) à chaque trame reçue. Si rien ne s'allume, vérifier que TX et RX sont bien croisés et que le GND est commun.

4. Trames et réponses. Le Pi envoie une trame `$TL` toutes les 100 ms, et le STM32 répond une trame `$ACK` de 37 octets. On regarde quelques réponses dans le terminal :
   - le `*` est bien à l'octet 31, juste avant le CRC
   - le numéro de séquence est le même que dans la trame `$TL`
   - le CRC est bon (le programme de Jessy ou le simulateur le vérifient)

5. Battement. On laisse tourner 1 minute. Aucune réponse ne doit manquer, et aucun `SAF`.

6. Mode sécurité. Jessy arrête son programme (ou on débranche le fil TX du Pi). Les feux doivent passer au rouge clignotant en moins de 300 ms. Filmer. Quand le Pi recommence, le STM32 doit revenir à la normale après 10 trames (environ 1 s), en passant par le tout-rouge.

7. Premier scénario de trafic. Profil 1 (trafic léger) en version maquette, pendant 3 minutes : une voiture par branche, déplacée à la main toutes les 20 secondes (voir `docs/experiments/profils-trafic.md`). Pour l'instant, sans la caméra, le Pi envoie des nombres de voitures fixes : on vérifie surtout que les phases changent normalement et que rien ne casse.

8. Si on a le temps : banc de fautes depuis le portable, avec l'adaptateur USB-série à la place du Pi :

       python banc_fautes.py --port COMx --jaune-min 2 --tout-rouge-min 2 --scenarios silence,conflit,jaune-saute

   (jaune et tout-rouge de 2 s, les valeurs actuelles d'Ahmed)

9. Si on a le temps : synchronisation d'horloge sur la vraie liaison, toujours avec l'adaptateur :

       python synchro_horloge.py --port COMx --echanges 100

   Noter le décalage, la dérive et l'incertitude. Ça termine la partie « synchronisation d'horloge » de la tâche Ethernet ou série.

## À garder

- les fichiers CSV du Pi et du banc
- les photos et vidéos (maquette, cycle fixe, rouge clignotant)
- ce qui a marché, ce qui n'a pas marché, et ce qu'on a changé, pour le journal de décisions

## Résultats

À remplir pendant la séance.

1. DEL une par une :
2. Cycle fixe :
3. Câblage :
4. Trames et réponses :
5. Battement :
6. Mode sécurité (délai observé) :
7. Premier scénario :
8. Banc de fautes :
9. Synchronisation d'horloge (décalage, dérive, incertitude) :
