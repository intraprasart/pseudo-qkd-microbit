#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Netlist for the Pseudo-QKD station carrier PCB.

Validates every node against the pads declared in layout.json, then emits
the netlist table and a to-scale TikZ drawing of the board.
"""
import json, io, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
L = json.load(io.open(HERE + '/layout.json', encoding='utf-8'))
PARTS = {p['ref']: p for p in L['parts']}
BW, BH = L['board']

# net -> (current class, [ "REF.padkey", ... ], comment)
NETS = [
 ('+12V_RAW',  'power-high', ['J1.1_+12V_RAW', 'F1.A_+12V_RAW'],
  'Unfused. Kept as short as physically possible: J1 to F1 only.'),
 ('+12V_FUSED','power-high', ['F1.B_+12V_FUSED', 'D1.K_+12V_FUSED', 'J2.1_+12V_FUSED',
                              'J6A.1_+12V_FUSED', 'U1.1_IN', 'C4.1_+12V_FUSED'],
  'Feeds the buck and the L7805 PRE e-stop, so the e-stop never reboots the micro:bit.'),
 ('+12V_SW',   'power-high', ['J2.2_+12V_SW', 'Q1.3_S_+12V_SW', 'R1.2_+12V_SW', 'TP1.1'],
  'Downstream of the mechanical e-stop. Motor power only.'),
 ('VMS',       'power-high', ['Q1.2_D_VMS', 'C1.+_VMS', 'J5.1_VMS', 'TP2.1', 'R12.1_VMS'],
  'Switched motor rail. C1 sits here, downstream of Q1. R12 bleeds it so the '
  'commissioning test "TP2 must read 0 V" is deterministic.'),
 ('MOT_A',     'power-high', ['J4.1_MOT_A', 'J3.1_MOT_A', 'C3.1_MOT_A'], ''),
 ('MOT_B',     'power-high', ['J4.2_MOT_B', 'J3.2_MOT_B', 'C3.2_MOT_B'], ''),

 # ---------------------------------------------------------------- the one ground
 ('GND', 'power-high',
  ['J1.2_PGND_IN', 'D1.A_PGND', 'C1.-_STAR', 'J5.2_PGND', 'J6A.2_PGND', 'U1.2_GND',
   'C4.2_GND', 'C5.-', 'TP0.1', 'R12.2_GND',
   'Q2.1_S_LGND', 'R3.2_LGND', 'J7.4_IN3', 'J7.5_IN4',
   'J8.4_LGND', 'J8.SH1', 'J8.SH2', 'J9.9_LGND', 'J10.2_SGND', 'J11.2_SGND'],
  'ONE net. The earlier design split this into PGND / LGND / SGND, which the netlist '
  'checker accepted because they were separate names - but they shared no node, so '
  'SGND floated and the encoder and HOME returns went nowhere. The star discipline is '
  'a POUR rule (see layout.py POUR), never a net-name rule. J7.4/J7.5 ground IN3/IN4 '
  'so bridge B stays quiet whatever the module does.'),

 ('GATE',      'signal',     ['Q1.1_G', 'R1.1_GATE', 'R4.2_GATE', 'TP4.1'],
  'Sits at +12V (Q1 off) or ~0V (Q1 on). TP4 makes the fail-safe state measurable.'),
 ('Q2D',       'signal',     ['Q2.3_D', 'R4.1_Q2D'], ''),
 ('Q2G',       'signal',     ['Q2.2_G', 'R2.1_Q2G', 'R3.1_Q2G'],
  'R3 holds this at 0V while micro:bit boots and P13 floats.'),

 ('5V_L',      'power-low',  ['U1.3_OUT_5V_L', 'J5.3_5V_L', 'C5.+', 'TP3.1'],
  'L298N logic supply ONLY. Independent of the buck and of Q1.'),
 ('5V_RAW',    'power-low',  ['J6B.1_5V_RAW', 'TP5.1', 'JP1.1_5V_RAW'],
  'Buck output. Dead-ends at JP1 until the shunt is fitted.'),
 ('5V_SW',     'power-low',  ['JP1.2_5V_SW', 'J8.1_VBUS'],
  'Only exists when the JP1 shunt is fitted. Goes nowhere but the USB socket.'),
 ('3V3_SENSE', 'signal',     ['J9.8_3V3', 'J10.1_3V3', 'R10.2_3V3'],
  'Borrowed from the IOBIT 3.3V row. Never from the 5V rail.'),

 ('P1',   'signal', ['J9.1_P1',  'R5.1_P1'],   ''),
 ('ENA',  'signal', ['R5.2_ENA', 'J7.1_ENA'],  ''),
 ('P2',   'signal', ['J9.2_P2',  'R6.1_P2'],   ''),
 ('IN1',  'signal', ['R6.2_IN1', 'J7.2_IN1'],  ''),
 ('P12',  'signal', ['J9.3_P12', 'R7.1_P12'],  ''),
 ('IN2',  'signal', ['R7.2_IN2', 'J7.3_IN2'],  ''),
 ('P13',  'signal', ['J9.4_P13', 'R2.2_P13'],  ''),
 ('P15',  'signal', ['J9.5_P15', 'R10.1_HOME', 'R11.2_P15'],
  'Pulled up by R10 to 3V3_SENSE.'),
 ('HOME_SW', 'signal', ['R11.1_J11', 'J11.1_HOME'],
  'R11 1k protects P15 - J11 is a 5.08 terminal identical to the 12V input.'),
 ('HALL_A', 'signal', ['J10.3_HALL_A', 'R8.1_J10'], ''),
 ('P8',     'signal', ['R8.2_P8', 'J9.6_P8'], ''),
 ('HALL_B', 'signal', ['J10.4_HALL_B', 'R9.1_J10'], ''),
 ('P16',    'signal', ['R9.2_P16', 'J9.7_P16'], ''),
]

WIDTHS = {'power-high': 2.0, 'power-low': 1.0, 'signal': 0.4}   # mm, IPC-2221 1oz dT 10C

# ------------------------------------------------------------------ validate
errs = []
seen = {}
for net, cls, nodes, _c in NETS:
    if len(nodes) < 2:
        errs.append('NET %s has only %d node(s)' % (net, len(nodes)))
    for n in nodes:
        ref, pad = n.split('.', 1)
        if ref not in PARTS:
            errs.append('NET %s: unknown ref %s' % (net, ref)); continue
        if pad not in PARTS[ref]['pads']:
            errs.append('NET %s: %s has no pad %r (has %s)'
                        % (net, ref, pad, sorted(PARTS[ref]['pads'])))
            continue
        if n in seen:
            errs.append('PAD %s is on two nets: %s and %s' % (n, seen[n], net))
        seen[n] = net

# every declared pad should land on a net (except deliberate no-connects)
# Only genuine, deliberate no-connects belong here. The previous whitelist quietly
# hid an unconnected TP0, an unconnected C4 and a floating SGND island.
NC_OK = {'J7.6_ENB', 'J8.2_Dm', 'J8.3_Dp'}
for ref, p in PARTS.items():
    for pad in p['pads']:
        key = '%s.%s' % (ref, pad)
        if key not in seen and key not in NC_OK and not ref.startswith(('H', 'CT', 'MH')):
            errs.append('ORPHAN pad %s (%s) is on no net' % (key, p['part'][:40]))

# --- connectivity graph: the check that would have caught the split-ground bug ---
# Nets sharing a part form a graph. If it breaks into more than one component, some
# subsystem is electrically stranded even though every individual net looks fine.
adj = {}
for net, _c, nodes, _k in NETS:
    for n in nodes:
        adj.setdefault(n.split('.', 1)[0], set()).add(net)
netadj = {}
for ref, nets in adj.items():
    for a in nets:
        for b in nets:
            if a != b:
                netadj.setdefault(a, set()).add(b)
allnets = {n[0] for n in NETS}
unseen, comps = set(allnets), []
while unseen:
    stack, comp = [unseen.pop()], set()
    while stack:
        cur = stack.pop()
        if cur in comp:
            continue
        comp.add(cur); unseen.discard(cur)
        stack.extend(netadj.get(cur, ()))
    comps.append(comp)
# The ONE island that is correct by design: the H-bridge output pair. On this carrier
# MOT_A/MOT_B only reach J4 (leads from the module), J3 (out to the motor) and C3
# (the snubber across them). They are a floating differential pair and must not touch
# ground. Any OTHER island is a wiring bug.
DELIBERATE_ISLANDS = [{'MOT_A', 'MOT_B'}]
for c in sorted(comps, key=len):
    if c in DELIBERATE_ISLANDS:
        continue
    if len(comps) - len(DELIBERATE_ISLANDS) > 1:
        errs.append('ISLAND: %d net(s) electrically stranded from the rest: %s'
                    % (len(c), ', '.join(sorted(c))))

# every part that switches or senses must reach GND somewhere in the design
GND_NODES = {n.split('.', 1)[0] for net, _c, nodes, _k in NETS if net == 'GND' for n in nodes}
# C3 is deliberately absent: it sits ACROSS the floating motor pair, not to ground.
NEEDS_GND = {'C1', 'C4', 'C5', 'U1', 'Q2', 'J8', 'J9', 'J10', 'J11', 'J1'}
missing = sorted(NEEDS_GND - GND_NODES)
if missing:
    errs.append('NO GROUND: %s have no node on GND' % ', '.join(missing))

print('=' * 74)
print('NETLIST  —  %d nets, %d connected pads' % (len(NETS), len(seen)))
print('=' * 74)
if errs:
    print('\n*** %d NETLIST ERRORS ***' % len(errs))
    for e in errs: print('  ' + e)
else:
    print('\nAll nodes resolve to declared pads. No pad on two nets. No orphans.')

# ------------------------------------------------------------------- TikZ
CLS_COLOR = {'power-high': 'pwrcol', 'power-low': 'logcol', 'signal': 'sigcol'}
ISLAND_FILL = {
    'POWER': 'pwrbg', 'DRIVER': 'drvbg', 'L298N-IF': 'ifbg', 'LM2596-IF': 'ifbg',
    'EXT': 'extbg', 'L298N-BAY': 'baybg', 'LM2596-BAY': 'baybg',
}
SC = 0.115   # tikz units per mm  ->  120 mm = 13.8 cm

out = []
out.append('\\begin{tikzpicture}[x=%.4fcm,y=%.4fcm,line width=0.35pt]' % (SC, SC))
out.append('  %% board outline %.0f x %.0f mm' % (BW, BH))
out.append('  \\draw[line width=1.1pt,rounded corners=3] (0,0) rectangle (%.1f,%.1f);' % (BW, BH))
out.append('  \\draw[step=10,gray!22,line width=0.15pt] (0,0) grid (%.0f,%.0f);' % (BW, BH))

for name, (x0, y0, x1, y1) in L['bays'].items():
    lbl = 'L298N' if 'L298' in name else 'LM2596'
    out.append('  \\filldraw[baybg,draw=gray!70,dashed,line width=0.6pt] '
               '(%.1f,%.1f) rectangle (%.1f,%.1f);' % (x0, y0, x1, y1))
    out.append('  \\node[font=\\bfseries\\footnotesize,gray!60!black] at (%.1f,%.1f) '
               '{%s};' % ((x0 + x1) / 2, (y0 + y1) / 2 + 5, lbl))
    out.append('  \\node[font=\\scriptsize,gray!60!black] at (%.1f,%.1f) '
               '{%.0f $\\times$ %.0f mm};' % ((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))

for p in sorted(L['parts'], key=lambda z: z['ref']):
    x0, y0, x1, y1 = p['cy']
    fill = ISLAND_FILL.get(p['island'], 'white')
    if p['ref'].startswith(('H', 'CT', 'MH')):
        out.append('  \\filldraw[fill=gray!45,draw=gray!70] (%.2f,%.2f) rectangle (%.2f,%.2f);'
                   % (x0, y0, x1, y1))
        continue
    out.append('  \\filldraw[fill=%s,draw=black!65] (%.2f,%.2f) rectangle (%.2f,%.2f);'
               % (fill, x0, y0, x1, y1))
    out.append('  \\node[font=\\tiny,inner sep=0] at (%.2f,%.2f) {%s};'
               % ((x0 + x1) / 2, (y0 + y1) / 2, p['ref']))

# ---- callouts placed OUTSIDE the board outline, with leader lines ----
SOUTH = [('MOTOR', 8.5), ('12\\,V IN', 24.5), ('E-STOP', 68.5)]
for txt, x in SOUTH:
    out.append('  \\draw[gray,line width=0.3pt] (%.1f,0) -- (%.1f,-3.2);' % (x, x))
    out.append('  \\node[font=\\scriptsize\\bfseries,anchor=north] at (%.1f,-3.4) {%s};'
               % (x, txt))

EAST = [('USB $\\to$ IOBIT', 52.0), ('IOBIT signals (XH-9)', 65.0),
        ('ENCODER (PH-4)', 75.8), ('HOME switch', 96.6)]
for txt, y in EAST:
    out.append('  \\draw[gray,line width=0.3pt] (%.1f,%.1f) -- (124,%.1f);' % (BW, y, y))
    out.append('  \\node[font=\\scriptsize\\bfseries,anchor=west] at (124.5,%.1f) {%s};'
               % (y, txt))

# ---- star ground marker (the negative pad of C1) ----
out.append('  \\filldraw[fill=black,draw=black] (41.5,25.0) circle (1.6);')
out.append('  \\draw[black,line width=0.4pt] (41.5,25.0) -- (30.0,15.0);')
out.append('  \\node[font=\\scriptsize\\bfseries,anchor=north east,fill=white,inner sep=1pt] '
           'at (30.0,15.0) {STAR 0\\,V};')

out.append('  %% dimension arrows')
out.append('  \\draw[<->,line width=0.4pt] (0,-8) -- (%.0f,-8) '
           'node[midway,fill=white,inner sep=1pt,font=\\scriptsize] {%.0f mm};' % (BW, BW))
out.append('  \\draw[<->,line width=0.4pt] (-8,0) -- (-8,%.0f) '
           'node[midway,fill=white,inner sep=1pt,font=\\scriptsize] {%.0f mm};' % (BH, BH))
out.append('\\end{tikzpicture}')

io.open(HERE + '/board_tikz.tex', 'w', encoding='utf-8').write('\n'.join(out))
print('\nwrote board_tikz.tex (%d lines)' % len(out))
print('\n--- trace width by current class (mm) ---')
for k, v in WIDTHS.items():
    print('  %-12s %.1f mm' % (k, v))

# ------------------------------------------------- LaTeX tables for the manual
rows = []
for net, cls, nodes, c in NETS:
    rows.append('%s & %s & %.1f & %s \\\\' % (
        net.replace('_', '\\_'), cls, WIDTHS[cls],
        ', '.join(n.replace('_', '\\_').replace('.', '.\\,') for n in nodes)))
def _emit(path, rows, colspec, header):
    """Emit a COMPLETE longtable environment.

    \\input of a bare row list inside a longtable body breaks the alignment
    (Misplaced \\noalign), so the generated fragment owns the whole environment
    and is \\input at top level instead.
    """
    body = ['{\\small',
            '\\begin{longtable}{@{}%s@{}}' % colspec,
            '\\toprule', header, '\\midrule', '\\endhead']
    body += rows
    body += ['\\bottomrule', '\\end{longtable}}', '']
    io.open(path, 'w', encoding='utf-8').write('\n'.join(body))

_emit(HERE + '/netlist_rows.tex', rows, 'p{2.3cm}p{2.0cm}p{1.3cm}p{9.6cm}',
      r'\textbf{เน็ต} & \textbf{ชนิด} & \textbf{กว้าง} & \textbf{ขาที่ต่อถึงกัน} \\')

prows = []
for p in L['parts']:
    if p['ref'].startswith(('H', 'CT', 'MH')):
        continue
    x0, y0, x1, y1 = p['cy']
    prows.append('%s & %s & %.1f & %.1f & %.1f$\\times$%.1f \\\\' % (
        p['ref'], p['part'].split(' - ')[0].replace('_', '\\_').replace('&', '\\&'),
        (x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0))
_emit(HERE + '/placement_rows.tex', prows,
      'p{1.3cm}p{8.4cm}p{1.5cm}p{1.5cm}p{2.4cm}',
      r'\textbf{รหัส} & \textbf{อุปกรณ์} & \textbf{X} & \textbf{Y} & \textbf{ขนาด (มม.)} \\')
print('wrote netlist_rows.tex, placement_rows.tex')
sys.exit(1 if errs else 0)
