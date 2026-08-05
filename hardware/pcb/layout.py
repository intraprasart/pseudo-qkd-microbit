#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Pseudo-QKD station carrier PCB — placement definition + deterministic collision check.

Origin (0,0) = bottom-left corner, viewed from the TOP (component) side.
+X east, +Y north.  All dimensions in mm.

Every part carries a COURTYARD rectangle (x0,y0,x1,y1) = the true body/hardware
envelope including screw-terminal bodies and wire mouths. The checker reports
every pairwise overlap and every board-edge violation, so "never courtyard
checked" cannot happen.
"""
import itertools, json, io, sys

BOARD_W, BOARD_H = 120.0, 100.0
EDGE_KEEPOUT = 0.5          # copper/part clearance to board edge (fab requirement)

# ---------------------------------------------------------------- part records
# (ref, part, courtyard, pads{name:(x,y)}, island, note)
P = []
def add(ref, part, cy, pads=None, island='', note='', height=0.0):
    P.append(dict(ref=ref, part=part, cy=[round(v, 2) for v in cy],
                  pads={k: (round(v[0], 2), round(v[1], 2)) for k, v in (pads or {}).items()},
                  island=island, note=note, height=height))

# ============================================================ POWER ISLAND (S)
# South edge, west->east: motor out | 12V in | fuse | e-stop loop.
# All heavy-current wiring leaves by the SAME edge, keeping the motor loop
# compact and as far as possible from the encoder connector (north-east).
add('J3', 'KF301 5.08mm 2P - GM25-370 MOTOR OUT', (2.4, 0.8, 14.6, 10.3),
    {'1_MOT_A': (5.5, 5.0), '2_MOT_B': (10.58, 5.0)}, 'POWER',
    'Wire mouth faces SOUTH. Same two nets as J4 - swapping them is harmless.', 10.0)

add('C3', '100nF ceramic disc - motor snubber, right at J3', (2.4, 12.0, 10.4, 17.0),
    {'1_MOT_A': (3.9, 14.5), '2_MOT_B': (8.98, 14.5)}, 'POWER', '', 6.0)

add('J1', 'KF301 5.08mm 2P - 12V INPUT', (18.4, 0.8, 30.6, 10.3),
    {'1_+12V_RAW': (21.5, 5.0), '2_PGND_IN': (26.58, 5.0)}, 'POWER',
    'Wire mouth faces SOUTH. RED to pin 1, BLACK to pin 2.', 10.0)

add('F1', '5x20mm open fuse clips (2x) - T2A slow-blow', (32.0, 1.0, 60.0, 9.0),
    {'A_+12V_RAW': (35.2, 5.0), 'B_+12V_FUSED': (56.8, 5.0)}, 'POWER',
    'Clip centres 21.6mm, NOT 20.0 - the jaws sit inboard of the mounting pin. '
    'T2A: motor stall (1.1x In) never opens it, a reverse fault (2.9x In) opens in <3s '
    'which D1 survives. Confirm the span against the purchased clip drawing.', 9.0)

add('D1', '1N5404 crowbar (cathode to +12V_FUSED)', (34.0, 12.0, 46.5, 17.0),
    {'K_+12V_FUSED': (35.5, 14.5), 'A_PGND': (45.66, 14.5)}, 'POWER',
    'DOWNSTREAM of F1 so a reversed supply drives fault current THROUGH the fuse.', 5.0)

add('J2', 'KF301 5.08mm 2P - E-STOP loop', (61.4, 0.8, 73.6, 10.3),
    {'1_+12V_FUSED': (64.5, 5.0), '2_+12V_SW': (69.58, 5.0)}, 'POWER',
    'FIT A SHORT WIRE LINK HERE IF NO E-STOP IS USED, or nothing will run.', 10.0)

add('Q1', 'IRF4905 P-channel MOSFET, TO-220 vertical', (18.0, 19.0, 29.0, 26.5),
    {'1_G': (20.0, 21.5), '2_D_VMS': (22.54, 21.5), '3_S_+12V_SW': (25.08, 21.5)}, 'POWER',
    'Tab = drain = VMS and is LIVE. Do not bolt it to a grounded chassis.', 16.0)

add('C1', '1000uF 25V radial - VMS bulk. Its (-) pad IS the star tie point.',
    (32.0, 18.0, 46.0, 32.0), {'+_VMS': (36.5, 25.0), '-_STAR': (41.5, 25.0)}, 'POWER',
    'MUST sit downstream of Q1 so it absorbs the motor inductive kick at cut-off.', 20.0)

add('U1', 'L7805CV +5V regulator, TO-220 vertical - L298N VSS only',
    (49.0, 19.0, 60.0, 26.5),
    {'1_IN': (51.0, 21.5), '2_GND': (53.54, 21.5), '3_OUT_5V_L': (56.08, 21.5)}, 'POWER',
    'Fed from +12V_FUSED (pre-Q1) so L298N logic stays alive when Q1 cuts VMS.', 16.0)

add('C4', '100uF 25V radial - U1 input AND the bulk on +12V_FUSED',
    (48.5, 27.5, 55.5, 34.5), {'1_+12V_FUSED': (50.5, 31.0), '2_GND': (53.0, 31.0)}, 'POWER',
    'One part, three jobs: L78 input cap, the bulk that holds the buck above dropout '
    'during C1 inrush, and the damper for PSU cable inductance.', 12.0)

add('C5', '100uF 25V radial - U1 output (same part as C4)', (63.0, 18.5, 71.5, 27.0),
    {'+': (66.0, 23.0), '-': (68.5, 23.0)}, 'POWER',
    'Route C5(-) straight to U1 pin 2, <=16mm, not through the pour.', 12.0)

add('TP0', 'TEST POINT - 0V, 10mm tinned-wire post in a 1.3mm hole',
    (42.5, 33.0, 45.5, 36.0), {'1': (44.0, 34.5)}, 'POWER',
    'A POST, not a pad - a crocodile clip can grip it from any direction. '
    'Silkscreen: "0 V - CLIP BLACK LEAD".', 12.0)

add('TP1', 'TEST POINT - +12V_SW (after e-stop, before Q1)', (63.0, 30.0, 67.0, 34.0),
    {'1': (65.0, 32.0)}, 'POWER', '', 3.0)

add('TP2', 'TEST POINT - VMS (after Q1) - THE commissioning probe',
    (70.0, 30.0, 74.0, 34.0), {'1': (72.0, 32.0)}, 'POWER',
    'Must read 0V before button A is pressed, and ~12V after.', 3.0)

add('TP3', 'TEST POINT - 5V_L (L7805 output = L298N VSS)', (74.0, 19.0, 78.0, 23.0),
    {'1': (76.0, 21.0)}, 'POWER', '', 3.0)

# ==================================================== GATE-DRIVER ISLAND (S-E)
add('R1', '47k 1/4W - Q1 gate pull-up to +12V_SW (the fail-safe OFF path)',
    (82.0, 3.0, 94.0, 7.0), {'1_GATE': (83.0, 5.0), '2_+12V_SW': (93.16, 5.0)}, 'DRIVER',
    'Whenever Q2 is off this resistor holds Q1 off. Never omit. 47k not 10k so even a '
    'worst-case 2N7000 (Vgs(th) 3.0V) saturates: Q2 sinks 0.25mA, Vgs(Q1) = -10.8V.', 4.0)

add('R12', '10k 1/4W - VMS bleed to GND', (82.0, 8.5, 94.0, 13.5),
    {'1_VMS': (83.0, 11.0), '2_GND': (93.16, 11.0)}, 'DRIVER',
    'Without it VMS floats on leakage with Q1 off and C1 stays charged between runs, '
    'so the commissioning step "TP2 must read 0V" is not deterministic. tau = 10s.', 4.0)

add('R4', '1k 1/4W - Q2 drain to Q1 gate', (82.0, 16.0, 94.0, 20.0),
    {'1_Q2D': (83.0, 18.0), '2_GATE': (93.16, 18.0)}, 'DRIVER', '', 4.0)

add('Q2', '2N7000 or BS170 N-channel, TO-92, leads formed to 2.54mm',
    (83.0, 22.0, 92.0, 27.0),
    {'1_S_LGND': (84.0, 24.0), '2_G': (86.54, 24.0), '3_D': (89.08, 24.0)}, 'DRIVER',
    'Pads MUST be 2.54mm apart: at the TO-92 native 1.27mm the 1.6mm pads overlap by '
    '0.33mm, which is a gate-drain short in copper that latches Q1 hard on. '
    'Source goes to logic ground so Vgs is referenced to the micro:bit.', 5.0)

add('R2', '1k 1/4W - P13 to Q2 gate', (97.0, 22.0, 109.0, 26.0),
    {'1_Q2G': (98.0, 24.0), '2_P13': (108.16, 24.0)}, 'DRIVER', '', 4.0)

add('R3', '100k 1/4W - Q2 gate to LGND   *** THE FAIL-SAFE RESISTOR ***',
    (97.0, 28.0, 109.0, 32.0), {'1_Q2G': (98.0, 30.0), '2_LGND': (108.16, 30.0)}, 'DRIVER',
    'Holds the motor OFF while micro:bit boots and P13 floats. Double-box on silk.', 4.0)

add('R5', '1k 1/4W - series in ENA (P1)', (82.0, 29.0, 94.0, 33.0),
    {'1_P1': (83.0, 31.0), '2_ENA': (93.16, 31.0)}, 'DRIVER',
    '1k not 220R: with the module enable shunt fitted and P1 driven LOW, 220R passes '
    '22.7mA against the nRF52833 +/-15mA per-pin absolute maximum. 1k gives 5.0mA.', 4.0)
add('R6', '1k 1/4W - series in IN1 (P2)', (97.0, 3.0, 109.0, 7.0),
    {'1_P2': (98.0, 5.0), '2_IN1': (108.16, 5.0)}, 'DRIVER', '', 4.0)
add('R7', '1k 1/4W - series in IN2 (P12)', (97.0, 9.0, 109.0, 13.0),
    {'1_P12': (98.0, 11.0), '2_IN2': (108.16, 11.0)}, 'DRIVER', '', 4.0)

add('TP4', 'TEST POINT - Q1 GATE (proves R3 works: 12V at boot, 0V when enabled)',
    (112.0, 3.0, 116.0, 7.0), {'1': (114.0, 5.0)}, 'DRIVER', '', 3.0)

# ================================================= L298N INTERFACE STRIP ======
add('J5', 'KF301 5.08mm 3P - flying leads to the L298N power terminal',
    (2.4, 36.0, 19.8, 45.5),
    {'1_VMS': (5.5, 40.5), '2_PGND': (10.58, 40.5), '3_5V_L': (15.66, 40.5)}, 'L298N-IF',
    'Net order matches the module silkscreen: +12V, GND, +5V.', 10.0)

add('J7', '1x6 MALE header 2.54mm - L298N logic ribbon',
    (23.0, 37.5, 40.0, 43.5),
    {'1_ENA': (25.0, 40.5), '2_IN1': (27.54, 40.5), '3_IN2': (30.08, 40.5),
     '4_IN3': (32.62, 40.5), '5_IN4': (35.16, 40.5), '6_ENB': (37.7, 40.5)}, 'L298N-IF',
    'MALE both ends so an ordinary female-female Dupont ribbon fits. IN3/IN4 are tied to '
    'GND so bridge B stays quiet; ENB is left floating (grounding it would short the '
    "module's 5V plane if a student leaves the ENB shunt fitted).", 9.0)

add('J4', 'KF301 5.08mm 2P - flying leads to L298N OUT1/OUT2',
    (2.4, 25.5, 14.6, 35.0), {'1_MOT_A': (5.5, 30.25), '2_MOT_B': (10.58, 30.25)}, 'L298N-IF',
    'Wire mouth faces SOUTH. Directly under J3 so the chopped motor pair runs 25mm, not '
    '76mm, and never passes the logic ribbon. Same nets as J3 - swapping them is harmless.', 10.0)

# ============================================= L298N BAY (north-west) =========
# Sized for Variant A (43 x 43) ONLY. The stretched 48x43 clone cannot be mounted
# either way its holes resolve, and Variant B (60x55) is a different board entirely.
# The manual says flatly: buy 43x43, four holes, 37mm pitch.
add('H1', 'L298N mount - ROUND DATUM 3.4mm NPTH', (3.4, 49.4, 8.4, 54.4),
    {'c': (5.9, 51.9)}, 'L298N-BAY', 'Nylon M3 only: the module holes are live copper.', 0)
add('H2', 'L298N mount - X-SLOT 3.4 x 8.4', (38.5, 49.4, 48.0, 54.4),
    {'c': (42.9, 51.9)}, 'L298N-BAY', 'Centre 37.0 east of H1, +/-2.5mm of travel.', 0)
add('H3', 'L298N mount - Y-SLOT 3.4 x 8.4', (3.4, 84.5, 8.4, 94.0),
    {'c': (5.9, 88.9)}, 'L298N-BAY', '', 0)
add('H4', 'L298N mount - FREE HOLE 8.0mm NPTH', (37.9, 84.9, 47.9, 92.9),
    {'c': (42.9, 88.9)}, 'L298N-BAY', 'Oversized so it never fights the other three.', 0)
add('CT1', 'Cable-tie slot 3.5 x 1.5', (13.0, 48.2, 16.5, 49.7), {'c': (14.75, 48.95)},
    'L298N-BAY', 'Cable ties are the primary retention; screws only locate.', 0)
add('CT2', 'Cable-tie slot 3.5 x 1.5', (13.0, 95.0, 16.5, 96.5), {'c': (14.75, 95.75)},
    'L298N-BAY', '', 0)
add('CT3', 'Cable-tie slot 3.5 x 1.5', (31.0, 48.2, 34.5, 49.7), {'c': (32.75, 48.95)},
    'L298N-BAY', '', 0)
add('CT4', 'Cable-tie slot 3.5 x 1.5', (31.0, 95.0, 34.5, 96.5), {'c': (32.75, 95.75)},
    'L298N-BAY', '', 0)

# ============================================ LM2596 INTERFACE STRIP ==========
add('J6A', 'KF301 5.08mm 2P - flying leads to LM2596 IN+/IN-',
    (58.4, 36.0, 70.6, 45.5), {'1_+12V_FUSED': (61.5, 40.5), '2_PGND': (66.58, 40.5)},
    'LM2596-IF', 'Fed PRE-e-stop, so pressing e-stop does not reboot the micro:bit.', 10.0)

add('J6B', 'KF301 5.08mm 1P - flying lead from LM2596 OUT+ only',
    (73.4, 36.0, 80.5, 45.5), {'1_5V_RAW': (76.5, 40.5)}, 'LM2596-IF',
    'OUT- is deliberately NOT wired. The buck ties its own input and output grounds '
    'together internally, so a second lead would create a parallel PGND-LGND tie that '
    'defeats the star. The 5V return runs USB -> pour -> star -> J6A.2. Mouth NORTH.', 10.0)

add('TP5', 'TEST POINT - 5V_RAW (trim the buck against TP0 HERE)',
    (88.0, 38.5, 92.0, 42.5), {'1': (90.0, 40.5)}, 'LM2596-IF',
    'Commissioning step 1 measures here while JP1 is still open.', 3.0)

add('JP1', '2-pin header + shunt - 5V ENABLE to the USB socket',
    (95.0, 36.5, 100.0, 42.5), {'1_5V_RAW': (97.0, 38.0), '2_5V_SW': (97.0, 40.54)},
    'LM2596-IF', 'Leave the shunt OFF until TP5 reads 5.00V. A real interlock, not a label.', 9.0)

# ============================================= LM2596 BAY (north, centre) =====
# Module stands with its LONG axis along Y, so even the 52mm long variant fits.
add('MH1', 'LM2596 mount - SLOT 5.4 x 7.4 (diagonal pair A)', (60.3, 53.0, 65.7, 60.4),
    {'c': (63.0, 56.7)}, 'LM2596-BAY',
    'Copper relief 6.0mm dia. Nylon M3 + 5mm nylon spacer + dia-7 washer. '
    'Slot is 5.4 wide (not 3.4) so Family B, whose hole pitch is 17.92 not 16.00, '
    'also reaches.', 0)
add('MH2', 'LM2596 mount - SLOT 5.4 x 7.4 (diagonal pair A)', (76.3, 83.0, 81.7, 90.4),
    {'c': (79.0, 86.7)}, 'LM2596-BAY', 'Copper relief 6.0mm dia, same as MH1.', 0)
add('MH3', 'LM2596 mount - SLOT 5.4 x 7.4 (diagonal pair B)', (60.3, 83.0, 65.7, 90.4),
    {'c': (63.0, 86.7)}, 'LM2596-BAY',
    "The module's two mounting holes are diagonally opposite, and the research never "
    'established WHICH diagonal. A 2-hole centrally-symmetric pattern is invariant under '
    '180 deg rotation, so a mirror-handed module cannot be rescued by turning it round. '
    'MH3/MH4 are the other diagonal: whichever handedness arrives, two screws fit.', 0)
add('MH4', 'LM2596 mount - SLOT 5.4 x 7.4 (diagonal pair B)', (76.3, 53.0, 81.7, 60.4),
    {'c': (79.0, 56.7)}, 'LM2596-BAY', 'Pairs with MH3.', 0)

# ================================================= EXTERNAL CONNECTORS (E) ====
add('J8', 'USB-A female through-hole - 5V to the IOBIT micro-USB port',
    (104.0, 46.0, 118.0, 58.0),
    {'1_VBUS': (108.0, 50.0), '2_Dm': (110.0, 50.0), '3_Dp': (112.0, 50.0),
     '4_LGND': (114.0, 50.0), 'SH1': (106.0, 47.5), 'SH2': (116.0, 47.5)}, 'EXT',
    'USB-A THT is 2.0mm pitch, not 7.0. D-/D+ get holes but no net; SH1/SH2 are the '
    'shell tabs and carry the mechanical load - without them the socket hangs on two '
    '0.9mm signal pins. Take the exact pattern from the purchased socket drawing. '
    'The ONLY 5V exit on the board: no 5V reaches any pin header.', 12.0)

add('J9', 'JST-XH 2.5mm 9-way - ALL micro:bit / IOBIT signals + 3V3 + GND',
    (92.0, 61.0, 117.0, 69.0),
    {'1_P1': (94.5, 65.0), '2_P2': (97.0, 65.0), '3_P12': (99.5, 65.0), '4_P13': (102.0, 65.0),
     '5_P15': (104.5, 65.0), '6_P8': (107.0, 65.0), '7_P16': (109.5, 65.0),
     '8_3V3': (112.0, 65.0), '9_LGND': (114.5, 65.0)},
    'EXT', 'The ONLY XH on the board, so there is no second XH it could be swapped with. '
           'Odd pin count also blocks a 2/4/6-way housing from seating cleanly.', 9.0)

add('J10', 'JST-PH 2.0mm 4-way - GM25-370 ENCODER (3.3V sensor domain)',
    (95.0, 73.0, 105.0, 78.5),
    {'1_3V3': (97.0, 75.5), '2_SGND': (99.0, 75.5), '3_HALL_A': (101.0, 75.5), '4_HALL_B': (103.0, 75.5)},
    'EXT', 'The only 2.0mm pitch on the board - it cannot mate with the XH or the screws.', 7.0)

add('R8', '1k 1/4W - series in HALL_A', (95.0, 80.0, 107.0, 84.0),
    {'1_J10': (96.0, 82.0), '2_P8': (106.16, 82.0)}, 'EXT', '', 4.0)
add('R9', '1k 1/4W - series in HALL_B', (95.0, 85.0, 107.0, 89.0),
    {'1_J10': (96.0, 87.0), '2_P16': (106.16, 87.0)}, 'EXT', '', 4.0)

add('J11', 'KF301 5.08mm 2P - HOME limit switch (wire the NC contact)',
    (95.0, 89.7, 107.2, 99.2), {'1_HOME': (98.1, 95.0), '2_SGND': (103.18, 95.0)}, 'EXT',
    'Wire mouth faces NORTH, body flush to the board edge. A KF301-2P body is 9.5mm '
    'deep, not 5.2 - the earlier courtyard understated it and hid an edge violation. '
    'NC contact = fail-safe on a broken wire.', 10.0)

add('R10', '10k 1/4W - HOME pull-up to 3V3_SENSE', (110.0, 81.0, 114.0, 93.0),
    {'1_HOME': (112.0, 82.0), '2_3V3': (112.0, 92.16)}, 'EXT', '', 4.0)

add('R11', '1k 1/4W - series in HOME (protects P15)', (115.0, 84.0, 119.0, 96.0),
    {'1_J11': (117.0, 85.0), '2_P15': (117.0, 95.16)}, 'EXT',
    'J11 is a 5.08 screw terminal identical to the 12V input, and HOME was the only '
    'micro:bit-facing net on the board with 0 ohm to the pin. With R11, 12V misapplied '
    'to J11 gives 8.1mA - inside abs max. Closed-switch level stays at 0.30-0.50V, '
    'well under the 0.99V VIL.', 4.0)

# ---------------------------------------------------------------- the checker
def overlap(a, b):
    ax0, ay0, ax1, ay1 = a; bx0, by0, bx1, by1 = b
    dx = min(ax1, bx1) - max(ax0, bx0)
    dy = min(ay1, by1) - max(ay0, by0)
    return (dx, dy) if (dx > 0 and dy > 0) else None

L298_BAY = (2.0, 47.0, 52.0, 97.0)
LM_BAY   = (58.5, 46.0, 85.0, 98.8)
BAYS = {'L298N bay': L298_BAY, 'LM2596 bay': LM_BAY}
BAY_MEMBERS = {'L298N bay': 'L298N-BAY', 'LM2596 bay': 'LM2596-BAY'}

errors, warnings = [], []

# 1. pairwise courtyard overlaps
for a, b in itertools.combinations(P, 2):
    ov = overlap(a['cy'], b['cy'])
    if ov:
        errors.append('COLLIDE  %-5s x %-5s  overlap %.2f x %.2f mm  (%s / %s)'
                      % (a['ref'], b['ref'], ov[0], ov[1], a['island'], b['island']))

# 2. board edge
for a in P:
    x0, y0, x1, y1 = a['cy']
    if x0 < EDGE_KEEPOUT or y0 < EDGE_KEEPOUT or x1 > BOARD_W - EDGE_KEEPOUT or y1 > BOARD_H - EDGE_KEEPOUT:
        # connectors whose mouth is intentionally at the edge get a pass if they
        # only touch the edge they face
        errors.append('EDGE     %-5s  courtyard %s exceeds the %.1f mm keep-out'
                      % (a['ref'], a['cy'], EDGE_KEEPOUT))

# 3. nothing (other than bay hardware) inside a module bay
for name, bay in BAYS.items():
    for a in P:
        if a['island'] == BAY_MEMBERS[name]:
            continue
        ov = overlap(a['cy'], bay)
        if ov:
            errors.append('IN-BAY   %-5s intrudes into %s by %.2f x %.2f mm'
                          % (a['ref'], name, ov[0], ov[1]))

# 4. the two bays must not overlap each other
ov = overlap(L298_BAY, LM_BAY)
if ov:
    errors.append('BAY-BAY  L298N bay and LM2596 bay overlap %.2f x %.2f mm' % ov)

# 5. bays inside the board
for name, bay in BAYS.items():
    if bay[0] < 0 or bay[1] < 0 or bay[2] > BOARD_W or bay[3] > BOARD_H:
        errors.append('BAY-EDGE %s %s falls outside the board' % (name, bay))

# 6. module envelopes actually fit their bays (with the measured variant spread)
FITS = [
    ('L298N Variant A  43.0 x 43.0', L298_BAY, 43.0, 43.0),
    ('L298N + 1mm factory spread   ', L298_BAY, 44.0, 44.0),
    ('LM2596 Family A  rotated 21.08 x 43.18', LM_BAY, 21.08, 43.18),
    ('LM2596 Family B  rotated 23.0 x 45.0 ', LM_BAY, 23.0, 45.0),
    ('LM2596 long variant rot 20 x 52', LM_BAY, 20.0, 52.0),
]
for label, bay, w, h in FITS:
    bw, bh = bay[2] - bay[0], bay[3] - bay[1]
    if w > bw or h > bh:
        warnings.append('FIT      %s does NOT fit bay %.1f x %.1f (needs %.1f x %.1f)'
                        % (label, bw, bh, w, h))
    else:
        warnings.append('fit ok   %s  in %.1f x %.1f  (margin %.1f / %.1f mm)'
                        % (label, bw, bh, bw - w, bh - h))

print('=' * 78)
print('BOARD %.1f x %.1f mm   |   %d placed items' % (BOARD_W, BOARD_H, len(P)))
print('=' * 78)
if errors:
    print('\n*** %d ERRORS ***' % len(errors))
    for e in errors: print('  ' + e)
else:
    print('\nNo collisions, no edge violations, no bay intrusions.')
print('\n--- module fit check ---')
for w in warnings: print('  ' + w)

json.dump({'board': [BOARD_W, BOARD_H], 'bays': {k: list(v) for k, v in BAYS.items()},
           'parts': P},
          io.open(__file__.rsplit('/', 1)[0] + '/layout.json', 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
POUR = [
 'Bottom-layer GND pour, split into a PGND region (south-west, everything feeding the',
 '  motor) and an LGND region (east, everything feeding micro:bit and the sensors).',
 'The two regions are joined at EXACTLY ONE point: the C1 negative pad (41.5, 25.0).',
 'LGND reaches that star by ONE dedicated 2.0mm bottom trace:',
 '  (41.5,25.0) -> (41.5,35.5) -> (79.0,35.5) -> into the east pour.',
 'C1(-) pad: solid pour connection, NO thermal relief - the relief spokes would BE the',
 '  entire bond between the two regions.',
 'BOTH BAY RECTANGLES: no top-layer copper at all. Solder mask + silkscreen hatch only.',
 '  Module undersides carry 1-1.5mm of live clipped leads and plated mounting rings.',
 'Trace widths by current class:  power-high 2.0mm | power-low 1.0mm | signal 0.4mm',
 '  (IPC-2221 external, 1oz, dT 10C: 2.0mm = 3.95A, 1.0mm = 2.39A)',
 'Mounting hardware: nylon M3 x 12 screws, 5mm nylon spacers, dia-7 nylon washers.',
 '  No cable ties - neither module has a bare top face to clamp.',
]
print('\n--- copper pour and hardware spec ---')
for line in POUR: print('  ' + line)
print('\nwrote layout.json')
sys.exit(1 if errors else 0)
