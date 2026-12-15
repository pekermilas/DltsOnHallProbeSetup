# HDS-4: Hall / DLTS / AUX / OPEN selector (replacement for the four manual A/B boxes)

Status: **design only, not built**. Revision 5 (2026-12-14): **four states per contact, BNC, StandardFirmata.**
- **Hardware:** three 8-channel Arduino relay modules (24 relays) and isolated BNC jacks, in a steel chassis.
- **Software:** the Arduino runs the stock StandardFirmata sketch; all the logic is in Python through pyfirmata2 (`hallDltsSelector_Control.py`).

This is the same build and the same code structure as the existing Hall switch box (`HallProbe_Software/switchBox.py`), so the two can be traced the same way. The driver is tested against a fake board (`tests/test_hall_dlts_selector.py`); nothing has run on hardware.

| Document | Contents |
|---|---|
| this README | What the box does and why it is built this way |
| [BuildGuide.md](BuildGuide.md) | Step-by-step build, wiring tables, test procedure, installation |
| [bom/](bom/) | Parts list (`hds_parts_list.xlsx`/`.csv`, per-supplier order files); edit `bom/makeBom.py`, never the generated files |
| `selector_signal_path.png`, `selector_control.png`, `selector_panels.png` | Diagrams; redraw with `python selector_schematic.py` (needs matplotlib) |

Earlier revisions are in the git history:
- **Rev 1:** reed relays with custom firmware.
- **Rev 2:** a CONNECT stage in front, so OPEN was the power-off state.
- **Rev 3:** SELECT-only, two paths (Hall/DLTS), triax jacks, one 8-channel module.
- **Rev 4:** three paths (Hall/DLTS/AUX), BNC, two modules. Decisions that still hold:
  - **AUX** is for the OCVD box (electrical OCVD first, photo-OCVD later) and any later method. Every contact gets it, so P3/P4 are ready for 4-contact methods.
  - **BNC, not triax.** Everything the box connects to is BNC, and no guard reaches the sample today.
  - **The shield is switched with the centre**, so an instrument that is not selected is fully disconnected and the instruments' grounds are not joined through the box. The BNC jacks are therefore isolated from the case.
  - **Lowest cost.**

Rev 5 change, decided by the owner on 2026-12-14:
- **A fourth state, OPEN: the contact is connected to nothing.** It is for troubleshooting a set-up: take the sample off every instrument from the PC, one contact or all four, without recabling.
- **How:** a third relay stage, K3, added after K2, on a third module (M3).
- **What stays:** no relay power still means Hall, as in rev 4. OPEN is a commanded state.
- **Cost:** about $54 more, about $443 in all.

## 1. Why

The Hall and DLTS setups share the whole bench except the measuring instrument:
- **Hall:** the Keithley 2450, through the Arduino switch box.
- **DLTS:** the MFIA.
- **AUX:** the OCVD box (designed next).

Today four manual "Data Transfer Switch" boxes pick the instrument for each stage contact (knob A = Hall, B = DLTS). See `docs/hardware_manual/HardwareManual.md` §A4 and §B1.

HDS-4 does the same job under software control, with a third path and an OPEN state:
- **The software can check the routing before a run.** A DLTS run can refuse to start while the sample is routed elsewhere.
- **A combined Hall + DLTS (+ OCVD) sequence can run unattended.** This is stage 3 of `docs/planning/hall_dlts_merge_feasibility.md`.
- **Troubleshooting.** OPEN disconnects a contact, or all four, from every instrument. For example:
  - check an instrument's open-circuit reading with the sample in place but disconnected;
  - find which contact carries a fault;
  - leave the sample floating while recabling the other side.

## 2. Circuit

### Signal path (one channel; built four times, P1–P4)

![HDS-4 signal path](selector_signal_path.png)

Each contact has three changeover relay pairs in cascade. A pair is two relays, one for the centre conductor (C) and one for the shield (S), driven together by one Arduino pin.

| Relay | Common | NC (released) | NO (energized) |
|---|---|---|---|
| K1Cn / K1Sn (module M1) | STAGE Pn centre / shield | HALL Pn | on to K2 common |
| K2Cn / K2Sn (module M2) | from K1 NO | DLTS Pn | on to K3 common |
| K3Cn / K3Sn (module M3) | from K2 NO | AUX Pn | nothing (left empty) |

