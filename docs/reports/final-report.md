# Real-time AI-driven smart intersection with formally verified safety

An AI that proposes the lights, a separate monitor that decides

CSI4900 – Honours Project, University of Ottawa, Fall 2026
Jessy Helaleh, Ahmed Omar, Daniella Phemba Disonama
Supervisor: Mohamed Ali Ibrahim
Final version of December 17

English translation of `rapport-final.md`, which is the version to hand in (the presentation is in French).

Final report: 12 to 15 pages.

## Report outline

1. Introduction (written)
2. Related work (written)
3. System architecture (written)
4. The monitor and what is verified (written)
5. Experimental method (written)
6. Results: one subsection per hypothesis, H1 to H7 (written)
7. Threats to validity (written)
8. Limitations and future work (written)
9. Conclusion (written)
References

## 1. Introduction

Fixed-cycle traffic lights give each direction a green for a time set in advance, even when one direction is empty and the other is backed up. Adaptive control, which looks at the queues in real time, can do much better. In our SUMO simulations, a "max-pressure" controller cuts the average waiting time by about 60% compared to a fixed cycle (from 14.9 s to 5.9 s).

The problem is that the parts that make the controller smart are also the hardest to verify. A neural-network vehicle detector, a siren classifier or a full operating system can make mistakes, crash or be attacked, and we cannot prove that they never will. But a mistake at a traffic light can cause a crash: two conflicting greens, a yellow that is too short, or a green given to a fake ambulance.

Our approach separates the two roles. A Raspberry Pi running QNX does the smart work: it counts cars and detects pedestrians with a camera, recognizes sirens with a microphone, and proposes a light phase. An STM32 board receives this proposal and decides whether it is safe before applying it. The part that decides, the monitor, is small and simple. It is written in C on FreeRTOS and enforces its rules by construction: never conflicting greens, yellows and all-reds that are always long enough, an emergency preemption accepted only if it is authenticated, and flashing red if the Pi goes silent. The authentication check uses SPARKNaCl, a cryptographic library written in SPARK and proven with GNATprove. The rest of the monitor has no formal proof (section 4).

Since the monitor's logic is not proven, the trials are what show whether it keeps its rules. To check that the real board, with the real serial link, actually respects these properties, we also built a fault-injection harness that plays the role of a faulty or malicious Pi: it goes silent, floods the link, sends contradictory commands, skips yellows, and forges or replays emergency requests.

Our contributions are:
- a two-level architecture for an intersection, where an unverified AI proposes and a simple, separate monitor decides;
- a serial protocol between the Pi and the STM32, designed so that its parser is simple to verify (fixed-length frames, CRC-16, 10 Hz heartbeat, safe mode after 300 ms), with HMAC authentication of emergency requests;
- a replay flaw in the first version of this protocol, found by the fault-injection harness, and its fix;
- a fault-injection harness and a physical model of the intersection, with an experiment campaign linked to each property of the monitor.

## 2. Related work

### 2.1 The Simplex architecture

Our system follows the idea of the Simplex architecture, proposed by Lui Sha [1, 2]. The control system is split in two: a high-performance controller, which can use advanced techniques that are hard to verify (such as neural networks), and a high-assurance controller, simple enough to be verified rigorously. A decision logic monitors the system state and hands control to the safe controller as soon as the state risks leaving a region from which it can still be recovered. The central idea is to use simplicity to control complexity: we get the performance of the complex component without having to prove it.

In our case, the Pi and its AI models play the role of the high-performance controller, and the monitor on the STM32 plays both the decision logic and the safe controller. The main difference with classic Simplex is that we do not monitor a continuous physical system (like a drone) with a computed recovery region, but a discrete-state system: the light phases. The "safe region" is therefore defined directly by rules on the phases and their durations, which makes it easier to verify.

### 2.2 NEMA TS-2 conflict monitors

Real intersections already apply a similar idea. The NEMA TS-2 standard, used in North America, requires a device in the traffic cabinet that is separate from the controller: the MMU (Malfunction Management Unit) [3]. The MMU measures the actual voltage on each signal output and compares the state of the lights to a list of permitted combinations. It detects conflicting greens, signals with no color lit, yellows that are too short (under 2.7 s) and loss of communication with the controller. When it detects a fault, it puts the intersection into flashing mode, and serious faults stay latched until someone resets them on site.

Ghena et al. [4] analyzed the security of a real traffic signal network in the United States. They took control of the controllers remotely, but showed that the MMU still prevented the most dangerous attacks: any attempt at conflicting greens or yellows put the intersection into flashing mode, since the MMU is a separate circuit that the controller software cannot bypass. However, attacks that stay within "safe" combinations remained possible: all-red everywhere, very short greens to create congestion, or repeated faults to keep the intersection flashing (denial of service).

Our monitor plays the same role as the MMU, with three differences. First, its check of emergency requests relies on a proven library, but the rest of its logic is, like the MMU, checked by testing. Second, it checks commands before applying them, while the MMU measures what is actually lit, so ours would not detect a burnt-out LED or a stuck relay. Third, it runs on the same board as the rest of the software, while the MMU is a separate device. Like Ghena et al., we observe that safety does not guarantee availability: an attacker who controls the link can keep the intersection in flashing red (section 7).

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

Current status (December 6): the camera works under QNX and counts the cars on each approach (section 6.9). The Pi runs a fixed cycle or max-pressure, sends authenticated emergency requests, and logs every frame and reply. The siren classifier is trained (mean recall 0.75 on UrbanSound8K) but was not yet used in the trials on the model.

