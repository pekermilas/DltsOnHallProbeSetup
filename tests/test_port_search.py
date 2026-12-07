"""Start-up port search (portSearch): the temperature controller by its USB
IDs, the 33220A by its VISA USB IDs, and the Input Parameters boxes set from it."""
from types import SimpleNamespace

import pytest

import dltsConfig as dltsc
import portSearch as psR
import runParamsTab as rpT

# The ports and VISA resources of the lab PC on 2026-12-07.
LAB_PORTS = [
    SimpleNamespace(device='COM5', vid=None, pid=None, description='Intel(R) Active Management Technology - SOL (COM5)', manufacturer='Intel'),
    SimpleNamespace(device='COM6', vid=0x10C4, pid=0xEA60, description='Silicon Labs CP210x USB to UART Bridge (COM6)', manufacturer='Silicon Labs'),
    SimpleNamespace(device='COM3', vid=0x2341, pid=0x0043, description='Arduino Uno (COM3)', manufacturer='Arduino LLC'),
    SimpleNamespace(device='COM8', vid=None, pid=None, description='Standard Serial over Bluetooth link (COM8)', manufacturer='Microsoft'),
    SimpleNamespace(device='COM7', vid=0x0483, pid=0x5740, description='USB Serial Device (COM7)', manufacturer='Microsoft'),
    SimpleNamespace(device='COM11', vid=0x1A86, pid=0x7523, description='USB-SERIAL CH340 (COM11)', manufacturer='wch.cn'),
]
LAB_VISA = ['USB0::0x05E6::0x2450::04375166::INSTR', 'USB0::0x0957::0x0407::MY44036454::INSTR',
            'ASRL3::INSTR', 'ASRL7::INSTR']


def stm32(device):
    return SimpleNamespace(device=device, vid=0x0483, pid=0x5740, description='USB Serial Device', manufacturer='Microsoft')


def test_lab_pc_ports_are_found():
    found, notes = psR.find_ports(LAB_PORTS)
    assert found == {'tController': 'COM7'} and notes == []


def test_no_controller_gives_none():
    found, _ = psR.find_ports([p for p in LAB_PORTS if p.device != 'COM7'])
    assert found['tController'] is None


def test_description_fallback_when_no_usb_ids():
    port = SimpleNamespace(device='COM4', vid=None, pid=None, description='STMicroelectronics Virtual COM Port', manufacturer='')
    assert psR.find_ports([port])[0]['tController'] == 'COM4'


def test_several_matches_prefer_default_then_lowest(monkeypatch):
    found, notes = psR.find_ports([stm32('COM12'), stm32('COM7'), stm32('COM4')])
    assert found['tController'] == 'COM7' and 'COM4, COM7, COM12' in notes[0]
    monkeypatch.setitem(psR.DEFAULT_PORTS, 'tController', 'COM99')
    assert psR.find_ports([stm32('COM12'), stm32('COM4')])[0]['tController'] == 'COM4'


@pytest.mark.parametrize('resource, ok', [
    ('USB0::0x0957::0x0407::MY44036454::INSTR', True),
    ('USB0::2391::1031::MY44036454::INSTR', True),          # decimal IDs
    ('USB0::0x05E6::0x2450::04375166::INSTR', False),       # Keithley 2450
    ('ASRL7::INSTR', False), ('', False), (None, False),
])
def test_awg_resource_recognised(resource, ok):
    assert psR.is_awg_resource(resource) is ok


def test_awg_found_after_the_keithley():
    assert psR.find_awg_resource(LAB_VISA) == 'USB0::0x0957::0x0407::MY44036454::INSTR'
    assert psR.find_awg_resource(['USB0::0x05E6::0x2450::04375166::INSTR']) is None


class Var:
    def __init__(self, value=''):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Box(dict):
    """A ttk.Combobox stand-in: cget/config for 'values', item access too."""
    def __init__(self, values=()):
        super().__init__(values=list(values))

    def cget(self, key):
        return self[key]

    def config(self, **kw):
        self.update(kw)


@pytest.fixture
def gui(monkeypatch):
    logs = []
    monkeypatch.setattr(dltsc, 'log_to_textbox', logs.append)
    monkeypatch.setattr(dltsc, 't_portVar', Var('COM7'))
    monkeypatch.setattr(dltsc, 't_param_inputField', {'Serial Port': Box(['COM3', 'COM6'])})
    monkeypatch.setattr(dltsc, 'l_params_vars', {'AWG VISA Resource': Var('')})
    monkeypatch.setattr(dltsc, 'l_param_inputField', {'AWG VISA Resource': Box()})
    return logs


def test_apply_sets_the_boxes(gui, monkeypatch):
    monkeypatch.setattr(psR, 'list_ports', lambda: [p for p in LAB_PORTS if p.device != 'COM7'] + [stm32('COM4')])
    monkeypatch.setattr(psR.awgC, 'list_resources', lambda: list(LAB_VISA))
    found = psR.apply_port_search()
    assert found == {'tController': 'COM4', 'awg': 'USB0::0x0957::0x0407::MY44036454::INSTR'}
    assert dltsc.t_portVar.get() == 'COM4'
    assert 'COM4' in dltsc.t_param_inputField['Serial Port'].cget('values')
    assert dltsc.l_params_vars['AWG VISA Resource'].get() == 'USB0::0x0957::0x0407::MY44036454::INSTR'
    assert dltsc.l_param_inputField['AWG VISA Resource']['values'] == LAB_VISA
    assert 'temperature controller COM4' in gui[0] and 'light source 33220A USB0::0x0957' in gui[0]


def test_apply_keeps_defaults_when_nothing_found(gui, monkeypatch):
    monkeypatch.setattr(psR, 'list_ports', lambda: [])
    monkeypatch.setattr(psR.awgC, 'list_resources', lambda: [])
    found = psR.apply_port_search()
    assert found == {'tController': None, 'awg': None}
    assert dltsc.t_portVar.get() == 'COM7' and dltsc.l_params_vars['AWG VISA Resource'].get() == ''
    assert 'not found (default COM7 kept)' in gui[0] and '33220A not found' in gui[0]


def test_refresh_visa_does_not_pick_the_keithley(gui, monkeypatch):
    monkeypatch.setattr(rpT.awgC, 'list_resources', lambda: list(LAB_VISA))
    rpT.refresh_visa_resources()
    assert dltsc.l_params_vars['AWG VISA Resource'].get() == 'USB0::0x0957::0x0407::MY44036454::INSTR'
    monkeypatch.setattr(rpT.awgC, 'list_resources', lambda: ['USB0::0x05E6::0x2450::04375166::INSTR'])
    dltsc.l_params_vars['AWG VISA Resource'].set('')
    rpT.refresh_visa_resources()
    assert dltsc.l_params_vars['AWG VISA Resource'].get() == ''
