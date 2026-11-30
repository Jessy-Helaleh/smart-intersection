# Données du rôle B (STM32)

Ahmed. Séance du lundi 30 novembre 2026.

Ce dossier garde ce qui vient du STM32 : le journal d'audit CSV (envoyé par le port USB du ST-LINK) et le coût de la vérification du MAC.

## Montage

Carte NUCLEO-L552ZE-Q avec main.c v2 ou plus récent. Liaison avec le Pi sur PD5 (TX) et PD6 (RX). Jaune de 2 s, tout-rouge de 1 s. Mode sécurité (rouge clignotant) après 300 ms sans trame valide, retour après 10 bonnes trames de suite.

Commit du STM32 utilisé : à remplir

## Ce qu'il y a ici

- le journal d'audit CSV du STM32, un fichier par essai (sert pour H1 et H3)
- le coût de la vérification du MAC en microsecondes, mesuré avec le compteur de cycles DWT (sert pour H7)