| Position | K1 line | K2 line | K3 line | Stage contact goes to |
|---|---|---|---|---|
| **A = Hall** (also at boot and with no relay power) | LOW | LOW | LOW | HALL jack |
| **B = DLTS** | HIGH | LOW | LOW | DLTS jack |
| **C = AUX** | HIGH | HIGH | LOW | AUX jack |
| **D = OPEN** | HIGH | HIGH | HIGH | nothing |

- **A contact is never on two paths**, because each relay is a changeover contact, which breaks before it makes.
- **A contact goes straight from its old path to its new one, never through a third.** The energized relays of a contact are always K1, or K1–K2, or K1–K3, and the first released relay decides the path. So the driver:
  - energizes relays deepest first (they are still behind a released relay);
  - releases relays shallowest first;
  - waits 50 ms between stages.

  For example, Hall → OPEN sets K3, then K2, then K1. The contact leaves HALL and lands on nothing without touching DLTS or AUX. OPEN → Hall releases K1 first, so the contact is back on HALL at once.
- **OPEN is commanded, not fail-safe.** With no relay power, RELAY POWER off, the USB unplugged or at boot, every relay is released and every contact is on HALL. Rev 2 made OPEN the power-off state; the owner kept Hall as the default.
- **Shields and case.** All 16 BNC jacks are isolated from the case (Pomona 3778; it replaced the backordered Mueller BU-P3778). The case (steel chassis and lid) shields the relays and is earthed through its own lug. No signal centre and no shield touches the case. 0 V reaches the case through the DC jack, which is harmless: it is already earthed through the PC's USB.
- **In OPEN, the K3 NO terminals are left empty.** The contact's centre and shield both float, ending in the open K3 contacts.

### Control and power

![HDS-4 control wiring](selector_control.png)

- **Arduino Nano running StandardFirmata**, on a screw-terminal carrier. It has its own USB serial port, separate from the Hall switch box's Arduino.
- **Relay modules: three 8-channel 5 V modules (plus one spare) with a HIGH/LOW trigger jumper per channel (an S1–S8 jumper block), all set to H.**
  - StandardFirmata sets the digital pins to output LOW when it boots, and leaves A1–A4 as inputs. With the jumpers on H, both mean released = Hall.
  - A LOW-trigger module would put contacts on another path at every boot.
  - With the jumper on H, a floating input (Nano in its bootloader, cable off) also leaves the relay released.

| Nano pin | Module inputs | Line |
|---|---|---|
| D2, D3, D4, D5 | M1 IN1+IN2, IN3+IN4, IN5+IN6, IN7+IN8 | K1 of P1, P2, P3, P4 |
| D6, D7, D8, D9 | M2 IN1+IN2, IN3+IN4, IN5+IN6, IN7+IN8 | K2 of P1, P2, P3, P4 |
| A1, A2, A3, A4 | M3 IN1+IN2, IN3+IN4, IN5+IN6, IN7+IN8 | K3 of P1, P2, P3, P4 |
| D10, D11, D12, D13 | LEDs HALL (green), DLTS (blue), AUX (yellow), OPEN (red), 1 kΩ each | written by the driver |
| A0 | switched relay supply through a 10 kΩ / 10 kΩ divider | `relay_power()` |

- **A1–A4 as digital outputs.** StandardFirmata supports this. pyfirmata2's automatic set-up leaves those pins out, so the driver opens the board with an explicit 20-pin layout and switches A1–A4 to output on connect. D13 also lights the Nano's on-board LED; that is harmless.
- **Power:** all three modules run only from an external 5 V supply (Mean Well GST25A05, 4 A) through the front **RELAY POWER** switch. Twenty-four coils at about 72 mA each is about 1.7 A worst case (all four contacts OPEN). The Nano runs from USB.
- **RELAY POWER off releases every relay**, so every contact is on Hall whatever the software wrote. The driver reads A0 and reports this before confirming DLTS, AUX or OPEN.
- **Ground:** Nano GND, all three module DC−, the supply 0 V, R5 and the LED cathodes share 0 V. The case/earth lug is **never** joined to a signal centre or shield.

