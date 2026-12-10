"""The 365 nm LED light source (Agilent 33220A) for O-DLTS / MCTS: excitation
methods (excitationTools), the run sequence switching the LED around each
acquisition, and the analysis finding optical-fill transients from
PulseReference. The 33220A driver's own tests are in tests/test_agilent_awg.py
(the same file as in the OCVD software)."""
import json
import os
from types import SimpleNamespace

import h5py
import numpy as np
import pytest

import dltsConfig as dltsc
import excitationTools as exT
import runDlts_Tools as rdT
import zurichInstruments_Control as ziC
import impedanceAnalysis_Tools as iaT
import liveDataTab as ldT
import detailedAnalysisTab as daT
from conftest import SAMPLE_DT_S, make_step, step_file_name

Z = {'State Enable Time': 0.5, 'State Disable Time': 0.001, 'Aux Output Scale': -5.0,
     'Aux Output Offset': 0.0, 'Aux Output Lower Limit': -10.0, 'Aux Output Upper Limit': 5.0}


def light(method, **over):
    return {**exT.DEFAULT_LIGHT_PARAMS, 'Excitation Method': method,
            'AWG VISA Resource': 'USB0::FAKE::INSTR', **over}


# --- excitationTools -----------------------------------------------------------

def test_electrical_method_needs_nothing_and_changes_nothing():
    params = light(exT.METHOD_ELECTRICAL, **{'AWG VISA Resource': ''})
    assert exT.validate(params, Z) == []
    assert exT.awg_settings(params) == {'mode': 'off'}
    assert exT.mfia_override(Z, params) is None
    assert exT.effective_mfia_params(Z, params) == Z
    assert not exT.records_imon(params)


def test_optical_fill_holds_the_bias_at_the_reverse_level():
    eff = exT.effective_mfia_params(Z, light(exT.METHOD_OPTICAL))
    assert eff['Aux Output Scale'] == 0.0
    assert eff['Aux Output Offset'] == -5.0          # Offset + Scale: the reverse-bias level
    assert Z['Aux Output Scale'] == -5.0            # the GUI's values are untouched


def test_optical_fill_reverse_level_respects_the_aux_limits():
    eff = exT.effective_mfia_params({**Z, 'Aux Output Lower Limit': -3.0}, light(exT.METHOD_OPTICAL))
    assert eff['Aux Output Offset'] == -3.0


@pytest.mark.parametrize('current,rangeCode,volts', [(10.0, exT.RANGE_100MA, 0.4), (100.0, exT.RANGE_100MA, 4.0),
                                                     (100.0, exT.RANGE_1A, 0.4), (1000.0, exT.RANGE_1A, 4.0)])
def test_current_to_ctrl_volts(current, rangeCode, volts):
    settings = exT.awg_settings(light(exT.METHOD_OPTICAL, **{'LED Pulse Current': current,
                                                            'LED Driver Range': rangeCode}))
    assert settings['mode'] == 'pulse'
    assert settings['highV'] == pytest.approx(volts)
    assert settings['limitHighV'] <= exT.CTRL_FULL_SCALE_V


def test_steady_light_is_a_dc_level():
    settings = exT.awg_settings(light(exT.METHOD_STEADY_LIGHT, **{'LED Steady Current': 5.0}))
    assert settings == {'mode': 'dc', 'dcV': pytest.approx(0.2), 'limitHighV': pytest.approx(0.2)}


@pytest.mark.parametrize('method,over,fragment', [
    (exT.METHOD_OPTICAL, {'LED Pulse Current': 150.0}, 'at most 100 mA'),
    (exT.METHOD_OPTICAL, {'LED Pulse Width': 0.0}, 'Width must be above 0'),
    (exT.METHOD_OPTICAL, {'LED Pulse Delay': 0.4, 'LED Pulse Width': 0.2}, 'must end before the next'),
    (exT.METHOD_OPTICAL, {'LED Driver Range': exT.RANGE_1A, 'LED Pulse Current': 1000.0, 'LED Pulse Width': 0.2},
     'thermal limit'),
    (exT.METHOD_ELECTRICAL_OPTICAL, {'LED Pulse Width': 0.002}, 'fit inside the electrical fill'),
    (exT.METHOD_STEADY_LIGHT, {'LED Driver Range': exT.RANGE_1A, 'LED Steady Current': 500.0}, 'at most 200 mA'),
    (exT.METHOD_OPTICAL, {'AWG VISA Resource': ''}, 'VISA resource'),
])
def test_validate_refuses_unsafe_or_inconsistent_settings(method, over, fragment):
    errors = exT.validate(light(method, **over), Z)
    assert any(fragment in e for e in errors), errors


