"""Agilent 33220A driver (agilent33220A_Control), offline with a fake instrument.
The same file is in the DLTS and the OCVD software (keep them identical). The
earlier DLTS driver tests are kept (pulse sequence, refusals, errors, output
off, safe connect), adapted to the head range given by the caller and 0 / -1
returns; plus the tests of what was added for the OCVD head and the merge."""
from types import SimpleNamespace

import pytest

import agilent33220A_Control as awgC

LED = dict(fullScaleV=4.0, lowLimitV=-0.1)       # the DLTS LED head (excitationTools, DLTS software)
IDN = 'Agilent Technologies,33220A,MY44036454,2.02-2.02-22-2'


class FakeInstrument:
    def __init__(self, idn=IDN, errors=()):
        self.writes = []
        self.idn = idn
        self.errors = list(errors)
        self.closed = False
        self.failWrites = False
        self.timeout = None
        self.levelError = 0.0          # what the instrument adds to a set level (read-back test)
        self.levels = {'VOLT:HIGH?': 0.05, 'VOLT:LOW?': -0.05, 'VOLT:OFFS?': 0.0,
                       'PULS:PER?': 1.25e-3, 'PULS:WIDT?': 1e-4}      # as found on the bench

    def write(self, cmd):
        if self.failWrites:
            raise IOError('VISA timeout')
        self.writes.append(cmd)
        for head, key in (('VOLT:HIGH ', 'VOLT:HIGH?'), ('VOLT:LOW ', 'VOLT:LOW?'), ('VOLT:OFFS ', 'VOLT:OFFS?'),
                          ('PULS:PER ', 'PULS:PER?'), ('PULS:WIDT ', 'PULS:WIDT?')):
            if cmd.startswith(head):
                value = float(cmd.split()[1])
                if key in ('VOLT:HIGH?', 'VOLT:OFFS?'):
                    value += self.levelError
                self.levels[key] = value
        # The 33220A's conflict rules (bench 9 Dec 2026): it adjusts the other setting and logs an error.
        lv = self.levels
        if cmd.startswith('PULS:PER ') and lv['PULS:WIDT?'] >= lv['PULS:PER?']:
            lv['PULS:WIDT?'] = lv['PULS:PER?'] / 2
            self.errors.append('-221,"Settings conflict; pulse width decreased due to period"')
        if cmd.startswith('PULS:WIDT ') and lv['PULS:WIDT?'] >= lv['PULS:PER?']:
            lv['PULS:WIDT?'] = lv['PULS:PER?'] / 2
            self.errors.append('-221,"Settings conflict; pulse width decreased due to period"')
        if cmd.startswith(('VOLT:HIGH ', 'VOLT:LOW ')) and lv['VOLT:LOW?'] >= lv['VOLT:HIGH?']:
            self.errors.append('-221,"Settings conflict; high level changed due to low level"')

    def query(self, cmd):
        if cmd == '*IDN?':
            return self.idn + '\n'
        if cmd == 'SYST:ERR?':
            return self.errors.pop(0) if self.errors else '+0,"No error"\n'
        if cmd in self.levels:
            return f'{self.levels[cmd]:+.13E}\n'
        replies = {'FUNC?': 'SIN', 'OUTP?': '0', 'OUTP:LOAD?': '+5.0E+01', 'BURS:STAT?': '0', 'BURS:MODE?': 'TRIG', 'BURS:NCYC?': '+1.0E+00',
                   'PULS:TRAN?': '+5.0E-09', 'TRIG:SOUR?': 'IMM', 'TRIG:SLOP?': 'POS', 'OUTP:POL?': 'NORM'}
        if cmd in replies:
            return replies[cmd] + '\n'
        raise AssertionError(cmd)

    def close(self):
        self.closed = True


def device(inst=None, **kw):
    return awgC.awgDevice(instrument=inst or FakeInstrument(), **{**LED, **kw})


# --- copied from the DLTS tests ----------------------------------------------------

def test_pulse_setup_sequence():
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.configure_pulse(highV=0.4, widthS=1e-3, delayS=0.0, cycleS=0.501) == 0
    w = inst.writes
    assert w[0] == 'OUTP OFF'                                   # off before anything changes
    for cmd in ('FUNC PULS', 'VOLT:LOW 0', 'VOLT:HIGH 0.4', 'PULS:WIDT 0.001', 'BURS:MODE TRIG',
                'BURS:NCYC 1', 'TRIG:SOUR EXT', 'TRIG:SLOP POS', 'BURS:STAT ON'):
        assert cmd in w, cmd
    assert not any(c.startswith(('VOLT:LIM', 'TRIG:DEL')) for c in w)   # not on this firmware
    period = float(next(c for c in w if c.startswith('PULS:PER')).split()[1])
    assert 1e-3 < period < 0.501                               # inside the trigger interval
    assert awg.configured
    assert 'OUTP ON' not in w and not awg.outputOn


