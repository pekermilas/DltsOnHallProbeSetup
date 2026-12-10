# agilent33220A_Control

## What it's for

`agilent33220A_Control.py` drives the Agilent / Keysight 33220A function generator over VISA (USB on the bench: `USB0::0x0957::0x0407::MY44036454::INSTR`, firmware 2.02). It makes the control signal of a pulsed source head: one pulse of a set height and width at each trigger from the MFIA (Zurich Instruments impedance analyzer) Trigger Out 2 on the rear Trig In.

**One driver for every head**, so the merged Hall / DLTS / OCVD / O+DLTS program needs one copy:

- the OCVD (Open Circuit Voltage Decay) head: the control voltage sets the current, the pulse width the injection time. Its range comes from the head design (not fixed yet);
- the 365 nm LED (light-emitting diode) head of O-DLTS / MCTS (optical DLTS): 0–4 V at CTRL IN, low limit −0.1 V (`excitationTools.CTRL_FULL_SCALE_V` / `CTRL_LOW_LIMIT_V`, DLTS software).

The driver knows no head: the caller gives the head's control range (`fullScaleV`, `lowLimitV`). Without `fullScaleV` it refuses to set any output level.

**Shared file.** The same `agilent33220A_Control.py`, and this same page, are in the DLTS software (`DltsOnHallProbeSetup`) and the OCVD (Open Circuit Voltage Decay) software (`OcvdOnHallProbeSetup`), so the merged program (Hall + DLTS + OCVD + O+DLTS) needs one copy. Offline tests: `tests/test_agilent_awg.py`, also the same file in both.

Callers:

- DLTS: `runParamsTab.connect_and_get_params('light')` (`awgDevice(fullScaleV=exT.CTRL_FULL_SCALE_V, lowLimitV=exT.CTRL_LOW_LIMIT_V)`, `connect_device`, logs `lastError`), `runParamsTab` (`led_off`, `disconnect_device`), `runDlts_Tools.dltsRun` (`apply_settings`, `output(True)`, `led_off`; a −1 raises, so the step fails with the LED off), `DLTSGUI_MainWindow` (close), `portSearch` (`list_resources`).
- OCVD: `benchmarks/hardware/hw_awg_check.py` (read only; `--settings`), with the instance in `ocvdConfig.awgDev`; no run code yet.
- Standalone: `python agilent33220A_Control.py [resource]`.

## History

Written for the DLTS software (LED head only). On 9 Dec 2026 it was reworked so one driver serves every head (owner: "make required changes on this 33220A library", then "update the other 33220A and MFIA libraries so both repos will be having same libraries"), and the DLTS callers were adapted the same day. Method names were kept.

### Changes from the earlier DLTS driver

| Earlier DLTS driver | This driver | Why |
|---|---|---|
| Imports `dltsConfig` and `excitationTools` | Imports neither | Driver rule (AGENTS.md): no app config, shareable unchanged |
| LED range 0–4 V from `excitationTools` | `fullScaleV`, `lowLimitV` given by the caller; refuses without them | One driver for the LED and the OCVD head |
| Raises `ValueError` / `RuntimeError`; logs to `dltsc.log_to_textbox` | Returns 0 / −1, reason in `lastError` | Driver rule; the caller logs |
| `VOLT:LIM:HIGH/LOW/STAT` clamp | Not sent; levels checked before sending and **read back** after each set-up | `VOLT:LIM` is an "Undefined header" on this firmware (bench, 9 Dec 2026) |
| `TRIG:DEL <delayS>` | `delayS` must be 0; anything else refused | `TRIG:DEL` is an "Undefined header" on this firmware |
| `output(True)` always sends `OUTP ON` | Refused unless the last set-up succeeded (and after `set_head_limits()`) | A failed set-up can never leave a caller switching the output on |
| — | `load` (50 Ω or `'INF'`), `triggerSource` (`'EXT'` or `'BUS'`), `maxDuty`, `trigger()`, `set_head_limits()`, `output_off()` (`led_off` kept as an alias), `find_resource()`, `read_settings()`, `status_report()`, `run_standalone()`, `__main__` | OCVD head, bench checks, standalone rule |

