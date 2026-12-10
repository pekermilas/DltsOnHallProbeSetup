import time
import json
import numpy as np
import os

from datetime import datetime

import warnings
warnings.filterwarnings("ignore", category=FutureWarning, module="uncertainties")

import dltsConfig as dltsc
import excitationTools as exT


def current_light_params():
    """Typed Light Source parameters as the GUI shows them now (so a run is
    checked against what is on screen), else the last pushed values, else the
    defaults (electrical DLTS) when there is no GUI."""
    param_vars = getattr(dltsc, 'l_params_vars', None) or {}
    if param_vars:
        values = {}
        for pName in param_vars:
            try:
                values[pName] = dltsc.recast_param_type('light', pName)
            except Exception:
                values[pName] = exT.DEFAULT_LIGHT_PARAMS.get(pName)
        return {**exT.DEFAULT_LIGHT_PARAMS, **values}
    pushed = getattr(dltsc, 'l_params_for_push', None) or {}
    return {**exT.DEFAULT_LIGHT_PARAMS, **pushed}


def _json_default(obj):
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, np.generic):
        return obj.item()
    return str(obj)


def _get_runtime_param_value(param_vars, param_name, fallback_bucket=None):
    """Read the current value from either the UI variables or the synced plain-value dict."""
    if fallback_bucket is not None and param_name in fallback_bucket:
        return fallback_bucket[param_name]

    if param_vars is None or param_name not in param_vars:
        return None

    try:
        return param_vars[param_name].get()
    except Exception:
        return param_vars[param_name]