@pytest.mark.parametrize('kwargs', [dict(highV=5.0, widthS=1e-3, delayS=0, cycleS=0.5),
                                    dict(highV=0.4, widthS=0.3, delayS=0.3, cycleS=0.5),
                                    dict(highV=0.4, widthS=1e-3, delayS=0, cycleS=None),
                                    dict(highV=0.4, widthS=10e-9, delayS=0, cycleS=0.5),
                                    dict(highV=0.4, widthS=1e-3, delayS=2e-3, cycleS=0.5)])   # no trigger delay
def test_pulse_setup_refuses_out_of_range(kwargs):
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.configure_pulse(**kwargs) == -1 and awg.lastError
    assert inst.writes == ['OUTP OFF'] and not awg.configured


def test_dc_setup_and_output():
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.apply_settings({'mode': 'dc', 'dcV': 0.2, 'limitHighV': 0.2}) == 0
    assert 'FUNC DC' in inst.writes and 'VOLT:OFFS 0.2' in inst.writes and 'BURS:STAT OFF' in inst.writes
    assert awg.output(True) == 0
    assert inst.writes[-1] == 'OUTP ON' and awg.outputOn


def test_instrument_error_switches_off_and_fails():
    inst = FakeInstrument(errors=['-222,"Data out of range"'])
    awg = device(inst)
    assert awg.configure_dc(0.2) == -1
    assert 'Data out of range' in awg.lastError
    assert inst.writes[-1] == 'OUTP OFF'


def test_led_off_never_raises():
    inst = FakeInstrument()
    inst.failWrites = True
    assert device(inst).led_off() is False
    assert awgC.awgDevice().led_off() is False
    assert awgC.awgDevice.led_off is awgC.awgDevice.output_off


@pytest.mark.parametrize('idn,ok', [('Agilent Technologies,33220A,MY1,2.02', True),
                                    ('Keysight Technologies,33500B,MY1,1.0', False)])
def test_connect_checks_the_model_and_starts_safe(idn, ok):
    inst = FakeInstrument(idn=idn)
    awg = awgC.awgDevice(rmFactory=lambda: SimpleNamespace(open_resource=lambda r: inst), **LED)
    assert (awg.connect_device('USB0::FAKE::INSTR') == 0) is ok
    assert awg.state is ok
    if ok:
        assert inst.writes[:4] == ['OUTP OFF', '*CLS', 'OUTP:LOAD 50', 'OUTP:POL NORM']
    else:
        assert inst.closed and inst.writes == [] and '33500B' in awg.lastError


# --- the merge / OCVD additions ------------------------------------------------------

def test_no_head_range_no_output_level():
    inst = FakeInstrument()
    awg = awgC.awgDevice(instrument=inst)                     # fullScaleV not given
    assert awg.configure_pulse(0.4, 50e-6, 0, 0.01) == -1 and 'no head control range' in awg.lastError
    assert awg.configure_dc(0.0) == -1
    assert 'FUNC PULS' not in inst.writes and 'FUNC DC' not in inst.writes


def test_output_on_needs_a_successful_setup():
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.output(True) == -1 and 'no successful set-up' in awg.lastError
    assert awg.configure_pulse(5.0, 50e-6, 0, 0.01) == -1         # failed set-up ...
    assert awg.output(True) == -1                                  # ... output stays off
    assert 'OUTP ON' not in inst.writes
    assert awg.configure_pulse(1.0, 50e-6, 0, 0.01) == 0
    awg.set_head_limits(fullScaleV=2.0)                            # another head: set up again
    assert awg.output(True) == -1 and 'OUTP ON' not in inst.writes


def test_ocvd_style_pulse_with_duty_limit_and_bus_trigger():
    inst = FakeInstrument()
    awg = device(inst, fullScaleV=5.0, lowLimitV=0.0)
    assert awg.configure_pulse(2.0, 100e-6, 0, 10e-3, maxDuty=0.005) == -1     # 1 % > 0.5 %
    assert 'duty cycle' in awg.lastError
    assert awg.configure_pulse(2.0, 10e-6, 0, 10e-3, triggerSource='BUS', maxDuty=0.005) == 0
    assert 'TRIG:SOUR BUS' in inst.writes and 'VOLT:HIGH 2' in inst.writes
    assert awg.trigger() == 0 and inst.writes[-1] == '*TRG'
    assert awg.configure_pulse(2.0, 10e-6, 0, 10e-3, triggerSource='IMM') == -1


