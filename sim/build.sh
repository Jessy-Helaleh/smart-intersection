#!/usr/bin/env bash
# Installe SUMO (Mac M1 inclus) et génère le réseau à feux à cycle fixe de 90 s.
set -e
pip install eclipse-sumo traci sumolib

netconvert \
  --node-files intersection.nod.xml \
  --edge-files intersection.edg.xml \
  --tls.cycle.time 90 \
  --no-turnarounds true \
  -o intersection.net.xml

echo "Réseau généré : intersection.net.xml"
echo "Référence : python baseline.py"
echo "Visualiser : sumo-gui -c intersection.sumocfg  (sur Mac, nécessite XQuartz)"
