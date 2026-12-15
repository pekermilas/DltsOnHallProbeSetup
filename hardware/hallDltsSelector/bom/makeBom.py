"""Parts list for the HDS-4 selector, revision 5: 24 relays, four states per contact, BNC jacks.

Each stage contact P1-P4 goes to HALL, DLTS, AUX (the OCVD box now, later methods too) or
OPEN (connected to nothing, for troubleshooting a set-up).
Per contact, three changeover relay pairs in cascade (centre + shield switched together):
  K1 pair: released = HALL, energized = on to K2
  K2 pair: released = DLTS, energized = on to K3
  K3 pair: released = AUX,  energized = OPEN (NO terminals left empty)
No relay power = every contact on HALL. 4 contacts x 3 pairs x 2 relays = 24 relays,
on three 8-channel HIGH-level-trigger modules: M1 = all K1, M2 = all K2, M3 = all K3 relays.

Same layout as the time tagger's list (PulseODMRSoftware/timetaggerHardware/bom/makeBom.py):
Item | Part name | Part number | Qty | Supplier | Web page | Unit price | Extended | Price basis | Notes.

Run:  python makeBom.py   ->  hds_parts_list.csv and hds_parts_list.xlsx (whole list)
      and by_supplier/hds_parts_<supplier>.xlsx (one order file per supplier)
Edit the PARTS table below, never the generated files.
"""
import csv
import os

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

HERE = os.path.dirname(os.path.abspath(__file__))
DATE = "2026-12-14"
LISTED = f"listed {DATE}"
EST = f"estimate {DATE} — check at order"
CART = "Digi-Key cart 2026-12-15 (quantities include spares)"
BUDGET_NOTE = "Before shipping and tax"

