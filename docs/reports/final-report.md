# Smart Intersection: an AI that proposes, a proven monitor that decides

CSI4900 – Honours Project
Jessy Helaleh, Ahmed, Daniella Phemba Disonama
Draft of November 10 (structure, introduction, related work, architecture, threats to validity)

Final report: 12 to 15 pages. Sections marked "To write" will be written after the experiment campaigns, or by the role in charge.

## Report outline

1. Introduction (written)
2. Related work (written)
3. System architecture (draft written, 3.2 and 3.3 to be reviewed by Jessy and Ahmed)
4. Formal verification of the monitor with SPARK (Ahmed, about 2 pages)
5. Experimental method: fault-injection harness, traffic profiles, experiment plan (about 1.5 pages)
6. Results: one subsection and one figure per hypothesis, H1 to H8 (about 3 pages)
7. Threats to validity (written)
8. Limitations and future work (about 0.5 page)
9. Conclusion (about 0.5 page)
References

## 1. Introduction

Fixed-cycle traffic lights give each direction a green for a time set in advance, even when one direction is empty and the other is backed up. Adaptive control, which looks at the queues in real time, can do much better. In our SUMO simulations, a "max-pressure" controller cuts the average waiting time by about 60% compared to a fixed cycle (from 14.9 s to 5.9 s).

The problem is that the parts that make the controller smart are also the hardest to verify. A neural-network vehicle detector, a siren classifier or a full operating system can make mistakes, crash or be attacked, and we cannot prove that they never will. But a mistake at a traffic light can cause a crash: two conflicting greens, a yellow that is too short, or a green given to a fake ambulance.

Our approach separates the two roles. A Raspberry Pi running QNX does the smart work: it counts cars and detects pedestrians with a camera, recognizes sirens with a microphone, and proposes a light phase. An STM32 board receives this proposal and decides whether it is safe before applying it. The part that decides, the monitor, is small and written in SPARK, and its safety properties are proven with GNATprove: never conflicting greens, yellows and all-reds that are always long enough, an emergency preemption accepted only if it is authenticated, and flashing red if the Pi goes silent.

A proof is about a model. To check that the real board, with the real serial link, actually respects these properties, we also built a fault-injection harness that plays the role of a faulty or malicious Pi: it goes silent, floods the link, sends contradictory commands, skips yellows, and forges or replays emergency requests.

Our contributions are:
- a two-level architecture for an intersection, where an unverified AI proposes and a proven monitor decides;
- a serial protocol between the Pi and the STM32, designed so that its parser is easy to prove (fixed-length frames, CRC-16, 10 Hz heartbeat, safe mode after 300 ms), with HMAC authentication of emergency requests;
- a replay flaw in the first version of this protocol, found by the fault-injection harness, and its fix;
- a fault-injection harness and a physical model of the intersection, with an experiment campaign linked to each proven property.

## 2. Related work

### 2.1 The Simplex architecture

Our system follows the idea of the Simplex architecture, proposed by Lui Sha [1, 2]. The control system is split in two: a high-performance controller, which can use advanced techniques that are hard to verify (such as neural networks), and a high-assurance controller, simple enough to be verified rigorously. A decision logic monitors the system state and hands control to the safe controller as soon as the state risks leaving a region from which it can still be recovered. The central idea is to use simplicity to control complexity: we get the performance of the complex component without having to prove it.

In our case, the Pi and its AI models play the role of the high-performance controller, and the SPARK monitor on the STM32 plays both the decision logic and the safe controller. The main difference with classic Simplex is that we do not monitor a continuous physical system (like a drone) with a computed recovery region, but a discrete-state system: the light phases. The "safe region" is therefore defined directly by rules on the phases and their durations, which makes it easier to prove.

### 2.2 NEMA TS-2 conflict monitors

Real intersections already apply a similar idea. The NEMA TS-2 standard, used in North America, requires a device in the traffic cabinet that is separate from the controller: the MMU (Malfunction Management Unit) [3]. The MMU measures the actual voltage on each signal output and compares the state of the lights to a list of permitted combinations. It detects conflicting greens, signals with no color lit, yellows that are too short (under 2.7 s) and loss of communication with the controller. When it detects a fault, it puts the intersection into flashing mode, and serious faults stay latched until someone resets them on site.

Ghena et al. [4] analyzed the security of a real traffic signal network in the United States. They took control of the controllers remotely, but showed that the MMU still prevented the most dangerous attacks: any attempt at conflicting greens or yellows put the intersection into flashing mode, since the MMU is a separate circuit that the controller software cannot bypass. However, attacks that stay within "safe" combinations remained possible: all-red everywhere, very short greens to create congestion, or repeated faults to keep the intersection flashing (denial of service).

