# hallDltsSelector_Control

`hallDltsSelector_Control.py` drives the **HDS-4 selector**, a planned relay box (revision 5) that puts each stage contact P1–P4 in one of four states:
- **A, the Hall path:** the Keithley through the Arduino switch box. This is also the state at boot and with no relay power.
- **B, the DLTS path:** the MFIA.
- **C, the AUX path:** the OCVD box for now; any later method plugs in there.
- **D, OPEN:** connected to nothing, for troubleshooting a set-up. It is a commanded state: with no relay power the contact is on Hall.

It is built and coded **the same way as the Hall software's switch box** (`HallProbe_Software/switchBox.py`):
- The Arduino runs the stock **StandardFirmata** sketch.
- This module writes the pins through **pyfirmata2**.
- The code has the same layout: a class, a mode table, `set_pins` / `set_state`, `connect_arduino` / `disconn_arduino`, and a module singleton with wrapper functions.

The one difference: the board handle and the connection flag live on the object, not in an app config module, so every program can use it.

Hardware, diagrams and build steps: [`hardware/hallDltsSelector/README.md`](../../hardware/hallDltsSelector/README.md) and [`BuildGuide.md`](../../hardware/hallDltsSelector/BuildGuide.md). Status: designed, not built, not used by any GUI yet. Tests: `tests/test_hall_dlts_selector.py`, which uses a fake pyfirmata2 board.

## How a contact is switched

Each contact has three relay pairs in cascade. Each pair is two relays (centre and shield) driven by one Nano pin.

| Position | K1 line (D2–D5) | K2 line (D6–D9) | K3 line (A1–A4) | Stage contact goes to |
|---|---|---|---|---|
| A (Hall) | LOW | LOW | LOW | HALL jack |
| B (DLTS) | HIGH | LOW | LOW | DLTS jack |
| C (AUX) | HIGH | HIGH | LOW | AUX jack |
| D (OPEN) | HIGH | HIGH | HIGH | nothing (K3 NO terminals are empty) |

The energized relays of a contact are always K1, or K1–K2, or K1–K3, and the first released relay decides the path. `set_state` writes the changes in steps, `SETTLE_S` apart, so a contact goes straight from its old path to its new one, never through a third:
- **Relays being energized:** deepest first. They are still behind a released relay until the shallowest one switches. For example, Hall → OPEN writes K3, then K2, then K1.
- **Relays being released:** shallowest first. For example, OPEN → Hall releases K1 first, which puts the contact back on Hall at once.

A move changes at most three stages, so it takes at most three steps (two pauses). Moves of all four contacts are done together, stage by stage.

## A1–A4 and the board layout

The K3 lines use the Nano's analog pins A1–A4 as digital outputs (Firmata pins 15–18). StandardFirmata supports this, but pyfirmata2's automatic set-up (its capability query) leaves analog-capable pins out of `board.digital`. So `connect_arduino`:
1. opens the board with `LAYOUT`, which lists pins 0–19;
2. sets `board.digital[15..18].mode = OUTPUT`.

Before that, the pins are still analog inputs, which leaves the HIGH-trigger relays released. A0 stays the analog power-sense input.

## Class constants