We also tried a learned version of the car detector. On October 29, a pre-trained YOLOv8n was retrained on 87 phone photos of the model (528 cars, car class only; 70 photos for training and 17 for validation). On validation, it reaches a precision of 0.999, a recall of 1.000 and a mAP50 of 0.995 (`vision/results/experiments.md`). These values are too optimistic: the validation photos come from the same session as the training photos and look very much like them, and they do not come from the Pi's camera. This detector could not run on the Pi, because Python on QNX has neither numpy nor onnxruntime (`decision.md`). Counting on the model therefore uses simple image processing: a reference image of the empty model, compared in one zone per approach.

### 3.3 STM32 and monitor (role B)

The STM32 is a NUCLEO-L552ZE-Q board, programmed in C with STM32CubeIDE. (The initial plan used a Nucleo-H563ZI.) It handles five phases:
- 0: all-red
- 1: north-south green
- 2: north-south yellow
- 3: east-west green
- 4: east-west yellow

The Pi can only propose 0, 1 or 3. Yellows and all-reds are transitions that the STM32 always does by itself, with a minimum duration, so the Pi cannot shorten them. In the firmware used for the trials, the yellow lasts 2 s and the all-red 1 s.

The 12 LEDs of the model are connected to pins PE2 to PE13 (north, south, east, west; red, yellow, green for each). The link to the Pi uses USART2 (PD5 for TX, PD6 for RX), at 115200 baud.

The safety decision is made by a monitor written in C on FreeRTOS (section 4). The target properties are: no runtime errors (P1), never conflicting greens (P2), yellows and all-reds always long enough (P3), a preemption that never cuts a yellow (P4) or a pedestrian crossing (P5), an emergency accepted only if it is authenticated (P6), flashing red after losing the Pi (P7), a preemption with a limited duration (P8), and a fixed priority order (P9).

### 3.4 Protocol between the Pi and the STM32 (role C)

The protocol is designed so that the part of the STM32 that reads frames is simple to verify. The main choices are:

- A UART serial link at 115200 baud, in ASCII text, so that frames can be read in a terminal while debugging.
- Fixed-length frames: 57 bytes from the Pi to the STM32 (`$TL`), 37 bytes for the reply (`$ACK`). Each field is padded with zeros and is always at the same position, so there is no need to search for commas.
- A CRC-16 (CCITT-FALSE) on each frame, instead of a simple XOR, which lets some errors through.
- A sequence number in each frame: the STM32 refuses old or replayed frames.
- A heartbeat: the Pi's frame arrives every 100 ms. With no valid frame for 300 ms, the STM32 switches to flashing red. To return to normal, it needs 10 valid frames in a row, then an all-red phase.
- A reply to every valid frame, with the phase actually shown, a decision (applied, refused or safe mode), a reason code when refused, and the STM32's time. These replies are used both by the Pi and by our experiments.
- An authentication tag (HMAC-SHA-256 truncated to 64 bits, with SPARKNaCl) on each emergency request.

An invalid frame is ignored without a reply. The STM32 checks, in order: the length, the fixed characters, the CRC, the value ranges, the consistency of the emergency fields, the proposed phase, then the sequence number. After invalid data, it resynchronizes on the next `$`.

The tag is computed over the first 34 characters of the frame (`TL,...,PP,`) with a shared demo key, and the STM32 compares it in constant time. A replayed emergency is refused with reason 03, the same code as a bad tag. The STM32 only accepts an emergency whose sequence number is higher than the last accepted one.

While testing version 1 against a fake STM32, our fault-injection harness showed a replay flaw: since the sequence number wraps around about every 1 h 49 min (at 10 Hz), a real emergency request recorded by an attacker could be replayed after a wraparound and be accepted. We proposed a version 2 that adds an epoch counter to the tag computation. The scheme used in the trials does not include it yet, so this flaw remains a known limitation (section 7.5). The trials found a related problem with the same counter after a restart of the Pi (section 6.11).

### 3.5 Physical model (role C)

The model is a 50 × 50 cm board with a four-way intersection. Each approach has an incoming lane and an outgoing lane, 5 cm wide, with room for two small cars (1:64 scale) waiting. There is a three-LED light at each corner, placed across and to the right of the lane it controls. The camera is mounted above the center, pointing down: at 45 cm with the Camera Module 3 Wide (120° field of view), or about 70 cm with the standard model. A top-down view keeps cars from hiding each other and shows the emergency lights clearly.

Two pedestrian push buttons were added, one per axis, wired to the STM32 (PC6 for the north-south axis, PD11 for the east-west axis). The initial plan also included a PIR sensor, an LCD screen, the microphone, a small speaker to play test sirens, and a small emergency vehicle with two flashing LEDs. The three wires of the serial link go through a header on the breadboard, so that either the Pi or, in its place, a laptop with a USB-serial adapter can be plugged in.

Since the red LEDs of the lights are in the camera's field of view, the model could mistake them for emergency lights. Their position is known, so these areas can be masked in the image.

### 3.6 Test tools (role C)

To test the STM32 without depending on the Pi, we wrote four tools in Python (details in section 5):
- a frame simulator, which plays the role of the Pi;
- a fault-injection harness, which plays the role of a faulty or attacked Pi and automatically checks the properties from the STM32's replies;
- a clock synchronization tool, which estimates the offset and drift between the PC's clock and the STM32's clock to measure end-to-end delays;
- analysis scripts, which produce the summary of the trials and the figures.

