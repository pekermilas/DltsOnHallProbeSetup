# HDS-4: Hall / DLTS / AUX selector (replacement for the four manual A/B boxes)

Status: **design only, not built**. Revision 4 (2026-12-03): **three paths per contact, BNC, StandardFirmata.**
- **Hardware:** two 8-channel Arduino relay modules (16 relays) and isolated BNC jacks, in a steel chassis.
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
- **Rev 2:** an extra CONNECT stage for an OPEN state.
- **Rev 3:** SELECT-only, two paths (Hall/DLTS), triax jacks, one 8-channel module.

Rev 4 changes, decided by the owner on 2026-12-03:
- **A third path, AUX**, for the OCVD box (electrical OCVD first, photo-OCVD later) and any later method. Every contact gets it, so P3/P4 are ready for 4-contact methods.
- **BNC instead of triax.** Everything the box connects to is BNC: the stage feedthroughs, the cables that now go to the A/B boxes, the MFIA, the OCVD box. No guard reaches the sample today, so triax would add only cost (adapters at both ends). Guarding for very high-resistance samples would need a guarded stage first; that is a separate future upgrade.
- **The shield is switched with the centre**, so each instrument (Keithley, MFIA, OCVD box) is fully disconnected when it is not selected, and their grounds are not joined through the box. The BNC jacks are therefore isolated from the case.
- **Lowest cost.** About $390 before shipping, with every part priced and linked (the triax version was about $1,070).

## 1. Why

The Hall and DLTS setups share the whole bench except the measuring instrument:
- **Hall:** the Keithley 2450, through the Arduino switch box.
- **DLTS:** the MFIA.
- **AUX (new):** the OCVD box (designed next).

Today four manual "Data Transfer Switch" boxes pick the instrument for each stage contact (knob A = Hall, B = DLTS). See `docs/hardware_manual/HardwareManual.md` §A4 and §B1.

HDS-4 does the same job under software control, with a third path:
- **The software can check the routing before a run.** A DLTS run can refuse to start while the sample is routed elsewhere.
- **A combined Hall + DLTS (+ OCVD) sequence can run unattended.** This is stage 3 of `docs/planning/hall_dlts_merge_feasibility.md`.

## 2. Circuit

### Signal path (one channel; built four times, P1–P4)

![HDS-4 signal path](selector_signal_path.png)

Each contact has two changeover relay pairs in cascade. A pair is two relays, one for the centre conductor (C) and one for the shield (S), driven together by one Arduino pin.

| Relay | Common | NC (released) | NO (energized) |
|---|---|---|---|
| K1Cn / K1Sn (module M1) | STAGE Pn centre / shield | HALL Pn | on to K2 common |
| K2Cn / K2Sn (module M2) | from K1 NO | DLTS Pn | AUX Pn |

| Position | K1 line | K2 line | Stage contact goes to |
|---|---|---|---|
| **A = Hall** (also at boot and with no relay power) | LOW | LOW | HALL jack |
| **B = DLTS** | HIGH | LOW | DLTS jack |
| **C = AUX** | HIGH | HIGH | AUX jack |

- **A contact is never on two paths**, because each relay is a changeover contact, which breaks before it makes.
- **Moving between Hall and AUX never passes through DLTS.** The driver sets K2 before K1 when leaving Hall and releases K1 before K2 when returning to Hall, with 50 ms between the steps.
- **Shields and case.** All 16 BNC jacks are isolated from the case (Mueller BU-P3778). The case (steel chassis and lid) shields the relays and is earthed through its own lug. No signal centre and no shield touches the case. 0 V reaches the case through the DC jack, which is harmless: it is already earthed through the PC's USB.

### Control and power

![HDS-4 control wiring](selector_control.png)

- **Arduino Nano running StandardFirmata**, on a screw-terminal carrier. It has its own USB serial port, separate from the Hall switch box's Arduino.
- **Relay modules: two 8-channel 5 V modules (plus one spare) with a HIGH/LOW trigger jumper per channel (an S1–S8 jumper block), all set to H.** StandardFirmata sets every pin to output LOW when it boots, and LOW must mean released = Hall. A LOW-trigger module would put contacts on DLTS or AUX at every boot. With the jumper on H, a floating input (Nano in its bootloader, cable off) also leaves the relay released.

| Nano pin | Module inputs | Line |
|---|---|---|
| D2, D3, D4, D5 | M1 IN1+IN2, IN3+IN4, IN5+IN6, IN7+IN8 | K1 of P1, P2, P3, P4 |
| D6, D7, D8, D9 | M2 IN1+IN2, IN3+IN4, IN5+IN6, IN7+IN8 | K2 of P1, P2, P3, P4 |
| D10, D11, D12 | LEDs HALL (green), DLTS (blue), AUX (yellow), 1 kΩ each | written by the driver |
| A0 | switched relay supply through a 10 kΩ / 10 kΩ divider | `relay_power()` |

