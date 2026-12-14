# -*- coding: utf-8 -*-
"""
HDS-4 selector (hardware/hallDltsSelector/), revision 5: the planned relay box
that replaces the four manual A/B boxes between the Instec stage contacts
P1-P4 and the instruments, with a third path (AUX) and a "not connected" state.

Built and driven the same way as the Hall software's switch box
(HallProbe_Software/switchBox.py): an Arduino running the stock
**StandardFirmata** sketch, with all the logic here in Python through
pyfirmata2. A table maps a mode to pin levels (set_pins), and set_state()
writes them with arduino.digital[pin].write().

    position A = Hall  (Keithley 2450 through the Arduino switch box)
                 - also every contact's state with no relay power / at boot
    position B = DLTS  (MFIA: P1 HCUR, P2 LCUR, P3 LPOT, P4 free)
    position C = AUX   (the OCVD box now; any later method that plugs in there)
    position D = OPEN  (connected to nothing: for troubleshooting a set-up)

Each contact has three changeover relay pairs in cascade, each pair switching
the centre conductor and the shield together:

    K1 pair: released = HALL,  energized = on to K2
    K2 pair: released = DLTS,  energized = on to K3
    K3 pair: released = AUX,   energized = OPEN (NO terminals left empty)

    position   K1 line   K2 line   K3 line
    A (Hall)   LOW       LOW       LOW
    B (DLTS)   HIGH      LOW       LOW
    C (AUX)    HIGH      HIGH      LOW
    D (OPEN)   HIGH      HIGH      HIGH

The energized relays of a contact are always K1..Kj (a prefix of the chain),
and the first released relay decides where the contact goes. Changeover
contacts break before they make, and set_state() orders the writes so that a
contact goes straight from its old path to its new one, never through a third:
relays being energized are set deepest first (they are still behind a released
relay), relays being released are cleared shallowest first. SETTLE_S separates
the steps (at most three).

OPEN is a commanded state: with no relay power, at boot, or with the USB
unplugged every contact falls back to Hall.

The K3 lines use the Nano's A1-A4 as digital outputs. pyfirmata2's automatic
set-up leaves those pins out, so the board is opened with LAYOUT (pins 0-19)
and A1-A4 are switched to output mode on connect.

Difference from switchBox.py, for the merge: the board handle and the
connection flag live on the object (self.board, self.connected), not in an app
config module, so every program can import this file.

Example:
    import hallDltsSelector_Control as hdsC
    hdsC.connect_arduino('COM8')
    hdsC.set_mode('open')
    hdsC.get_state()          # {'P1': 'D', 'P2': 'D', 'P3': 'D', 'P4': 'D'}
    hdsC.disconn_arduino(to_hall=True)
"""
import time

from pyfirmata2 import Arduino, OUTPUT