DLTS changes made with it (9 Dec 2026): `runParamsTab` passes the LED range and logs `lastError`; `runDlts_Tools` turns a −1 from `apply_settings` / `output` into a failed step (LED off); `excitationTools.validate()` refuses an LED Pulse Delay other than 0 (no trigger delay on this 33220A).

## Import

```python
import agilent33220A_Control as awgC
```

Standard library only; `pyvisa` is imported when connecting or searching.

## Module constants

| Name | Value | Meaning |
|---|---|---|
| `MODEL` | `'33220A'` | Must appear in `*IDN?`. |
| `MIN_AMPLITUDE_V` | `0.01` | Lowest pulse high level accepted (33220A minimum 10 mVpp). |
| `MIN_PULSE_WIDTH_S` | `20e-9` | Shortest pulse width of the 33220A. |
| `MIN_PULSE_PERIOD_S` | `200e-9` | Shortest pulse period. |
| `EDGE_TIME_S` | `5e-9` | Edge time sent (`PULS:TRAN`); the head sets the real edges. |
| `TRIGGER_SOURCES` | `('EXT', 'BUS')` | Rear Trig In (MFIA), or `trigger()` for bench checks. |
| `LOADS` | `(50, 'INF')` | The head's control input: 50 Ω terminated or high impedance. |
| `VISA_TIMEOUT_MS` | `5000` | |
| `MAX_ERRORS_READ` | `20` | |
| `LEVEL_TOLERANCE_V` | `1e-3` | Read-back level may differ from the set one by this much. |

## Commands sent

`*IDN?`, `*CLS`, `*TRG`, `OUTP OFF` / `OUTP ON`, `OUTP:LOAD 50|INF`, `OUTP:POL NORM`, `FUNC PULS` / `FUNC DC`, `VOLT:LOW 0`, `VOLT:HIGH`, `VOLT:OFFS`, `PULS:PER`, `PULS:WIDT`, `PULS:TRAN`, `BURS:STAT`, `BURS:MODE TRIG`, `BURS:NCYC 1`, `TRIG:SOUR EXT|BUS`, `TRIG:SLOP POS`, `SYST:ERR?`. Read back: `FUNC?`, `OUTP?`, `OUTP:LOAD?`, `VOLT:HIGH?`, `VOLT:LOW?`, `VOLT:OFFS?`, `PULS:PER?`, `PULS:WIDT?`, `PULS:TRAN?`, `BURS:STAT?`, `BURS:MODE?`, `BURS:NCYC?`, `TRIG:SOUR?`, `TRIG:SLOP?`, `OUTP:POL?` (all answered on the bench 9 Dec 2026).

Not sent (not on firmware 2.02): `VOLT:LIM:*`, `TRIG:DEL`.

## Attributes of awgDevice

| Name | Meaning |
|---|---|
| `resource`, `dev`, `rm`, `rmFactory`, `idn` | VISA resource name, session (or test double), resource manager and its factory, `*IDN?` reply |
| `state` | Connected |
| `outputOn` | Last output command was on |
| `configured` | The last set-up succeeded and nothing has changed since; `output(True)` needs it |
| `fullScaleV`, `lowLimitV` | Control range of the head being driven |
| `load` | 50 or `'INF'` |
| `params` | Values from a GUI (`set_param_value`); not used by the driver |
| `lastError` | Reason for the last failure (`''` after a success) |

## Module functions

### list_resources()

**Returns** the VISA resource names (`'?*::INSTR'`), or `[]` on any VISA error.

### find_resource(rmFactory=None, timeoutMs=2000)

Sends only `*IDN?` to every VISA instrument. **Returns** the first resource naming a 33220A, or `None`.

### run_standalone(resource=None, rmFactory=None)

Finds the 33220A (or uses `resource`), prints `status_report()`. Does not call `connect_device()` (which switches the output off): only queries are sent. **Returns** 0 or −1.

## Methods of awgDevice

### \_\_init\_\_(self, resource=None, instrument=None, fullScaleV=None, lowLimitV=0.0, load=50, rmFactory=None)

| Name | Default | Meaning |
|---|---|---|
| `fullScaleV` | `None` | Highest control level the head accepts. `None`: no output level can be set. |
| `lowLimitV` | `0.0` | Lowest level the output may reach (checked on read-back). |
| `load` | `50` | The head's control input (`OUTP:LOAD`). |
| `instrument`, `rmFactory` | `None` | Test doubles. |