DK = "Digi-Key"
AMZ = "Amazon"
# (item, part name, part number, qty, supplier, web page, unit USD, price basis, notes)
# Designators (A1, M1, J1 ...) are the ones used in BuildGuide.md and the diagrams.
PARTS = [
    # 1 -- control and relays
    ("1", "Control: Arduino Nano (ATmega328P), USB mini-B", "Arduino A000005", 1, DK,
     "https://www.digikey.com/en/products/result?keywords=1050-1001-ND", 25.7, CART,
     "A1. Stock StandardFirmata. D2-D5 = K1 lines, D6-D9 = K2 lines, A1-A4 = K3 lines, D10-D13 LEDs, A0 power sense"),
    ("2", "Relays: 24 relays (SRD-05VDC-SL-C, 5 V SPDT) on three 8-channel modules + 1 spare module; red board with "
          "a HIGH/LOW trigger jumper per channel (yellow jumper blocks) and DC+/DC- power",
     "UHUZZ 5V Relay Module 1 Pack, 8 Channel, Optocoupler Isolation, High Low Level Trigger (ASIN B0HDHJCD1J)", 4, AMZ,
     "https://www.amazon.com/dp/B0HDHJCD1J", 9.99, LISTED,
     "Choose 'Set name: 8 Channel'. M1 = the 8 K1 relays, M2 = the 8 K2 relays, M3 = the 8 K3 relays, fourth = spare. "
     "Checked from the listing photos: 5 V SRD-05VDC-SL-C relays, per-channel trigger jumpers, NO/COM/NC screw terminals. "
     "Do NOT substitute the ELEGOO 8-channel board (B09ZQRLD95): its inputs are active-low (JD-VCC style)"),
    ("2.1", "Control: Arduino Nano Screw Terminal Adapter", "Arduino ASX00037", 1, DK,
     "https://www.digikey.com/en/products/result?keywords=1050-ASX00037-ND", 12.3, CART,
     "A1 carrier: every Nano wire goes into a screw terminal (with a ferrule). 4 x 3.2 mm mounting holes"),
    # 3 -- power
    ("3", "Power: 5 V 4 A desktop supply, 2.1 mm plug, IEC C14 inlet", "Mean Well GST25A05-P1J", 1, DK,
     "https://www.digikey.com/en/products/result?keywords=1866-2087-ND", 14.3, CART,
     "PS1. Relay modules only: 24 coils x ~72 mA = ~1.7 A worst case (all four contacts OPEN). Jameco lists it at $14.30. "
     "Needs the IEC C13 cord (item 23)"),
    ("4", "Power: panel DC jack 2.1 mm, solder lugs, threaded bushing", "Switchcraft 722A", 2, DK,
     "https://www.digikey.com/en/products/result?keywords=SC1049-ND", 4.76, CART,
     "J17, rear. Panel hole 0.313 in (8 mm). Matches the GST25A05's 2.1 mm plug"),
    ("5", "Power: toggle switch SPDT, panel mount, 1/4-40 threaded bushing, solder lugs, 5 A", "E-Switch 100SP1T1B1M1QEH", 2, DK,
     "https://www.digikey.com/en/products/result?keywords=EG2350-ND", 2.91, CART,
     "SW1 RELAY POWER, front; use common + one outer lug. Panel hole 6.35 mm (1/4 in). "
     "Off = all three modules unpowered = every contact on HALL"),
    ("6", "Power: capacitor 470 µF 16 V electrolytic, radial", "Nichicon UHV1C471MPD1TA", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=493-UHV1C471MPD1TACT-ND", 0.527, CART,
     "C1, C2, C3: across DC+/DC- of M1, M2, M3. Replaces Panasonic EEU-FR1C471 (backordered to Feb 2027, "
     "Digi-Key 2026-12-14); any 470 µF >= 10 V radial electrolytic works here (bulk decoupling of the 5 V coil supply)"),
    ("7", "Power: capacitor 100 nF (0.1 µF) 50 V ceramic X7R, radial", "KEMET C320C104K5R5TA", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=399-4264-ND", 0.961, CART,
     "C4, C5, C6: next to C1, C2, C3. The old link (Digi-Key product 817946) opened C315C223M5U5TA, a 22 nF part, "
     "now backordered; do NOT order that or its 22 nF substitutes. Any 100 nF (code 104), >= 16 V, X7R radial "
     "ceramic works here (supply decoupling), e.g. Vishay K104K15X7RF5TL2 or TDK FG28X7R1H104KNT06: "
     "check value and stock at order"),
    # 8 -- resistors
    ("8", "Passives: resistors, metal film 1 %, 1/4 W", "", None, "", "", None, "", "Order the values below"),
    ("8.1", "Resistor 1.0 kΩ", "Yageo MFR-25FRF52-1K", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=13-MFR-25FRF52-1KCT-ND", 0.042, CART, "R1-R3 and R6 LED series + spares"),
    ("8.2", "Resistor 10 kΩ", "Yageo MFR-25FBF52-10K", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=10.0KXBK-ND", 0.042, CART,
     "R4, R5 power-sense divider to A0 + spares"),
    # 9 -- front and rear panel
    ("9", "Panel: BNC bulkhead jack 50 Ω, ground ISOLATED from the chassis, solder cup, PTFE",
     "Pomona Electronics 3778 (Digi-Key 501-1037-ND)", 17, DK,
     "https://www.digikey.com/en/products/result?keywords=501-1037-ND", 7.82, CART,
     "J1-J4 STAGE (front); J5-J8 HALL, J9-J12 DLTS, J13-J16 AUX (rear); 1 spare. Replaces Mueller BU-P3778 "
     "(Digi-Key 314-1249-ND, backordered to Jan 2027, 2026-12-14); Digi-Key lists Pomona 3778 as its direct substitute. "
     "Price is the single-unit price seen on 2026-12-14; check the 10+ break at order. "
     "Check the panel hole size in the Pomona datasheet before drilling (BuildGuide.md 4.3 test hole). "
     "Panel hole 0.375 in (9.52 mm) round, panels up to 0.25 in; insulated flange 12 mm. "
     "Isolated is required: the shields are switched, so they must not touch the case"),
    ("10", "Panel: LED 5 mm green, diffused", "Lumex SSL-LX5093GD", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=67-1098-ND", 0.186, CART, "LED1 HALL"),
    ("11", "Panel: LED 5 mm blue, diffused", "Lumex SSL-LX5093USBD", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=67-1751-ND", 1.33, CART, "LED2 DLTS"),
    ("12", "Panel: LED 5 mm yellow, diffused", "Lumex SSL-LX5093YD", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=67-1116-ND", 0.211, CART, "LED3 AUX"),
    ("12.1", "Panel: LED 5 mm red, diffused", "Lumex SSL-LX5093ID", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=67-1105-ND", 0.199, CART,
     "LED4 OPEN, driven from D13 (which also lights the Nano's own LED). Check the part number at order"),
    ("13", "Panel: 5 mm LED panel bezel/clip, black nylon", "Lumex SSH-LXH501", 10, DK,
     "https://www.digikey.com/en/products/result?keywords=67-1333-ND", 0.149, CART,
     "For LED1-LED4; panel hole per its datasheet"),
    # 14 -- enclosure and mechanics
    ("14", "Enclosure: steel chassis 12 x 8 x 3 in (305 x 203 x 77 mm), open bottom", "Hammond 1441-24", 1, DK,
     "https://www.digikey.com/en/products/result?keywords=HM2733-ND", 43.85, CART,
     "Room for M1, M2, M3 and A1 (tight: dry-fit first, BuildGuide.md 4.4); the 12 in rear panel takes the 12 rear BNCs in two rows. Digi-Key HM2733-ND"),
    ("15", "Enclosure: bottom plate 12 x 8 in, steel, for the 1441 series", "Hammond 1431-22", 1, "Hammond / distributor",
     "https://www.hammfg.com/part/1431-22", 12.00, EST,
     "Hammond lists 1431-22 as the 12 x 8 in (305 x 203 mm) cover for 1441-series steel chassis, which fits the "
     "1441-24's 12 x 8 footprint (there is no 1431-24). Used as the lid"),
    ("16", "Enclosure: nylon M3 screw and standoff set (420 pcs)", "Adafruit 4685", 1, "Adafruit",
     "https://www.adafruit.com/product/4685", 16.95, EST,
     "M1, M2, M3 (3.1 mm holes) and the Nano adapter (3.2 mm holes) off the floor"),
    ("17", "Enclosure: rubber grommet for a 1/2 in hole", "Keystone 745", 2, "Mouser",
     "https://www.mouser.com/ProductDetail/534-745", 0.26, LISTED, "G1 USB cable entry + spare. Panel hole 1/2 in (12.7 mm)"),
    ("17.1", "Enclosure: adhesive rubber bumper feet, pack of 4", "Adafruit 550", 1, "Adafruit",
     "https://www.adafruit.com/product/550", 0.95, LISTED,
     "Under the floor. One pack = the 4 feet needed. Replaces 3M SJ-5003 from Digi-Key (minimum order 56)"),
    ("18", "Enclosure: M4 screw, star washers, nut, ring lug + green/yellow earth wire", "any", 1,
     "local hardware store", "", 3.00, EST, "Case to earth. Never to a signal centre or shield"),
    # 19 -- wire and consumables
    ("19", "Wire: coax RG-174 50 Ω, per foot", "Ease Electronics 9212680B0004", 30, DK,
     "https://www.digikey.com/en/products/result?keywords=4627-9212680B0004-DS-ND", 1.8968, CART,
     "24 runs x ~30 cm (~24 ft) + spare. Sold per foot; price at the 10+ break"),
    ("20", "Wire: bootlace ferrule kit, 26/24/22/20/18 AWG, 30 each (150 pcs)", "American Electrical 161025", 2, DK,
     "https://www.digikey.com/en/products/result?keywords=288-1147-ND", 31.45, CART,
     "64 relay-terminal ends: 32 RG-174 centres (26 AWG) and 32 braid pigtails (24 AWG); one kit has 30 of each, so two kits; 22/20 AWG for hook-up wire "
     "and for the two jumper wires that share one Nano terminal. Needs a ferrule crimper (lab stock)"),
    ("20.1", "Wire: lever connector, 5-way", "Wago 221-415", 5, DK,
     "https://www.digikey.com/en/products/result?keywords=2946-221-415-ND", 1.17, CART,
     "+5V_SW bus (one connector) and 0 V bus (two linked connectors) + 2 spares"),
    ("21", "Wire: hook-up wire 22 AWG solid, 6-colour set", "Adafruit 1311", 1, "Adafruit",
     "https://www.adafruit.com/product/1311", 15.95, EST, "Power, LEDs, ground. Skip if the lab has 22 AWG wire"),
    ("21.1", "Wire: female-female jumper wires, 40 x 6 in", "Adafruit 266", 1, "Adafruit",
     "https://www.adafruit.com/product/266", 3.95, EST, "Cut in half: female end on the module input pins"),
    ("21.2", "Wire: heat-shrink pack", "Adafruit 344", 1, "Adafruit",
     "https://www.adafruit.com/product/344", 4.95, LISTED, "Coax ends, LED legs, resistor joints"),
    # 22 -- cables
    ("22", "Cable: USB A to mini-B, data, 1 m", "Adafruit 260", 1, "Adafruit",
     "https://www.adafruit.com/product/260", 3.95, EST, "Nano to the PC / USB hub"),
    ("23", "Cable: power cord NEMA 5-15P to IEC C13, 6.56 ft", "Qualtek 312007-01", 1, DK,
     "https://www.digikey.com/en/products/result?keywords=Q102-ND", 7.14, CART, "For PS1. Skip if the lab has one"),
]

HEAD = ["Item", "Part name", "Part number", "Qty", "Supplier", "Web page",
        "Unit price (USD)", "Extended (USD)", "Price basis", "Notes"]


def rows():
    """Priced lines: item, name, pn, qty, supplier, url, unit, extended, basis, note."""
    for it, name, pn, q, sup, url, unit, basis, note in PARTS:
        if q is not None and unit is not None:
            yield [it, name, pn, q, sup, url, unit, round(q * unit, 2), basis, note]


def total():
    return round(sum(r[7] for r in rows()), 2)


def write_csv(path):
    total = 0.0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(HEAD)
        for it, name, pn, q, sup, url, unit, basis, note in PARTS:
            ext = round(q * unit, 2) if q is not None and unit is not None else ""
            if ext != "":
                total += ext
            w.writerow([it, name, pn, "" if q is None else q, sup, url,
                        "" if unit is None else f"{unit:.2f}", "" if ext == "" else f"{ext:.2f}", basis, note or ""])
        w.writerow(["", "TOTAL", "", "", "", "", "", f"{total:.2f}", "", BUDGET_NOTE])
    return total


# Per-supplier order files: one file per supplier with several lines, the single-line suppliers together.
SPLIT = [("Digi-Key", ["Digi-Key"]),
         ("Adafruit", ["Adafruit"]),
         ("Other suppliers", ["Amazon", "Mouser", "Hammond / distributor", "local hardware store"])]


def parts_for(suppliers):
    """Lines bought from these suppliers, with a group heading (8) kept when one of its sub-items is in."""
    out = []
    for p in PARTS:
        if p[4] in suppliers:
            head = p[0].split(".")[0]
            if "." in p[0] and not any(o[0] == head for o in out):
                # only an unpriced group heading (like 8, resistors); a priced line belongs to its own supplier
                out.extend(h for h in PARTS if h[0] == head and h[3] is None)
            out.append(p)
    return out


def write_xlsx(path, parts=PARTS, title="Parts list rev 5",
               subtotals=("Digi-Key", "Adafruit", "Amazon", "Mouser")):
    wb = Workbook()
    ws = wb.active
    ws.title = title
    ws.append(HEAD)
    for c in ws[1]:
        c.font = Font(name="Calibri", bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="2F3A4A")
        c.alignment = Alignment(vertical="center", wrap_text=True)
    for it, name, pn, q, sup, url, unit, basis, note in parts:
        r = ws.max_row + 1
        ws.append([it, name, pn or None, q, sup or None, url or None, unit,
                   f"=D{r}*G{r}" if q is not None and unit is not None else None, basis or None, note or None])
        if url:
            ws.cell(r, 6).hyperlink = url
            ws.cell(r, 6).font = Font(name="Calibri", color="0563C1", underline="single")
        if q is None:
            ws.cell(r, 2).font = Font(name="Calibri", bold=True)
    last = ws.max_row
    ws.append([None, "TOTAL", None, None, None, None, None, f"=SUM(H2:H{last})", None, BUDGET_NOTE])
    ws.cell(ws.max_row, 2).font = Font(name="Calibri", bold=True)
    ws.cell(ws.max_row, 8).font = Font(name="Calibri", bold=True)
    for sup in subtotals:
        ws.append([None, f"of which {sup}", None, None, None, None, None,
                   f'=SUMIF(E2:E{last},"{sup}",H2:H{last})', None, None])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.column in (7, 8):
                c.number_format = "$#,##0.00"
            if c.font is None or c.font.name != "Calibri":
                c.font = Font(name="Calibri")
            c.alignment = Alignment(vertical="top", wrap_text=c.column in (2, 10))
    for col, wdt in zip("ABCDEFGHIJ", (6, 52, 30, 6, 22, 60, 16, 14, 18, 50)):
        ws.column_dimensions[col].width = wdt
    ws.freeze_panes = "A2"
    wb.save(path)


if __name__ == "__main__":
    t = write_csv(os.path.join(HERE, "hds_parts_list.csv"))
    write_xlsx(os.path.join(HERE, "hds_parts_list.xlsx"))
    print(f"{len(PARTS)} lines, total ${t:.2f}")
    sub = os.path.join(HERE, "by_supplier")
    os.makedirs(sub, exist_ok=True)
    for name, sups in SPLIT:
        parts = parts_for(sups)
        fn = "hds_parts_" + name.replace(" ", "_").replace("-", "") + ".xlsx"
        write_xlsx(os.path.join(sub, fn), parts, name[:31], sups if len(sups) > 1 else ())
        tot = sum(p[3] * p[6] for p in parts if p[3] is not None and p[6] is not None)
        print(f"  by_supplier/{fn}: {sum(p[3] is not None for p in parts)} lines, ${tot:.2f}")
    missing = {p[4] for p in PARTS if p[3] is not None} - {x for _, s in SPLIT for x in s}
    assert not missing, f"suppliers not in any split file: {missing}"