def test_validate_accepts_a_normal_optical_setting():
    assert exT.validate(light(exT.METHOD_OPTICAL, **{'LED Pulse Width': 0.001}), Z) == []


def test_i_mon_reference_always_records_aux_in_2():
    assert exT.records_imon(light(exT.METHOD_OPTICAL, **{'Record I_MON': 0}))
    assert not exT.records_imon(light(exT.METHOD_OPTICAL, **{'Record I_MON': 0,
                                                             'Optical Timing Reference': exT.REF_COMMANDED}))
    assert exT.records_imon(light(exT.METHOD_ELECTRICAL_OPTICAL, **{'Record I_MON': 1}))


def test_commanded_marker_marks_each_led_pulse():
    params = light(exT.METHOD_OPTICAL, **{'LED Pulse Delay': 0.002, 'LED Pulse Width': 0.001,
                                         'Commanded Timing Offset': 0.0005})
    t = np.arange(0, 1.5, 1e-4)
    marker = exT.commanded_marker(t, params, Z)
    rising = t[1:][np.diff(marker) > 0]
    assert rising == pytest.approx([0.0025, 0.5035, 1.0045], abs=1.5e-4)   # every 501 ms cycle
    assert marker.sum() * 1e-4 == pytest.approx(3 * 0.001, rel=0.15)


def test_commanded_marker_never_loses_a_pulse_shorter_than_a_sample():
    params = light(exT.METHOD_OPTICAL, **{'LED Pulse Width': 1e-6})
    t = np.arange(0, 1.6, SAMPLE_DT_S)
    assert np.count_nonzero(np.diff(exT.commanded_marker(t, params, Z)) > 0) >= 3


def test_run_timing_electrical_and_optical():
    assert exT.run_timing(Z) == pytest.approx((1.0, 500.0))
    optical = {**Z, **light(exT.METHOD_OPTICAL, **{'LED Pulse Width': 0.0002})}
    assert exT.run_timing(optical) == pytest.approx((0.2, 500.8))
    assert exT.run_timing({}) is None


def test_old_run_params_read_as_electrical():
    assert exT.method_of({'State Enable Time': 0.5}) == exT.METHOD_ELECTRICAL
    assert exT.method_of({'Excitation Method': 'nonsense'}) == exT.METHOD_ELECTRICAL


# --- 33220A driver: tests/test_agilent_awg.py (the same file as in the OCVD software) ---


# --- run sequence ------------------------------------------------------------------

class RecordingAwg:
    """Stands in for awgDevice in a run: records the order of calls."""
    def __init__(self, events):
        self.events = events
        self.state = True

    def apply_settings(self, settings, cycleS=None):
        self.events.append(('apply', settings['mode'], cycleS))
        return 0

    def output(self, on):
        self.events.append(('output', on))
        return 0

    def led_off(self):
        self.events.append(('off',))
        return True


class StepImpDev(ziC.ziDevice):
    def __init__(self, steps, events, fail=False):
        self.steps, self.events, self.fail = list(steps), events, fail
        self.device = SimpleNamespace(factory_reset=lambda: None)
        self.session = None

    def reload_params(self):
        pass

    def pull_data(self, plot=False, trigger=True, numPoints=None, numReps=None, recordAuxIn2=False):
        self.events.append(('pull', recordAuxIn2))
        if self.fail:
            raise IOError('DAQ failed')
        return self.steps.pop(0)


class FakeTempDev:
    tRamp, tStableDelay = 5, 0

    def __init__(self, grid):
        self.tempGrid = grid

    def go_to_temp(self, T, ramp, delay):
        pass

    def read_temp(self):
        return None