def test_high_impedance_load_and_bad_load():
    inst = FakeInstrument()
    rm = lambda: SimpleNamespace(open_resource=lambda r: inst)
    assert awgC.awgDevice(load='INF', rmFactory=rm, **LED).connect_device('USB0::FAKE::INSTR') == 0
    assert 'OUTP:LOAD INF' in inst.writes
    assert awgC.awgDevice(load=75, rmFactory=rm, **LED).connect_device('USB0::FAKE::INSTR') == -1


def test_send_failure_during_setup_returns_minus_one():
    inst = FakeInstrument()
    awg = device(inst)
    inst.failWrites = True
    assert awg.configure_pulse(0.4, 1e-3, 0, 0.5) == -1 and 'VISA timeout' in awg.lastError


@pytest.mark.parametrize('nowWidth,nowPeriod,widthS,cycleS', [
    (1e-4, 1.25e-3, 10e-6, 10e-3),     # the bench case: shorter period than the present width
    (1e-6, 2e-6, 1e-3, 0.5),           # longer width than the present period
    (1e-3, 2e-3, 1e-3, 0.5)])          # same width
def test_pulse_timing_order_never_conflicts(nowWidth, nowPeriod, widthS, cycleS):
    inst = FakeInstrument()
    inst.levels.update({'PULS:WIDT?': nowWidth, 'PULS:PER?': nowPeriod})
    awg = device(inst)
    assert awg.configure_pulse(1.0, widthS, 0, cycleS) == 0, awg.lastError
    assert inst.levels['PULS:WIDT?'] == widthS


@pytest.mark.parametrize('nowHigh,nowLow', [(0.05, -0.05), (-1.0, -2.0), (0.0, -0.1)])
def test_level_order_never_conflicts(nowHigh, nowLow):
    inst = FakeInstrument()
    inst.levels.update({'VOLT:HIGH?': nowHigh, 'VOLT:LOW?': nowLow})
    assert device(inst).configure_pulse(0.4, 1e-3, 0, 0.5) == 0


def test_level_read_back_must_match_and_fit_the_head():
    inst = FakeInstrument()
    inst.levelError = 0.05                                    # the instrument did not take the level
    awg = device(inst)
    assert awg.configure_pulse(0.4, 1e-3, 0, 0.5) == -1
    assert 'high level reads 0.45 V' in awg.lastError and inst.writes[-1] == 'OUTP OFF'
    assert awg.output(True) == -1


def test_dc_read_back_inside_the_range():
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.configure_dc(4.0) == 0                         # full scale itself is allowed
    assert awg.configure_dc(4.2) == -1 and 'outside 0-4 V' in awg.lastError


def test_apply_settings_off_and_unknown():
    inst = FakeInstrument()
    awg = device(inst)
    assert awg.apply_settings({'mode': 'off'}) == 0 and inst.writes == ['OUTP OFF']
    assert awg.apply_settings({'mode': 'sweep'}) == -1


def test_status_report_is_read_only():
    inst = FakeInstrument()
    awg = device(inst)
    awg.idn, awg.resource = IDN, 'USB0::FAKE::INSTR'
    lines = awg.status_report()
    assert lines[0] == f'{IDN} on USB0::FAKE::INSTR'
    assert lines[1] == 'output OFF, load 50, function SIN'
    assert inst.writes == []


class FakeBusRM:
    def __init__(self, bus):
        self.bus = bus

    def list_resources(self, query):
        return tuple(self.bus)

    def open_resource(self, name):
        if self.bus[name] is None:
            raise OSError('VI_ERROR_TMO')
        return self.bus[name]


def test_find_resource_and_standalone_run_send_only_queries(capsys):
    awgInst, scope = FakeInstrument(), FakeInstrument(idn='TEKTRONIX,TDS5054,B040716,FV:1.1.4')
    bus = {'GPIB0::1::INSTR': scope, 'GPIB0::3::INSTR': None, 'USB0::0x0957::0x0407::MY44036454::INSTR': awgInst}
    rm = lambda: FakeBusRM(bus)
    assert awgC.find_resource(rmFactory=rm) == 'USB0::0x0957::0x0407::MY44036454::INSTR'
    assert awgC.run_standalone(rmFactory=rm) == 0
    assert 'output OFF, load 50, function SIN' in capsys.readouterr().out
    assert awgInst.writes == [] and scope.writes == []
    assert awgC.run_standalone(rmFactory=lambda: FakeBusRM({})) == -1