Our monitor plays the same role as the MMU, with three differences. First, it is proven mathematically instead of only tested. Second, it checks commands before applying them, while the MMU measures what is actually lit, so ours would not detect a burnt-out LED or a stuck relay. Third, it runs on the same board as the rest of the software, while the MMU is a separate device. Like Ghena et al., we observe that safety does not guarantee availability: an attacker who controls the link can keep the intersection in flashing red (section 7).

### 2.3 Hijacking emergency preemption

Preemption lets emergency vehicles get a green as they approach an intersection. Widely used optical systems (for example Opticom) use an infrared emitter on the vehicle, the MIRT (Mobile Infrared Transmitter), which flashes at a set frequency: about 10 Hz for low priority (buses) and about 14 Hz for high priority (emergency) [5]. A receiver on the pole detects this signal and changes the lights.

Since the signal is not authenticated in many systems, anyone who can reproduce the flashing can change the lights. In the United States, the SAFETEA law of 2005 banned the sale and unauthorized use of these emitters [5], and some cities use coded pulses to block home-made emitters. In 2023, a Flipper Zero device reprogrammed to imitate Opticom emitters was reported, which shows that these attacks are within reach of a hobbyist [6]. A Trend Micro report on the security of intelligent transportation systems also mentions this kind of hijacking [5].

Our system does not receive an infrared signal: preemption is requested by the Pi after a detection by the camera (emergency lights) and the microphone (siren). But the same risk exists on the link between the Pi and the STM32, since someone who controls it could send fake emergency requests. This is why each emergency request carries an HMAC tag that the STM32 checks (property P6), and our fault-injection harness tests forging and replay attacks.

## 3. System architecture

Draft (role C). Sections 3.2 and 3.3 are to be reviewed by Jessy and Ahmed.

### 3.1 Overview

The system has two boards connected by a serial link (figure 1). The Raspberry Pi does the "smart" work: it observes the intersection with a camera and a microphone, and every 100 ms it sends the STM32 a phase proposal, with the number of cars waiting in each direction and, if needed, an emergency request. The STM32 checks each proposal and decides. It is the only board connected to the lights. It answers every frame by saying which phase is actually shown, and whether the proposal was applied or refused (and why).

If the Pi goes silent, makes a mistake or sends invalid data, the STM32 does not follow it: it keeps a safe cycle, or switches to flashing red if nothing valid arrives anymore.

Figure 1: overview diagram (to insert, reuse figure 1 of the protocol v1 document, `docs/protocol/protocole-v1.md`).

### 3.2 Raspberry Pi and AI (role A)

The Pi runs QNX SDP 8. The camera is used to count the cars waiting on each approach, to detect pedestrians and to recognize emergency vehicles by their lights. The microphone is used to recognize sirens, with a classifier trained on UrbanSound8K and on our own recordings. Vision and sound are combined to decide whether there is an emergency.

To choose which phase to propose, we tested a "max-pressure" controller in SUMO, which gives the green to the most loaded queues. It cuts the average waiting time by about 60% compared to a fixed cycle.

Current status: the Pi sends protocol frames every 100 ms and reads the STM32's replies. The camera and microphone are not yet supported under QNX (we are waiting for the Camera Module 3), and for now the Pi always sends "no emergency".

### 3.3 STM32 and monitor (role B)

The STM32 is a NUCLEO-L552ZE-Q board, programmed in C with STM32CubeIDE. (The initial plan used a Nucleo-H563ZI.) It handles five phases:
- 0: all-red
- 1: north-south green
- 2: north-south yellow
- 3: east-west green
- 4: east-west yellow

The Pi can only propose 0, 1 or 3. Yellows and all-reds are transitions that the STM32 always does by itself, with a minimum duration, so the Pi cannot shorten them. In the current prototype, the all-red lasts 2 s, the green 5 s and the yellow 2 s. The minimum yellow duration is still to be set (2 s or 3 s, see the requirements).

The 12 LEDs of the model are connected to pins PE2 to PE13 (north, south, east, west; red, yellow, green for each). The link to the Pi uses USART3 (PB10 for TX, PB11 for RX).

The safety decision is made by a monitor written in SPARK, whose properties are proven with GNATprove (section 4). The target properties are: no runtime errors (P1), never conflicting greens (P2), yellows and all-reds always long enough (P3), a preemption that never cuts a yellow (P4) or a pedestrian crossing (P5), an emergency accepted only if it is authenticated (P6), flashing red after losing the Pi (P7), a preemption with a limited duration (P8), and a fixed priority order (P9).