@pytest.fixture
def run_state(monkeypatch):
    monkeypatch.setattr(dltsc, 'log_to_textbox', lambda m: None)
    monkeypatch.setattr(dltsc, 'recast_param_type', lambda dev, name: 6 if 'Points' in name else 1)
    monkeypatch.setattr(dltsc, 'run_abortRequested', False)
    monkeypatch.setattr(dltsc, 'run_pauseRequested', False)


def optical_step(T, seed=0, imon_level=None):
    """An optical-fill acquisition: constant reverse bias in AuxInput1, the LED
    pulses (where make_step's electrical fill was) in AuxInput2 = I_MON."""
    step = make_step(T, n=2 ** 15, seed=seed, rb_ms=50.0)
    ledOn = step['AuxInput1'] > -2.5
    step['AuxInput2'] = np.where(ledOn, imon_level if imon_level is not None else 0.01, 0.0)
    step['AuxInput1'] = np.full_like(step['AuxInput1'], -5.0)
    return step


def make_optical_run(folder, grid, steps, events, params, fail=False):
    run = rdT.dltsRun()
    run.tempDevice = FakeTempDev(grid)
    run.impDevice = StepImpDev(steps, events, fail=fail)
    run.lightDevice = RecordingAwg(events)
    run.lightParams = params
    run.runOutputFileType = 'hdf5'
    run.dataFileNames = [os.path.join(folder, step_file_name(T, '.h5')) for T in grid]
    run.impDeviceParams = {**Z, 'State Enable Time': 0.05}
    run.tempDeviceParams, run.outputParams = {}, {'Data File Format': 'HDF5'}
    return run


def test_led_is_on_only_during_each_acquisition(run_state, tmp_path):
    events = []
    params = light(exT.METHOD_OPTICAL)
    run = make_optical_run(str(tmp_path), [25.0, 50.0], [optical_step(25.0), optical_step(50.0, 1)], events, params)
    assert run.run_experiment() == 'completed'
    assert events == [('apply', 'pulse', pytest.approx(0.051)), ('output', True), ('pull', True), ('off',)] * 2


def test_led_is_switched_off_when_the_acquisition_fails(run_state, tmp_path):
    events = []
    run = make_optical_run(str(tmp_path), [25.0], [], events, light(exT.METHOD_OPTICAL), fail=True)
    assert run.run_experiment() == 'error'
    assert events[-1] == ('off',) and ('output', True) in events


class RefusingAwg(RecordingAwg):
    """The shared 33220A driver returns -1 when the instrument refuses a set-up."""
    lastError = '33220A pulse set-up rejected: -222,"Data out of range"'

    def apply_settings(self, settings, cycleS=None):
        super().apply_settings(settings, cycleS)
        return -1


def test_refused_led_setup_fails_the_step_with_the_led_off(run_state, tmp_path):
    events = []
    run = make_optical_run(str(tmp_path), [25.0], [optical_step(25.0)], events, light(exT.METHOD_OPTICAL))
    run.lightDevice = RefusingAwg(events)
    assert run.run_experiment() == 'error'
    assert ('output', True) not in events and ('pull', True) not in events
    assert events[-1] == ('off',)


def test_led_pulse_delay_must_be_zero_on_the_bench_33220a():
    errors = exT.validate(light(exT.METHOD_OPTICAL, **{'LED Pulse Delay': 0.002, 'LED Pulse Width': 0.001}), Z)
    assert any('no trigger delay' in e for e in errors)
    assert exT.validate(light(exT.METHOD_OPTICAL, **{'LED Pulse Width': 0.001}), Z) == []


def test_current_z_params_order_for_the_mfia_driver(monkeypatch):
    class Var:
        def __init__(self, v):
            self.v = v

        def get(self):
            return self.v

    monkeypatch.setattr(dltsc, 'z_params_vars', {'Oscillation Frequency': Var('501000'),
                                                 'Aux Output Scale': Var('-5')}, raising=False)
    monkeypatch.setattr(dltsc, 'z_params_for_push', {'Oscillation Frequency': 1000.0, 'Aux Output Scale': -5.0},
                        raising=False)
    monkeypatch.setattr(dltsc, 'z_params_effective', {'Aux Output Scale': 0.0}, raising=False)
    assert dltsc.current_z_params() == {'Oscillation Frequency': 1000.0, 'Aux Output Scale': 0.0}
    dev = ziC.ziDevice(paramSource=dltsc.current_z_params)
    dev.set_param_value('Aux Output Scale')            # as reload_params() after a factory reset
    assert dev.params['Aux Output Scale'] == 0.0       # the optical-fill value is kept


