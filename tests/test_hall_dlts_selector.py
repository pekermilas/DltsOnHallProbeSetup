"""HDS-4 selector driver, revision 5 (Hall / DLTS / AUX / OPEN; StandardFirmata +
pyfirmata2, the same structure as HallProbe_Software/switchBox.py), against a fake
pyfirmata2 board."""
import itertools

import pytest

import hallDltsSelector_Control as hdsC


class FakePin:
    def __init__(self, log, n):
        self.log, self.n = log, n
        self.value = None
        self.callback = None
        self.reporting = False
        self.modes = []                      # modes set from Python (SET_PIN_MODE messages)

    @property
    def mode(self):
        return self.modes[-1] if self.modes else None

    @mode.setter
    def mode(self, m):
        self.modes.append(m)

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

    def __init__(self, port, layout=None):
        self.port = port
        self.layout = layout
        self.writes = []
        self.digital = [FakePin(self.writes, n) for n in range(20)]
        self.analog = [FakePin(self.writes, 100 + n) for n in range(8)]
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
    """{contact: (K1, K2, K3) levels} as last written to the board."""
    return {c: tuple(s.board.digital[p].value for p in s._relay_pins(c)) for c in s.CONTACTS}


def leds(s):
    return {n: s.board.digital[p].value for n, p in s.LED_PINS.items()}


def path_of(levels):
    """Where a contact is routed for relay levels (K1, K2, K3): the first released relay decides."""
    for k, pos in zip(levels, 'ABC'):
        if not k:
            return pos
    return 'D'


ALL = {'hall': 'A', 'dlts': 'B', 'aux': 'C', 'open': 'D'}
LEVELS = {'A': (0, 0, 0), 'B': (1, 0, 0), 'C': (1, 1, 0), 'D': (1, 1, 1)}


def test_pin_plan_is_disjoint_and_fits_a_nano():
    s = make()
    pins = (list(s.K1_PINS.values()) + list(s.K2_PINS.values()) + list(s.K3_PINS.values())
            + list(s.LED_PINS.values()))
    assert len(set(pins)) == len(pins) == 16
    assert all(2 <= p <= 19 for p in pins)                # D0/D1 are the serial port
    assert s.POWER_SENSE_PIN + 14 not in pins             # A0 stays the analog power sense
    assert set(s.K3_PINS.values()) == {15, 16, 17, 18}    # A1-A4


def test_connect_uses_the_full_layout_and_makes_a1_a4_outputs(sel):
    assert sel.board.layout['digital'] == tuple(range(20))
    for p in sel.K3_PINS.values():
        assert sel.board.digital[p].mode == hdsC.OUTPUT
    assert sel.board.digital[14].modes == []              # A0 is left alone


def test_connect_puts_every_contact_on_hall(sel):
    assert sel.connected and sel.board.port == 'COM8'
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, (0, 0, 0))
    assert sel.get_mode() == 'hall'
    assert leds(sel) == {'hall': 1, 'dlts': 0, 'aux': 0, 'open': 0}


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
    for mode, pos in ALL.items():
        assert s.configurations(mode.upper()) == dict.fromkeys(hdsC.CONTACTS, pos)
    with pytest.raises(ValueError):
        s.configurations('both')


def test_set_pins_maps_positions_to_three_relay_lines():
    s = make()
    pinsDict, pinMap = s.set_pins({'P1': 'B', 'P2': 'open', 'P3': 'c'})
    assert pinMap == {'P1': 'B', 'P2': 'D', 'P3': 'C', 'P4': 'A'}
    # K1: D2-D5, K2: D6-D9, K3: A1-A4 (15-18)
    assert pinsDict == {2: 1, 6: 0, 15: 0,
                        3: 1, 7: 1, 16: 1,
                        4: 1, 8: 1, 17: 0,
                        5: 0, 9: 0, 18: 0}
    with pytest.raises(ValueError):
        s.set_pins({'P5': 'A'})
    with pytest.raises(ValueError):
        s.set_pins({'P1': 'E'})


@pytest.mark.parametrize('mode', list(ALL))
def test_modes(sel, mode):
    sel.set_mode('dlts' if mode == 'hall' else 'hall')
    sel.set_mode(mode)
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, LEVELS[ALL[mode]])
    assert sel.get_mode() == mode
    assert leds(sel) == {m: int(m == mode) for m in ALL}


def test_single_channels_and_mixed(sel):
    sel.set_mode('dlts')
    sel.set_channel(4, 'open')
    assert sel.get_state()['P4'] == 'D' and sel.get_mode() == 'mixed'
    assert relay_levels(sel)['P4'] == (1, 1, 1)
    sel.set_channel('P1', 'aux')
    sel.set_channel('p2', 'A')
    assert relay_levels(sel)['P1'] == (1, 1, 0)
    assert leds(sel) == {'hall': 1, 'dlts': 1, 'aux': 1, 'open': 1}
    assert 'nothing (OPEN)' in sel.routing_table()