class HallDltsSelector:
    CONTACTS = ('P1', 'P2', 'P3', 'P4')
    # Arduino pins. Each pin drives two module inputs: the centre and the shield
    # relay of one pair (K1 relays on module M1, K2 on M2, K3 on M3).
    K1_PINS = {'P1': 2, 'P2': 3, 'P3': 4, 'P4': 5}
    K2_PINS = {'P1': 6, 'P2': 7, 'P3': 8, 'P4': 9}
    K3_PINS = {'P1': 15, 'P2': 16, 'P3': 17, 'P4': 18}     # A1-A4 used as digital pins
    # Front-panel LEDs: lit when some contact is on that path (D13 also lights the Nano's own LED).
    LED_PINS = {'hall': 10, 'dlts': 11, 'aux': 12, 'open': 13}
    # Analog input reading the switched relay supply through a 10k/10k divider.
    POWER_SENSE_PIN = 0          # A0
    POWER_ON_LEVEL = 0.4         # fraction of 5 V at A0 (about 2 V)
    # pyfirmata2 board layout: an Arduino Nano with A0-A5 also usable as digital pins 14-19.
    LAYOUT = {'digital': tuple(range(20)), 'analog': tuple(range(8)),
              'pwm': (3, 5, 6, 9, 10, 11), 'use_ports': True, 'disabled': (0, 1)}
    # StandardFirmata drives every pin LOW at boot, so the relay modules must
    # energize on HIGH ("high-level trigger"): LOW = released = Hall.
    RELAY_ON_LEVEL = 1
    # Time between write steps of a change (relays operate in ~10 ms).
    SETTLE_S = 0.05
    POSITION_NAMES = {'A': 'Hall', 'B': 'DLTS', 'C': 'AUX', 'D': 'OPEN'}
    POSITION_ALIASES = {'HALL': 'A', 'DLTS': 'B', 'AUX': 'C', 'OPEN': 'D'}
    # (K1, K2, K3) energized for each position.
    POSITION_RELAYS = {'A': (0, 0, 0), 'B': (1, 0, 0), 'C': (1, 1, 0), 'D': (1, 1, 1)}
    MODES = {'hall': 'A', 'dlts': 'B', 'aux': 'C', 'open': 'D'}
    # What each DLTS-side (B) jack is cabled to on the MFIA (2-terminal setup).
    DLTS_CABLING = {'P1': 'MFIA Signal Output HCUR', 'P2': 'MFIA Signal Input LCUR',
                    'P3': 'MFIA Signal Input LPOT', 'P4': 'free'}
    # What each AUX-side (C) jack is cabled to (OCVD box, when built).
    AUX_CABLING = {'P1': 'AUX P1 (OCVD box)', 'P2': 'AUX P2 (OCVD box)',
                   'P3': 'AUX P3 (free)', 'P4': 'AUX P4 (free)'}

    def __init__(self, boardFactory=Arduino, sleep=time.sleep):
        self.boardFactory = boardFactory     # tests pass a fake board class
        self.sleep = sleep                   # tests pass a recorder
        self.board = None
        self.connected = False
        self.port = None
        # Last positions written (Firmata cannot read them back); boot state = Hall.
        self.positions = dict.fromkeys(self.CONTACTS, 'A')
        self.powerLevel = None               # latest A0 sample, 0-1 (None until one arrives)

    def _relay_pins(self, contact):
        """(K1 pin, K2 pin, K3 pin) of a contact, shallowest first."""
        return self.K1_PINS[contact], self.K2_PINS[contact], self.K3_PINS[contact]

    # ---- mode table -----------------------------------------------------------
    def configurations(self, mode):
        """Position of each contact for `mode` ('hall', 'dlts', 'aux' or 'open')."""
        mode = str(mode).lower()
        if mode not in self.MODES:
            raise ValueError("Unsupported selector mode (use 'hall', 'dlts', 'aux' or 'open')")
        return dict.fromkeys(self.CONTACTS, self.MODES[mode])

    def _position(self, pos):
        pos = str(pos).upper()
        pos = self.POSITION_ALIASES.get(pos, pos)
        if pos not in self.POSITION_NAMES:
            raise ValueError(f"Unknown position {pos!r} "
                             "(use 'A' = Hall, 'B' = DLTS, 'C' = AUX or 'D' = OPEN)")
        return pos

    def set_pins(self, P):
        """Pin levels for positions P ({'P1': 'A'|'B'|'C'|'D', ...}; contacts left out
        keep their current position). Returns (pinsDict {pin: level}, pinMap {contact: position})."""
        pinMap = dict(self.positions)
        for contact, pos in P.items():
            contact = str(contact).upper()
            if contact not in self.CONTACTS:
                raise ValueError(f"Unknown contact {contact!r} (use P1-P4)")
            pinMap[contact] = self._position(pos)
        off = 1 - self.RELAY_ON_LEVEL
        pinsDict = {}
        for c in self.CONTACTS:
            for pin, energized in zip(self._relay_pins(c), self.POSITION_RELAYS[pinMap[c]]):
                pinsDict[pin] = self.RELAY_ON_LEVEL if energized else off
        return pinsDict, pinMap

    def _current_level(self, pin):
        """Level last written to a relay pin (from the recorded positions)."""
        for c in self.CONTACTS:
            pins = self._relay_pins(c)
            if pin in pins:
                energized = self.POSITION_RELAYS[self.positions[c]][pins.index(pin)]
                return self.RELAY_ON_LEVEL if energized else 1 - self.RELAY_ON_LEVEL
        return None

    def _write_order(self, pinsDict):
        """Split the writes into steps. Per contact, the relays to energize go
        deepest first and the relays to release go shallowest first, one relay
        stage per step, so a contact moves straight to its new path. Step k
        holds the k-th change of every contact; unchanged relay pins and the
        non-relay pins go in the first step."""
        on = self.RELAY_ON_LEVEL
        steps = [{}]
        for c in self.CONTACTS:
            pins = self._relay_pins(c)
            energize = [p for p in reversed(pins)
                        if p in pinsDict and pinsDict[p] == on and self._current_level(p) != on]
            release = [p for p in pins
                       if p in pinsDict and pinsDict[p] != on and self._current_level(p) == on]
            changes = energize + release      # a move only ever does one of the two
            for k, p in enumerate(changes):
                while len(steps) <= k:
                    steps.append({})
                steps[k][p] = pinsDict[p]
            for p in pins:                     # unchanged: re-write in step 1 (harmless)
                if p in pinsDict and p not in changes:
                    steps[0][p] = pinsDict[p]
        relayPins = {p for c in self.CONTACTS for p in self._relay_pins(c)}
        for pin, level in pinsDict.items():
            if pin not in relayPins:
                steps[0][pin] = level
        return [s for s in steps if s]

    def set_state(self, pinsDict, pinMap=None):
        """Write the pin levels to the board in the safe order, then the front LEDs."""
        if not self.connected or self.board is None:
            raise RuntimeError("Hall/DLTS selector is not connected")
        for i, step in enumerate(self._write_order(pinsDict)):
            if i:
                self.sleep(self.SETTLE_S)
            for pin, level in step.items():
                self.board.digital[pin].write(level)
        if pinMap is not None:
            self.positions = dict(pinMap)
        used = set(self.positions.values())
        for name, pos in (('hall', 'A'), ('dlts', 'B'), ('aux', 'C'), ('open', 'D')):
            self.board.digital[self.LED_PINS[name]].write(int(pos in used))
        return 0

    # ---- connection -------------------------------------------------------------
    def connect_arduino(self, port):
        """Open the StandardFirmata board on `port`. Every contact is put on Hall
        (the boot state, written again so the record matches the board)."""
        if self.connected:
            print('Hall/DLTS selector is already connected!')
            return 0
        if not port:
            print('Please specify the Hall/DLTS selector port!')
            return -1
        self.board = self.boardFactory(port, layout=self.LAYOUT)
        self.port = port
        self.connected = True
        # A1-A4 boot as analog inputs (relays released); make them digital outputs, LOW.
        for pin in self.K3_PINS.values():
            self.board.digital[pin].mode = OUTPUT
        try:
            sense = self.board.analog[self.POWER_SENSE_PIN]
            sense.register_callback(self._on_power_sample)
            sense.enable_reporting()
            self.board.samplingOn(100)
        except Exception:
            self.powerLevel = None           # relay_power() then reports "unknown"
        self.positions = dict.fromkeys(self.CONTACTS, 'A')
        self.set_state(*self.set_pins(self.configurations('hall')))
        return 0

    def disconn_arduino(self, to_hall=False):
        """Close the board. The routing is left as it is unless to_hall=True."""
        if not self.connected:
            print('Nothing to do!')
            return 0
        if to_hall:
            self.set_state(*self.set_pins(self.configurations('hall')))
        try:
            self.board.exit()
            self.board.sp.close()
        finally:
            self.board = None
            self.connected = False
        return 0

    def _on_power_sample(self, value):
        self.powerLevel = value

    # ---- routing ---------------------------------------------------------------
    def set_mode(self, mode):
        """'hall', 'dlts', 'aux' or 'open' for all four contacts. Switch only with
        the instrument outputs off."""
        return self.set_state(*self.set_pins(self.configurations(mode)))

    def set_channel(self, contact, position):
        """One contact: contact 1-4 or 'P1'-'P4'; position 'A'/'hall', 'B'/'dlts',
        'C'/'aux' or 'D'/'open'."""
        contact = str(contact).upper()
        if not contact.startswith('P'):
            contact = 'P' + contact
        return self.set_state(*self.set_pins({contact: position}))

    def get_state(self):
        """Positions last written {'P1': 'A'|'B'|'C'|'D', ...}."""
        return dict(self.positions)

    def get_mode(self):
        """'hall', 'dlts', 'aux', 'open' or 'mixed', from the positions last written."""
        values = set(self.positions.values())
        for mode, pos in self.MODES.items():
            if values == {pos}:
                return mode
        return 'mixed'

    def relay_power(self):
        """True / False from the A0 power sense, or None before the first sample."""
        if self.powerLevel is None:
            return None
        return self.powerLevel >= self.POWER_ON_LEVEL

    def require_mode(self, mode):
        """None if the sample is routed to `mode`, else the reason. For a run's
        setup check (planned). With relay power off every contact is on Hall."""
        mode = str(mode).lower()
        if not self.connected:
            return 'Hall/DLTS selector is not connected'
        current = self.get_mode()
        if current != mode:
            return f'Hall/DLTS selector is in {current.upper()} mode, not {mode.upper()}'
        if mode != 'hall' and self.relay_power() is False:
            return 'Hall/DLTS selector RELAY POWER switch is off (every contact is on Hall)'
        return None

    def routing_table(self):
        """Text table: each contact, its position and what it is connected to."""
        lines = ['Contact  Position   Connected to']
        for c, p in self.positions.items():
            if p == 'A':
                to = 'Arduino switch box (Keithley)'
            elif p == 'B':
                to = self.DLTS_CABLING[c]
            elif p == 'C':
                to = self.AUX_CABLING[c]
            else:
                to = 'nothing (OPEN)'
            lines.append(f'{c:<9}{p + " (" + self.POSITION_NAMES[p] + ")":<11}{to}')
        return '\n'.join(lines)


selector = HallDltsSelector()
CONTACTS = HallDltsSelector.CONTACTS
K1_PINS = HallDltsSelector.K1_PINS
K2_PINS = HallDltsSelector.K2_PINS
K3_PINS = HallDltsSelector.K3_PINS
DLTS_CABLING = HallDltsSelector.DLTS_CABLING
AUX_CABLING = HallDltsSelector.AUX_CABLING


def configurations(mode):
    return selector.configurations(mode)


def set_pins(P):
    return selector.set_pins(P)


def set_state(pinsDict, pinMap=None):
    return selector.set_state(pinsDict, pinMap)


def connect_arduino(port):
    return selector.connect_arduino(port)


def disconn_arduino(to_hall=False):
    return selector.disconn_arduino(to_hall)


def set_mode(mode):
    return selector.set_mode(mode)


def set_channel(contact, position):
    return selector.set_channel(contact, position)


def get_state():
    return selector.get_state()


def get_mode():
    return selector.get_mode()


def relay_power():
    return selector.relay_power()


def require_mode(mode):
    return selector.require_mode(mode)


def routing_table():
    return selector.routing_table()


if __name__ == '__main__':
    print('Hall/DLTS selector Lib is loaded')
    print(routing_table())