### Panels

![HDS-4 panels](selector_panels.png)

- **Front:** STAGE P1–P4, RELAY POWER and the four LEDs.
- **Rear:** HALL P1–P4, DLTS P1–P4, AUX P1–P4, the 5 V input and the USB cable grommet.

Hole positions are in BuildGuide.md §4. The floor is tight with three modules: dry-fit before drilling.

## 3. Leakage and capacitance

Arduino relay modules are not low-leakage parts. The existing Hall switch box uses them and works for the Hall measurements, so HDS-4 matches its performance. Steps to keep it there:
- **Physical separation.** Mount the modules on standoffs. Keep the signal wiring on the screw-terminal side of the modules and the control wiring on the input side. Use short coax runs to the relay terminals.
- **DLTS compensation.** Redo the MFIA open/short compensation with HDS-4 in the path.
- **Upgrade path.** If leakage ever limits the highest-resistance Hall samples, swap the modules for low-leakage relays wired the same way. Nothing in the software changes.

## 4. Python driver

`hallDltsSelector_Control.py` (repo root). Reference: `docs/reference/hallDltsSelector_Control.md`. It is laid out like `switchBox.py`:

| switchBox.py (Hall) | hallDltsSelector_Control.py (HDS-4) |
|---|---|
| `class SwitchBox` + singleton `switch_box` + module wrappers | `class HallDltsSelector` + singleton `selector` + module wrappers |
| `configurations(config)`: config 1–20 → contact of each Keithley terminal | `configurations(mode)`: `'hall'` / `'dlts'` / `'aux'` / `'open'` → position of each contact |
| `set_pins(P)` → `(pinsDict, pinMap)` | `set_pins(P)` → `(pinsDict, pinMap)` |
| `set_state(pinsDict)`: `arduino.digital[pin].write(level)` | `set_state(pinsDict, pinMap)`: the same, in the safe order, plus the four LEDs |
| `connect_arduino()` / `disconn_arduino()` with `pyfirmata2.Arduino(port)` | `connect_arduino(port)` / `disconn_arduino(to_hall=False)`, the same calls (`Arduino(port, layout=LAYOUT)`) |
| board in `hpc.switchBox`, flag `hpc.switchBoxOnOff` | board in `selector.board`, flag `selector.connected` (no app config imported, so every program can use it) |

Added for HDS-4:
- `set_mode(mode)`, `set_channel(contact, position)`, `get_state()`, `get_mode()`, `routing_table()`.
- `relay_power()`: from the A0 callback; `None` until the first sample.
- `require_mode(mode)`: for a run's setup check.

Firmata cannot read the outputs back, so the driver reports the positions it last wrote. That is the same trust the Hall software places in its switch box.

```python
import hallDltsSelector_Control as hdsC
hdsC.connect_arduino('COM8')      # all contacts written to Hall
hdsC.set_mode('dlts')             # all contacts to the MFIA
hdsC.set_mode('open')             # all contacts to nothing (troubleshooting)
hdsC.set_channel(2, 'dlts')       # only P2 back to the MFIA
hdsC.get_state()                  # {'P1': 'D', 'P2': 'B', 'P3': 'D', 'P4': 'D'}
print(hdsC.routing_table())
hdsC.disconn_arduino(to_hall=True)
```

Not yet wired into either GUI. Planned:
- a selector panel on the DLTS Input Parameters tab and the Hall Hardware Test tab, with an OPEN button per contact;
- `check_setup` refusing a run when the mode is wrong;
- the combined sequencer switching between Hall, DLTS and OCVD.

**Switch dry.** Change the routing only with the instrument outputs off: the Keithley output, the MFIA signal output and the OCVD source. This includes OPEN: disconnecting a biased contact is also hot switching.

## 5. Build and test

See [BuildGuide.md](BuildGuide.md).

## 6. Parts list

See [bom/hds_parts_list.xlsx](bom/hds_parts_list.xlsx) (or `.csv`), and the per-supplier order files in `bom/by_supplier/`. Check part numbers, stock and prices before ordering; most prices are estimates, marked in the "Price basis" column.