During development, the harness was tested against a fake STM32 written in Python. We added bugs on purpose (skipped yellow, no safe mode, no resynchronization) to check that the harness detects them.

## 4. The monitor and what is verified

This section describes the monitor as it runs on the board during our trials. The initial plan was to write the monitor in SPARK and prove its properties with GNATprove. The final monitor is written in C on FreeRTOS, and only the check of the emergency tag uses proven code: the SPARKNaCl library.

### 4.1 What the monitor does

The monitor runs on the NUCLEO-L552ZE-Q, in a FreeRTOS task that loops every millisecond. Reception on USART2 is interrupt-driven, one byte at a time: a frame starts with `$`, must be exactly 57 bytes long and end with `\n`, otherwise it is dropped.

For each complete frame, the monitor runs the following checks, in this order:

1. The frame format: fixed characters, commas in the right places, CRC-16 over bytes 1 to 50, and value ranges (counts, confidence from 0 to 100, direction only if there is an emergency, proposed phase 0, 1 or 3, tag set to zero if there is no emergency). A malformed frame is dropped without a reply.
2. For an emergency request, the HMAC tag (section 4.2). A bad tag gives `REJ 03`.
3. For an emergency request, replay: if its sequence number is not greater than that of the last accepted emergency, it is refused with `REJ 03`. In the version used for the trials, this number was not reset after a link loss (section 6.11).
4. The sequence number of every frame: it must advance by 1 to 32,767 from the previous frame (compared modulo 65,536). After a link loss, the monitor accepts any number to resynchronize, which lets the Pi restart at 0.

A frame that passes all of this is valid. If the monitor is in safe mode, it answers `REJ 06` and counts valid frames; at the 10th in a row, it leaves safe mode through all-red. Otherwise, it answers `ACC 00` and takes the requested phase into account.

The lights follow a five-state machine (0 all-red, 1 north-south green, 2 north-south yellow, 3 east-west green, 4 east-west yellow). A green can only go to the yellow of its axis, a yellow only to all-red, and all-red only to a green. Yellow lasts at least 2 s and all-red at least 1 s. A green lasts at least 10 s (a minimum added to the STM32 after December 7, section 6.10), except during an emergency: the current green then goes to yellow right away, but the yellow and all-red are kept. The twelve LEDs are driven from this single phase variable, which makes it impossible by construction to light two conflicting greens.

If no valid frame arrives for 300 ms, the monitor enters safe mode: the four reds flash (500 ms on, 500 ms off) and everything else is off. The monitor also handles two pedestrian push buttons, one per axis, with a 30 ms debounce: a press is served at the end of the minimum green: yellow, 1 s of all-red, 5 s of crossing with all lights red, then 1 more second of all-red before the next green. A press is ignored in safe mode, and it waits while an emergency is active. Each decision is written to a 32-entry audit log in memory.

### 4.2 Checking the tag with SPARKNaCl

The HMAC-SHA-256 check uses SPARKNaCl, a cryptographic library written in SPARK. It is compiled for the Cortex-M33 with the GNAT runtime library, and called from C through a small Ada bridge (`mac_bridgeinit`, `verify_mac`). The authors of SPARKNaCl proved with GNATprove the absence of runtime errors in the library.

At startup, the monitor tests the bridge before trusting any emergency. It checks a test vector with a known key (tag `2A3B60DC6B1C15A3`, which we recomputed on our side), then three test frames from the Pi (two valid and one forged). If any of these tests fails, all emergency requests are refused: the monitor fails safe.

Ahmed measured the time of one check with the DWT cycle counter, read in the debugger: 26,697 cycles at 110 MHz, or 242 µs. This is far below the 100 ms between two frames.

### 4.3 Properties P1 to P9 in the code

- P1 (no runtime errors): the C code uses fixed-size arrays and bounded writes, but it is not proven. Only the SPARKNaCl library is.
- P2 (never conflicting greens): guaranteed by construction, since a single phase variable drives the LEDs. Never seen to fail in the trials.
- P3 (yellow and all-red long enough): respected in normal operation and during emergencies, but not when entering safe mode, which sets the phase to 0 right away (section 6.11).
- P4 (preemption never cuts a yellow): respected, tested with H5 (20 complete yellows and 20 complete all-reds).
- P5 (preemption never cuts a pedestrian crossing): crossings are coded, but no trial combined an emergency and a crossing.
- P6 (emergency accepted only if authenticated): coded with SPARKNaCl and the startup self-test, tested with H7 (30 out of 30).
- P7 (flashing red after losing the Pi): coded (300 ms), tested with H3.
- P8 (preemption with a limited duration): not coded. The emergency green stays as long as the Pi sends the emergency.
- P9 (fixed priority order): coded. Safe mode comes before the emergency, then the pedestrian, then the AI's request. The manual stop is not coded.

The audit log also has a limit: it keeps 32 entries, the oldest is overwritten without a signal, and it is not sent off the board.

### 4.4 What is not proven

The monitor's logic (frame parsing, phase machine, safe mode, pedestrian buttons) is written in C and has no GNATprove proof. The only proven part is the SPARKNaCl library, and its proof does not cover the bridge that calls it. The guarantees on the lights therefore come from the simplicity of the monitor, its construction (a single phase variable, a five-state machine) and the trials on the real board (section 6), not from a proof. Section 7.4 comes back to this limit.

