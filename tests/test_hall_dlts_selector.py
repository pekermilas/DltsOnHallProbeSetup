"""HDS-4 selector driver, revision 4 (Hall / DLTS / AUX; StandardFirmata + pyfirmata2,
the same structure as HallProbe_Software/switchBox.py), against a fake pyfirmata2 board."""
import pytest

import hallDltsSelector_Control as hdsC


class FakePin:
    def __init__(self, log, n):
        self.log, self.n = log, n
        self.value = None
        self.callback = None
        self.reporting = False

    def write(self, value):
        self.value = value
        self.log.append((self.n, value))

    def register_callback(self, cb):
        self.callback = cb

    def enable_reporting(self):
        self.reporting = True


class FakeSerial:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class FakeBoard:
    """Stands in for pyfirmata2.Arduino: StandardFirmata boots with every pin LOW."""

    def __init__(self, port):
        self.port = port
        self.writes = []
        self.digital = [FakePin(self.writes, n) for n in range(20)]
        self.analog = [FakePin(self.writes, 100 + n) for n in range(6)]
        self.sp = FakeSerial()
        self.sampling = None
        self.exited = False

    def samplingOn(self, ms):
        self.sampling = ms

    def exit(self):
        self.exited = True


def make(sleeps=None):
    return hdsC.HallDltsSelector(boardFactory=FakeBoard,
                                 sleep=(sleeps.append if sleeps is not None else (lambda s: None)))


@pytest.fixture
def sel():
    s = make()
    assert s.connect_arduino('COM8') == 0
    return s


def relay_levels(s):
    """{contact: (K1 level, K2 level)} as last written to the board."""
    return {c: (s.board.digital[s.K1_PINS[c]].value, s.board.digital[s.K2_PINS[c]].value)
            for c in s.CONTACTS}


def leds(s):
    return {n: s.board.digital[p].value for n, p in s.LED_PINS.items()}


def test_pin_plan_is_disjoint_and_fits_a_nano():
    s = make()
    pins = list(s.K1_PINS.values()) + list(s.K2_PINS.values()) + list(s.LED_PINS.values())
    assert len(set(pins)) == len(pins) == 11
    assert all(2 <= p <= 13 for p in pins)        # D0/D1 are the serial port


def test_connect_puts_every_contact_on_hall(sel):
    assert sel.connected and sel.board.port == 'COM8'
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, (0, 0))
    assert sel.get_mode() == 'hall'
    assert leds(sel) == {'hall': 1, 'dlts': 0, 'aux': 0}


def test_connect_starts_power_sensing(sel):
    a0 = sel.board.analog[0]
    assert a0.reporting and a0.callback is not None and sel.board.sampling == 100
    assert sel.relay_power() is None              # no sample yet
    a0.callback(0.9)
    assert sel.relay_power() is True
    a0.callback(0.0)
    assert sel.relay_power() is False


def test_configurations_table():
    s = make()
    assert s.configurations('hall') == dict.fromkeys(hdsC.CONTACTS, 'A')
    assert s.configurations('DLTS') == dict.fromkeys(hdsC.CONTACTS, 'B')
    assert s.configurations('aux') == dict.fromkeys(hdsC.CONTACTS, 'C')
    with pytest.raises(ValueError):
        s.configurations('open')


def test_set_pins_maps_positions_to_both_relay_lines():
    s = make()
    pinsDict, pinMap = s.set_pins({'P1': 'B', 'P3': 'c', 'P4': 'aux'})
    assert pinMap == {'P1': 'B', 'P2': 'A', 'P3': 'C', 'P4': 'C'}
    # K1: D2-D5, K2: D6-D9
    assert pinsDict == {2: 1, 6: 0, 3: 0, 7: 0, 4: 1, 8: 1, 5: 1, 9: 1}
    with pytest.raises(ValueError):
        s.set_pins({'P5': 'A'})
    with pytest.raises(ValueError):
        s.set_pins({'P1': 'OPEN'})


@pytest.mark.parametrize('mode, levels, led', [
    ('dlts', (1, 0), {'hall': 0, 'dlts': 1, 'aux': 0}),
    ('aux', (1, 1), {'hall': 0, 'dlts': 0, 'aux': 1}),
    ('hall', (0, 0), {'hall': 1, 'dlts': 0, 'aux': 0}),
])
def test_modes(sel, mode, levels, led):
    sel.set_mode(mode)
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, levels)
    assert sel.get_mode() == mode and leds(sel) == led


