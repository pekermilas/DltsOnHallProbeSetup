# Project status and handoff

Last updated: **2026-12-03**. Purpose: let anyone pick up the work on another PC, in another environment, or with another AI assistant, without the original chat history. Read this first, then `AGENTS.md` (repo root) for conventions.

Branch: `DLTSwithGUI_ModularTABS` (main branch: `main`). Remote: GitHub `pekermilas/DltsOnHallProbeSetup`. **The owner commits and pushes; assistants must not commit or push.**

## 1. The system in one paragraph

DLTS (deep-level transient spectroscopy) GUI in Python/tkinter (`DLTSGUI_MainWindow.py`).
- **Instruments:**
  - a Zurich Instruments MFIA (DEV32271) measures capacitance transients and makes the bias pulse;
  - an Instec mK2000B steps the temperature of an Instec HCP621G-PMH Hall-probe stage (77–850 K);
  - a home-built 365 nm LED source driven by an Agilent 33220A adds optical excitation (O-DLTS/MCTS). This is written in software but **not yet installed on the bench**.
- **Shared bench:** a separate program, `HallProbe_Software` (sibling repo), does Hall/resistivity measurements with a Keithley 2450 on the same stage. The two setups share everything except the MFIA vs the Keithley. Four manual A/B boxes pick the instrument per stage contact (A = Hall, B = DLTS).

## 2. Work streams

| Stream | State | Where |
|---|---|---|
| Launcher (.bat/.vbs/.lnk that find the repo) | Done, committed | `DLTSGUI.*` |
| Qualitative plot fixes and live auto-update | Done, committed | `liveDataTab.py` |
| O-DLTS light source integration (all excitation methods; I_MON or commanded timing reference) | Code done and tested offline (fake VISA). **Not on hardware.** Committed. | `excitationTools.py`, `agilent33220A_Control.py`, `docs/optical_dlts_light_source.md`, `tests/test_light_source.py` |
| Temperature driver bug fixes (go_to_temp args, safe disconnect, connect errors, Serial Port box, abort) | Done, tests pass. Committed (`167f46a`). Not yet checked on hardware. | `instecTempStage_Control.py`, `runParamsTab.py`, `tests/test_temperature_driver.py` |
| Start-up port search (as in `HallProbe_Software/portSearch.py`): temperature controller by USB ID (STM32 0483:5740, default COM7), 33220A by VISA USB ID (0957:0407). **Refresh VISA List** no longer picks the Keithley 2450. | Done 2026-12-07, tests pass (318). Checked on the bench PC: COM7 and the 33220A found in the GUI; stage read 29.6 °C. Not committed. | `portSearch.py`, `tests/test_port_search.py`, `docs/reference/portSearch.md` |
| MFIA and 33220A drivers shared with the OCVD software (2026-12-09, owner: "both repos will be having same libraries") | Done, 346 tests pass. `zurichInstruments_Control.py` and `agilent33220A_Control.py` are now the same files as in `OcvdOnHallProbeSetup` (also `tests/test_zurich_mfia.py`, `tests/test_agilent_awg.py` and both reference pages). Neither imports `dltsConfig`: the MFIA gets the GUI values through `paramSource=dltsc.current_z_params` (new in `dltsConfig`, same order as before) and `log`; the 33220A gets the LED head's range from `runParamsTab`, returns 0 / -1 (`runDlts_Tools` turns -1 into a failed step, LED off), allows output on only after a successful set-up, and reads its levels back. **Bench finding (read only, 9 Dec 2026): the 33220A (MY44036454, firmware 2.02) has no `VOLT:LIM` and no `TRIG:DEL`** ("Undefined header"), so the old driver's LED set-up would have been refused; neither is sent now, and `excitationTools.validate()` refuses an LED Pulse Delay other than 0. Docs corrected: `optical_dlts_light_source.md`, hardware manual (cable 21, connections draft). Not committed. 33220A pulse set-up checked on the bench with the output off (`OcvdOnHallProbeSetup/benchmarks/hardware/hw_awg_check.py --settings`, passed); the DLTS GUI was not started. | `zurichInstruments_Control.py`, `agilent33220A_Control.py`, `dltsConfig.py`, `runParamsTab.py`, `runDlts_Tools.py`, `excitationTools.py`, `benchmarks/hardware/hw_common.py`, `tests/test_light_source.py`, `tests/test_agilent_awg.py`, `tests/test_zurich_mfia.py`, `docs/reference/` (both driver pages, `dltsConfig.md`, `runParamsTab.md`, `runDlts_Tools.md`) |
| Hall + DLTS merge | **Study only, do not implement** until the owner says so | `docs/planning/hall_dlts_merge_feasibility.md` |
| Hardware manual | **v1.0 written** (2026-11-24): Part A for users, Part B for builders. Status marks Installed / Planned / Designed / TBD. Included in `docs/README.md` and in the PDF (`docs/DLTS_Software_Documentation.pdf`, rebuilt). | `docs/hardware_manual/HardwareManual.md` (working notes: `connections_draft.md`; photos: `photos/`) |
| HDS-4 Hall/DLTS/AUX relay selector | **Revision 4 designed (2026-12-03): three paths per contact (Hall / DLTS / AUX), BNC.** AUX is for the OCVD box (electrical OCVD first, photo-OCVD later) and later methods. Still no OPEN state, and no power = all Hall. Two 8-channel Arduino relay modules (16 relays: two cascaded changeover pairs per contact, centre + shield switched), its own Arduino Nano, isolated BNC jacks (no triax: the stage and everything else are BNC). **No custom firmware:** stock StandardFirmata; `hallDltsSelector_Control.py` follows `HallProbe_Software/switchBox.py` through pyfirmata2 and orders the relay writes so Hall ↔ AUX never passes through DLTS. Every H/L trigger jumper on H. Includes diagrams (`selector_schematic.py`), a detailed `BuildGuide.md`, the parts list (`bom/makeBom.py`, about $390), and the driver with tests against a fake board. **Not built**, not in any GUI. | `hardware/hallDltsSelector/`, `hallDltsSelector_Control.py`, `tests/test_hall_dlts_selector.py` |

