# -*- coding: utf-8 -*-
"""
Agilent / Keysight 33220A function generator: the control signal of a pulsed
source head. One driver for every head it drives, so the merged Hall / DLTS /
OCVD program needs one copy:

- the 365 nm LED head (BuiltLightSourceFor_O-DLTS_MCTS) for O-DLTS / MCTS
  (optical DLTS): CTRL IN 0-4 V sets 0 to full-scale current; the limits are in
  excitationTools (DLTS software);
- the OCVD (Open Circuit Voltage Decay) head: the control voltage sets the
  current, the pulse width sets the injection time; its range comes from the
  head design (not fixed yet).

The driver knows no head: the caller gives the control range of the head it is
driving (fullScaleV, lowLimitV). Without a full scale it refuses to set any
output level.

Wiring: 33220A Output -> head's control input; MFIA Trigger Out 2 -> 33220A rear
Trig In (each pulse locked to the MFIA cycle); USB to the PC (VISA).

Safety: the output is switched off on connect, before every reconfiguration,
on every failure, on disconnect, and by output_off() (= led_off()), which never
raises so it can be called from any error / close path. output(True) is refused
unless the last set-up succeeded. Levels are checked against the head's range
before they are sent and read back after every set-up (out of range: output
off, set-up refused). This 33220A (firmware 2.02) has no VOLT:LIMit and no
TRIGger:DELay command (both "Undefined header", checked 9 Dec 2026), so the
instrument cannot clamp the output itself and the pulse starts at the trigger
(delay 0; the MFIA sets the timing).

Copied from the DLTS software 9 Dec 2026 and reworked for the merge (see
docs/reference/agilent33220A_Control.md): imports no app config and no head
module, returns 0 / -1 with the reason in lastError (the DLTS copy raised), and
sends neither VOLT:LIM nor TRIG:DEL.

EXAMPLE
# import agilent33220A_Control as awgC
# awg = awgC.awgDevice(fullScaleV=4.0, lowLimitV=-0.1)      # the LED head
# if awg.connect_device('USB0::0x0957::0x0407::MY44036454::INSTR') != 0: print(awg.lastError)
# if awg.configure_pulse(highV=0.4, widthS=50e-6, delayS=0.0, cycleS=0.009) == 0:
#     awg.output(True); ...; awg.output_off()
# awg.disconnect_device()
"""
MODEL = '33220A'
MIN_AMPLITUDE_V = 0.01          # 33220A minimum 10 mVpp into 50 ohm
MIN_PULSE_WIDTH_S = 20e-9       # 33220A pulse width range 20 ns ...
MIN_PULSE_PERIOD_S = 200e-9
EDGE_TIME_S = 5e-9              # fastest edge; the head sets the real edges
TRIGGER_SOURCES = ('EXT', 'BUS')   # EXT: rear Trig In (MFIA); BUS: trigger() / *TRG (bench checks)
LOADS = (50, 'INF')             # the head's control input: 50 ohm terminated or high impedance
VISA_TIMEOUT_MS = 5000
MAX_ERRORS_READ = 20
LEVEL_TOLERANCE_V = 1e-3        # read-back level may differ from the set one by this much


def list_resources():
    """VISA resource names currently visible (empty on any VISA error)."""
    try:
        import pyvisa
        return list(pyvisa.ResourceManager().list_resources('?*::INSTR'))
    except Exception:
        return []


def find_resource(rmFactory=None, timeoutMs=2000):
    """The first VISA resource whose *IDN? names a 33220A, or None. Sends only
    *IDN? to each instrument."""
    try:
        if rmFactory is None:
            import pyvisa
            rmFactory = pyvisa.ResourceManager
        rm = rmFactory()
        names = rm.list_resources('?*::INSTR')
    except Exception:
        return None
    for name in names:
        try:
            inst = rm.open_resource(name)
            inst.timeout = timeoutMs
            idn = inst.query('*IDN?').strip()
            inst.close()
        except Exception:
            continue
        if MODEL in idn:
            return name
    return None