def test_electrical_run_never_switches_the_led_on(run_state, tmp_path):
    events = []
    run = make_optical_run(str(tmp_path), [25.0], [make_step(25.0, n=64)], events, light(exT.METHOD_ELECTRICAL))
    assert run.run_experiment() == 'completed'
    assert ('output', True) not in events and ('pull', False) in events


def test_optical_files_carry_imon_and_the_pulse_reference(run_state, tmp_path):
    events = []
    params = light(exT.METHOD_OPTICAL)          # 10 mA on the 100 mA range -> I_MON 0.1 V... at 10 V/A
    step = optical_step(25.0, imon_level=0.1)
    run = make_optical_run(str(tmp_path), [25.0], [step], events, params)
    assert run.run_experiment() == 'completed'
    rec = iaT.read_h5_record(run.dataFileNames[0])
    assert np.array_equal(rec['AuxInput2'], step['AuxInput2'])
    assert set(np.unique(np.round(rec['PulseReference'], 6))) == {0.0, 1.0}   # normalized to the set current


def test_imon_reference_without_imon_fails_the_step(run_state, tmp_path):
    events = []
    step = optical_step(25.0)
    del step['AuxInput2']
    run = make_optical_run(str(tmp_path), [25.0], [step], events, light(exT.METHOD_OPTICAL))
    assert run.run_experiment() == 'error'


def test_commanded_reference_is_written_without_imon(run_state, tmp_path):
    events = []
    step = optical_step(25.0)
    del step['AuxInput2']
    params = light(exT.METHOD_OPTICAL, **{'Optical Timing Reference': exT.REF_COMMANDED, 'Record I_MON': 0})
    run = make_optical_run(str(tmp_path), [25.0], [step], events, params)
    assert run.run_experiment() == 'completed'
    assert ('pull', False) in events
    assert iaT.read_h5_record(run.dataFileNames[0])['PulseReference'].max() == 1.0


def test_run_params_are_written_at_the_start_with_the_light_settings(tmp_path, monkeypatch):
    class Var:
        def __init__(self, v): self.v = v
        def get(self): return self.v

    class GridStage:
        tempGrid = np.array([25.0])
        def set_temp_grid(self): pass

    monkeypatch.setattr(dltsc, 'log_to_textbox', lambda m: None)
    monkeypatch.setattr(dltsc, 'impDev', object(), raising=False)
    monkeypatch.setattr(dltsc, 'tempDev', GridStage(), raising=False)
    monkeypatch.setattr(dltsc, 'lightDev', RecordingAwg([]), raising=False)
    monkeypatch.setattr(dltsc, 'z_params_vars', {k: Var(str(v)) for k, v in Z.items()}, raising=False)
    monkeypatch.setattr(dltsc, 'z_params_for_push', dict(Z), raising=False)
    monkeypatch.setattr(dltsc, 'z_params_effective', None, raising=False)
    monkeypatch.setattr(dltsc, 't_params_vars', {'Initial Temperature (C)': Var('25')}, raising=False)
    monkeypatch.setattr(dltsc, 'd_params_vars', {'Data File Format': Var('HDF5'), 'Data Root Folder': Var(str(tmp_path))},
                        raising=False)
    params = light(exT.METHOD_OPTICAL)
    monkeypatch.setattr(dltsc, 'l_params_vars', {}, raising=False)
    monkeypatch.setattr(dltsc, 'l_params_for_push', params, raising=False)

    run = rdT.dltsRun()
    assert run.init_experiment() == 0
    with open(run.paramsFileName) as f:
        saved = json.load(f)
    assert saved['Excitation Method'] == exT.METHOD_OPTICAL and saved['LED Pulse Width'] == 0.001
    # The MFIA keeps the optical override on every reload after a factory reset.
    assert dltsc.z_params_effective['Aux Output Scale'] == 0.0


