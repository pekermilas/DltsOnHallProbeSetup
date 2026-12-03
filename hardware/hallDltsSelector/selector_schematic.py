"""HDS-4 selector, revision 4: circuit and panel diagrams.

Rev 4: three paths per contact (HALL / DLTS / AUX), 16 relays on two 8-channel
modules, isolated BNC jacks, centre and shield both switched, StandardFirmata.

Run:  python selector_schematic.py
      -> selector_signal_path.png, selector_control.png, selector_panels.png
Requires: matplotlib

The panel hole positions are in PANEL below; BuildGuide.md quotes the same table
(print_panel_table() prints it), so change them here only.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
K = '#222'
BLUE, GREEN, RED, GREY, ORANGE, PURPLE = '#1f5fa8', '#2e7d32', '#b71c1c', '#666', '#c56a00', '#6a1b9a'

# --------------------------------------------------------------------------
# Enclosure: Hammond 1441-24, 305 x 203 x 77 mm (12 x 8 x 3 in), used with its
# solid deck as the floor and the bottom plate as the lid.
# Top-view frame: x along the front wall, left to right as seen from the FRONT
# (0 = left outer edge), y from the front wall (0) to the rear wall (203).
# z = height of a hole centre above the outer floor surface.
# --------------------------------------------------------------------------
BOX_L, BOX_W, BOX_H = 305.0, 203.0, 77.0
PANEL = {
    # name: (wall, x, z, hole, label)
    'J1': ('front', 60, 48, 'BNC', 'STAGE P1'),
    'J2': ('front', 90, 48, 'BNC', 'STAGE P2'),
    'J3': ('front', 120, 48, 'BNC', 'STAGE P3'),
    'J4': ('front', 150, 48, 'BNC', 'STAGE P4'),
    'SW1': ('front', 250, 48, 'switch', 'RELAY POWER'),
    'LED1': ('front', 215, 22, 'LED', 'HALL'),
    'LED2': ('front', 240, 22, 'LED', 'DLTS'),
    'LED3': ('front', 265, 22, 'LED', 'AUX'),
    'J5': ('rear', 115, 52, 'BNC', 'HALL P1'),
    'J6': ('rear', 90, 52, 'BNC', 'HALL P2'),
    'J7': ('rear', 65, 52, 'BNC', 'HALL P3'),
    'J8': ('rear', 40, 52, 'BNC', 'HALL P4'),
    'J9': ('rear', 245, 52, 'BNC', 'DLTS P1'),
    'J10': ('rear', 220, 52, 'BNC', 'DLTS P2'),
    'J11': ('rear', 195, 52, 'BNC', 'DLTS P3'),
    'J12': ('rear', 170, 52, 'BNC', 'DLTS P4'),
    'J13': ('rear', 245, 24, 'BNC', 'AUX P1'),
    'J14': ('rear', 220, 24, 'BNC', 'AUX P2'),
    'J15': ('rear', 195, 24, 'BNC', 'AUX P3'),
    'J16': ('rear', 170, 24, 'BNC', 'AUX P4'),
    'J17': ('rear', 40, 24, 'DC', '5 V IN'),
    'G1': ('rear', 90, 24, 'grommet', 'USB'),
}
HOLE_NOTE = {'BNC': '3/8 in (9.5 mm) round', 'switch': '1/4 in (6.35 mm) round',
             'LED': 'per SSH-LXH501 datasheet', 'DC': '5/16 in (8 mm) round', 'grommet': '1/2 in (12.7 mm) round'}
# Suggested floor layout (dry-fit before drilling): (x0, y0, w, h) in the top-view frame.
FLOOR = {
    'M1 (K1 relays)': (30, 40, 141.5, 50),
    'M2 (K2 relays)': (133.5, 120, 141.5, 50),
    'A1 Nano on carrier': (25, 120, 70, 45),
}


def outside_x(wall, x):
    """x measured from the left end of the wall as seen from OUTSIDE that wall."""
    return x if wall == 'front' else BOX_L - x


def print_panel_table():
    print('| Part | Label | Wall | From left, seen from outside (mm) | Height above floor (mm) | Hole |')
    print('|---|---|---|---|---|---|')
    for name, (wall, x, z, hole, label) in PANEL.items():
        print(f'| {name} | {label} | {wall} | {outside_x(wall, x):g} | {z:g} | {HOLE_NOTE[hole]} |')


# --------------------------------------------------------------------------
# drawing helpers
# --------------------------------------------------------------------------
def L(ax, *pts, c=K, lw=1.4, ls='-'):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=c, lw=lw, ls=ls, solid_capstyle='round')


def dot(ax, x, y, c=K):
    ax.plot(x, y, 'o', color=c, ms=4.5)


def box(ax, x, y, w, h, title, fc='#f4f6f8', ec=K, fs=10):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.3', fc=fc, ec=ec, lw=1.3))
    ax.text(x + w / 2, y + h + 0.8, title, ha='center', va='bottom', fontsize=fs, weight='bold')


def bnc(ax, x, y, label, side='left'):
    """Isolated BNC jack: shield ring (blue) and centre (black). Returns terminal points."""
    ax.add_patch(Circle((x, y), 1.8, fill=False, ec=BLUE, lw=1.4))
    ax.add_patch(Circle((x, y), 0.5, fill=True, fc=K, ec=K))
    ha = 'center'
    ax.text(x, y + 2.6, label, ha=ha, va='bottom', fontsize=9, weight='bold')
    return {'C': (x, y), 'S': (x, y - 1.8)}


def spdt(ax, x, y, name, c=K, energized=False):
    """Changeover contact: common at (x,y); NC at (x+6,y+2.5), NO at (x+6,y-2.5)."""
    L(ax, (x, y), (x + 1.5, y), c=c); dot(ax, x + 1.5, y, c)
    tip = (x + 4.4, y - 2.3) if energized else (x + 4.4, y + 2.3)
    L(ax, (x + 1.5, y), tip, c=c)
    for dy, t in ((2.5, 'NC'), (-2.5, 'NO')):
        ax.plot(x + 4.5, y + dy, 'o', mfc='white', mec=c, ms=4.5)
        L(ax, (x + 4.5, y + dy), (x + 6, y + dy), c=c)
        ax.text(x + 4.5, y + dy + (0.7 if dy > 0 else -0.7), t, ha='center',
                va='bottom' if dy > 0 else 'top', fontsize=7, color=GREY)
    ax.text(x + 3, y + 4.4, name, ha='center', va='bottom', fontsize=8.5, color=c)
    ax.text(x - 0.3, y - 1.0, 'COM', ha='right', va='top', fontsize=7, color=GREY)
    return (x + 6, y + 2.5), (x + 6, y - 2.5)


# --------------------------------------------------------------------------
# 1. Signal path, one channel (built 4 times)
# --------------------------------------------------------------------------
def signal_path():
    fig = plt.figure(figsize=(16, 8.6), dpi=130)
    ax = fig.add_axes([0.01, 0.01, 0.98, 0.86]); ax.set_xlim(-6, 124); ax.set_ylim(-14, 58); ax.axis('off')
    fig.text(0.01, 0.955, 'HDS-4 rev 4 signal path, one channel Pn (built 4 times: n = 1-4)', fontsize=15, weight='bold')
    fig.text(0.01, 0.915, 'All relays drawn released (no power) = HALL. Each pair (centre relay + shield relay) is driven by one '
             'Nano pin. K1 picks HALL or "on"; K2 picks DLTS or AUX. Changeover contacts break before they make, so a contact '
             'is never on two paths. All BNC jacks are ISOLATED from the case: the shields are switched.',
             fontsize=9.5, color='#444', wrap=True)

    st = bnc(ax, 4, 30, 'STAGE Pn\nJ(n), front')
    hl = bnc(ax, 116, 50, 'HALL Pn  J(n+4)\n→ switch box Pn')
    dl = bnc(ax, 116, 24, 'DLTS Pn  J(n+8)\n→ MFIA')
    au = bnc(ax, 116, 2, 'AUX Pn  J(n+12)\n→ OCVD box')

    # centre conductor (black)
    yC1, yC2 = 36, 22
    L(ax, st['C'], (9, 30), (9, yC1), (30, yC1))
    nc1, no1 = spdt(ax, 30, yC1, 'K1Cn (M1, centre)')
    L(ax, nc1, (95, nc1[1]), (95, 50), hl['C'])
    L(ax, no1, (42, no1[1]), (42, yC2), (60, yC2))
    nc2, no2 = spdt(ax, 60, yC2, 'K2Cn (M2, centre)')
    L(ax, nc2, (100, nc2[1]), (100, 24), dl['C'])
    L(ax, no2, (100, no2[1]), (100, 2), au['C'])
    for y in (50, 24, 2):
        ax.text(104, y + 0.6, 'centre', fontsize=8)

    # shield (blue)
    yS1, yS2 = 12, -2
    L(ax, st['S'], (6, 28.2), (6, yS1), (30, yS1), c=BLUE)
    nc1s, no1s = spdt(ax, 30, yS1, 'K1Sn (M1, shield)', c=BLUE)
    L(ax, nc1s, (92, nc1s[1]), (92, 47.6), (114, 47.6), (hl['S'][0], hl['S'][1]), c=BLUE)
    L(ax, no1s, (44, no1s[1]), (44, yS2), (60, yS2), c=BLUE)
    nc2s, no2s = spdt(ax, 60, yS2, 'K2Sn (M2, shield)', c=BLUE)
    L(ax, nc2s, (97, nc2s[1]), (97, 21.6), (114, 21.6), (dl['S'][0], dl['S'][1]), c=BLUE)
    L(ax, no2s, (103, no2s[1]), (103, -0.4), (114, -0.4), (au['S'][0], au['S'][1]), c=BLUE)
    for y in (47.6, 21.6, -0.4):
        ax.text(104, y - 1.6, 'shield', fontsize=8, color=BLUE)

    ax.text(36, 44, 'K1Cn + K1Sn: Nano pin D(n+1)\n(M1 inputs IN(2n-1), IN(2n))', ha='center', fontsize=8.5, color=GREEN)
    ax.text(66, 29, 'K2Cn + K2Sn: Nano pin D(n+5)\n(M2 inputs IN(2n-1), IN(2n))', ha='center', fontsize=8.5, color=GREEN)

    ax.text(20, -7, 'Each wire run is one piece of RG-174: centre conductor to the K_C relay, braid to the K_S relay. '
            'Jack centre pin = centre, jack ground tab = braid.', fontsize=8.5, color='#444')
    tx, ty = 20, -11.5
    ax.text(tx, ty, 'Position   K1 line (D2-D5)   K2 line (D6-D9)   STAGE Pn goes to', fontsize=9, family='monospace',
            weight='bold')
    rows = ['A = Hall   LOW  (released)    LOW  (released)    HALL jack   <- also at boot and with RELAY POWER off',
            'B = DLTS   HIGH (energized)   LOW  (released)    DLTS jack',
            'C = AUX    HIGH (energized)   HIGH (energized)   AUX jack']
    for i, r in enumerate(rows):
        ax.text(tx, ty - 2.1 * (i + 1), r, fontsize=9, family='monospace')
    fig.savefig(os.path.join(HERE, 'selector_signal_path.png'), bbox_inches='tight')
    plt.close(fig)


# --------------------------------------------------------------------------
# 2. Control and power wiring
# --------------------------------------------------------------------------
def control():
    fig = plt.figure(figsize=(16, 9.4), dpi=130)
    ax = fig.add_axes([0.01, 0.01, 0.98, 0.86]); ax.set_xlim(-4, 124); ax.set_ylim(-10, 66); ax.axis('off')
    fig.text(0.01, 0.955, 'HDS-4 rev 4 control and power wiring (Arduino Nano A1 with StandardFirmata + two 8-channel 5 V relay modules)',
             fontsize=15, weight='bold')
    fig.text(0.01, 0.915, 'Both modules: ALL 8 trigger jumpers on H (IN HIGH = energized). StandardFirmata drives every pin LOW at boot, '
             'which must mean HALL. Each Nano pin drives two module inputs (centre + shield relay of one pair). '
             'The modules are powered only through RELAY POWER (SW1); the Nano is powered by USB.',
             fontsize=9.5, color='#444', wrap=True)

    box(ax, 0, -4, 16, 64, 'A1 Arduino Nano')
    ys1 = [56 - 3.0 * i for i in range(8)]
    ys2 = [27 - 3.0 * i for i in range(8)]
    box(ax, 44, ys1[-1] - 2.6, 24, ys1[0] - ys1[-1] + 5.2, 'M1: K1 relays (HALL / on)', fc='#eef5ee')
    box(ax, 44, ys2[-1] - 2.6, 24, ys2[0] - ys2[-1] + 5.2, 'M2: K2 relays (DLTS / AUX)', fc='#eef0f8')
    for ys, pre, pins in ((ys1, 'K1', (2, 3, 4, 5)), (ys2, 'K2', (6, 7, 8, 9))):
        for i, y in enumerate(ys):
            n = i // 2 + 1
            ax.text(44.6, y, f'IN{i + 1}  {pre}{"C" if i % 2 == 0 else "S"}{n}', ha='left', va='center', fontsize=8.5)
        for j, pin in enumerate(pins):
            y1, y2 = ys[2 * j], ys[2 * j + 1]
            ax.text(15.5, y1, f'D{pin}', ha='right', va='center', fontsize=9)
            ax.text(1, y1, f'{pre} P{j + 1}', ha='left', va='center', fontsize=7.5, color=GREY)
            L(ax, (16, y1), (44, y1), c=GREEN); dot(ax, 40, y1, GREEN)
            L(ax, (40, y1), (40, y2), (44, y2), c=GREEN)
    ax.text(8, 31.5, 'USB → PC\n(StandardFirmata,\npyfirmata2)', ha='center', va='center', fontsize=8.5)

    # supply, switch, module power
    box(ax, 92, 56, 26, 5.5, 'PS1: 5 V 4 A (GST25A05)', fc='#fff6e5')
    ax.text(105, 58.7, '→ J17 DC jack (rear)', ha='center', va='center', fontsize=8)
    L(ax, (100, 56), (100, 51)); dot(ax, 100, 51)
    L(ax, (100, 51), (98.5, 48.3)); ax.plot(100, 48, 'o', mfc='white', mec=K, ms=4.5)
    ax.text(101.5, 49.5, 'SW1 RELAY POWER\n(front)', fontsize=8.5, va='center')
    L(ax, (100, 48), (100, 44)); dot(ax, 100, 44)
    ax.text(101.5, 44, '+5V_SW', fontsize=8.5, va='center', color=RED)
    L(ax, (100, 44), (74, 44), (74, 51), (68.3, 51), c=RED); ax.text(69, 51.6, 'DC+', fontsize=8, color=RED)
    L(ax, (74, 44), (74, 22), (68.3, 22), c=RED); ax.text(69, 22.6, 'DC+', fontsize=8, color=RED)
    for y in (48, 19):
        L(ax, (68.3, y), (72, y)); ax.text(69, y + 0.6, 'DC-', fontsize=8)
        L(ax, (72, y), (72, y - 3)); L(ax, (70.8, y - 3), (73.2, y - 3))
    ax.text(77, 33, 'At each module:\nC1/C2 470 µF + C3/C4 100 nF\nacross DC+ / DC-', fontsize=8, va='center')

    # sense divider -> A0
    L(ax, (100, 44), (100, 36)); ax.text(101.5, 34.5, 'R4 10 kΩ', fontsize=8); L(ax, (100, 36), (100, 30))
    dot(ax, 100, 30); L(ax, (100, 30), (100, 24)); ax.text(101.5, 27, 'R5 10 kΩ', fontsize=8)
    L(ax, (98, 24), (102, 24)); ax.text(103, 24, 'GND', fontsize=8, va='center')
    L(ax, (100, 30), (121, 30), (121, -2), (16, -2), c=PURPLE)
    ax.text(15.5, -2, 'A0', ha='right', va='center', fontsize=9)
    ax.text(65, -3, 'power sense → A0  (relay_power() = True above ≈ 2 V)', fontsize=8, color=PURPLE, ha='center',
            va='top')

    # LEDs
    box(ax, 92, 4, 26, 8, 'Front LEDs, 1 kΩ each (R1-R3)', fc='#f8f8f8')
    ax.text(105, 8, 'D10 → LED1 HALL (green)\nD11 → LED2 DLTS (blue)\nD12 → LED3 AUX (yellow)', ha='center',
            va='center', fontsize=8)
    L(ax, (16, 5), (91.7, 5), c=GREY)
    ax.text(15.5, 5, 'D10-D12', ha='right', va='center', fontsize=8.5)

    ax.text(-2, -7.5, 'Common 0 V: Nano GND, M1 DC-, M2 DC-, PS1 0 V (via J17), R5, LED cathodes. 0 V may touch the case at J17 '
            '(it is earthed through the PC USB anyway). NEVER connect a signal centre or shield to the case.',
            fontsize=8.5, color='#444')
    fig.savefig(os.path.join(HERE, 'selector_control.png'), bbox_inches='tight')
    plt.close(fig)


# --------------------------------------------------------------------------
# 3. Panels (outside views) and floor layout (top view)
# --------------------------------------------------------------------------
def _wall(ax, wall, title):
    ax.add_patch(Rectangle((0, 0), BOX_L, BOX_H, fill=False, ec=K, lw=1.5))
    ax.set_xlim(-12, BOX_L + 12); ax.set_ylim(-26, BOX_H + 14); ax.set_aspect('equal'); ax.axis('off')
    ax.set_title(title, fontsize=11, weight='bold', loc='left')
    ticks = set()
    for name, (w, x, z, hole, label) in PANEL.items():
        if w != wall:
            continue
        xo = outside_x(wall, x)
        r = {'BNC': 4.8, 'switch': 3.2, 'LED': 3.2, 'DC': 4.0, 'grommet': 6.0}[hole]
        c = {'BNC': BLUE, 'switch': RED, 'LED': GREEN, 'DC': ORANGE, 'grommet': GREY}[hole]
        ax.add_patch(Circle((xo, z), r, fill=False, ec=c, lw=1.4))
        ax.plot([xo - r - 2, xo + r + 2], [z, z], color=GREY, lw=0.5)
        ax.plot([xo, xo], [z - r - 2, z + r + 2], color=GREY, lw=0.5)
        ax.text(xo, z + r + 1.5, f'{name}\n{label}', ha='center', va='bottom', fontsize=6.5)
        if xo not in ticks:
            ticks.add(xo)
            ax.text(xo, -4, f'{xo:g}', ha='center', va='top', fontsize=6.5, color=GREY)
    ax.text(-3, 0, 'floor', ha='right', va='center', fontsize=7, color=GREY)
    ax.text(BOX_L / 2, -20, 'x from the LEFT end as seen from outside this wall (mm); hole heights in the table',
            ha='center', fontsize=7.5, color=GREY)


def panels():
    fig = plt.figure(figsize=(16, 15), dpi=130)
    fig.text(0.01, 0.975, 'HDS-4 rev 4 panels and floor layout (Hammond 1441-24, 305 × 203 × 77 mm)', fontsize=15,
             weight='bold')
    fig.text(0.01, 0.955, 'Mark from the outside of each wall. Hole heights are above the outer floor surface. '
             'Check every position against your chassis (bends, lid flange) and dry-fit the parts before drilling.',
             fontsize=9.5, color='#444')
    ax1 = fig.add_axes([0.03, 0.70, 0.94, 0.23]); _wall(ax1, 'front', 'FRONT wall, seen from outside')
    ax2 = fig.add_axes([0.03, 0.44, 0.94, 0.23]); _wall(ax2, 'rear', 'REAR wall, seen from outside')

    ax3 = fig.add_axes([0.10, 0.02, 0.80, 0.40])
    ax3.add_patch(Rectangle((0, 0), BOX_L, BOX_W, fill=False, ec=K, lw=1.5))
    ax3.set_xlim(-20, BOX_L + 20); ax3.set_ylim(-40, BOX_W + 40); ax3.set_aspect('equal'); ax3.axis('off')
    ax3.set_title('Floor, top view (front wall at the bottom): suggested layout. Measure your modules and dry-fit '
                  'before drilling the floor.', fontsize=10, weight='bold', loc='left')
    for name, (x0, y0, w, h) in FLOOR.items():
        ax3.add_patch(Rectangle((x0, y0), w, h, fc='#eef5ee' if 'M' in name else '#f4f6f8', ec=K, lw=1.0))
        ax3.text(x0 + w / 2, y0 + h / 2, name, ha='center', va='center', fontsize=9)
    groups = {}
    for name, (wall, x, z, hole, label) in PANEL.items():
        groups.setdefault((wall, x), []).append((z, name, hole))
    for (wall, x), items in groups.items():
        items.sort(reverse=True)
        yw = 0 if wall == 'front' else BOX_W
        hole = items[0][2]
        ax3.plot(x, yw, 's', ms=4,
                 color={'BNC': BLUE, 'switch': RED, 'LED': GREEN, 'DC': ORANGE, 'grommet': GREY}[hole])
        txt = '/'.join(n for _, n, _ in items)
        ax3.text(x, yw - 3 if wall == 'front' else yw + 3, txt, ha='center',
                 va='top' if wall == 'front' else 'bottom', fontsize=7, rotation=90)
    ax3.text(-8, BOX_W / 2, 'left side wall', ha='right', va='center', fontsize=8, rotation=90, color=GREY)
    ax3.text(BOX_L / 2, -24, 'FRONT (STAGE jacks)', ha='center', va='top', fontsize=10, weight='bold')
    ax3.text(BOX_L / 2, BOX_W + 22, 'REAR (HALL, DLTS, AUX jacks)', ha='center', va='bottom', fontsize=10,
             weight='bold')
    fig.savefig(os.path.join(HERE, 'selector_panels.png'))
    plt.close(fig)


if __name__ == '__main__':
    signal_path()
    control()
    panels()
    print('wrote selector_signal_path.png, selector_control.png and selector_panels.png')
