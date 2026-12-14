# DLTS control software: documentation

Control and analysis software for deep-level transient spectroscopy on the Hall-probe
stage: a Zurich Instruments MFIA impedance analyzer and an Instec mK2000B temperature
controller, driven from one Tkinter GUI.

![Detailed Analysis on a 47-temperature run](images/gui_detailed_analysis.png)

## Guides

1. [Getting started](getting_started.md): requirements, installation, starting the GUI,
   repository layout.
2. [Running a DLTS experiment](running_a_dlts_experiment.md): every step in the GUI, from
   parameters to the Arrhenius result.
3. [Quick run examples](quick_run.md): four worked cases on real data, with the
   settings to use and the results to expect.
4. [Standalone instruments](standalone_instruments.md): the stage and the MFIA from
   Python scripts, without the GUI.
5. [Optical DLTS with the 365 nm light source](optical_dlts_light_source.md): wiring the
   Agilent 33220A and the LED driver, excitation methods, safety, commissioning.
6. [Hardware manual](hardware_manual/HardwareManual.md): the shared Hall / DLTS bench:
   equipment, safety, switching between Hall and DLTS, the complete cable table, port
   allocation, device limits, and planned upgrades (light source, HDS-4 selector).

All of these pages are also in one PDF, `docs/DLTS_Software_Documentation.pdf`. After
editing the docs, rebuild it with `python docs/build_docs_pdf.py` (needs Microsoft Edge;
it downloads mermaid.js for the diagram below).

## How the parts fit together

```mermaid
flowchart LR
    GUI[DLTSGUI_MainWindow] --> RP[runParamsTab<br/>Input Parameters]
    GUI --> LD[liveDataTab<br/>Live Tools]
    GUI --> QA[dataAnalysisTab<br/>Quick Analysis]
    GUI --> DA[detailedAnalysisTab<br/>Detailed Analysis]
    RP --> ZI[zurichInstruments_Control<br/>ziDevice: MFIA]
    RP --> TS[instecTempStage_Control<br/>mK2000B: stage]
    LD --> RUN[runDlts_Tools<br/>dltsRun]
    RUN --> ZI
    RUN --> TS
    RUN -->|p25p0.h5 / .txt| FILES[(run folder)]
    FILES --> IA[impedanceAnalysis_Tools<br/>impdData]
    FILES --> LD
    FILES --> DA
    IA --> LD
    IA --> QA
    CFG[dltsConfig<br/>shared state] -.-> RP & LD & QA & DA & RUN & ZI
```

## Reference: one page per module

Each page lists the module's constants and globals, every class, method and function
with its parameters and return value, how to call it, and known limitations.

| Module | What it is |
|---|---|
| [DLTSGUI_MainWindow](reference/DLTSGUI_MainWindow.md) | GUI entry point, tab construction, close and room-temperature return |
| [runParamsTab](reference/runParamsTab.md) | Input Parameters tab |
| [liveDataTab](reference/liveDataTab.md) | Live Tools tab: run control, live/offline plots, Qualitative Analysis of the running experiment, transient extractors |
| [dataAnalysisTab](reference/dataAnalysisTab.md) | Quick Analysis tab: Offline Data folder loader, rate windows and Arrhenius |
| [detailedAnalysisTab](reference/detailedAnalysisTab.md) | Detailed Analysis tab: multi-window analysis, maps, weighted fits |
| [runDlts_Tools](reference/runDlts_Tools.md) | `dltsRun`: the run sequence, Redo/Retake, file naming |
| [zurichInstruments_Control](reference/zurichInstruments_Control.md) | `ziDevice`: MFIA parameters, acquisition, file writers (same file as in the OCVD software) |
| [agilent33220A_Control](reference/agilent33220A_Control.md) | `awgDevice`: the Agilent 33220A for the LED head (and the OCVD head); same file as in the OCVD software |
| [instecTempStage_Control](reference/instecTempStage_Control.md) | `mK2000B`: stage ramps, stabilization, room return |
| [portSearch](reference/portSearch.md) | Start-up search for the temperature controller's serial port and the 33220A's VISA resource (by USB ID) |
| [impedanceAnalysis_Tools](reference/impedanceAnalysis_Tools.md) | `impdData`: reading, cleanup, emission selection, denoising, DLTS signals |
| [dltsConfig](reference/dltsConfig.md) | Shared globals, logging, GUI-label conversion |
| [convert_json_to_h5](reference/convert_json_to_h5.md) | JSON run folders to HDF5 |
| [convert_h5_to_text](reference/convert_h5_to_text.md) | One HDF5 step to a readable table or JSON |
| [data_formats](reference/data_formats.md) | Run folders, step files, runParams.txt, HDF5 layout, ZI CSV exports |
| [other_scripts](reference/other_scripts.md) | Legacy apps, tests, benchmarks |
| [hallDltsSelector_Control](reference/hallDltsSelector_Control.md) | `HallDltsSelector`: the planned HDS-4 Hall/DLTS/AUX/OPEN relay selector, rev 5 (StandardFirmata, like the Hall switch box) |

## Checking the software

```
python -m pytest tests -q
```

163 tests, all offline, about 40 s. The real-hardware benchmark and its stored report are
in `benchmarks/hardware/` (latest: `reports/HDF5_Hardware_Benchmark_2026-09-28.pdf`).