def test_single_channels_and_mixed(sel):
    sel.set_mode('dlts')
    sel.set_channel(4, 'A')
    assert sel.get_state()['P4'] == 'A' and sel.get_mode() == 'mixed'
    assert relay_levels(sel)['P4'] == (0, 0)
    sel.set_channel('P1', 'aux')
    assert relay_levels(sel)['P1'] == (1, 1)
    assert leds(sel) == {'hall': 1, 'dlts': 1, 'aux': 1}
    sel.set_channel('P4', 'B')
    sel.set_channel('p1', 'dlts')
    assert sel.get_mode() == 'dlts'


def _order(board, start):
    """Pins written after index `start`, in order, relay lines only."""
    return [n for n, _ in board.writes[start:] if 2 <= n <= 9]


def test_hall_to_aux_sets_k2_before_k1(sel):
    sleeps = []
    sel.sleep = sleeps.append
    start = len(sel.board.writes)
    sel.set_channel(1, 'C')
    order = _order(sel.board, start)
    assert order.index(6) < order.index(2)        # K2 (D6) before K1 (D2)
    assert sleeps == [sel.SETTLE_S]


def test_aux_to_hall_releases_k1_before_k2(sel):
    sel.set_channel(1, 'C')
    start = len(sel.board.writes)
    sel.set_channel(1, 'A')
    order = _order(sel.board, start)
    assert order.index(2) < order.index(6)        # K1 (D2) released before K2 (D6)
    assert relay_levels(sel)['P1'] == (0, 0)


def test_never_passes_through_dlts_between_hall_and_aux(sel):
    """Replay every write: at no point is a contact routed to DLTS (K1 on, K2 off)
    while moving between HALL and AUX."""
    for target in ('C', 'A', 'C', 'A'):
        start = len(sel.board.writes)
        before = dict(relay_levels(sel))
        sel.set_channel(2, target)
        k1, k2 = before['P2']
        for pin, level in sel.board.writes[start:]:
            if pin == sel.K1_PINS['P2']:
                k1 = level
            elif pin == sel.K2_PINS['P2']:
                k2 = level
            else:
                continue
            assert (k1, k2) != (1, 0), f'passed through DLTS on the way to {target}'


def test_bad_arguments_write_nothing(sel):
    before = len(sel.board.writes)
    with pytest.raises(ValueError):
        sel.set_mode('both')
    with pytest.raises(ValueError):
        sel.set_channel(5, 'A')
    with pytest.raises(ValueError):
        sel.set_channel(1, 'D')
    assert len(sel.board.writes) == before


def test_require_mode(sel):
    assert 'HALL mode, not DLTS' in sel.require_mode('dlts')
    assert sel.require_mode('hall') is None
    for mode in ('dlts', 'aux'):
        sel.set_mode(mode)
        assert sel.require_mode(mode) is None     # power unknown: not blocked
        sel.board.analog[0].callback(0.0)         # RELAY POWER off
        assert 'RELAY POWER' in sel.require_mode(mode)
        sel.board.analog[0].callback(1.0)
        assert sel.require_mode(mode) is None


def test_not_connected():
    s = make()
    with pytest.raises(RuntimeError, match='not connected'):
        s.set_mode('dlts')
    assert 'not connected' in s.require_mode('dlts')
    assert s.connect_arduino('') == -1


def test_disconnect_leaves_routing_unless_asked(sel):
    sel.set_mode('aux')
    board = sel.board
    sel.disconn_arduino()
    assert board.exited and board.sp.closed and not sel.connected
    assert board.digital[2].value == 1 and board.digital[6].value == 1   # left on AUX

    s = make()
    s.connect_arduino('COM8')
    s.set_mode('aux')
    board = s.board
    s.disconn_arduino(to_hall=True)
    assert board.digital[2].value == 0 and board.digital[6].value == 0 and not s.connected


def test_reconnect_resets_the_record_to_hall(sel):
    sel.set_mode('aux')
    sel.disconn_arduino()
    sel.connect_arduino('COM8')                   # a new board boots LOW = Hall
    assert sel.get_mode() == 'hall'
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, (0, 0))


def test_routing_table_names_the_cabling(sel):
    sel.set_channel(1, 'B')
    sel.set_channel(2, 'C')
    table = sel.routing_table()
    assert 'HCUR' in table and 'switch box' in table and 'OCVD box' in table


def test_module_wrappers_use_the_singleton(monkeypatch):
    monkeypatch.setattr(hdsC, 'selector', make())
    assert hdsC.connect_arduino('COM8') == 0
    hdsC.set_mode('aux')
    assert hdsC.get_mode() == 'aux' and hdsC.require_mode('aux') is None
    hdsC.disconn_arduino(to_hall=True)
    assert hdsC.get_state() == dict.fromkeys(hdsC.CONTACTS, 'A')