## 5. Experimental method

The hypotheses H1 to H7 and the planned factors, levels and repetitions are in `docs/plan-experiences.md`. The trials on the real board took place in two sessions:

- November 25: first working link between the Pi and the STM32 (`data/role-a/link/link_cycle_ok.csv`).
- December 2: H7, H3 and H5 (`data/role-a/link/`, with the full terminal output in `dec2_session.txt`).
- December 7: H2 (`data/role-a/H2/`) and H6 (`data/role-a/H6/`), with cars on the model. The same day, the full loop of milestone J3 ran end to end for about 3 minutes: the camera counts the cars, the Pi proposes phases with max-pressure and the STM32 drives the lights (`data/role-a/j3/dec7_j3.csv`).
- Filming of the demonstration video (data committed on December 10, `data/role-a/demo/`): six sessions with the normal Pi program, two of them with the police car (`demo_urgence.csv`, `demo_urgence2.csv`) and two with the pedestrian buttons (`demo_pietons.csv`, `ped_fix.csv`). In these logs, the time comes from the Pi's clock, not the STM32's; it is accurate to about 10 ms.

H4 was measured by Jessy on the Pi alone on November 21 and 22 (`data/role-a/H4/`), and the car-counting test was done on November 21.

In every trial on the board, the Pi (or a test script running on the Pi) sends frames every 100 ms and logs each reply. Each `$ACK` carries the phase actually shown, the decision, the reason code and the STM32's clock in milliseconds. Durations of phases are therefore measured with the STM32's own clock, with a resolution of one frame (100 ms between replies, but the change itself is time-stamped to the millisecond). The figures of section 6 are produced by `tools/analyse/analyse_dec2.py` (H3, H5, H7) and `tools/analyse/analyse_dec7.py` (H2, H6) from these logs. One H3 run was also filmed with a phone (30 images per second), which shows what the LEDs do when the Pi stops and no replies can be logged.

For H2, we simplified the original plan, because the model only holds 2 cars per approach. Instead of having cars arrive for 5 minutes, we place the same group of cars at the start, start the lights, and every 3 seconds remove the front car of each approach that has a green, until the board is empty. Three starting layouts: p1 balanced (2 cars on each approach), p2 heavier on North-South (2, 2, 1, 1), and p3 heavier on East-West. Each layout is run with the fixed cycle (42 s of green per axis), then with max-pressure (10 s minimum green, 60 s maximum). The camera counts the cars every second, and Jessy's `h2_metrics.py` computes the total waiting time in car-seconds (the number of waiting cars, summed second by second).

For H6, a single run of the Pi program was used for the whole session. The police car, lights flashing, is placed on an approach, and we check whether the camera reports the right approach and whether the STM32 gives the green to that axis.

The tests used three scripts written by Jessy: `h7_test.py` (valid, forged and replayed emergency requests), `preempt_test.py` (an authenticated emergency request sent during a green, then the phases are followed until the requested green), and `pi_link.py` (the normal Pi program, stopped with Ctrl+C or with a wire pulled out to cut the link).

## 6. Results

### 6.1 Summary

- H1 (safety under faults): not run on the real board. The fault-injection harness was only run against the fake STM32.
- H2 (efficiency on the model): supported in a small trial. With the same cars, max-pressure reduced the total waiting time by 39% (from 866 to 524 car-seconds over the three layouts), with a single repetition.
- H3 (loss of the Pi): supported. The STM32 switched to flashing red in 6 of 6 link cuts and came back through all-red at the 10th valid frame in 8 of 8 cases. But entering safe mode does not wait for the yellow (section 6.11).
- H4 (heartbeat jitter on the Pi): supported under saturating load. The worst deviation dropped from 13.75 ms to 0.94 ms with isolation.
- H5 (preemption): supported. 10 of 10 emergency requests got their green in about 3.1 s, with the full yellow and all-red every time.
- H6 (emergency detection by the camera): partly supported. 18 alerts for the police car, 17 accepted by the STM32, and the green on the right axis after 3.1 s every time its approach was red. During the filming of the demo, 26 more alerts, all accepted. But a December 7 session produced 4 alerts we cannot explain, all refused by the STM32 because of the emergency counter (section 6.11).
- H7 (forged and replayed preemption): supported. 30 of 30 requests decided as expected.
- Minimum green (outside the initial hypotheses): on the board, no green shorter than 10 s during the filming of the demo (section 6.10).
- Pedestrian buttons (outside the initial hypotheses): 4 crossings during the filming of the demo, each with a 2 s yellow and 7 s of all-red, including 5 s of crossing (section 6.10).

### 6.2 H1: safety under faults

H1 was not tested on the real board. The fault-injection harness (`tools/banc/banc_fautes.py`) needs a second serial connection to the STM32 in place of the Pi, and we had neither a USB-serial adapter nor the time to run it from the Pi. The harness was run against the fake STM32 with the same settings as the real board (yellow 2 s, all-red 1 s, safe-mode code 06): all its checks pass, and it detects the bugs we added on purpose. This shows that the harness works, but not that the real board resists the faults. For the real board, the arguments for H1 are the construction of the monitor (section 4) and the indirect evidence of H3, H5 and H7: in the logs of the November 25 run and all December 2 runs, we checked 153 phase changes. All 43 yellows lasted at least 2 s, and the only changes outside the permitted sequence were 6 direct entries into safe mode from a green (section 6.11).

### 6.3 H2: efficiency on the model

