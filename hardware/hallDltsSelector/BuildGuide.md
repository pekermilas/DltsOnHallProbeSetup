# HDS-4 rev 5: build guide

This guide takes the HDS-4 selector from a box of parts to a tested box installed on the Hall/DLTS bench. Read it once from start to end before you order or drill anything. Work through it in order. Do not skip the tests: each one catches a mistake while it is still cheap to fix.

What the box does, and why it is built this way: [README.md](README.md). Parts: [bom/hds_parts_list.xlsx](bom/hds_parts_list.xlsx). Diagrams: `selector_signal_path.png`, `selector_control.png`, `selector_panels.png`.

**Designators.** This guide uses the same names as the parts list and the diagrams:

| Name | Part |
|---|---|
| A1 | Arduino Nano, on its screw-terminal carrier |
| M1 | Relay module 1: the eight **K1** relays (HALL / on to K2) |
| M2 | Relay module 2: the eight **K2** relays (DLTS / on to K3) |
| M3 | Relay module 3: the eight **K3** relays (AUX / OPEN) |
| K1Cn, K1Sn | Centre and shield relay of contact n on M1 = M1 relays 2n−1 and 2n |
| K2Cn, K2Sn | Centre and shield relay of contact n on M2 = M2 relays 2n−1 and 2n |
| K3Cn, K3Sn | Centre and shield relay of contact n on M3 = M3 relays 2n−1 and 2n |
| J1–J4 | STAGE P1–P4 (front) |
| J5–J8 | HALL P1–P4 (rear) |
| J9–J12 | DLTS P1–P4 (rear) |
| J13–J16 | AUX P1–P4 (rear) |
| J17 | 5 V DC input jack (rear) |
| G1 | Grommet for the USB cable (rear) |
| SW1 | RELAY POWER switch (front) |
| LED1–LED4 | HALL (green), DLTS (blue), AUX (yellow), OPEN (red), front |
| R1–R3, R6 | LED resistors, 1 kΩ |
| R4, R5 | Power-sense divider, 10 kΩ + 10 kΩ |
| C1–C3 / C4–C6 | 470 µF / 100 nF across the DC+ and DC− of M1, M2, M3 |
| PS1 | 5 V 4 A desktop supply (Mean Well GST25A05) |

So for contact P2, for example: K1C2 is M1 relay 3, K1S2 is M1 relay 4, K2C2 is M2 relay 3, K2S2 is M2 relay 4, K3C2 is M3 relay 3, K3S2 is M3 relay 4.

**The four states of a contact:** A = Hall (all released, also with no power), B = DLTS (K1 energized), C = AUX (K1 and K2 energized), D = OPEN (K1, K2 and K3 energized; the contact goes to the empty K3 NO terminals, i.e. nowhere).

---

## 0. Before you start

### 0.1 Safety

- **The box is low voltage inside** (5 V). Mains only reaches the external supply PS1. Never open PS1.
- **Drilling steel:** wear safety glasses. Clamp the chassis; never hold it by hand on the drill press. Steel swarf is sharp.
- **Soldering:** ventilation, safety glasses, iron in its stand.
- **On the bench:** connect and disconnect HDS-4 only with the Keithley output off, the MFIA signal output off and the OCVD source off ("switch dry"). Stop any Hall or DLTS program first.

### 0.2 Tools

| Tool | For |
|---|---|
| Drill press (or a steady hand drill), 3 mm pilot bit, step drill bit up to at least 13 mm | Panel holes |
| Half-round file, deburring tool | Deburring holes |
| Centre punch, fine marker, steel ruler, square, calliper | Marking |
| Soldering iron (temperature controlled, ~350 °C), solder, flux | Jack terminals, LEDs, resistors |
| Wire stripper for RG-174 (or a sharp blade used carefully), side cutters | Coax |
| **Bootlace-ferrule crimper** | Every wire that goes into a screw terminal |
| Small flat screwdriver (2.5 mm) | Module and carrier screw terminals |
| Heat gun (or the side of the iron) | Heat-shrink |
| **Digital multimeter** with continuity beep and a 20 MΩ (or higher) resistance range | All tests |
| Label maker or printed labels | Panels and wire tags |
| Vacuum cleaner and a magnet | Removing swarf |
| A PC with the Arduino IDE and this repository (Python 3, `pip install pyfirmata2`) | Flashing and testing |

