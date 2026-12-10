"""zurichInstruments_Control (MFIA), shared by the DLTS and OCVD software:
it imports no app config; the program passes its parameter values (paramSource)
and its log in. Offline: no data server is contacted. The same file is in
both repositories."""
import builtins
import sys

import pytest

import zurichInstruments_Control as ziC


def test_driver_imports_no_app_config():
    src = open(ziC.__file__, encoding='utf-8').read()
    assert 'import dltsConfig' not in src and 'import ocvdConfig' not in src


def test_configure_without_a_gui_uses_the_defaults_and_never_prompts(monkeypatch):
    monkeypatch.setattr(builtins, 'input', lambda *a: pytest.fail('console prompt'))
    dev = ziC.ziDevice()
    params = dev.configure({'Trigger Source Signal': 36, 'Trigger 2 Source Signal': 36}, push=False)
    assert params['Oscillation Frequency'] == ziC.DEFAULT_PARAMS['Oscillation Frequency']
    assert params['Trigger 2 Source Signal'] == 36


def test_values_from_the_program_win_over_configure():
    dev = ziC.ziDevice(paramSource=lambda: {'Oscillation Frequency': 1000.0})
    dev.configure(push=False)
    dev.set_param_value('Oscillation Frequency')
    dev.set_param_value('Oscillation Amplitude')          # not in the source: configure()'s value
    assert dev.params['Oscillation Frequency'] == 1000.0
    assert dev.params['Oscillation Amplitude'] == ziC.DEFAULT_PARAMS['Oscillation Amplitude']


def test_a_failing_source_is_logged_and_the_configured_value_used():
    log = []

    def broken():
        raise KeyError('no GUI')

    dev = ziC.ziDevice(paramSource=broken, log=log.append)
    dev.configure(push=False)
    dev.set_param_value('Oscillation Frequency')
    assert dev.params['Oscillation Frequency'] == ziC.DEFAULT_PARAMS['Oscillation Frequency']
    assert log and 'could not read the parameter values' in log[0]


def test_instances_made_without_init_have_the_hooks():
    dev = ziC.ziDevice.__new__(ziC.ziDevice)                # as the analysis tools do
    assert dev.paramSource is None and dev.log is None
    dev._log('to stdout')                                   # no log set: printed, no error


def test_push_needs_a_connection():
    with pytest.raises(RuntimeError, match='not connected'):
        ziC.ziDevice().configure()


class FakeDiscovery:
    def __init__(self, found=True):
        self.found = found

    def find(self, serial):
        if not self.found:
            raise RuntimeError('Device not found')
        return serial.upper()

    def get(self, devId):
        return {'deviceid': devId, 'devicetype': 'MFIA', 'options': ['F5M', 'IA'], 'status': 'Available'}


def test_standalone_run_only_uses_discovery(monkeypatch, capsys):
    monkeypatch.setattr(ziC.zi, 'ziDiscovery', lambda: FakeDiscovery())
    assert ziC.run_standalone() == 0
    out = capsys.readouterr().out
    assert 'deviceid: DEV32271' in out and 'devicetype: MFIA' in out
    monkeypatch.setattr(ziC.zi, 'ziDiscovery', lambda: FakeDiscovery(found=False))
    assert ziC.run_standalone() == -1