With the same starting cars, max-pressure emptied the board faster and with less waiting in all three layouts (figure 2):

- p1 (2 cars on each approach): from 455 to 275 car-seconds (−40%), and a 66 s run instead of 135 s;
- p2 (heavier on North-South): from 157 to 124 car-seconds (−21%), 38 s instead of 55 s;
- p3 (heavier on East-West): from 254 to 125 car-seconds (−51%), 31 s instead of 63 s.

In total, waiting drops from 866 to 524 car-seconds, 39% less. This is the same direction as in SUMO (−60% waiting time), with a smaller gap, which is expected with only 2 cars per approach.

Figure 2: total waiting and length of each run, fixed cycle against max-pressure (`docs/figures/fig-h2-policies.png`).

The logs show why. The Pi always starts with the North-South green. With the fixed cycle, this green lasts 42 s even when North and South are already empty, and the East-West cars wait for nothing. Max-pressure switches to the other axis as soon as the 10 s minimum green is over, because it sees more cars on the other side. We compare total waiting (car-seconds) rather than the mean queue, because the mean queue is divided by the length of the run: a shorter run can have a higher mean queue while making the cars wait much less.

These numbers come from a single repetition, and three things make them weaker. First, the camera sometimes saw a car that was no longer there: in the fixed-cycle p1 run, it counted one car on East and on West for about 70 s, which extended that run until the next East-West green. Second, the p3 pair was run twice, and the second try overwrote the files of the first; the p3 numbers above come from the summary of the first try. Third, the second max-pressure p3 run went wrong (300 s, 2105 car-seconds, 20 light changes, and up to 12 cars counted when there were at most 8 on the board): the camera or the handling clearly made a mistake, and we left it out. All the numbers stay in `h2_summary_pilot_dec7.csv`.

### 6.4 H3: loss of the Pi

We cut the link six times: five times by stopping `pi_link.py` with Ctrl+C at different moments of the cycle (the Pi was in a yellow three times, in a green once and in an all-red once), and once by pulling out the Pi's TX wire for about 30 s. In the six cases, the lights switched to flashing red (observed on the model, and filmed for one run). In the wire run (figure 3), the Pi received no reply from 15.8 s to 46.3 s.

The way out of safe mode was exactly as specified (EX03) every time we could observe it in the logs: at each of the seven starts of `pi_link.py` and after the wire was plugged back in, the STM32 answered the first 9 frames with `REJ 06` and accepted the 10th. It then held the all-red for about 1.1 s before giving the first green.

Figure 3: phase reported by the STM32 during the wire run (`docs/figures/fig-h3-recovery.png`). Blue dots are accepted frames, orange crosses are frames refused in safe mode.

The video shows that only the red LEDs flash in safe mode. But it also shows a problem when the cut happens at the start of a yellow: the yellow lasts only about 0.4 s before the flashing red starts (measured at 10 images per second around the cut). The same thing appears in the logs of section 6.11, where the STM32 went from a green straight to safe mode. Safe mode is entered as soon as the 300 ms timeout expires, without finishing the clearance.

### 6.5 H4: heartbeat jitter on the Pi

Jessy measured the interval between two heartbeat frames on the Pi under three loads (the car counter alone, plus 2 busy threads, plus 4 busy threads that saturate the CPU), with and without QNX scheduling isolation (priority, sporadic scheduling and core pinning): 18 runs of 5 minutes. Under saturating load, isolation divides the standard deviation by 31 (2.65 ms to 0.085 ms) and the worst deviation from 100 ms by 15 (13.75 ms to 0.94 ms). Without isolation, the requirement of 100 ms ± 10 ms (EX01) was violated in all 3 runs (99.78% of intervals within the limit); with isolation, never. Under light and medium load, there is no measurable difference: both modes stay under about 2 ms. The heartbeat in these runs did not write to the serial port, so the real link adds its own delay.

Figure 4: H4 results (`data/role-a/H4/h4_jitter.png`).

### 6.6 H5: preemption

`preempt_test.py` sent an authenticated emergency request during a green, five times from the west (while north-south had the green) and five times from the north (while east-west had the green). All 10 requests were accepted and the requested green was reached, always through the yellow and the all-red: 2 → 0 → 3 from the west, 4 → 0 → 1 from the north.

Measured on the Pi, the green arrived 3146 ms after the request on average from the west and 3149 ms from the north (maximum 3153 ms). Measured with the STM32's clock, from the reply that accepted the emergency to the first reply showing the green, the delay is 3034 to 3046 ms. Almost all of it is the clearance itself. Figure 5 shows every yellow and all-red during these trials: the 20 yellows lasted 2019 to 2031 ms and the 20 all-reds 1009 to 1023 ms, always above the minimums of 2000 ms and 1000 ms. The emergency never shortened the clearance (property P4).

Figure 5: yellow and all-red durations during the preemption trials (`docs/figures/fig-h5-clearance.png`).

The emergency requests in these trials were sent by the test script, not triggered by the camera. The delay from the moment a real emergency vehicle is placed on the model to the green is therefore this delay plus the detection time, which belongs to H6.

### 6.7 H6: emergency detection by the camera

During the session with the police car (about 4 minutes), the camera raised 18 alerts, on all four approaches (figure 6). The Pi sent a signed emergency request for each one, and the STM32 accepted 17. The 18th came during start-up, while the STM32 was still in safe mode (`REJ 06`).