Not committed at the time of writing (the owner will commit):
- Port search (2026-12-07): `portSearch.py`, `tests/test_port_search.py`, `docs/reference/portSearch.md`; edits to `DLTSGUI_MainWindow.py`, `runParamsTab.py`, `docs/README.md`, `docs/reference/DLTSGUI_MainWindow.md`, `docs/reference/runParamsTab.md`, `docs/optical_dlts_light_source.md`. On 2026-12-07 the MFIA (USB RNDIS, 192.168.176.30) first answered neither ping nor port 8004. After a power cycle, `benchmarks/hardware/hw_preflight.py` passed with the probes on sapphire (no sample): it connected, pushed the GUI defaults, and pulled 2^18 points × 1/2/10 reps in 12.6/12.7/14.3 s.
- HDS-4 revision 4 (2026-12-03): `hardware/hallDltsSelector/` (README, BuildGuide.md, bom/, the three diagrams), `hallDltsSelector_Control.py`, `tests/test_hall_dlts_selector.py`, `docs/reference/hallDltsSelector_Control.md`, and the HDS-4 lines of the hardware manual. The rev-3 `hardware/hallDltsSelector/BOM.csv` is replaced by `bom/`. `docs/DLTS_Software_Documentation.pdf` was rebuilt on 2026-12-07 (it includes HDS-4 rev 4 and the new portSearch page).
- `docs/hardware_manual/` (draft and 15 photos)
- `hardware/hallDltsSelector/`
- `hallDltsSelector_Control.py`
- `tests/test_hall_dlts_selector.py`
- this file, `AGENTS.md`, `CLAUDE.md`
- edits to `docs/planning/hall_dlts_merge_feasibility.md`

## 3. Next steps (in the owner's order)

1. **Hardware manual follow-ups:** fill the TBD items:
   - USB hub port map (§B4) and tubing map (§B5);
   - vacuum pump model;
   - whether the A/B selector boxes switch the shields;
   - the switch box and magnet-box firmware.

   When the light source is installed, change its marks from Planned to Installed and add photos.
2. **Light source commissioning** (owner, at the bench):
   - wire cables 21–26 of the draft;
   - check that the 33220A idles at 0 V in triggered burst (done 2026-12-09 on the scope, from the OCVD repository: −5 mV between pulses, 982 mV high for 1 V, edges 11–12 ns; pulse 136 ns after the MFIA Trigger Out 2 edge, 3 ns standard deviation; see `docs/reference/agilent33220A_Control.md`);
   - bench-test into a 3 Ω dummy load;
   - calibrate the Commanded Timing Offset against I_MON.