def test_optical_run_refuses_to_start_without_the_awg(tmp_path, monkeypatch):
    log = []
    monkeypatch.setattr(dltsc, 'log_to_textbox', log.append)
    monkeypatch.setattr(dltsc, 'lightDev', None, raising=False)
    monkeypatch.setattr(dltsc, 'l_params_vars', {}, raising=False)
    monkeypatch.setattr(dltsc, 'l_params_for_push', light(exT.METHOD_OPTICAL), raising=False)
    run = rdT.dltsRun()
    run.impDeviceParams = dict(Z)
    assert run.check_light_source() > 0
    assert any('not connected' in m for m in log)


# --- analysis ----------------------------------------------------------------------

@pytest.fixture
def optical_and_electrical_folders(tmp_path):
    """The same acquisitions stored as an electrical run and as an optical-fill
    run (bias constant, the fill timing only in PulseReference)."""
    dev = ziC.ziDevice.__new__(ziC.ziDevice)
    temps = [-10.0, 25.0, 50.5]
    folders = {}
    for kind in ('electrical', 'optical'):
        folder = tmp_path / kind
        folder.mkdir()
        for i, T in enumerate(temps):
            step = make_step(T, n=2 ** 17, seed=i)
            if kind == 'optical':
                step['PulseReference'] = (step['AuxInput1'] > -2.5).astype(float)
                step['AuxInput1'] = np.full_like(step['AuxInput1'], -5.0)
            dev.writeDataH5(step, str(folder / step_file_name(T, '.h5')), setpoint_C=T)
        params = {'State Enable Time': 0.5, 'State Disable Time': 0.001}
        if kind == 'optical':
            params.update({'Excitation Method': exT.METHOD_OPTICAL, 'LED Pulse Width': 0.001})
        (folder / 'runParams.txt').write_text(json.dumps(params))
        folders[kind] = str(folder)
    return folders, temps


def extract(folder):
    registry = ldT._compute_legacy_dataset(folder, [])
    return ldT._compute_legacy_transients(sorted(registry), 500.0, 450.0, registry, SAMPLE_DT_S)


def test_qualitative_extraction_finds_optical_fill_transients(optical_and_electrical_folders):
    folders, temps = optical_and_electrical_folders
    electrical, eErrors = extract(folders['electrical'])
    optical, oErrors = extract(folders['optical'])
    assert eErrors == [] and oErrors == []
    assert sorted(optical) == temps
    for T in temps:
        assert np.array_equal(optical[T]['avg_cap_pf'], electrical[T]['avg_cap_pf'])


def test_optical_run_timing_comes_from_the_led(optical_and_electrical_folders):
    folders, _ = optical_and_electrical_folders
    assert ldT._legacy_run_timing(folders['optical']) == pytest.approx((1.0, 500.0))


def test_constant_bias_without_a_reference_reports_no_pulses(optical_and_electrical_folders, tmp_path):
    folders, temps = optical_and_electrical_folders
    with h5py.File(os.path.join(folders['optical'], step_file_name(temps[0], '.h5')), 'a') as f:
        del f['PulseReference']
    optical, errors = extract(folders['optical'])
    assert temps[0] not in optical and errors


def test_impd_clustering_uses_the_pulse_reference(optical_and_electrical_folders):
    folders, temps = optical_and_electrical_folders
    labels = {}
    for kind, folder in folders.items():
        impd = iaT.impdData(fName=[os.path.join(folder, step_file_name(T, '.h5')) for T in temps])
        assert impd.read_data() == 0
        impd.cleanup_data()
        means, stds, labels[kind] = impd.find_data_levels_scikit(dataType='excitation', model='hybrid')
        assert np.all(np.isfinite(means))
    # Same fill / reverse split: label 0 = fill (bias high / LED on).
    assert np.array_equal(labels['optical'], labels['electrical'])


def test_detailed_analysis_marks_optical_fill(optical_and_electrical_folders):
    folders, temps = optical_and_electrical_folders
    registry = ldT._compute_legacy_dataset(folders['optical'], [])
    loadInfo = {'optical_fill': False}
    out = daT._read_step_records(folders['optical'], temps, registry, [], loadInfo)
    assert loadInfo['optical_fill'] is True
    assert all(info is None for _, info in out.values())
