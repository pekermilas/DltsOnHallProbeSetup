# portSearch

## What it's for

`portSearch.py` finds the instruments' ports at start-up, as `HallProbe_Software/portSearch.py` does for the Hall program. Each instrument is recognised by the USB vendor/product ID (VID:PID) that Windows or VISA reports. The search opens no port and talks to no instrument.

| Device | Key | Found by | ID | Default |
|---|---|---|---|---|
| Temperature controller (Instec mK2000B) | `tController` | serial port (pyserial) | STM32 virtual COM port `0483:5740`; without USB IDs, a description with "STM32" or "STMicroelectronics" | `COM7` (`instecTempStage_Control.DEFAULT_PORT`, the same as the Hall program) |
| Light source AWG (Agilent 33220A) | `awg` | VISA USB resource name | `0957:0407` (`USB0::0x0957::0x0407::<serial>::INSTR`) | none (the box keeps what it had) |

Not searched:
- **MFIA:** `zurichInstruments_Control` finds DEV32271 by its serial through Zurich Instruments' discovery.
- **HDS-4 selector:** not built yet.

The bench PC's other ports belong to the Hall program: the switch box (CP210x, COM6), the magnet Arduino (COM3), the GRBL card (CH340, COM11), and the Keithley 2450 (VISA `USB0::0x05E6::0x2450::…`). The search does not take any of them.

## What the user sees

About 0.2 s after the window opens, the Input Parameters log shows one line, for example:

```
Port search: temperature controller COM7, light source 33220A USB0::0x0957::0x0407::MY44036454::INSTR.
```

- **Serial Port** box: set to the controller's port. The port is added to the list if it is missing.
- **AWG VISA Resource** box: its list is filled with the VISA resources, and the 33220A is selected.

A device that is not found is reported as `not found`. Its box keeps its value (`COM7` for the controller). If the search itself fails, the log shows `Port search failed (...): the default ports are used.` If the controller matches several ports, the default port is used when it is one of them; otherwise the lowest-numbered port is used, and the log adds a warning.

## Functions

| Name | Does |
|---|---|
| `DEFAULT_PORTS` | `{'tController': tsC.DEFAULT_PORT}` |
| `SERIAL_DEVICE_IDS` | device → (name, accepted (VID, PID) pairs, description fragments) |
| `AWG_USB_IDS` | accepted (VID, PID) pairs of the AWG |
| `list_ports()` | pyserial's `comports()`; `[]` on error (logged) |
| `find_ports(ports=None)` | `({device: port or None}, notes)` |
| `find_port(device)` | one device's port, or `None` |
| `is_awg_resource(resource)` | `True` when a VISA name carries the 33220A's USB IDs (hex or decimal) |
| `find_awg_resource(resources=None)` | the first 33220A resource, or `None` |
| `apply_port_search()` | Tk thread: sets `dltsc.t_portVar`, the Serial Port list, the AWG VISA Resource list and value; logs a summary; returns `{'tController': ..., 'awg': ...}` |

**Called by** `DLTSGUI_MainWindow` (`root.after(200, ...)`). `runParamsTab.refresh_visa_resources()` (the **Refresh VISA List** button) uses `find_awg_resource()` when the box is empty. Before, it took the first `USB…` resource, which on the bench PC is the Keithley 2450.

**Tests:** `tests/test_port_search.py`.