3. **Bench check of the temperature fixes:** connect on COM7, do one short ramp, close the program.
4. **Later, only when asked:**
   - build HDS-4 (rev 4, `hardware/hallDltsSelector/BuildGuide.md`) and wire it into the GUIs;
   - OCVD: design the OCVD box (electrical OCVD on SiC PiN, high injection) on the HDS-4 AUX path, then the software;
   - feasibility stages 1–3 (shared driver package, a single window for both apps, the combined sequencer);
   - an optical-fill Nt model in Trap Concentration.

## 4. Decisions the owner has made (do not re-open)

- **MFIA:** the bench runs in **2-terminal** mode (sample between P1/HCUR and P2/LCUR; HPOT unconnected; the LPOT→P3 cable is unused). The GUI default stays `0 - 4-Terminal`. **Do not change the default.**
- **HDS-4 rev 4 (2026-12-03):** three paths (Hall / DLTS / AUX) on all four contacts, 16 relays, BNC not triax, centre and shield switched, lowest cost. OCVD: electrical first (SiC PiN, ohmic anode and cathode, high injection), optical later; the MFIA has MF-F5M, not MF-DIG.
- **Selector knobs:** A = Hall, B = DLTS. The MFIA Trigger In 1 cable has a loose far end. The ultrasonic sensors on the magnet stage are wired to the magnet-box Arduino; leave them out for now.
- **Equipment names:** Instec C100W water pump, Instec LN2-P4C LN2 pump. The vacuum pump is oil-free; its model is still to be given.
- **Hardware manual audience:** users and builders. Procedures are those of the software (Hall or DLTS). Power-on order and sample limits depend on the sample and device. The manual gives device limits only.
- **Light source:**
  - Pulse source: the Agilent 33220A.
  - Modes: all modes are supported (optical fill, combined electrical + optical, steady light), and the design stays extensible for future electrical/optical methods.
  - Timing reference: I_MON on Aux In 2 is the default; commanded timing is selectable.
- **Merge:** no big-bang merge. Staged plan in the feasibility study.

## 5. Standing preferences for code (also in `AGENTS.md`)

- **Shared state in `dltsConfig.py`.** All cross-module/GUI state lives there as module globals: declared at module level and reset in `dltsConfig.init()`. Tabs build their UI against `dltsc.<name>`. Do not introduce classes or module-local state for GUI state, even when porting code written in another style. Instrument drivers are classes and import no app config.
- **Fits carry errors.** Every fit uses lmfit with per-point uncertainties as weights and reports the standard errors of all fitted and derived parameters. For models beyond linear, also offer a smoothing-spline alternative with bootstrap errors, selectable in the UI. Do not keep an unweighted fit just to match old numbers.
- **Temperature units:** Kelvin in the analysis tabs (Quick, Detailed, Trap Concentration); °C in the hardware tabs (Input Parameters, Live Tools, room-temperature dialog) "for now".
- **Trap concentration:**
  - Detailed Analysis has the Dr. Kayi v3.1 Et/σ corrections and a simple uncorrected Nt.
  - The Trap Concentration tab has the Nt physics (`dltsPhysics.py`) and reads traps from the last Detailed or Quick run.
  - `tests/test_kayi_v31_compat.py` compares the code with v3.1.
- **Hardware facts:** never guess a connection from a photo; list the uncertain ones back to the owner.

## 6. How to run and test

- **Python:** 3.13 (Anaconda). On the lab PCs it is `C:\Users\<user>\anaconda3\python.exe`. Packages: `pip install -r requirements.txt`.
- **Tests:** all offline, no hardware needed. About 300 tests; all pass as of 2026-11-24.

  ```
  python -m pytest -q -p no:cacheprovider
  ```

- **GUI:** `DLTSGUI.lnk` / `DLTSGUI.vbs`, or `python DLTSGUI_MainWindow.py`.
- **Git** may not be on PATH on the lab PC; GitHub Desktop's bundled git works.

## 7. Key documents

| Topic | File |
|---|---|
| Docs index | `docs/README.md` |
| Module reference | `docs/reference/*.md` |
| Running a DLTS experiment | `docs/running_a_dlts_experiment.md` |
| Light source software guide | `docs/optical_dlts_light_source.md` |
| Merge feasibility study | `docs/planning/hall_dlts_merge_feasibility.md` |
| Hardware connection draft | `docs/hardware_manual/connections_draft.md` |
| HDS-4 selector design | `hardware/hallDltsSelector/README.md` |
| Sibling repos | `HallProbe_Software` (Hall GUI), `BuiltLightSourceFor_O-DLTS_MCTS` (LED head and driver build/user docs), `InstrumentControlLibraries` (old loose drivers, unused) |
