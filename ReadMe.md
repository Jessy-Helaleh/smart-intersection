Carrefour Intelligent sous Assurance à l'Exécution
Smart Intersection with Runtime Safety Assurance

CSI 4900 — Honours Research Project, Fall 2026 School of Electrical Engineering and Computer Science, University of Ottawa

An AI running on a Raspberry Pi 4 under QNX watches a model intersection by camera and microphone, counts vehicles and pedestrians, detects emergency vehicles, and proposes traffic light phases. Every command it produces is checked by a conflict monitor written in SPARK and mathematically proven correct with GNATprove, running on a Nucleo-H563ZI under FreeRTOS guaranteeing the intersection can never display an unsafe combination of lights, even if the AI is wrong, misbehaving, or under attack.

Research question: Can a formally proven conflict monitor guarantee the safety of an AI-regulated intersection, including under emergency preemption, without losing the throughput gains the AI provides?
