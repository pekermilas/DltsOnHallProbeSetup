# hallDltsSelector_Control

`hallDltsSelector_Control.py` drives the **HDS-4 selector**, a planned relay box (revision 4) that switches each stage contact P1–P4 between three paths:
- **A, the Hall path:** the Keithley through the Arduino switch box. This is also the state at boot and with no relay power.
- **B, the DLTS path:** the MFIA.
- **C, the AUX path:** the OCVD box for now; any later method plugs in there.

It is built and coded **the same way as the Hall software's switch box** (`HallProbe_Software/switchBox.py`):
- The Arduino runs the stock **StandardFirmata** sketch.
- This module writes the pins through **pyfirmata2**.
- The code has the same layout: a class, a mode table, `set_pins` / `set_state`, `connect_arduino` / `disconn_arduino`, and a module singleton with wrapper functions.

The one difference: the board handle and the connection flag live on the object, not in an app config module, so the DLTS and the Hall software can both use it.

Hardware, diagrams and build steps: [`hardware/hallDltsSelector/README.md`](../../hardware/hallDltsSelector/README.md) and [`BuildGuide.md`](../../hardware/hallDltsSelector/BuildGuide.md). Status: designed, not built, not used by any GUI yet. Tests: `tests/test_hall_dlts_selector.py`, which uses a fake pyfirmata2 board.

## How a contact is switched

Each contact has two relay pairs in cascade. Each pair is two relays (centre and shield) driven by one Nano pin.

| Position | K1 line (D2–D5) | K2 line (D6–D9) | Stage contact goes to |
|---|---|---|---|
| A (Hall) | LOW | LOW | HALL jack |
| B (DLTS) | HIGH | LOW | DLTS jack |
| C (AUX) | HIGH | HIGH | AUX jack |

`set_state` writes in two steps, `SETTLE_S` apart, so a contact moving between Hall and AUX never passes through DLTS:
- **Away from Hall** (to B or C): K2 first (it is not yet connected to the stage), then K1.
- **To Hall:** K1 first (the contact is back on Hall at once), then K2.

## Class constants

| Name | Value | Meaning |
|---|---|---|
| `CONTACTS` | `('P1', 'P2', 'P3', 'P4')` | |
| `K1_PINS` | `{'P1': 2, 'P2': 3, 'P3': 4, 'P4': 5}` | Pin driving each contact's K1 pair (relay module M1). |
| `K2_PINS` | `{'P1': 6, 'P2': 7, 'P3': 8, 'P4': 9}` | Pin driving each contact's K2 pair (relay module M2). |
| `LED_PINS` | `{'hall': 10, 'dlts': 11, 'aux': 12}` | Front LEDs, lit when any contact is on that path. |
| `POWER_SENSE_PIN` | `0` | Analog pin A0, reading the switched relay supply through a 10 kΩ/10 kΩ divider. |
| `POWER_ON_LEVEL` | `0.4` | A0 fraction (of 5 V) above which relay power counts as on. |
| `RELAY_ON_LEVEL` | `1` | The pin level that energizes a relay. It needs HIGH-level-trigger modules, because StandardFirmata boots every pin LOW. |
| `SETTLE_S` | `0.05` | Seconds between the two write steps. |
| `POSITION_NAMES` | `{'A': 'Hall', 'B': 'DLTS', 'C': 'AUX'}` | `set_channel` also accepts `'hall'`, `'dlts'`, `'aux'`. |
| `POSITION_RELAYS` | `{'A': (0, 0), 'B': (1, 0), 'C': (1, 1)}` | (K1, K2) energized per position. |
| `DLTS_CABLING` | dict | What each B jack is cabled to (P1 HCUR, P2 LCUR, P3 LPOT, P4 free). |
| `AUX_CABLING` | dict | What each C jack is cabled to (P1/P2 the OCVD box, P3/P4 free). |

## class HallDltsSelector(boardFactory=pyfirmata2.Arduino, sleep=time.sleep)

`boardFactory` builds the board from a port name and `sleep` waits between the write steps; the tests pass fakes.

| Method | Returns | Notes |
|---|---|---|
| `configurations(mode)` | `{'P1': 'A', ...}` | `'hall'` → all A, `'dlts'` → all B, `'aux'` → all C. Anything else raises `ValueError`. |
| `set_pins(P)` | `(pinsDict, pinMap)` | `pinsDict` = `{pin: level}` for both lines of all four contacts. Contacts missing from `P` keep their position. Bad contact or position raises `ValueError`. |
| `set_state(pinsDict, pinMap=None)` | `0` | Writes `board.digital[pin].write(level)` in the safe order above, then the LEDs. Raises `RuntimeError` if not connected. |
| `connect_arduino(port)` | `0` / `-1` | Opens the board, starts A0 reporting (`samplingOn(100)`), and writes every contact to Hall. `-1` if no port is given. |
| `disconn_arduino(to_hall=False)` | `0` | `board.exit()` and `board.sp.close()`. The routing is left as it is unless `to_hall=True`. |
| `set_mode(mode)` | `0` | All four contacts. |
| `set_channel(contact, position)` | `0` | Contact `1`–`4` or `'P1'`–`'P4'`; position `'A'`/`'B'`/`'C'` or `'hall'`/`'dlts'`/`'aux'`. |
| `get_state()` / `get_mode()` | dict / `'hall'`, `'dlts'`, `'aux'`, `'mixed'` | The positions **last written**. Firmata cannot read outputs back. |
| `relay_power()` | `True` / `False` / `None` | From the A0 callback. `None` until the first sample. |
| `require_mode(mode)` | `None` or a message | For a run's setup check (planned). Fails when not connected, in another mode, or (for DLTS and AUX) with relay power off. |
| `routing_table()` | `str` | Each contact, its position and what it is connected to. |

Module-level wrappers, like `switchBox.py`: `configurations`, `set_pins`, `set_state`, `connect_arduino`, `disconn_arduino`, `set_mode`, `set_channel`, `get_state`, `get_mode`, `relay_power`, `require_mode`, `routing_table`. They act on the singleton `selector`.

Switch only with the instrument outputs off: the Keithley output, the MFIA signal output and the OCVD source.