- In 7 cases, the police car's approach was red. The green came on the right axis 3.1 s after the alert, every time, always after a 2.1 s yellow and a 1.0 s all-red.
- In 10 cases, the approach was already green, so nothing had to change, and nothing did.

Figure 6: police car alerts (with the approach) and the phase shown by the STM32 during the H6 session (`docs/figures/fig-h6-emergencies.png`).

What is missing. The logs show the alerts, not the trials where the car was placed without being seen. Without the trial sheet, we cannot count missed detections, or check that each alert named the approach where the car was placed. The delay between placing the car and the alert was not timed; on November 21, Jessy had measured less than one second.

False alerts. A second session (`h6_false_alarms_dec7.csv`, about 3 minutes), meant for the objects that should trigger nothing, produced 4 alerts (three on East, one on South). We do not know which object was on the board at those moments. If they were objects without flashing lights, that is 4 false alerts in 3 minutes, which is too many for a real intersection. The STM32 refused all 4 with `REJ 03`, but not for a good reason: the Pi program had been restarted and its sequence numbers had started again from 0, so the STM32 took these requests for replays (section 6.11). After each refusal, the intersection went into safe mode for about 6 s, three times straight from a green, with no yellow.

The demo sessions. During the filming of the video, the camera raised 26 more flashing-light alerts, on all four approaches (`demo_urgence.csv` and `demo_urgence2.csv`). The STM32 accepted all 26. When the alert's approach was already green, it stayed green; otherwise, the green came within 3.1 s at most, after the yellow and the all-red. Twice, two alerts on two conflicting axes arrived less than a second apart: the green went to one of the axes, and the other waited 18.1 s in one case and 24.7 s in the other. The protocol does not say which emergency goes first in this case; the last request received wins. In these sessions, all 59 yellows lasted at least 2.0 s, and no phase change left the permitted sequence.

The siren was not tested on the model: QNX does not support the microphone on the Pi. The classifier alone has a mean recall of 0.75, an AUC of 0.95 and a 4% false alarm rate offline.

### 6.8 H7: forged and replayed preemption

`h7_test.py` sent 10 rounds of three emergency requests from the west: a valid request, a request with a forged tag, and an exact replay of the valid one. All 30 were decided as expected (figure 7): the 10 valid requests were accepted (`ACC`), the 10 forged ones and the 10 replays were refused with reason 03. With the rule of three, 10 forged requests without failure only bound the acceptance rate of forged requests under about 30%. The stronger guarantee comes from checking the tag with SPARKNaCl, a proven library, and from the self-test at startup (section 4.2).

The round trip from the Pi to the STM32 and back took 8.8 to 16.2 ms, with a median of 9.1 ms for valid requests, 9.4 ms for forged ones and 9.6 ms for replays. Sending 57 + 37 bytes at 115200 baud already takes 8.2 ms, so the STM32 answers in about 1 ms, whatever the kind of request. Ahmed measured the HMAC check alone with the debugger: 26,697 cycles at 110 MHz, or 242 µs. That is about a quarter of this millisecond.

Figure 7: round trip for each emergency request (`docs/figures/fig-h7-rtt.png`).

A first run gave 20 of 30: the valid requests were refused with reason 06 (safe mode). The test script sent only 5 normal frames before each round, while the STM32 needs 10 to leave safe mode. The script was fixed to send 15 frames, and the second run is the result above. This first run is kept in the session log.

A second H7 run, done during the filming of the demo (`demo_h7.csv`, 3 rounds), is not valid. The 3 valid requests were refused with reason 06, because the STM32 was still in safe mode; we do not know why, since the corrected script sends 15 normal frames before each round. The forged and replayed requests were refused, mostly with reason 03, but one replayed request got reason 06 and one forged request got no valid reply. The H7 result remains the one of December 2 (30 of 30).

### 6.9 Car counting by the camera

Max-pressure decides from the car counts, so we checked the counting before H2. On 13 still setups of the model (from an empty board to 5 cars), the camera counted every approach correctly in 11 setups. Both errors were over-counts (3 cars counted as 4, and 4 cars counted as 9), caused by a car being seen as several pieces. After joining the pieces, the two failing setups were run again and counted correctly, as was one new setup (3 of 3 after the fix). Over all approaches, 48 of 52 counts were exact. The cars were not moving, the test was done in a single session and lighting, and only 3 setups were tried after the fix.

### 6.10 Minimum green and pedestrian buttons

The 10 s minimum green. In the full J3 loop of December 7, some greens were very short: 1.9 s and 6.9 s for the north-south axis, 2.0 s and 4.9 s for the east-west axis. The STM32 did not enforce a minimum green yet. The 10 s minimum was added afterwards, and checked during the filming of the demo (`demo_vertmax.csv`, about 3 minutes, with max-pressure): the 9 complete greens last between 10.0 and 24.8 s, the yellows 2.0 to 2.1 s and the all-reds 1.0 s. The STM32 accepted 1,745 frames; the other 9, at startup, were refused with reason 06.

The pedestrian buttons. The two buttons were tried during two sessions of the demo filming (`demo_pietons.csv`, about 6 minutes, and `ped_fix.csv`, about 1 minute). The Pi does not see the presses: we find the crossings in the phases reported by the STM32, as an all-red much longer than usual.

There were 4 crossings, two from the north-south green and two from the east-west green. Each time, the green before the crossing lasted at least 10 s, the minimum, followed by a 2.0 s yellow and 7.0 s of all-red: 1 s of clearance, 5 s of crossing and 1 more second before giving back the green. After the crossing, the green went back to the same axis, because the AI controller was still asking for it.