- **Power:** both modules run only from an external 5 V supply (Mean Well GST25A05, 4 A) through the front **RELAY POWER** switch. Sixteen coils at about 72 mA each is about 1.2 A worst case. The Nano runs from USB.
- **RELAY POWER off releases every relay**, so every contact is on Hall whatever the software wrote. The driver reads A0 and reports this before confirming DLTS or AUX.
- **Ground:** Nano GND, both module DC−, the supply 0 V, R5 and the LED cathodes share 0 V. The case/earth lug is **never** joined to a signal centre or shield.

### Panels

![HDS-4 panels](selector_panels.png)

Front: STAGE P1–P4, RELAY POWER, the three LEDs. Rear: HALL P1–P4, DLTS P1–P4, AUX P1–P4, the 5 V input and the USB cable grommet. Hole positions are in BuildGuide.md §4.

## 3. Leakage and capacitance

Arduino relay modules are not low-leakage parts. The existing Hall switch box uses them and works for the Hall measurements, so HDS-4 matches its performance. Steps to keep it there:
- **Physical separation.** Mount the modules on standoffs. Keep the signal wiring on the screw-terminal side of the modules and the control wiring on the input side. Short coax runs to the relay terminals.
- **DLTS compensation.** Redo the MFIA open/short compensation with HDS-4 in the path.
- **Upgrade path.** If leakage ever limits the highest-resistance Hall samples, swap the modules for low-leakage relays wired the same way. Nothing in the software changes.

## 4. Python driver

`hallDltsSelector_Control.py` (repo root). Reference: `docs/reference/hallDltsSelector_Control.md`. It is laid out like `switchBox.py`:

| switchBox.py (Hall) | hallDltsSelector_Control.py (HDS-4) |
|---|---|
| `class SwitchBox` + singleton `switch_box` + module wrappers | `class HallDltsSelector` + singleton `selector` + module wrappers |
| `configurations(config)`: config 1–20 → contact of each Keithley terminal | `configurations(mode)`: `'hall'` / `'dlts'` / `'aux'` → position of each contact |
| `set_pins(P)` → `(pinsDict, pinMap)` | `set_pins(P)` → `(pinsDict, pinMap)` |
| `set_state(pinsDict)`: `arduino.digital[pin].write(level)` | `set_state(pinsDict, pinMap)`: the same, in the safe order, plus the three LEDs |
| `connect_arduino()` / `disconn_arduino()` with `pyfirmata2.Arduino(port)` | `connect_arduino(port)` / `disconn_arduino(to_hall=False)`, the same calls |
| board in `hpc.switchBox`, flag `hpc.switchBoxOnOff` | board in `selector.board`, flag `selector.connected` (no app config imported, so both programs can use it) |

Added for HDS-4: `set_mode(mode)`, `set_channel(contact, position)`, `get_state()`, `get_mode()`, `routing_table()`, `relay_power()` (from the A0 callback; `None` until the first sample) and `require_mode(mode)` for a run's setup check.

Firmata cannot read the outputs back, so the driver reports the positions it last wrote. That is the same trust the Hall software places in its switch box.

```python
import hallDltsSelector_Control as hdsC
hdsC.connect_arduino('COM8')      # all contacts written to Hall
hdsC.set_mode('dlts')             # all contacts to the MFIA
hdsC.set_mode('aux')              # all contacts to the AUX jacks (OCVD box)
hdsC.get_state()                  # {'P1': 'C', 'P2': 'C', 'P3': 'C', 'P4': 'C'}
hdsC.require_mode('aux')          # None if routed to AUX (and relay power not off), else the reason
print(hdsC.routing_table())
hdsC.disconn_arduino(to_hall=True)
```

Not yet wired into either GUI. Planned:
- a selector panel on the DLTS Input Parameters tab and the Hall Hardware Test tab;
- `check_setup` refusing a run when the mode is wrong;
- the combined sequencer switching between Hall, DLTS and OCVD.

**Switch dry.** Change the routing only with the instrument outputs off: the Keithley output, the MFIA signal output and the OCVD source.

## 5. Build and test

See [BuildGuide.md](BuildGuide.md).

## 6. Parts list

See [bom/hds_parts_list.xlsx](bom/hds_parts_list.xlsx) (or `.csv`), and the per-supplier order files in `bom/by_supplier/`. Check part numbers, stock and prices before ordering; most prices are estimates, marked in the "Price basis" column.