### connect_device(self, resource=None)

Opens the resource, checks `MODEL` in `*IDN?`, then `initialize()`. **Returns** 0, or −1 with `lastError` (no resource, bad `load`, cannot open, wrong model; the session is closed).

### initialize(self)

Safe state: `OUTP OFF`, `*CLS`, `OUTP:LOAD`, `OUTP:POL NORM`; `configured` cleared. **Returns** 0 or −1.

### disconnect_device(self)

`output_off()`, close. **Returns** 0.

### set_head_limits(self, fullScaleV, lowLimitV=0.0)

Changes the head being driven: output off, `configured` cleared. **Returns** 0.

### set_param_value(self, pName, valueDict)

GUI hook (DLTS `runParamsTab`): stores `valueDict[pName]` in `params`. **Returns** 0.

### write(self, cmd) / query(self, cmd)

Raise `RuntimeError` when not connected; `query` strips the reply.

### check_errors(self)

Reads `SYST:ERR?` until empty (at most 20). **Returns** the error strings.

### configure_pulse(self, highV, widthS, delayS, cycleS, triggerSource='EXT', maxDuty=None)

One pulse per trigger: `highV` (0 V between pulses), width `widthS`, starting at the trigger. `cycleS` is the trigger interval; the pulse period is kept inside it. Output off first and left off.

The pair `PULS:WIDT` / `PULS:PER` is sent in the order that never conflicts with the instrument's present setting (width first when it fits the present period), and so is `VOLT:LOW 0` / `VOLT:HIGH` (low first when the present high level is above 0): the 33220A otherwise adjusts the other setting and logs −221 "Settings conflict" (bench, 9 Dec 2026). The present period and high level are queried first.

Refused (−1, output off) when: no `fullScaleV`; `highV` outside `MIN_AMPLITUDE_V`–`fullScaleV`; `widthS` < 20 ns; the pulse does not fit in `cycleS`; `delayS` ≠ 0; `widthS / cycleS` > `maxDuty`; unknown `triggerSource`; the instrument reports an error; a read-back level differs from the set one by more than `LEVEL_TOLERANCE_V` or lies outside `lowLimitV`–`fullScaleV`.

**Returns** 0 (`configured` set) or −1.

### configure_dc(self, dcV)

Constant level `dcV` (0–`fullScaleV`), read back. Output left off. **Returns** 0 or −1.

### apply_settings(self, settings, cycleS=None)

`{'mode': 'pulse', 'highV', 'widthS', 'delayS'[, 'triggerSource', 'maxDuty']}` → `configure_pulse()`; `{'mode': 'dc', 'dcV'}` → `configure_dc()`; `{'mode': 'off'}` → output off. The LED head's dict comes from `excitationTools.awg_settings()` (DLTS). **Returns** 0 or −1.

### output(self, on)

`on=True`: `OUTP ON` only if `configured`, else −1 (output off). `on=False`: `output_off()`. **Returns** 0 or −1.

### trigger(self)

`*TRG` (for `triggerSource='BUS'`). **Returns** 0 or −1.

### output_off(self) (alias `led_off`)

`OUTP OFF`; **never raises**. **Returns** `True` if sent.

### read_settings(self)

Queries only. **Returns** `{name: text}` (numbers as plain text, e.g. `'50'`, `'1e-05'`), or `None` with `lastError`.

### status_report(self)

Read only. **Returns** text lines (identity; output, load, function; levels, width, period, edges; burst and trigger), or `None`.

## Standalone use

`python agilent33220A_Control.py [resource]` prints `Agilent 33220A Lib loaded!` and the status, sending only queries. Bench, 9 Dec 2026:

```
Agilent Technologies,33220A,MY44036454,2.02-2.02-22-2 on USB0::0x0957::0x0407::MY44036454::INSTR
output OFF, load 50, function SIN
levels high 0.05 V, low -0.05 V, offset 0 V; pulse width 0.0001 s, period 0.00125 s, edges 5e-09 s
burst OFF (TRIG, 1 cycle), trigger IMM POS, polarity NORM
```

## Examples