These trials show that the crossing respects the clearance, but they are short: 4 crossings, with no measure of the pedestrian's waiting time (the time of the press is not logged), and no emergency during a crossing (property P5, section 4.3).

### 6.11 Problems found by the trials

The trials found three problems that the protocol document did not show. The first two appeared again on December 7, which shows they were not fixed yet.

Safe mode does not wait for the clearance. When the link is lost during a green or a yellow, the STM32 enters flashing red as soon as the 300 ms timeout expires, without finishing the yellow and the all-red. We saw it in the video (a yellow of about 0.4 s) and in the logs of the first north preemption run, where the STM32 went from the east-west green to safe mode after 302 ms, five times out of five, then three times in the second H6 session. This follows the requirement as written (flashing red after 300 ms), but it goes against the rule that a yellow always lasts at least the minimum, and a driver would get no yellow or a very short one before the red. A possible fix is to finish the yellow and the all-red before flashing.

The emergency counter is not reset after a restart. In that same first north run, every emergency request was refused as a replay. The test restarted its sequence numbers at 30000, below the last emergency of the west run (about 30400), and the STM32 keeps the last accepted emergency sequence number across link losses. The real emergencies were refused, and since only refused frames arrived, the STM32 fell into safe mode. After a reset of the board, the same run passed 5 of 5. On December 7, this is exactly what happened after the Pi program was restarted: the 4 emergency requests of the second H6 session were refused as replays. Jessy proposed to reset this counter when the link is lost: replay protection then restarts, but only after safe mode and 10 valid frames. This is the same weakness as the wraparound flaw of section 3.4: an emergency counter compared as a plain number, with no epoch. The team reports that it fixed this problem after December 7 and checked it again on the board. The fixed code is not in the repository yet: the STM32 branch, committed on December 10, still keeps the last emergency number after a link loss. We therefore cannot describe this fix here.

Test scripts must respect the warm-up. The first H7 run failed because the test sent fewer than 10 frames before its requests. This is not a fault of the board, but it shows that every test must start by bringing the STM32 out of safe mode, as our harness does with 1.5 s of normal frames.

## 7. Threats to validity

### 7.1 Internal validity

Measuring from the replies. The harness does not see the LEDs: it infers the active phase and its duration from the STM32's `$ACK` replies, which arrive every 100 ms. A measured duration can therefore be off by about 100 ms, and we accept a margin of 0.15 s. A very short phase (under 100 ms) could fall between two replies without being seen. Also, the harness checks what the STM32 says it does, not what is actually lit: a bug between the monitor and the GPIO outputs would not be detected.

Same author for the protocol and the harness. The protocol, the fault-injection harness and the fake STM32 were written by the same person. A misunderstanding of the protocol could therefore end up on both sides and go unnoticed. Tests on the real board, programmed by Ahmed from the protocol document, reduce this risk.

Fake STM32. The harness was developed and checked against a fake STM32 in Python. To show that the harness really detects faults, we added bugs on purpose to the fake STM32 (skipped yellow, no safe mode, no resynchronization), and the harness detected all of them. But only results obtained on the real board count for the hypotheses.

Clock synchronization. End-to-end delays (H5) depend on the synchronization between the Pi's or PC's clock and the STM32's clock. Its uncertainty is half of the shortest measured round trip, and it is recorded at each session.

Few repetitions. Each hypothesis was tested in a single session, by the team that built the system: 5 to 10 repetitions per case for H3, H5 and H7, a single repetition for H2, and a single 4-minute session for H6. The H2 results in particular are a first trial: with one repetition, we cannot say whether the gap between the two policies would be the same each time.

Trial sheets. For H2 and H6, the sheets filled in during the session were not kept. So we know neither the stopwatch times of H2, nor the missed detections of H6, nor the object on the board during the 4 unexplained alerts.

Counting errors. During H2, the camera sometimes counted a car that was no longer there, or too many cars (up to 12 for 8). These errors directly change the measured waiting and, for max-pressure, the decisions themselves.

Observing the LEDs. When the Pi stops, no reply can be logged, so what the LEDs do after a cut comes from observation and from one video. The 0.4 s yellow was measured on that video at 10 images per second, so it is accurate to about 0.1 s.

Order of the trials. To keep one trial from affecting the next (for example, an STM32 still in safe mode), each scenario starts with 1.5 s of normal heartbeat, and the order of the scenarios is shuffled with a recorded seed.

### 7.2 External validity

Scale of the model. The model is 50 × 50 cm and only holds 2 waiting cars per approach. Heavy-traffic scenarios can only be run in SUMO.

Traffic profiles. On the model, H2 compares two policies that clear the same small group of cars, with no new arrivals. It is a fair comparison between the two policies, but far from real traffic. We chose the layouts, and the measured gap mostly comes from the fixed cycle keeping 42 s of green on an empty axis. The result with a real flow of cars comes from SUMO.

Hardware. All trials use a single board (NUCLEO-L552ZE-Q), a single serial link and the lighting of a single room. Vehicle detection was first evaluated on images from the same session as the training, and the siren classifier has a recall of 0.75: these results could change on the model or at a real intersection.

Simple intersection. We only model a four-way intersection with two main phases. Real intersections have protected turns, more phases and controllers coordinated with each other.

### 7.3 Construct validity