| Name | Value | Meaning |
|---|---|---|
| `CONTACTS` | `('P1', 'P2', 'P3', 'P4')` | |
| `K1_PINS` | `{'P1': 2, 'P2': 3, 'P3': 4, 'P4': 5}` | Pin driving each contact's K1 pair (relay module M1). |
| `K2_PINS` | `{'P1': 6, 'P2': 7, 'P3': 8, 'P4': 9}` | Pin driving each contact's K2 pair (M2). |
| `K3_PINS` | `{'P1': 15, 'P2': 16, 'P3': 17, 'P4': 18}` | A1–A4, driving each contact's K3 pair (M3). |
| `LED_PINS` | `{'hall': 10, 'dlts': 11, 'aux': 12, 'open': 13}` | Front LEDs, lit when any contact is in that state. D13 also lights the Nano's own LED. |
| `POWER_SENSE_PIN` | `0` | Analog pin A0, reading the switched relay supply through a 10 kΩ/10 kΩ divider. |
| `POWER_ON_LEVEL` | `0.4` | A0 fraction (of 5 V) above which relay power counts as on. |
| `LAYOUT` | `digital` 0–19, `analog` 0–7, `disabled` (0, 1) | pyfirmata2 board layout, so A1–A4 can be digital pins. |
| `RELAY_ON_LEVEL` | `1` | The pin level that energizes a relay. It needs HIGH-level-trigger modules, because StandardFirmata boots every digital pin LOW. |
| `SETTLE_S` | `0.05` | Seconds between write steps. |
| `POSITION_NAMES` | `{'A': 'Hall', 'B': 'DLTS', 'C': 'AUX', 'D': 'OPEN'}` | `set_channel` also accepts `'hall'`, `'dlts'`, `'aux'`, `'open'`. |
| `POSITION_RELAYS` | `{'A': (0, 0, 0), 'B': (1, 0, 0), 'C': (1, 1, 0), 'D': (1, 1, 1)}` | (K1, K2, K3) energized per position. |
| `MODES` | `{'hall': 'A', 'dlts': 'B', 'aux': 'C', 'open': 'D'}` | |
| `DLTS_CABLING` | dict | What each B jack is cabled to (P1 HCUR, P2 LCUR, P3 LPOT, P4 free). |
| `AUX_CABLING` | dict | What each C jack is cabled to (P1/P2 the OCVD box, P3/P4 free). |

## class HallDltsSelector(boardFactory=pyfirmata2.Arduino, sleep=time.sleep)

`boardFactory(port, layout=...)` builds the board and `sleep` waits between write steps; the tests pass fakes.

| Method | Returns | Notes |
|---|---|---|
| `configurations(mode)` | `{'P1': 'A', ...}` | `'hall'` → all A, `'dlts'` → all B, `'aux'` → all C, `'open'` → all D. Anything else raises `ValueError`. |
| `set_pins(P)` | `(pinsDict, pinMap)` | `pinsDict` = `{pin: level}` for all three lines of all four contacts. Contacts missing from `P` keep their position. Bad contact or position raises `ValueError`. |
| `set_state(pinsDict, pinMap=None)` | `0` | Writes `board.digital[pin].write(level)` in the safe order above, then the LEDs. Raises `RuntimeError` if not connected. |
| `connect_arduino(port)` | `0` / `-1` | Opens the board with `LAYOUT`, makes A1–A4 outputs, starts A0 reporting (`samplingOn(100)`), and writes every contact to Hall. `-1` if no port is given. |
| `disconn_arduino(to_hall=False)` | `0` | `board.exit()` and `board.sp.close()`. The routing is left as it is unless `to_hall=True`. |
| `set_mode(mode)` | `0` | All four contacts. |
| `set_channel(contact, position)` | `0` | Contact `1`–`4` or `'P1'`–`'P4'`; position `'A'`–`'D'` or `'hall'`/`'dlts'`/`'aux'`/`'open'`. |
| `get_state()` / `get_mode()` | dict / `'hall'`, `'dlts'`, `'aux'`, `'open'`, `'mixed'` | The positions **last written**. Firmata cannot read outputs back. |
| `relay_power()` | `True` / `False` / `None` | From the A0 callback. `None` until the first sample. |
| `require_mode(mode)` | `None` or a message | For a run's setup check (planned). Fails when not connected, in another mode, or (for DLTS, AUX and OPEN) with relay power off, because then every contact is on Hall. |
| `routing_table()` | `str` | Each contact, its position and what it is connected to (`nothing (OPEN)` for D). |

Module-level wrappers, like `switchBox.py`: `configurations`, `set_pins`, `set_state`, `connect_arduino`, `disconn_arduino`, `set_mode`, `set_channel`, `get_state`, `get_mode`, `relay_power`, `require_mode`, `routing_table`. They act on the singleton `selector`.

Switch only with the instrument outputs off: the Keithley output, the MFIA signal output and the OCVD source. This includes going to OPEN: disconnecting a biased contact is also hot switching.