### 0.3 Time

About two working days: half a day for checking parts and bench tests, half a day for the metal work, one day for wiring and testing. Do not rush the wiring: 24 coax runs, 96 terminal ends.

### 0.4 Rules that make or break this build

1. **All 24 relay trigger jumpers on H.** If even one is on L, that relay energizes at every boot and puts a contact on the wrong instrument.
2. **The BNC jacks must be isolated from the case.** The shields are switched. A jack whose shell touches the case joins that shield to earth and to the other shields.
3. **No signal centre and no shield touches the case.** The case goes to earth through its own lug. (0 V reaches the case through the DC jack J17; that is fine, because 0 V is earthed through the PC's USB anyway.)
4. **One conductor per screw terminal, always with a ferrule.** Bare stranded wire (and coax braid) in a screw terminal works loose over time.
5. **Clean all swarf out before any wiring.** A steel chip across two relay terminals is a fault you will not find by looking.

---

## 1. Check the parts when they arrive

Check against `bom/hds_parts_list.xlsx`. Then:

1. **Relay modules (M1, M2, M3).** Each must have:
   - eight relays with three screw terminals each, marked NO, COM, NC (the order of the three terminals is on the silkscreen; write it down);
   - **one H/L trigger jumper per channel** (often marked S1–S8, with pins LOW / COM / HIGH);
   - a power input DC+ / DC− (or VCC / GND) and an input header IN1–IN8.

   If a module has no per-channel H/L jumper, or only a LOW-trigger option, **stop**: it cannot be used (rule 1). Return it and order the board in the parts list (UHUZZ, ASIN B0HDHJCD1J, 8 Channel). Four modules are ordered so that one dud does not stop the build; keep the fourth as a spare.
2. **Measure one module**: length, width, mounting-hole positions, which edge has the screw terminals and which has the input header. This board family is usually 141.5 × 50 mm with four 3.1 mm holes on a 136 × 44.5 mm pitch (the floor layout uses these numbers); go by your measurement. You need it for §4.4.
3. **BNC jacks (17, Pomona 3778, Digi-Key 501-1037-ND).** Take the spare one. Look up the panel hole size in its datasheet and use it in §4.2/§4.3 if it differs from 3/8 in. It has an insulating flange: the jack's shell must have no continuity to its mounting nut once fitted in a test hole (§4.3). Plug one of your existing bench BNC cables into it to check the fit.
4. **Nano and carrier.** Plug the Nano into the screw-terminal carrier and check that the pin labels on the carrier match the Nano (D2, D3 … A0, GND, 5V).
5. **Supply PS1.** Plug it in and measure its plug: centre pin +5 V, sleeve 0 V. Unplug it.

---

## 2. Bench-test the relay modules (before any drilling)

The aim: know that all 24 relays work, that H means "IN high = energized", and which terminal is NC.

For each module:

1. Set **all eight trigger jumpers to H**. Check twice, channel by channel.
2. Connect PS1 to the module's DC+ / DC− with two short test leads (or a spare DC jack with leads). The power LED lights. **No relay clicks.** If any relay clicks now, its jumper is on L: power off and fix it.
3. With the multimeter on continuity, on relay 1: COM–NC beeps, COM–NO is open.
4. Take a jumper wire from DC+ and touch it to IN1. Relay 1 clicks and its channel LED lights. Now COM–NO beeps and COM–NC is open. Remove the jumper: it clicks back.
5. Repeat step 4 for IN2 … IN8.
6. Leave IN1 unconnected (floating) and power-cycle the module: relay 1 must stay released.
7. Unplug PS1.

Write the result on a label and stick it on the module: "M1, all H, tested <date>". Do the same for M2 and M3.

---

## 3. Flash and bench-test the Nano

1. Install the Arduino IDE on the PC. Connect the Nano by USB.
2. **Tools → Board → Arduino Nano. Tools → Processor → ATmega328P** (for a clone that fails to upload, choose **ATmega328P (Old Bootloader)**). **Tools → Port →** the new COM port. Note this COM number; you will need it later (Windows Device Manager → Ports also shows it).
3. **File → Examples → Firmata → StandardFirmata.** Upload. The IDE reports "Done uploading".
4. Close the Arduino IDE (it holds the COM port).
5. Quick check with one LED: put LED1 with its 1 kΩ resistor in series between carrier terminal D10 and GND (anode to the resistor side, towards D10). In a Python console in the repository folder:

   ```python
   import hallDltsSelector_Control as hdsC
   hdsC.connect_arduino('COM8')      # your COM port
   ```

   LED1 lights (Hall). Then:

   ```python
   hdsC.set_mode('dlts')             # LED1 goes off
   hdsC.set_mode('hall')             # LED1 on again
   hdsC.disconn_arduino()
   ```

   Remove the test LED.

---

## 4. Metal work

The chassis (Hammond 1441-24) is a steel tray: a solid deck and four walls, open on one side. **Use the solid deck as the floor** and the separate bottom plate (Hammond 1431-22, the 12 × 8 in plate for 1441-series chassis) as the lid. "Front" is the long wall that will face the stage; "rear" is the opposite long wall.

### 4.1 Before marking

- Mark FRONT and REAR inside the chassis with the marker.
- Measure your chassis. If the walls have a lip or flange along the open edge, or the lid's screws come down inside the walls, keep every hole at least 12 mm away from them. Adjust the heights in the table below if needed and note your changes.
- Place the panel parts (a jack, the switch, the DC jack) loosely against the inside of the walls at their positions and check that nothing collides inside: a jack body sticks about 20 mm into the box.

### 4.2 Hole table

Positions are measured **from the left end of each wall, as seen from outside that wall**, and **heights above the outer floor surface**. The same numbers are drawn in `selector_panels.png`.

| Part | Label | Wall | From left, seen from outside (mm) | Height above floor (mm) | Hole |
|---|---|---|---|---|---|
| J1 | STAGE P1 | front | 60 | 48 | 3/8 in (9.5 mm) round |
| J2 | STAGE P2 | front | 90 | 48 | 3/8 in (9.5 mm) round |
| J3 | STAGE P3 | front | 120 | 48 | 3/8 in (9.5 mm) round |
| J4 | STAGE P4 | front | 150 | 48 | 3/8 in (9.5 mm) round |
| SW1 | RELAY POWER | front | 250 | 48 | 1/4 in (6.35 mm) round |
| LED1 | HALL | front | 190 | 22 | per SSH-LXH501 datasheet |
| LED2 | DLTS | front | 215 | 22 | per SSH-LXH501 datasheet |
| LED3 | AUX | front | 240 | 22 | per SSH-LXH501 datasheet |
| LED4 | OPEN | front | 265 | 22 | per SSH-LXH501 datasheet |
| J5 | HALL P1 | rear | 190 | 52 | 3/8 in (9.5 mm) round |
| J6 | HALL P2 | rear | 215 | 52 | 3/8 in (9.5 mm) round |
| J7 | HALL P3 | rear | 240 | 52 | 3/8 in (9.5 mm) round |
| J8 | HALL P4 | rear | 265 | 52 | 3/8 in (9.5 mm) round |
| J9 | DLTS P1 | rear | 60 | 52 | 3/8 in (9.5 mm) round |
| J10 | DLTS P2 | rear | 85 | 52 | 3/8 in (9.5 mm) round |
| J11 | DLTS P3 | rear | 110 | 52 | 3/8 in (9.5 mm) round |
| J12 | DLTS P4 | rear | 135 | 52 | 3/8 in (9.5 mm) round |
| J13 | AUX P1 | rear | 60 | 24 | 3/8 in (9.5 mm) round |
| J14 | AUX P2 | rear | 85 | 24 | 3/8 in (9.5 mm) round |
| J15 | AUX P3 | rear | 110 | 24 | 3/8 in (9.5 mm) round |
| J16 | AUX P4 | rear | 135 | 24 | 3/8 in (9.5 mm) round |
| J17 | 5 V IN | rear | 265 | 24 | 5/16 in (8 mm) round |
| G1 | USB | rear | 215 | 24 | 1/2 in (12.7 mm) round |

From outside the rear wall the DLTS and AUX jacks are on the left and the HALL jacks on the right; inside, the DLTS/AUX group sits over M2. That is intended.

### 4.3 Drilling the panel holes

1. Mark every centre with the ruler and square, then centre-punch it.
2. **Test hole first.** On a piece of scrap sheet of similar thickness, drill one 3/8 in (9.5 mm) round hole and fit the spare Pomona 3778 with its insulating parts as supplied. Tighten the nut. Check with the multimeter: jack shell to the sheet must be **open**. If it is not, the hole is too big or a washer is missing; fix that before drilling the box.
3. For each BNC hole: 3 mm pilot, then the step drill up to exactly 3/8 in (9.5 mm). Do not oversize: the insulating flange must sit on metal all round.
4. Drill SW1 1/4 in (6.35 mm), J17 5/16 in (8 mm), G1 1/2 in (12.7 mm), and the LED clip holes to the SSH-LXH501 datasheet size (drill one in scrap first and test the clip).
5. Deburr every hole on both sides.
6. Mark the label strip above each group on the outside: "STAGE P1 … P4", "RELAY POWER", "HALL / DLTS / AUX / OPEN" (front); "DLTS P1 … P4", "AUX P1 … P4", "HALL P1 … P4", "5 V", "USB" (rear).

### 4.4 Floor: dry-fit and drill

1. Put M1, M2, M3 and the Nano carrier on the floor on their standoffs, roughly as in the floor view of `selector_panels.png`:
   - M1 at the front-left, behind the STAGE jacks;
   - M2 at the front-right, behind the LEDs and RELAY POWER;
   - M3 behind M2, in front of the DLTS/AUX jacks;
   - the Nano carrier at the rear-left, near the USB grommet and the 5 V jack.
2. **Three modules make the floor tight.** The side walls carry nothing, so the modules may come within about 8 mm of a side wall. Towards the front and rear walls, keep clear of the jack bodies (about 20 mm deep) and leave room for the coax bends. If your modules are bigger than 141.5 × 50 mm and do not fit, mount M3 on longer standoffs above the Nano carrier instead of on the floor, and note it in the build record.
3. Turn each module so that its screw terminals face the next stage of the chain (M1's towards M2, M2's towards M3, M3's towards the rear jacks) and its input header faces the Nano. The coax then stays on the terminal side and the control wires on the header side; where they must meet, they cross at right angles. Leave at least 15 mm under the lid above the tallest part.
4. Mark the standoff holes through the module mounting holes. Mark one more hole for the **earth lug**, near the rear wall, away from everything else.
5. Drill (3.2 mm for M3; 4.2 mm for the M4 earth screw). Deburr.

### 4.5 Clean

Vacuum the chassis, then wipe every surface with a magnet wrapped in a paper towel. Look into every corner. Repeat until no chip comes off. **No wiring before this is done** (rule 5).

### 4.6 Earth lug

At the earth hole, scrape the paint off both sides down to bare metal (about 10 mm round). Fit the M4 screw from outside, then inside: star washer, ring lug with the green/yellow earth wire, nut. Tighten. Check with the multimeter: lug to bare metal anywhere on the chassis < 1 Ω.

**TBD (owner):** where the earth wire connects on the bench (the instruments' common earth point). Do not guess; ask.

---

## 5. Mount the panel parts

1. **BNC jacks J1–J16.** Each through its hole from the outside with its insulating flange seated, then the lock washer and nut inside. Tighten firmly with a spanner while holding the jack. Turn all solder cups the same way.
2. **Check every jack right away:** multimeter on the highest resistance range, one probe on the jack shell, the other on bare chassis metal (the earth lug): **open (over range)**. Then the centre pin to the chassis: open. A jack that shows continuity is not isolated: remove it and find out why before going on.
3. **SW1** on the front. The lever connects the middle lug to the outer lug on the **opposite** side: choose the outer lug so that lever-down is OFF, and label OFF/ON.
4. **LED clips** and LED1 (green, HALL), LED2 (blue, DLTS), LED3 (yellow, AUX), LED4 (red, OPEN). The longer leg is the anode.
5. **J17** on the rear (5/16 in hole, nut inside). Its sleeve (0 V) now touches the case; that is expected (rule 3).
6. **G1** grommet.
7. **Standoffs** on the floor; mount M1, M2, M3 and the Nano carrier. Not tight yet.

---

## 6. Power and control wiring

Use 22 AWG hook-up wire; red for +5 V, black for 0 V, other colours for signals. Ferrule every end that goes into a screw terminal or a Wago lever connector (twin ferrule where two wires share one module input terminal).

### 6.1 Power

| From | To | Wire |
|---|---|---|
| J17 centre (+5 V) | SW1 middle (common) lug | red |
| SW1 one outer lug | Wago "+5V_SW" | red (the other outer lug stays empty) |
| Wago "+5V_SW" | M1 DC+, M2 DC+, M3 DC+ | red, one wire each |
| Wago "+5V_SW" | R4 (10 kΩ) → carrier A0 | red to R4; R4 lead into A0 (twin ferrule with R5) |
| J17 sleeve (0 V) | Wago "0V" (two 5-way connectors linked by a short black wire: the 0 V bus has seven wires) | black |
| Wago "0V" | M1 DC−, M2 DC−, M3 DC−, carrier GND | black, one wire each |
| carrier A0 | R5 (10 kΩ) → carrier GND | R5 lead into A0 (twin ferrule with R4), other lead into a free GND terminal |
| M1 DC+ / DC− | C1 (470 µF, + to DC+) and C4 (100 nF) | short leads, twin ferrules with the supply wire |
| M2 DC+ / DC− | C2 (470 µF) and C5 (100 nF) | the same |
| M3 DC+ / DC− | C3 (470 µF) and C6 (100 nF) | the same |

**Polarity of C1–C3:** the stripe on an electrolytic capacitor marks the **negative** lead; it goes to DC−.

Do **not** connect the module's DC+ to the Nano's 5V pin. The modules take power only through SW1; the Nano takes power only from USB.

### 6.2 Control

Cut female–female jumpers in half: the female end goes on the module input pin, the cut end (stripped, ferruled) into the carrier terminal. Each Nano pin drives **two** module inputs (centre and shield relay of one pair), so two wires go into one carrier terminal with a twin ferrule.

| Carrier terminal | Module | Inputs |
|---|---|---|
| D2 | M1 | IN1 + IN2 (K1C1, K1S1) |
| D3 | M1 | IN3 + IN4 (K1C2, K1S2) |
| D4 | M1 | IN5 + IN6 (K1C3, K1S3) |
| D5 | M1 | IN7 + IN8 (K1C4, K1S4) |
| D6 | M2 | IN1 + IN2 (K2C1, K2S1) |
| D7 | M2 | IN3 + IN4 (K2C2, K2S2) |
| D8 | M2 | IN5 + IN6 (K2C3, K2S3) |
| D9 | M2 | IN7 + IN8 (K2C4, K2S4) |
| A1 | M3 | IN1 + IN2 (K3C1, K3S1) |
| A2 | M3 | IN3 + IN4 (K3C2, K3S2) |
| A3 | M3 | IN5 + IN6 (K3C3, K3S3) |
| A4 | M3 | IN7 + IN8 (K3C4, K3S4) |

A1–A4 are the analog pins, used here as digital outputs (the driver switches them to output when it connects). A0 stays the power-sense input; do not swap A0 and A1.

If a module's input header also has its own VCC/GND pins (some boards do), leave VCC unconnected and connect its GND to the 0 V bus only if the module's instructions require it; the DC− connection of §6.1 is normally the input reference.

### 6.3 LEDs

Solder each resistor R1–R3 and R6 to its LED's anode leg; insulate with heat-shrink. Then:

| Carrier terminal | Through | To |
|---|---|---|
| D10 | R1 1 kΩ | LED1 (green, HALL) anode |
| D11 | R2 1 kΩ | LED2 (blue, DLTS) anode |
| D12 | R3 1 kΩ | LED3 (yellow, AUX) anode |
| D13 | R6 1 kΩ | LED4 (red, OPEN) anode (D13 also lights the Nano's own LED) |
| GND (Wago 0V) | | all four cathodes |

### 6.4 USB

Run the USB cable through G1 and plug it into the Nano. Leave enough slack inside that the Nano is not pulled; tie the cable to a standoff.

### 6.5 Check before signal wiring

Multimeter, PS1 unplugged:
- J17 centre to J17 sleeve, with SW1 ON: about 20 kΩ (the R4 + R5 divider) in parallel with the modules — anything above a few hundred ohms is fine; **0 Ω is a short**.
- +5V_SW to the chassis: open (0 V to the chassis reads 0 Ω through J17; that is expected).

Then plug PS1 in, SW1 ON: all three module power LEDs light, **no relay clicks**, the voltage at A0 to GND is about 2.5 V. SW1 OFF: module LEDs off. Unplug PS1.

---

## 7. Signal wiring (24 coax runs)

Each run is one piece of RG-174. The **centre conductor** carries the signal; the **braid** carries the shield. Inside the box, centre and braid of a run always go to the same position on the "C" relay and the "S" relay of a pair.

### 7.1 Preparing one run

1. Measure the route with a piece of string; cut the coax to that length **plus 5 cm**.
2. Tag both ends with the run name (S1, H1, …) before stripping.
3. **Relay end:** strip 30 mm of jacket. Comb the braid out, twist it into a pigtail, put a 20 mm piece of heat-shrink over the braid pigtail. Strip 6 mm of the centre insulation. Crimp a ferrule on the centre and one on the braid pigtail. Shrink a larger piece of heat-shrink over the jacket end so no braid strands escape.
4. **Jack end:** strip 15 mm of jacket, make a short braid pigtail, strip 4 mm of centre. Solder the centre into the jack's centre cup and the braid to the jack's ground tab. Heat-shrink over the joint.
5. Tug test every end.

### 7.2 Run table (repeat for n = 1, 2, 3, 4)

Relay numbers on each module: centre relay = **2n−1**, shield relay = **2n**.

| Run | End 1: centre / braid | End 2: centre / braid |
|---|---|---|
| **Sn** | Jn (STAGE Pn): centre pin / ground tab | M1 relay 2n−1 **COM** / M1 relay 2n **COM** |
| **Hn** | M1 relay 2n−1 **NC** / M1 relay 2n **NC** | J(n+4) (HALL Pn): centre pin / ground tab |
| **Ln** | M1 relay 2n−1 **NO** / M1 relay 2n **NO** | M2 relay 2n−1 **COM** / M2 relay 2n **COM** |
| **Dn** | M2 relay 2n−1 **NC** / M2 relay 2n **NC** | J(n+8) (DLTS Pn): centre pin / ground tab |
| **Tn** | M2 relay 2n−1 **NO** / M2 relay 2n **NO** | M3 relay 2n−1 **COM** / M3 relay 2n **COM** |
| **Xn** | M3 relay 2n−1 **NC** / M3 relay 2n **NC** | J(n+12) (AUX Pn): centre pin / ground tab |
| (OPEN) | M3 relay 2n−1 **NO** / M3 relay 2n **NO** | **nothing**: leave both terminals empty |

Written out for P1 (n = 1): S1 = J1 → M1 relays 1 (centre) and 2 (braid), COM; H1 = M1 relays 1/2 NC → J5; L1 = M1 relays 1/2 NO → M2 relays 1/2 COM; D1 = M2 relays 1/2 NC → J9; T1 = M2 relays 1/2 NO → M3 relays 1/2 COM; X1 = M3 relays 1/2 NC → J13; M3 relays 1/2 NO stay empty.

Order of work: all four **S** runs, then **H**, **L**, **D**, **T**, **X**. After each group, tick it off on a printed copy of this table.

**Every used relay terminal gets exactly one ferrule.** When you finish, 64 of the 72 relay terminals (24 relays × 3) are used. The eight **NO terminals of M3 stay empty**: they are the OPEN position. Screw them down closed so nothing can be pushed in later, and mark them "OPEN — leave empty".

### 7.3 Dressing

- Lay the coax flat on the floor on the terminal side of each module; tie it with cable ties to the standoffs, not to the modules.
- Keep the coax away from the input headers and the control wires; where they must cross, cross at a right angle.
- No coax over the top of a relay (they get warm).

Tighten all module standoff screws now.

---

## 8. Tests with the box open

Print this section and tick each line.

### 8.1 Unpowered (PS1 unplugged, USB unplugged)

Every relay is released, so every contact must be on HALL. For each n = 1–4, with the multimeter:

| Test | Expected |
|---|---|
| Jn centre → J(n+4) centre | < 1 Ω |
| Jn shell → J(n+4) shell | < 1 Ω |
| Jn centre → J(n+8) centre, J(n+12) centre | open |
| Jn shell → J(n+8) shell, J(n+12) shell | open |
| Jn centre → Jn shell | open |
| Jn centre → J(m) centre, any other contact m | open |
| Jn shell → chassis, Jn centre → chassis | open (highest range) |
| Jn shell → 0 V (Wago), Jn centre → 0 V | open (0 V is on the case through J17, so this is the same check as the line above) |

### 8.2 Powered, driven from Python

Plug in PS1, SW1 ON, USB to the PC. **Nothing should click when the USB is plugged in** (the Nano boots with every pin LOW). Then:

```python
import hallDltsSelector_Control as hdsC
hdsC.connect_arduino('COM8')      # your COM port; no click, LED1 (HALL) on
print(hdsC.relay_power())         # True (after about 0.1 s)
```

Check each state for every contact n (the same table as §8.1, with the path that should be closed):

| Command | Clicks | LED | Jn → HALL J(n+4) | Jn → DLTS J(n+8) | Jn → AUX J(n+12) |
|---|---|---|---|---|---|
| `hdsC.set_mode('dlts')` | M1 (8 relays) | DLTS | open | **< 1 Ω** (centre and shell) | open |
| `hdsC.set_mode('aux')` | M2 (8 relays) | AUX | open | open | **< 1 Ω** |
| `hdsC.set_mode('open')` | M3 (8 relays) | OPEN | open | open | open, and Jn centre → Jn shell open |
| `hdsC.set_mode('hall')` | M1, then M2 and M3 | HALL | **< 1 Ω** | open | open |

Then one contact at a time (this finds swapped runs):

```python
hdsC.set_channel(1, 'B'); print(hdsC.routing_table())   # only P1 to DLTS
hdsC.set_channel(1, 'C')                                # only P1 to AUX
hdsC.set_channel(1, 'D')                                # only P1 to nothing (OPEN)
hdsC.set_channel(1, 'A')                                # P1 back to Hall
```

Repeat for contacts 2, 3, 4. Each time, only that contact's relays may click, and only that contact's path may change.

**RELAY POWER test:** `hdsC.set_mode('open')`, then switch SW1 OFF: every relay drops, every contact is on HALL (check one), and `hdsC.relay_power()` becomes `False`. `hdsC.require_mode('open')` now reports the RELAY POWER switch. (OPEN is a commanded state, not a fail-safe one: without relay power the box is on HALL.) **Careful:** when SW1 goes back ON, the relays return at once to the last state the software wrote, because the Nano pins are still set. So check that the instrument outputs are off before you switch RELAY POWER back on. Finish with:

```python
hdsC.set_mode('hall')
hdsC.disconn_arduino()
```

**USB unplug test:** with the box in AUX mode, unplug the USB. The Nano loses power and its pins float: every relay must release (contacts on HALL).

### 8.3 Leakage

In DLTS mode with the HALL jacks open, measure from each HALL jack centre to its shell, to the case and to the other channels with the Keithley 2450 on a low current range (for example 10 V applied, 10 nA range). Do the same for the DLTS jacks in HALL mode. In OPEN mode, measure from each STAGE jack centre to its shell and to the case: that is the leakage the sample sees when it is "disconnected" by the box. Compare with the same measurement on the old switch box (it uses the same kind of relays). Write the numbers in the build record (§11).

---

## 9. Close the box

1. Check once more that no loose strand, ferrule or chip is inside (shake the box gently, listen, look).
2. Fit the lid (bottom plate). Check lid to chassis continuity (< 1 Ω): paint can insulate the lid; if so, scrape under one lid screw and use a star washer.
3. Stick on the rubber feet.
4. Label the lid: "HDS-4 rev 5 — StandardFirmata — COM__ — built <date> by <name>".
5. Repeat the §8.2 mode table once with the lid on.

---

## 10. Install on the bench

**Switch dry:** Keithley output off, MFIA signal output off, OCVD source off, Hall and DLTS programs closed.

1. Remove the four manual A/B boxes. Keep their cables.
2. Connect, using the existing cables (hardware manual §B3):

   | Old cable (manual §B3) | Was on | Now on HDS-4 |
   |---|---|---|
   | 9–12 (to stage P1–P4) | selector P1–P4, I/O | **STAGE P1–P4** (J1–J4, front) |
   | 5–8 (from switch box P1–P4) | selector P1–P4, A | **HALL P1–P4** (J5–J8) |
   | 13 (MFIA HCUR) | selector P1, B | **DLTS P1** (J9) |
   | 14 (MFIA LCUR) | selector P2, B | **DLTS P2** (J10) |
   | 15 (MFIA LPOT) | selector P3, B | **DLTS P3** (J11) |
   | – | – | DLTS P4 (J12), AUX P1–P4 (J13–J16): free until the OCVD box is built |

3. PS1 to J17; USB to the hub. Earth wire to the bench earth point (§4.6, TBD).
4. SW1 ON. In Python: `connect_arduino(<port>)` → Hall. Note the COM port in hardware manual §B4.
5. **Redo the MFIA open/short compensation** in DLTS mode (the DLTS path is now longer).
6. Repeat one known Hall measurement and one known DLTS measurement and compare with results taken through the old boxes. Write the comparison in the build record.

---

## 11. Build record

Fill in and keep with the repository (for example as `hardware/hallDltsSelector/build_record.md`).

| Item | Value |
|---|---|
| Built by / date | |
| Relay module make, all three all-H checked | |
| Nano COM port | |
| §8.1 unpowered matrix | pass / notes |
| §8.2 powered states (Hall, DLTS, AUX, OPEN), single channels, RELAY POWER, USB unplug | pass / notes |
| §8.3 leakage, STAGE jacks (OPEN mode), worst case | |
| §8.3 leakage, HALL jacks (DLTS mode), worst case | |
| §8.3 leakage, DLTS jacks (HALL mode), worst case | |
| Old switch box, same measurement | |
| MFIA open/short redone (date) | |
| Hall check sample: old boxes vs HDS-4 | |
| DLTS check sample: old boxes vs HDS-4 | |

---

## 12. Troubleshooting

| Symptom | Likely cause | Check |
|---|---|---|
| A relay clicks at power-up or when USB is plugged in | Its trigger jumper is on L | §2 step 1 |
| A contact stays on HALL in DLTS/AUX mode | Input wire off, or the jumper on L, or SW1 off | Module channel LED; `relay_power()`; §6.2 table |
| A contact goes to DLTS when AUX is asked (or the reverse) | D and T runs swapped, or NC/NO swapped at M2 | §7.2 table; terminal order noted in §1 |
| A contact reaches the AUX jack in OPEN (or nothing in AUX) | X run on M3 NO instead of NC, or NC/NO swapped at M3 | §7.2 table: X goes to NC, NO stays empty |
| AUX and OPEN never happen (contacts stop at DLTS), all relays on M3 stay off | A1–A4 not set as outputs: pyfirmata2 opened without the driver's layout, or the M3 wires on A0/A5 | Connect with `hdsC.connect_arduino()`, not a bare `pyfirmata2.Arduino()`; §6.2 table |
| Two contacts move together | Two runs swapped between contacts, or two inputs on the wrong Nano pin | §8.2 single-channel test; §6.2 table |
| Shell of a jack has continuity to the case | Jack not isolated, or insulating washer missing/cracked | §5 step 2 |
| `relay_power()` stays `None` | A0 reporting not started (old pyfirmata2), or the board not answering | Reconnect; check the COM port |
| `relay_power()` is `False` with SW1 on | R4/R5 not connected, or PS1 not plugged in | A0 voltage should be about 2.5 V |
| "could not open port" | Arduino IDE or another program holds the COM port | Close it |
| Hall results noisier than with the old boxes | A shield pair crossed, or the earth wire missing | §8.1; §4.6 |
| DLTS capacitance offset | Compensation not redone | §10 step 5 |