### 3.4 Protocol between the Pi and the STM32 (role C)

The protocol is designed so that the part of the STM32 that reads frames is simple to prove. The main choices are:

- A UART serial link at 115200 baud, in ASCII text, so that frames can be read in a terminal while debugging.
- Fixed-length frames: 57 bytes from the Pi to the STM32 (`$TL`), 37 bytes for the reply (`$ACK`). Each field is padded with zeros and is always at the same position, so there is no need to search for commas.
- A CRC-16 (CCITT-FALSE) on each frame, instead of a simple XOR, which lets some errors through.
- A sequence number in each frame: the STM32 refuses old or replayed frames.
- A heartbeat: the Pi's frame arrives every 100 ms. With no valid frame for 300 ms, the STM32 switches to flashing red. To return to normal, it needs 10 valid frames in a row, then an all-red phase.
- A reply to every valid frame, with the phase actually shown, a decision (applied, refused or safe mode), a reason code when refused, and the STM32's time. These replies are used both by the Pi and by our experiments.
- An authentication tag (HMAC-SHA-256 truncated to 64 bits, with SPARKNaCl) on each emergency request.

An invalid frame is ignored without a reply. The STM32 checks, in order: the length, the fixed characters, the CRC, the value ranges, the consistency of the emergency fields, the proposed phase, then the sequence number. After invalid data, it resynchronizes on the next `$`.

Version 2 of the protocol fixes a replay flaw that our fault-injection harness found in version 1: since the sequence number wraps around to zero about every 1 h 49 min (at 10 Hz), a real emergency request recorded by an attacker could be replayed about 55 minutes later and be accepted. Version 2 adds an epoch counter, which counts the wraparounds, to the tag computation, without changing the frame size (section 6).

### 3.5 Physical model (role C)

The model is a 50 × 50 cm board with a four-way intersection. Each approach has an incoming lane and an outgoing lane, 5 cm wide, with room for two small cars (1:64 scale) waiting. There is a three-LED light at each corner, placed across and to the right of the lane it controls. The camera is mounted above the center, pointing down: at 45 cm with the Camera Module 3 Wide (120° field of view), or about 70 cm with the standard model. A top-down view keeps cars from hiding each other and shows the emergency lights clearly.

The model also includes four pedestrian buttons, a PIR sensor, an LCD screen, the microphone, a small speaker to play test sirens, and a small emergency vehicle with two flashing LEDs. The three wires of the serial link go through a header on the breadboard, so that either the Pi or, in its place, a laptop with a USB-serial adapter can be plugged in.

Since the red LEDs of the lights are in the camera's field of view, the model could mistake them for emergency lights. Their position is known, so these areas can be masked in the image.

### 3.6 Test tools (role C)

To test the STM32 without depending on the Pi, we wrote four tools in Python (details in section 5):
- a frame simulator, which plays the role of the Pi;
- a fault-injection harness, which plays the role of a faulty or attacked Pi and automatically checks the properties from the STM32's replies;
- a clock synchronization tool, which estimates the offset and drift between the PC's clock and the STM32's clock to measure end-to-end delays;
- analysis scripts, which produce the summary of the trials and the figures.

During development, the harness was tested against a fake STM32 written in Python. We added bugs on purpose (skipped yellow, no safe mode, no resynchronization) to check that the harness detects them.

## 4. Formal verification of the monitor

To write by Ahmed: phase model, conflict matrix, SPARK contracts, properties P1 to P9, GNATprove results, counterexamples found and fixed.

## 5. Experimental method

To write after the campaigns, based on `docs/experiments/plan-experiences.md` and `docs/experiments/profils-trafic.md`: fault-injection harness, fake STM32 used during development, traffic profiles, hypotheses H1 to H8, factors, levels and repetitions.

## 6. Results

To write after the campaigns (November 16 to 20): one subsection per hypothesis, with the figure produced by `tools/analyse/analyse.py` and the table of trials and failures.

## 7. Threats to validity

### 7.1 Internal validity

Measuring from the replies. The harness does not see the LEDs: it infers the active phase and its duration from the STM32's `$ACK` replies, which arrive every 100 ms. A measured duration can therefore be off by about 100 ms, and we accept a margin of 0.15 s. A very short phase (under 100 ms) could fall between two replies without being seen. Also, the harness checks what the STM32 says it does, not what is actually lit: a bug between the monitor and the GPIO outputs would not be detected.