The LED head (DLTS):

```python
dltsc.lightDev = awgC.awgDevice(fullScaleV=exT.CTRL_FULL_SCALE_V, lowLimitV=exT.CTRL_LOW_LIMIT_V)
if dltsc.lightDev.connect_device(resource) != 0:
    dltsc.log_to_textbox(f'Light source: {dltsc.lightDev.lastError}')
```

The OCVD head:

```python
import agilent33220A_Control as awgC
import ocvdConfig as ocvdc
ocvdc.awgDev = awgC.awgDevice(fullScaleV=HEAD_FULL_SCALE_V, lowLimitV=0.0)   # from the OCVD head design
awg = ocvdc.awgDev
if awg.connect_device(ocvdc.awgResource) != 0 or awg.configure_pulse(1.0, 50e-6, 0, 10e-3, maxDuty=0.01) != 0:
    ocvdc.log_to_textbox(awg.lastError)
else:
    try:
        awg.output(True)
        ...                                   # MFIA triggers, scope records
    finally:
        awg.output_off()
```

## Tests

`tests/test_agilent_awg.py` (offline, fake instrument that remembers its levels, fake bus): the DLTS tests (pulse sequence, refusals, DC, instrument error → off, `led_off()` never raises, model check and safe start) adapted to 0 / −1 and no `VOLT:LIM` / `TRIG:DEL`; no range → no level; output on only after a successful set-up and not after `set_head_limits()`; duty-cycle limit, BUS trigger and `*TRG`; load `INF` / bad load; send failure; level read-back mismatch and range; `apply_settings` off / unknown; width / period and low / high order against a fake that copies the 33220A's conflict rules; `status_report()`, `find_resource()` and `run_standalone()` send no command.

In DLTS, `tests/test_light_source.py` checks the run side: the LED is on only during each acquisition, and a refused set-up fails the step with the LED off.

Bench: `benchmarks/hardware/hw_awg_check.py` (OCVD repository). Read-only level and `--settings` passed 9 Dec 2026 (output off throughout): range, delay and output-on refusals; a 1 V / 10 µs pulse on BUS trigger read back exactly (period 20 µs, edges 5 ns, load 50 Ω), error queue empty; also from a 100 µs pulse down to 10 µs (the case that first gave −221).

## Notes and limitations

- **No hardware clamp on this firmware.** Safety rests on the range check, the read-back, and the head's own protection. The OCVD head should limit its control input in hardware too (head design).
- **No trigger delay.** The pulse starts about 136 ns after the trigger edge (±5 ns shot to shot, measured above). Any further delay must be made at the MFIA.
- **Pulse on the scope** (9 Dec 2026, `benchmarks/hardware/hw_awg_pulse_on_scope.py`, 33220A OUTPUT into the TDS5054's 50 Ω CH1, 1 V / 10 µs, software trigger, one pulse per record): level before and after the pulse −5.5 / −5.0 mV (noise 5.6 mV rms), so the 33220A idles at the low level (0 V) between triggered pulses; high level 982 mV (1.8 % below 1 V: within the 33220A's and the scope's DC accuracy together, not separated); width at 50 % 9.9996 µs; rise 11.8 ns and fall 11.1 ns (10–90 %), though 5 ns was set with `PULS:TRAN`. For the OCVD head this edge only shapes the control signal; the current switch-off is set by the head's gate driver. **Delay from the trigger to the pulse** (9 Dec 2026, `benchmarks/hardware/hw_awg_trigger_delay.py`: MFIA Trigger Out 2 teed to the 33220A's rear Ext Trig and scope CH2 at 1 MΩ; MFIA threshold unit free-running at 9 ms): 136.4 ns mean from the MFIA edge (50 % of its −0.2 to 4.9 V swing) to the pulse (0.5 V), standard deviation 3.1 ns, 131.4–141.2 ns over 30 shots. The ~10 ns spread is the jitter of every shot; OCVD analysis must take each shot's time zero from its own record (the measured current switch-off), not from the trigger.
- The OCVD head's `fullScaleV`, input load and `maxDuty` come from the head design.
- **Keep the two copies identical.** Change the driver in one repository, copy the file (and `tests/test_agilent_awg.py`, and this page) to the other, and run both test suites.