class dltsRun:
    def __init__(self, fName=None):
        self.impDevice = None
        self.tempDevice = None
        self.impDeviceParams = None
        self.tempDeviceParams = None
        self.outputParams = None
        self.lightParams = None     # typed Light Source parameters (None = electrical DLTS)
        self.lightDevice = None     # agilent33220A_Control.awgDevice when the method uses the LED
        self.dataFolder = None
        self.runOutputFileType = None
        self.dataFileNames = None
        self.paramsFileName = None
        # self.livePlot = True
        # self.senseRunFailure = True
        # self.excludedRuns = []

        # Pause/resume/redo/retake bookkeeping.
        self.currentStepIndex = 0   # next tempGrid index the main sequence will run (resume point)
        self.stepStatus = {}        # tempGrid index -> 'pending'/'running'/'done'/'failed'/'paused'
        self._everPulled = False    # tracks whether ANY pull has happened yet on this device
                                     # connection, regardless of which tempGrid index it was --
                                     # factory_reset() is skipped only for the very first one

    def check_device_connections(self):
        if hasattr(dltsc, 'impDev') and hasattr(dltsc, 'tempDev'):
            if dltsc.impDev is None and dltsc.tempDev is None:
                print("Error: Impedance Analyzer device and temperature stage device are not connected.")
                returnVal = [0, 0]
            if not dltsc.impDev is None and dltsc.tempDev is None:
                print("Error: Temperature controller device is not connected.")
                returnVal = [1, 0]
            if dltsc.impDev is None and not dltsc.tempDev is None:
                print("Error: Impedance Analyzer device is not connected.")
                returnVal = [0, 1]
            if not dltsc.impDev is None and not dltsc.tempDev is None:
                print("Impedance Analyzer device and temperature stage device are connected.")
                self.impDevice = dltsc.impDev
                self.tempDevice = dltsc.tempDev
                returnVal = [1, 1]

        if hasattr(dltsc, 'impDev') and not hasattr(dltsc, 'tempDev'):
            if dltsc.impDev is None:
                print("Error: Impedance Analyzer device is not connected and "
                      "temperature stage device does not exist.")
                returnVal = [0, -1]
            if not dltsc.impDev is None:
                print("Error: Temperature controller device does not exist.")
                returnVal = [1, -1]

        if not hasattr(dltsc, 'impDev') and hasattr(dltsc, 'tempDev'):
            if dltsc.tempDev is None:
                print("Error: Temperature controller device is not connected and "
                      "impedance analyzer device does not exist.")
                returnVal = [-1, 0]
            if not dltsc.tempDev is None:
                print("Error: Impedance analyzer device does not exist.")
                returnVal = [-1, 1]

        if not hasattr(dltsc, 'impDev') and not hasattr(dltsc, 'tempDev'):
            print("Error: Impedance Analyzer device and Temperature controller device do not exist.")
            returnVal = [-1, -1]

        return returnVal

    def check_device_parameters(self, device='impDev'):
        if device == 'impDev':
            self.impDeviceParams = dict()
            impfail = []
            param_vars = getattr(dltsc, 'z_params_vars', {})
            push_values = getattr(dltsc, 'z_params_for_push', {})
            if hasattr(dltsc, 'z_params_vars'):
                for p in param_vars:
                    value = _get_runtime_param_value(param_vars, p, push_values)
                    self.impDeviceParams[p] = value
                    if value is None:
                        impfail.append(p)
            else:
                dltsc.log_to_textbox("Error: Impedance analyzer parameters do not exist.")

            if len(impfail)>0:
                for f in impfail:
                    dltsc.log_to_textbox("Error: Parameter " + str(f) + " does not exist.")
            return len(impfail)

        if device == 'tempDev':
            self.tempDeviceParams = dict()
            tempfail = []
            param_vars = getattr(dltsc, 't_params_vars', {})
            push_values = getattr(dltsc, 't_params_for_push', {})
            if hasattr(dltsc, 't_params_vars'):
                for p in param_vars:
                    value = _get_runtime_param_value(param_vars, p, push_values)
                    self.tempDeviceParams[p] = value
                    if value is None:
                        tempfail.append(p)
            else:
                dltsc.log_to_textbox("Error: Temperature controller parameters do not exist.")

            if len(tempfail) > 0:
                for f in tempfail:
                    dltsc.log_to_textbox("Error: Parameter " + str(f) + " does not exist.")
            return len(tempfail)

        if device == 'output':
            self.outputParams = dict()
            outputfail = []
            param_vars = getattr(dltsc, 'd_params_vars', {})
            if hasattr(dltsc, 'd_params_vars'):
                for p in param_vars:
                    value = _get_runtime_param_value(param_vars, p)
                    self.outputParams[p] = value
                    if value is None:
                        outputfail.append(p)
            else:
                dltsc.log_to_textbox("Error: Output parameters do not exist.")
            if len(outputfail) > 0:
                for f in outputfail:
                    dltsc.log_to_textbox("Error: Parameter " + str(f) + " does not exist.")
            return len(outputfail)

    def check_setup(self):
        returnVal = 0
        # 1. Check if devices exists, if not report error
        device_status = self.check_device_connections()
        if sum(device_status) < 2:
            dltsc.log_to_textbox("Error: One or more devices are not connected.")
            returnVal -= 1
        else:
            dltsc.log_to_textbox("All devices are connected.")
            returnVal += 1
        # 2. Check device parameters and I/O parameters, report the errors if any
        param_status = self.check_device_parameters('impDev')
        param_status += self.check_device_parameters('tempDev')
        param_status += self.check_device_parameters('output')
        if param_status > 0:
            dltsc.log_to_textbox("Error: One or more device parameters are not set.")
            returnVal -= 1
        else:
            dltsc.log_to_textbox("All device parameters are set.")
            returnVal += 1
        # 3. Light source: only when the excitation method uses the LED.
        if self.check_light_source() != 0:
            returnVal -= 1

        return returnVal

    def check_light_source(self):
        """Validate the Light Source settings against the MFIA timing and, when
        the method uses the LED, require a connected 33220A. 0 = ready."""
        self.lightParams = current_light_params()
        method = exT.method_info(self.lightParams)
        errors = exT.validate(self.lightParams, self.impDeviceParams or {})
        if method['awg'] is not None:
            lightDev = getattr(dltsc, 'lightDev', None)
            if lightDev is None or not getattr(lightDev, 'state', False):
                errors.append("Light source (33220A) is not connected.")
            self.lightDevice = lightDev
        else:
            self.lightDevice = None
        for err in errors:
            dltsc.log_to_textbox(f"Error: {err}")
        if not errors and method['awg'] is not None:
            dltsc.log_to_textbox(f"Excitation: {method['name']}. Check the LED driver's arming switch is ON.")
        return len(errors)

    def _push_effective_mfia_params(self):
        """Push the MFIA parameters this excitation method needs (an optical
        fill holds the bias at its reverse level). Stored in
        dltsc.z_params_effective, which ziDevice.set_param_value() prefers, so
        every reload_params() after a factory_reset() keeps them."""
        # From the typed values pushed at Connect / Apply (the GUI strings are
        # not pushable). None for methods that keep the GUI values.
        typed = getattr(dltsc, 'z_params_for_push', None) or {}
        effective = exT.mfia_override(typed, self.lightParams) if typed else None
        dltsc.z_params_effective = effective
        impDev = self.impDevice
        if effective is None or getattr(impDev, 'session', None) is None:
            return
        for pName in list(impDev.params):
            if pName in effective:
                impDev.set_param_value(pName, effective)
                impDev.push_param_to_device(pName)

    def write_run_params(self):
        """runParams.txt: written when the run starts (the live analysis needs
        the excitation method and timing while the run is going) and again
        when it finishes."""
        if self.paramsFileName is None:
            return
        with open(self.paramsFileName, 'w') as f:
            json.dump(self._current_run_params(), f, indent=4, default=_json_default)

    def init_experiment(self):
        hardware_status = self.check_setup()
        if hardware_status < 2:
            dltsc.log_to_textbox("Error: Cannot initialize experiment. Hardware is not ready.")
            return -1
        else:
            dltsc.log_to_textbox("1. Hardware initialized.")
            self.tempDevice.set_temp_grid()
            dltsc.log_to_textbox("2. Temperature grid set.")

            rootFolder = str(self.outputParams.get('Data Root Folder') or '').strip()
            # An empty root used to give '\\MMDDYY\\HHMMSS\\', i.e. a run folder at
            # the root of the current drive; a relative one lands wherever the GUI
            # was started. Refuse both before anything is created.
            if not rootFolder or not os.path.isabs(rootFolder):
                dltsc.log_to_textbox(
                    "Error: Data Root Folder is not set" if not rootFolder else
                    f"Error: Data Root Folder '{rootFolder}' is not a full path")
                dltsc.log_to_textbox("Choose it with Browse... on the Input Parameters tab, then Apply + Push Params.")
                return -1
            outputType = str(self.outputParams['Data File Format']).strip().lower()
            if outputType == 'json':
                ext = '.json'
            elif outputType == 'hdf5':
                ext = '.h5'
            elif outputType == 'txt':
                ext = '.txt'
            else:
                ext = '.json'

            # Root\MMDDYY\HHMMSS\
            timeAndDate = datetime.now()
            subFolder = os.path.join(rootFolder, timeAndDate.strftime('%m%d%y'), timeAndDate.strftime('%H%M%S'))
            try:
                os.makedirs(subFolder, exist_ok=True)
            except OSError as exc:
                dltsc.log_to_textbox(f"Error: cannot create the run folder {subFolder}: {exc}")
                return -1

            self.runOutputFileType = outputType
            self.dataFolder = subFolder

            fName = []
            for i in range(len(dltsc.tempDev.tempGrid)):
                if '-' in str(dltsc.tempDev.tempGrid[i]):
                   prefix = 'n'
                else:
                   prefix = 'p'
                fName.append(os.path.join(self.dataFolder, prefix +
                            str(np.abs(dltsc.tempDev.tempGrid[i])).replace('.','p') + ext))
            self.dataFileNames = fName
            self.paramsFileName = os.path.join(self.dataFolder, 'runParams.txt')

            # Publish this run's file manifest so liveDataTab.py can watch for
            # each temperature's file without reaching into this instance.
            dltsc.run_dataFolder = self.dataFolder
            dltsc.run_startTime = timeAndDate
            dltsc.run_dataFileNames = list(self.dataFileNames)
            dltsc.run_outputFileType = self.runOutputFileType

            dltsc.log_to_textbox("3. Output file names set.")
            self._push_effective_mfia_params()
            try:
                self.write_run_params()
            except OSError as exc:
                dltsc.log_to_textbox(f"Warning: could not write runParams.txt at the start of the run: {exc}")
            return 0

    def _read_stage_temp(self):
        """Measured stage temperature (C), or None if the controller can't be read.
        Only used as HDF5 metadata, so a failed read must not fail the step."""
        try:
            return self.tempDevice.read_temp()
        except Exception:
            return None

    def _current_run_params(self):
        """The merged device + output (+ light source) parameters, as also
        written to runParams.txt."""
        if self.impDeviceParams is not None and self.tempDeviceParams is not None and self.outputParams is not None:
            merged = {**self.impDeviceParams, **self.tempDeviceParams, **self.outputParams}
            if self.lightParams is not None:
                merged.update(self.lightParams)
            return merged
        return {}

    def _run_single_step(self, i, deleteFirst=False):
        """Acquire and write the data for tempGrid index i. Shared by the main
        sequential run and by redo/retake, which call this for arbitrary,
        possibly out-of-order indices.
        """
        tempDev = self.tempDevice
        impdDev = self.impDevice

        if deleteFirst and self.dataFileNames is not None:
            fPath = self.dataFileNames[i]
            try:
                if os.path.exists(fPath):
                    os.remove(fPath)
                    dltsc.log_to_textbox(f"Removed existing data file for T = {tempDev.tempGrid[i]} C.")
            except Exception as exc:
                dltsc.log_to_textbox(f"Warning: could not remove existing data file for T = {tempDev.tempGrid[i]} C: {exc}")

        self.stepStatus[i] = 'running'
        ramp = tempDev.tRamp
        delay = tempDev.tStableDelay
        moveStatus = tempDev.go_to_temp(tempDev.tempGrid[i], ramp, delay)
        if dltsc.run_abortRequested or moveStatus == -1:
            # GUI closing (or the stage was aborted, e.g. by a watchdog): the
            # stage is no longer holding this set-point, so don't acquire.
            self.stepStatus[i] = 'aborted'
            return 'aborted'
        time.sleep(1)
        # factory_reset() is skipped only for the very first pull this device
        # connection has ever done (right after setup); any later pull --
        # whether the next step in sequence, a resume, or an out-of-order
        # redo/retake of an EARLIER step -- resets first for a clean read.
        if self._everPulled:
            impdDev.device.factory_reset()
        impdDev.reload_params()

        numPoints = 2 ** dltsc.recast_param_type('output', 'Number of Points (power of 2)')
        numReps = dltsc.recast_param_type('output', 'Number of Reps')
        outType = str(self.runOutputFileType).strip().lower()
        if outType in ('txt', 'json', 'hdf5'):
            fName = self.dataFileNames[i]
            # Stage temperature is read before and after the acquisition and
            # averaged; it is only recorded as HDF5 metadata.
            stageTs = [self._read_stage_temp()]
            data = self._acquire_with_light(impdDev, numPoints, numReps)
            stageTs.append(self._read_stage_temp())
            stageTs = [t for t in stageTs if t is not None]
            stageT = sum(stageTs) / len(stageTs) if stageTs else None
            if dltsc.run_abortRequested:
                # The GUI was closed during this acquisition and the stage
                # started ramping to room temperature part-way through it, so
                # this data wasn't taken at a stable temperature: discard it
                # rather than write a file that looks valid.
                self.stepStatus[i] = 'aborted'
                dltsc.log_to_textbox(f"Discarded T = {tempDev.tempGrid[i]} C data: GUI closed during acquisition.")
                return 'aborted'
            if outType == 'hdf5':
                impdDev.writeDataH5(data, fName,
                                    setpoint_C=tempDev.tempGrid[i],
                                    stage_temperature_C=stageT,
                                    runParams=self._current_run_params())
            else:
                impdDev.writeDataJson(data, fName)

        self._everPulled = True
        self.stepStatus[i] = 'done'
        return 0

    def _acquire_with_light(self, impdDev, numPoints, numReps):
        """pull_data() with the LED driven as the excitation method asks: the
        33220A is configured and its output switched on just before the
        acquisition and always switched off after it, so the LED only ever
        runs while data is being taken. An optical-fill step gets its
        PulseReference channel (the LED pulse timing the analysis uses)."""
        light = self.lightParams or {}
        settings = exT.awg_settings(light)
        lightDev = self.lightDevice
        pullArgs = dict(plot=False, trigger=True, numPoints=numPoints, numReps=numReps)
        if exT.records_imon(light):
            pullArgs['recordAuxIn2'] = True
        zParams = self.impDeviceParams or {}

        if settings['mode'] == 'off':
            if lightDev is not None:
                lightDev.led_off()
            return impdDev.pull_data(**pullArgs)

        if lightDev is None:
            raise RuntimeError("the excitation method uses the LED, but no 33220A is connected")
        try:
            # The shared 33220A driver returns 0 / -1 (reason in lastError); a
            # failure still fails the step, with the LED off (finally below).
            if lightDev.apply_settings(settings, cycleS=exT.cycle_period_s(zParams)) != 0:
                raise RuntimeError(f"light source set-up failed: {lightDev.lastError}")
            if lightDev.output(True) != 0:
                raise RuntimeError(f"light source output not switched on: {lightDev.lastError}")
            data = impdDev.pull_data(**pullArgs)
        finally:
            lightDev.led_off()

        reference = exT.build_pulse_reference(data, light, zParams)
        if reference is not None:
            data[exT.PULSE_REFERENCE_CHANNEL] = reference
        return data

    def run_experiment(self, indices=None, deleteFirst=False):
        """Run the experiment.

        indices=None (the default) runs the full temperature grid in order,
        starting from self.currentStepIndex -- 0 on a fresh run, or wherever
        a previous pause left off, so calling this again after a pause simply
        resumes rather than needing a separate "restart" code path. Between
        each step it checks dltsc.run_pauseRequested; if set, it records the
        NEXT index to resume from in self.currentStepIndex and returns
        'paused' without advancing further, leaving devices connected and
        the temperature grid untouched (unlike stopping the run) so a resume
        picks up exactly where it left off.

        indices=[...] (redo / remove & retake) instead runs ONLY those
        tempGrid indices, in ascending temperature order (fewer thermal
        cycles back and forth than the selection's original order), without
        touching self.currentStepIndex -- it doesn't affect where the main
        sequence would resume from. deleteFirst=True additionally deletes
        each index's existing data file before reacquiring it ("remove &
        retake"); deleteFirst=False just overwrites it in place ("redo").

        Returns 'completed', 'paused', 'error', or 'aborted' (the GUI is
        closing -- dltsc.run_abortRequested -- see DLTSGUI_MainWindow.on_closing).
        """
        tempDev = self.tempDevice
        runIndices = sorted(indices) if indices is not None else range(self.currentStepIndex, len(tempDev.tempGrid))
        isMainSequence = indices is None

        try:
            for i in runIndices:
                if dltsc.run_abortRequested:
                    return 'aborted'
                if isMainSequence and dltsc.run_pauseRequested:
                    self.currentStepIndex = i
                    self.stepStatus[i] = 'paused'
                    dltsc.log_to_textbox(f"Run paused before T = {tempDev.tempGrid[i]} C (step {i + 1}/{len(tempDev.tempGrid)}).")
                    return 'paused'

                if self._run_single_step(i, deleteFirst=deleteFirst) == 'aborted':
                    return 'aborted'

                if isMainSequence:
                    self.currentStepIndex = i + 1
        except Exception as exc:
            if 0 <= i < len(tempDev.tempGrid):
                self.stepStatus[i] = 'failed'
            dltsc.log_to_textbox(f"Error during step T = {tempDev.tempGrid[i]} C: {exc}")
            return 'error'

        return 'completed'

    def finish_experiment(self):
        tempDev = self.tempDevice
        impdDev = self.impDevice

        if self.lightDevice is not None:
            self.lightDevice.led_off()
        self.write_run_params()

        # The return to room temperature is no longer done here: this runs on
        # the Tk main thread, and waiting out the ramp froze the GUI for
        # minutes. liveDataTab._return_to_room_temp_async() calls
        # return_to_room_temp() on a background thread instead.
        dltsc.log_to_textbox("Run complete: devices remain connected for the next run until the GUI is closed.")
        return 0

    def return_to_room_temp(self):
        """Ramp the stage back to the Room Temperature (C) / Room Ramp (C/min)
        set on the Input Parameters tab and wait until it gets there. Blocking
        (polls the controller), so call it from a background thread. Returns
        the controller's status: 0 reached, 1 gave up waiting, -1 failed/not connected.
        """
        tempDev = self.tempDevice
        if tempDev is None:
            return -1
        Tr, ramp = tempDev.Troom, tempDev.roomRamp
        dltsc.log_to_textbox(f"Returning stage to room temperature: {Tr} C at {ramp} C/min...")
        try:
            status = tempDev.go_to_room_temp(Tr=Tr, ramp=ramp)
        except Exception as exc:
            dltsc.log_to_textbox(f"Warning: could not return stage to room temperature: {exc}")
            return -1
        if status == 0:
            dltsc.log_to_textbox(f"Stage is at room temperature ({Tr} C).")
        elif status == 1:
            dltsc.log_to_textbox(f"Warning: stage did not settle at {Tr} C in the expected time; "
                                 f"it is still ramping/holding toward {Tr} C.")
        else:
            dltsc.log_to_textbox("Warning: temperature controller not connected; stage was not returned to room temperature.")
        return status
        
        
        
        
        
        
        