Same author for the protocol and the harness. The protocol, the fault-injection harness and the fake STM32 were written by the same person. A misunderstanding of the protocol could therefore end up on both sides and go unnoticed. Tests on the real board, programmed by Ahmed from the protocol document, reduce this risk.

Fake STM32. The harness was developed and checked against a fake STM32 in Python. To show that the harness really detects faults, we added bugs on purpose to the fake STM32 (skipped yellow, no safe mode, no resynchronization), and the harness detected all of them. But only results obtained on the real board count for the hypotheses.

Clock synchronization. End-to-end delays (H8) depend on the synchronization between the Pi's or PC's clock and the STM32's clock. Its uncertainty is half of the shortest measured round trip, and it is recorded at each session.

Order of the trials. To keep one trial from affecting the next (for example, an STM32 still in safe mode), each scenario starts with 1.5 s of normal heartbeat, and the order of the scenarios is shuffled with a recorded seed.

### 7.2 External validity

Scale of the model. The model is 50 × 50 cm and only holds 2 waiting cars per approach. Heavy-traffic scenarios can only be run in SUMO.

Traffic profiles. The flow rates of the profiles were chosen by us to represent typical situations; they do not come from real traffic counts. The efficiency results (H6) depend on these choices.

Hardware. All trials use a single board (NUCLEO-L552ZE-Q), a single serial link and the lighting of a single room. Vehicle detection was first evaluated on images from the same session as the training, and the siren classifier has a recall of 0.75: these results could change on the model or at a real intersection.

Simple intersection. We only model a four-way intersection with two main phases. Real intersections have protected turns, more phases and controllers coordinated with each other.

### 7.3 Construct validity

No failure is not a proof. A trial without failure does not show that the system is always safe. With the rule of three, n trials without failure bound the real failure rate below about 3/n (with 95% confidence), which is about 10% for 30 trials. The strong guarantees come from the SPARK proofs; the trials mostly check that the real board behaves like the proven model.

Reply codes. We use the STM32's decisions (`ACC`, `REJ`, `SAF`) as indicators of its behavior. If the STM32 replied `REJ` without really refusing the command, the harness would not see it directly; it would only see it if the active phase changed in a forbidden way.

Replay after a wraparound. To test a replay after a full wraparound of the sequence numbers without waiting 1 h 49 min, the harness jumps the sequence number twice by 30,000, which the protocol rule allows. A real attacker would wait for the natural wraparound; the result (frame accepted or refused) should be the same, but the path is not identical.

### 7.4 Scope of the proofs

The SPARK proofs cover the monitor. They do not cover the C code around it, the UART driver, the GPIOs or the hardware. An error in these parts could bypass a proven property. This is one of the reasons why trials on the real board are still necessary.

### 7.5 What an attacker can still do

As Ghena et al. show for real intersections [4], safety does not guarantee availability. Normal frames are not authenticated: someone who controls the link can send valid but bad proposals (for example, keeping the green on one side), or a frame with a sequence number far ahead, which makes the STM32 refuse the Pi's real frames and puts the intersection in flashing red. The lights stay safe, but the intersection is blocked. Finally, if the HMAC key is stolen, fake emergency requests become possible.

## References

[1] L. Sha, "Using Simplicity to Control Complexity," IEEE Software, vol. 18, no. 4, 2001.

[2] L. Sha, "Using Simplicity to Control Complexity" (slides, University of Illinois at Urbana-Champaign). https://engineering.purdue.edu/dcsl/reading/2007/foob-using_simplicity_to_control_complexity.pdf

[3] Eberle Design, MMU-16LE SmartMonitor, operations manual. https://manualmachine.com/eberledesign/mmu16le/17901724-operations-manual

[4] B. Ghena, W. Beyer, A. Hillaker, J. Pevarnek and J. A. Halderman, "Green Lights Forever: Analyzing the Security of Traffic Infrastructure," 8th USENIX Workshop on Offensive Technologies (WOOT 14), 2014. https://jhalderm.com/pub/papers/traffic-woot14.pdf

[5] "Mobile infrared transmitter," Wikipedia (cites N. Huq, R. Vosseler and M. Swimmer, Trend Micro, 2018). https://en.wikipedia.org/wiki/Mobile_infrared_transmitter

[6] B. Schneier, "A Device to Turn Traffic Lights Green," Schneier on Security, February 22, 2023. https://www.schneier.com/blog/archives/2023/02/a-device-to-turn-traffic-lights-green.html