@pytest.mark.parametrize('start, target', list(itertools.product('ABCD', repeat=2)))
def test_every_move_goes_straight_to_the_new_path(start, target):
    """Replay every write of a move: the contact is only ever on its old path or
    its new one, never on a third (e.g. Hall -> OPEN never touches DLTS or AUX)."""
    sleeps = []
    s = make(sleeps)
    s.connect_arduino('COM8')
    s.set_channel(2, start)
    sleeps.clear()
    begin = len(s.board.writes)
    s.set_channel(2, target)
    levels = list(LEVELS[start])
    seen = {path_of(levels)}
    pins = s._relay_pins('P2')
    for pin, level in s.board.writes[begin:]:
        if pin in pins:
            levels[pins.index(pin)] = level
            seen.add(path_of(levels))
    assert tuple(levels) == LEVELS[target]
    assert seen <= {start, target}, f'{start} -> {target} passed through {seen - {start, target}}'
    # one settle per extra relay stage that changes
    changed = sum(a != b for a, b in zip(LEVELS[start], LEVELS[target]))
    assert len(sleeps) == max(changed - 1, 0)


def test_hall_to_open_energizes_deepest_first(sel):
    begin = len(sel.board.writes)
    sel.set_channel(1, 'D')
    order = [n for n, _ in sel.board.writes[begin:] if n in (2, 6, 15)]
    assert order == [15, 6, 2]                    # K3, then K2, then K1


def test_open_to_hall_releases_shallowest_first(sel):
    sel.set_channel(1, 'D')
    begin = len(sel.board.writes)
    sel.set_channel(1, 'A')
    order = [n for n, _ in sel.board.writes[begin:] if n in (2, 6, 15)]
    assert order[0] == 2                          # K1 first: back on Hall at once


def test_all_four_contacts_move_together_in_three_steps():
    sleeps = []
    s = make(sleeps)
    s.connect_arduino('COM8')
    sleeps.clear()
    s.set_mode('open')
    assert sleeps == [s.SETTLE_S, s.SETTLE_S]
    assert relay_levels(s) == dict.fromkeys(hdsC.CONTACTS, (1, 1, 1))


def test_bad_arguments_write_nothing(sel):
    before = len(sel.board.writes)
    with pytest.raises(ValueError):
        sel.set_mode('both')
    with pytest.raises(ValueError):
        sel.set_channel(5, 'A')
    with pytest.raises(ValueError):
        sel.set_channel(1, 'E')
    assert len(sel.board.writes) == before


def test_require_mode(sel):
    assert 'HALL mode, not DLTS' in sel.require_mode('dlts')
    assert sel.require_mode('hall') is None
    for mode in ('dlts', 'aux', 'open'):
        sel.set_mode(mode)
        assert sel.require_mode(mode) is None     # power unknown: not blocked
        sel.board.analog[0].callback(0.0)         # RELAY POWER off: everything is on Hall
        assert 'RELAY POWER' in sel.require_mode(mode)
        sel.board.analog[0].callback(1.0)
        assert sel.require_mode(mode) is None


def test_not_connected():
    s = make()
    with pytest.raises(RuntimeError, match='not connected'):
        s.set_mode('open')
    assert 'not connected' in s.require_mode('dlts')
    assert s.connect_arduino('') == -1


def test_disconnect_leaves_routing_unless_asked(sel):
    sel.set_mode('open')
    board = sel.board
    sel.disconn_arduino()
    assert board.exited and board.sp.closed and not sel.connected
    assert [board.digital[p].value for p in (2, 6, 15)] == [1, 1, 1]   # left OPEN

    s = make()
    s.connect_arduino('COM8')
    s.set_mode('open')
    board = s.board
    s.disconn_arduino(to_hall=True)
    assert [board.digital[p].value for p in (2, 6, 15)] == [0, 0, 0] and not s.connected


def test_reconnect_resets_the_record_to_hall(sel):
    sel.set_mode('open')
    sel.disconn_arduino()
    sel.connect_arduino('COM8')                   # a new board boots LOW = Hall
    assert sel.get_mode() == 'hall'
    assert relay_levels(sel) == dict.fromkeys(hdsC.CONTACTS, (0, 0, 0))


def test_routing_table_names_the_cabling(sel):
    sel.set_channel(1, 'B')
    sel.set_channel(2, 'C')
    sel.set_channel(3, 'D')
    table = sel.routing_table()
    assert 'HCUR' in table and 'switch box' in table and 'OCVD box' in table and 'OPEN' in table


def test_module_wrappers_use_the_singleton(monkeypatch):
    monkeypatch.setattr(hdsC, 'selector', make())
    assert hdsC.connect_arduino('COM8') == 0
    hdsC.set_mode('open')
    assert hdsC.get_mode() == 'open' and hdsC.require_mode('open') is None
    hdsC.disconn_arduino(to_hall=True)
    assert hdsC.get_state() == dict.fromkeys(hdsC.CONTACTS, 'A')