No failure is not a proof. A trial without failure does not show that the system is always safe. With the rule of three, n trials without failure bound the real failure rate below about 3/n (with 95% confidence), which is about 10% for 30 trials. Since the monitor's logic is not proven, these trials and the construction of the code are our main safety arguments: they show correct behavior in the cases tested, not in all cases.

Reply codes. We use the STM32's decisions (`ACC`, `REJ`, `SAF`) as indicators of its behavior. If the STM32 replied `REJ` without really refusing the command, the harness would not see it directly; it would only see it if the active phase changed in a forbidden way.

Replay after a wraparound. To test a replay after a full wraparound of the sequence numbers without waiting 1 h 49 min, the harness jumps the sequence number twice by 30,000, which the protocol rule allows. A real attacker would wait for the natural wraparound; the result (frame accepted or refused) should be the same, but the path is not identical.

### 7.4 Scope of the formal verification

The only proven part is the SPARKNaCl library, used to check the tag of emergency requests. Its proof, done by its authors, shows the absence of runtime errors in the library. It covers neither the bridge between C and Ada, nor the monitor's logic (frame parsing, phase machine, safe mode), nor the UART driver, the GPIOs or the hardware. The project title speaks of formally verified safety: that was the initial goal, and we reached it only for authentication.

### 7.5 What an attacker can still do

As Ghena et al. show for real intersections [4], safety does not guarantee availability. Normal frames are not authenticated: someone who controls the link can send valid but bad proposals (for example, keeping the green on one side), or a frame with a sequence number far ahead, which makes the STM32 refuse the Pi's real frames and puts the intersection in flashing red. The lights stay safe, but the intersection is blocked. Finally, if the HMAC key is stolen, fake emergency requests become possible. In the version used for the trials, a real emergency request recorded by an attacker could also be replayed after a wraparound of the sequence numbers, since the tag has no epoch (section 3.4).

## 8. Limitations and future work

The trials show that the real board behaves as expected in the cases we tested, but several points remain open.

What was not shown. H1, safety under injected faults, was not tested on the real board: the fault-injection harness only ran against the fake STM32. For H2, we have a single repetition, with no new cars arriving. For H6, we have neither the number of missed detections nor an explanation for the 4 alerts of the second session, and the siren was not tested on the model. For the pedestrian buttons, we only have 4 crossings, without the time of the presses.

What needs fixing. Two problems were seen on December 2 and again on December 7. First, safe mode should finish the yellow and the all-red before flashing, instead of cutting the clearance. Second, the sequence number of the last accepted emergency should be reset, or better, protected by an epoch, so that a restart of the Pi does not make real emergencies be refused. The team says it fixed this second problem, but the fix still has to be committed to the STM32 branch. After these fixes, H3 and H5 should be run again to check that nothing broke.

Future work. Add an epoch counter, drawn at random at each start, to the tag computation: it would close both the replay after a full wraparound and the restart problem. Run the fault-injection harness on the real board, from the Pi or with a USB-serial adapter. Run H2 again with several repetitions and cars arriving during the run, and H6 with a filled-in trial sheet, to count missed detections and false alerts. Get the siren working on the Pi to test the fusion of camera and sound. Finally, rewrite the monitor's logic in SPARK and prove it with GNATprove, as first planned: at least the absence of runtime errors (P1), conflicting greens (P2) and minimum durations (P3).

## 9. Conclusion

Our question was: can we let an unverified AI propose the lights of an intersection, if a small, separate monitor has the last word? On our model, the answer is yes for the cases we tested.

When the AI works, it helps: with the same cars, max-pressure reduced waiting by 39% compared with the fixed cycle, in the same direction as the 60% from SUMO. When the AI stops, the STM32 puts the intersection in flashing red and only comes back after 10 valid frames and an all-red, every time. Emergencies get their green in about 3 s, without ever shortening the yellow or the all-red, and none of the 20 forged or replayed emergency requests was accepted.

The trials also found what the code and the protocol did not show: a safe mode that cuts the yellow, and an emergency counter that makes real emergencies be refused after a restart. Only the authentication of emergencies relies on a proven library; the rest of the safety relies on the simplicity of the monitor and on these trials. The next step is to prove the monitor itself in SPARK, so that its guarantees no longer depend only on the cases tested.

## References

[1] L. Sha, "Using Simplicity to Control Complexity," IEEE Software, vol. 18, no. 4, 2001.

[2] L. Sha, "Using Simplicity to Control Complexity" (slides, University of Illinois at Urbana-Champaign). https://engineering.purdue.edu/dcsl/reading/2007/foob-using_simplicity_to_control_complexity.pdf

[3] Eberle Design, MMU-16LE SmartMonitor, operations manual. https://manualmachine.com/eberledesign/mmu16le/17901724-operations-manual

[4] B. Ghena, W. Beyer, A. Hillaker, J. Pevarnek and J. A. Halderman, "Green Lights Forever: Analyzing the Security of Traffic Infrastructure," 8th USENIX Workshop on Offensive Technologies (WOOT 14), 2014. https://jhalderm.com/pub/papers/traffic-woot14.pdf

[5] "Mobile infrared transmitter," Wikipedia (cites N. Huq, R. Vosseler and M. Swimmer, Trend Micro, 2018). https://en.wikipedia.org/wiki/Mobile_infrared_transmitter

[6] B. Schneier, "A Device to Turn Traffic Lights Green," Schneier on Security, February 22, 2023. https://www.schneier.com/blog/archives/2023/02/a-device-to-turn-traffic-lights-green.html