class awgDevice:

    def __init__(self, resource=None, instrument=None, fullScaleV=None, lowLimitV=0.0,
                 load=50, rmFactory=None):
        """fullScaleV / lowLimitV: control range of the head being driven
        (highest level it accepts, lowest the output may reach; checked on the
        read-back levels after each set-up). load: the
        head's control input, 50 (ohm) or 'INF'."""
        self.resource = resource
        self.dev = instrument            # pyvisa resource (or a test double)
        self.rmFactory = rmFactory
        self.rm = None
        self.idn = None
        self.state = instrument is not None
        self.outputOn = False
        self.configured = False          # True only after a set-up that succeeded
        self.fullScaleV = fullScaleV
        self.lowLimitV = lowLimitV
        self.load = load
        self.params = dict()             # GUI values (set_param_value); the driver does not use them
        self.lastError = ''

    def _fail(self, message):
        self.lastError = message
        return -1

    # --- connection -------------------------------------------------------
    def connect_device(self, resource=None):
        """Open the VISA resource, check it is a 33220A, then initialize()
        (output off). Returns 0, or -1 with the reason in lastError."""
        if resource:
            self.resource = resource
        if not self.resource:
            return self._fail(f'{MODEL}: no VISA resource selected.')
        if self.load not in LOADS:
            return self._fail(f'{MODEL}: load {self.load!r} not one of {LOADS}.')
        try:
            if self.rmFactory is None:
                import pyvisa
                self.rmFactory = pyvisa.ResourceManager
            self.rm = self.rmFactory()
            self.dev = self.rm.open_resource(self.resource)
            self.dev.timeout = VISA_TIMEOUT_MS
            self.idn = self.dev.query('*IDN?').strip()
        except Exception as exc:
            self._close_quietly()
            return self._fail(f'{MODEL}: cannot open {self.resource}: {exc}')
        if MODEL not in self.idn:
            self._close_quietly()
            return self._fail(f"{MODEL}: {self.resource} is '{self.idn}', not a {MODEL}; not used.")
        self.state = True
        return self.initialize()

    def initialize(self):
        """Known safe state: output off, errors cleared, the head's load, normal
        polarity. Returns 0 or -1 (output off attempted either way)."""
        self.configured = False
        try:
            self.write('OUTP OFF')
            self.outputOn = False
            self.write('*CLS')
            self.write(f'OUTP:LOAD {self.load}')
            self.write('OUTP:POL NORM')
        except Exception as exc:
            self.output_off()
            return self._fail(f'{MODEL}: initialize: {exc}')
        self.lastError = ''
        return 0

    def disconnect_device(self):
        self.output_off()
        self._close_quietly()
        return 0

    def _close_quietly(self):
        try:
            if self.dev is not None:
                self.dev.close()
        except Exception:
            pass
        self.dev = None
        self.state = False
        self.configured = False

    def set_head_limits(self, fullScaleV, lowLimitV=0.0):
        """Change the head being driven. Output off; the next output needs a new set-up."""
        self.output_off()
        self.configured = False
        self.fullScaleV, self.lowLimitV = fullScaleV, lowLimitV
        return 0

    def set_param_value(self, pName, valueDict):
        """GUI sync hook (DLTS runParamsTab._sync_param_values_to_device)."""
        self.params[pName] = valueDict.get(pName)
        return 0

    # --- low level --------------------------------------------------------
    def write(self, cmd):
        if self.dev is None:
            raise RuntimeError(f"{MODEL} not connected")
        self.dev.write(cmd)

    def query(self, cmd):
        if self.dev is None:
            raise RuntimeError(f"{MODEL} not connected")
        return self.dev.query(cmd).strip()

    def check_errors(self):
        """Drain the instrument's error queue; returns the error strings."""
        errors = []
        for _ in range(MAX_ERRORS_READ):
            reply = self.query('SYST:ERR?')
            if reply.startswith('+0') or reply.startswith('0,'):
                break
            errors.append(reply)
        return errors

    # --- set-up -----------------------------------------------------------
    def _check_level(self, levelV, what):
        """'' if levelV fits the head's range, else the reason."""
        if self.fullScaleV is None:
            return f'{MODEL}: no head control range set (fullScaleV); {what} refused.'
        if not MIN_AMPLITUDE_V <= levelV <= self.fullScaleV:
            return f'{MODEL}: {what} level {levelV:.4g} V outside {MIN_AMPLITUDE_V}-{self.fullScaleV:g} V.'
        return ''

    def _verify_levels(self, mode, levelV):
        """Read the levels back; '' if they are what was set and inside
        [lowLimitV, fullScaleV], else the reason."""
        if mode == 'pulse':
            readback = {'high': (float(self.query('VOLT:HIGH?')), levelV), 'low': (float(self.query('VOLT:LOW?')), 0.0)}
        else:
            readback = {'DC': (float(self.query('VOLT:OFFS?')), levelV)}
        for name, (got, wanted) in readback.items():
            if abs(got - wanted) > LEVEL_TOLERANCE_V:
                return f'{MODEL}: {name} level reads {got:.4g} V, {wanted:.4g} V was set.'
            if not self.lowLimitV - LEVEL_TOLERANCE_V <= got <= self.fullScaleV + LEVEL_TOLERANCE_V:
                return f'{MODEL}: {name} level {got:.4g} V outside the head range {self.lowLimitV:g}-{self.fullScaleV:g} V.'
        return ''

    def configure_pulse(self, highV, widthS, delayS, cycleS, triggerSource='EXT', maxDuty=None):
        """One pulse of height highV (V at the head's control input, 0 V
        between pulses), width widthS, starting at each trigger: delayS must be
        0 (this firmware has no trigger delay). cycleS is the
        trigger interval (the MFIA cycle); the pulse's own period is kept
        inside it so no trigger is missed. maxDuty: refuse widthS / cycleS above
        it (heating of the head). triggerSource 'EXT' (rear Trig In, MFIA) or
        'BUS' (trigger(), for bench checks). Output stays off; call output(True).
        Returns 0, or -1 with lastError (output off)."""
        self.configured = False
        reason = self._check_level(highV, 'pulse')
        if not reason:
            if cycleS is None or not (widthS >= MIN_PULSE_WIDTH_S and delayS >= 0 and delayS + widthS < cycleS):
                reason = (f'{MODEL}: the pulse must fit in the trigger interval (width >= '
                          f'{MIN_PULSE_WIDTH_S:g} s, delay >= 0, delay + width < cycle).')
            elif delayS != 0:
                reason = (f'{MODEL}: trigger delay {delayS:g} s refused: this 33220A has no TRIGger:DELay; '
                          'the pulse starts at the trigger (set the timing at the MFIA).')
            elif maxDuty is not None and widthS / cycleS > maxDuty:
                reason = f'{MODEL}: duty cycle {widthS / cycleS:.3g} above the head\'s {maxDuty:g}.'
            elif triggerSource not in TRIGGER_SOURCES:
                reason = f'{MODEL}: trigger source {triggerSource!r} not one of {TRIGGER_SOURCES}.'
        if reason:
            self.output_off()
            return self._fail(reason)
        gap = cycleS - delayS - widthS
        period = max(widthS + min(widthS, 0.5 * gap), MIN_PULSE_PERIOD_S)
        # Order each pair so the instrument never sees a conflict with its present
        # setting (bench 9 Dec 2026: period 20 us sent while the width was still
        # 100 us -> -221 "pulse width decreased due to period"): the width goes
        # first when it fits the present period, the low level first when it is
        # below the present high level.
        try:
            nowPeriod = float(self.query('PULS:PER?'))
            nowHigh = float(self.query('VOLT:HIGH?'))
        except Exception as exc:
            self.output_off()
            return self._fail(f'{MODEL} pulse set-up: {exc}')
        timing = ([f'PULS:WIDT {widthS:.9g}', f'PULS:PER {period:.9g}'] if widthS < nowPeriod
                  else [f'PULS:PER {period:.9g}', f'PULS:WIDT {widthS:.9g}'])
        levels = (['VOLT:LOW 0', f'VOLT:HIGH {highV:.6g}'] if nowHigh > 0
                  else [f'VOLT:HIGH {highV:.6g}', 'VOLT:LOW 0'])
        return self._send_setup('pulse set-up', [
            'OUTP OFF', 'BURS:STAT OFF', 'FUNC PULS', *levels, *timing,
            f'PULS:TRAN {EDGE_TIME_S:.3g}', 'BURS:MODE TRIG', 'BURS:NCYC 1',
            f'TRIG:SOUR {triggerSource}', 'TRIG:SLOP POS', 'BURS:STAT ON'],
            'pulse', highV)

    def configure_dc(self, dcV):
        """Constant level dcV at the head's control input (steady light for the
        LED head). Output stays off. Returns 0 or -1."""
        self.configured = False
        if self.fullScaleV is None:
            reason = self._check_level(dcV, 'DC')
        elif not 0 <= dcV <= self.fullScaleV:
            reason = f'{MODEL}: DC level {dcV:.4g} V outside 0-{self.fullScaleV:g} V.'
        else:
            reason = ''
        if reason:
            self.output_off()
            return self._fail(reason)
        return self._send_setup('DC set-up', ['OUTP OFF', 'BURS:STAT OFF', 'FUNC DC',
                                              f'VOLT:OFFS {dcV:.6g}'], 'dc', dcV)

    def _send_setup(self, what, commands, mode, levelV):
        try:
            for cmd in commands:
                self.write(cmd)
            self.outputOn = False
            errors = self.check_errors()
            if not errors:
                bad = self._verify_levels(mode, levelV)
                errors = [bad] if bad else []
        except Exception as exc:
            self.output_off()
            return self._fail(f'{MODEL} {what}: {exc}')
        if errors:
            self.output_off()
            return self._fail(f"{MODEL} {what} rejected: {'; '.join(errors)}")
        self.configured = True
        self.lastError = ''
        return 0

    def apply_settings(self, settings, cycleS=None):
        """Set up from a settings dict: {'mode': 'pulse', 'highV', 'widthS',
        'delayS'[, 'triggerSource', 'maxDuty']}, {'mode': 'dc', 'dcV'} or
        {'mode': 'off'} (output off only). For the LED head the dict comes from
        excitationTools.awg_settings() (DLTS software). Returns 0 or -1."""
        mode = settings.get('mode')
        if mode == 'pulse':
            return self.configure_pulse(settings['highV'], settings['widthS'], settings['delayS'], cycleS,
                                        settings.get('triggerSource', 'EXT'), settings.get('maxDuty'))
        if mode == 'dc':
            return self.configure_dc(settings['dcV'])
        if mode == 'off':
            self.configured = False
            return 0 if self.output_off() or self.dev is None else self._fail(f'{MODEL}: output off failed.')
        return self._fail(f'{MODEL}: unknown settings mode {mode!r}.')

    # --- output -----------------------------------------------------------
    def output(self, on):
        """Output on (only after a set-up that succeeded) or off. Returns 0 or -1."""
        if not on:
            return 0 if self.output_off() else self._fail(f'{MODEL}: output off failed.')
        if not self.configured:
            self.output_off()
            return self._fail(f'{MODEL}: output not switched on: no successful set-up since the last change.')
        try:
            self.write('OUTP ON')
        except Exception as exc:
            self.output_off()
            return self._fail(f'{MODEL}: output on: {exc}')
        self.outputOn = True
        return 0

    def trigger(self):
        """One software trigger (*TRG), for triggerSource='BUS'. Returns 0 or -1."""
        try:
            self.write('*TRG')
        except Exception as exc:
            return self._fail(f'{MODEL}: trigger: {exc}')
        return 0

    def output_off(self):
        """Switch the output off; never raises (safe in every error/close path).
        Returns True if the command was sent."""
        try:
            if self.dev is None:
                return False
            self.dev.write('OUTP OFF')
            self.outputOn = False
            return True
        except Exception:
            return False

    led_off = output_off               # the DLTS software's name

    # --- read back ----------------------------------------------------------
    READBACK = (('function', 'FUNC?'), ('output', 'OUTP?'), ('load', 'OUTP:LOAD?'),
                ('highV', 'VOLT:HIGH?'), ('lowV', 'VOLT:LOW?'), ('offsetV', 'VOLT:OFFS?'),
                ('periodS', 'PULS:PER?'), ('widthS', 'PULS:WIDT?'), ('burst', 'BURS:STAT?'),
                ('burstMode', 'BURS:MODE?'), ('burstCycles', 'BURS:NCYC?'),
                ('edgeS', 'PULS:TRAN?'), ('triggerSource', 'TRIG:SOUR?'), ('triggerSlope', 'TRIG:SLOP?'),
                ('polarity', 'OUTP:POL?'))

    def read_settings(self):
        """The instrument's present settings (queries only): {name: reply text},
        or None with lastError."""
        out = {}
        try:
            for key, cmd in self.READBACK:
                reply = self.query(cmd)
                try:                                   # numbers as plain text: '+5.0000E+01' -> '50'
                    reply = f'{float(reply):g}' if any(c.isdigit() for c in reply) else reply
                except ValueError:
                    pass
                out[key] = reply
        except Exception as exc:
            self._fail(f'{MODEL}: read settings: {exc}')
            return None
        self.lastError = ''
        return out

    def status_report(self):
        """Text lines: identity, output, function and level / pulse / burst /
        trigger settings. Read only. None on failure."""
        s = self.read_settings()
        if s is None:
            return None
        return [f'{self.idn} on {self.resource}',
                f'output {"ON" if s["output"].startswith("1") else "OFF"}, load {s["load"]}, function {s["function"]}',
                f'levels high {s["highV"]} V, low {s["lowV"]} V, offset {s["offsetV"]} V; '
                f'pulse width {s["widthS"]} s, period {s["periodS"]} s, edges {s["edgeS"]} s',
                f'burst {"ON" if s["burst"].startswith("1") else "OFF"} ({s["burstMode"]}, {s["burstCycles"]} cycle), '
                f'trigger {s["triggerSource"]} {s["triggerSlope"]}, polarity {s["polarity"]}']


def run_standalone(resource=None, rmFactory=None):
    """Standalone check (python agilent33220A_Control.py [resource]): find the
    33220A (or use resource) and print its status. Read only: it does not
    connect_device() (which would switch the output off), it only queries.
    Returns 0 or -1."""
    resource = resource or find_resource(rmFactory)
    if not resource:
        print(f'No {MODEL} found (is it on and connected by USB?).')
        return -1
    try:
        if rmFactory is None:
            import pyvisa
            rmFactory = pyvisa.ResourceManager
        inst = rmFactory().open_resource(resource)
        inst.timeout = VISA_TIMEOUT_MS
        awg = awgDevice(resource=resource, instrument=inst)
        awg.idn = awg.query('*IDN?')
    except Exception as exc:
        print(f'{MODEL}: cannot open {resource}: {exc}')
        return -1
    lines = awg.status_report()
    try:
        inst.close()
    except Exception:
        pass
    if lines is None:
        print(awg.lastError)
        return -1
    print('\n'.join(lines))
    return 0


if __name__ == '__main__':
    import sys
    print('Agilent 33220A Lib loaded!')
    sys.exit(0 if run_standalone(sys.argv[1] if len(sys.argv) > 1 else None) == 0 else 1)
