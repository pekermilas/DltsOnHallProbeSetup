# -*- coding: utf-8 -*-
"""
HDS-4 selector (hardware/hallDltsSelector/), revision 4: the planned relay box
that replaces the four manual A/B boxes between the Instec stage contacts
P1-P4 and the instruments, and adds a third path, AUX.

Built and driven the same way as the Hall software's switch box
(HallProbe_Software/switchBox.py): an Arduino running the stock
**StandardFirmata** sketch, with all the logic here in Python through
pyfirmata2. A table maps a mode to pin levels (set_pins), and set_state()
writes them with arduino.digital[pin].write().

    position A = Hall  (Keithley 2450 through the Arduino switch box)
                 - also every contact's state with no relay power / at boot
    position B = DLTS  (MFIA: P1 HCUR, P2 LCUR, P3 LPOT, P4 free)
    position C = AUX   (the OCVD box now; any later method that plugs in there)

Each contact has two changeover relay pairs in cascade, each pair switching
the centre conductor and the shield together:

    K1 pair: released = HALL,  energized = on to K2
    K2 pair: released = DLTS,  energized = AUX

    position   K1 line   K2 line
    A (Hall)   LOW       LOW
    B (DLTS)   HIGH      LOW
    C (AUX)    HIGH      HIGH

Changeover contacts break before they make, so a contact is never on two
paths at once. set_state() also orders the writes so that a contact moving
between HALL and AUX never passes through DLTS: going away from Hall, K2 is
set first (it is not connected to the stage yet), then K1; going to Hall, K1
is released first, then K2. SETTLE_S separates the two steps.

Difference from switchBox.py, for the Hall + DLTS merge: the board handle and
the connection flag live on the object (self.board, self.connected), not in an
app config module, so both programs can import this file.

Example:
    import hallDltsSelector_Control as hdsC
    hdsC.connect_arduino('COM8')
    hdsC.set_mode('aux')
    hdsC.get_state()          # {'P1': 'C', 'P2': 'C', 'P3': 'C', 'P4': 'C'}
    hdsC.disconn_arduino(to_hall=True)
"""
import time

from pyfirmata2 import Arduino


class HallDltsSelector:
    CONTACTS = ('P1', 'P2', 'P3', 'P4')
    # Arduino digital pins. Each pin drives two module inputs: the centre and
    # the shield relay of one pair (K1 relays on module M1, K2 relays on M2).
    K1_PINS = {'P1': 2, 'P2': 3, 'P3': 4, 'P4': 5}
    K2_PINS = {'P1': 6, 'P2': 7, 'P3': 8, 'P4': 9}
    # Front-panel LEDs: lit when some contact is on that path.
    LED_PINS = {'hall': 10, 'dlts': 11, 'aux': 12}
    # Analog input reading the switched relay supply through a 10k/10k divider.
    POWER_SENSE_PIN = 0          # A0
    POWER_ON_LEVEL = 0.4         # fraction of 5 V at A0 (about 2 V)
    # StandardFirmata drives every pin LOW at boot, so the relay modules must
    # energize on HIGH ("high-level trigger"): LOW = released = Hall.
    RELAY_ON_LEVEL = 1
    # Time between the two write steps of a change (relays operate in ~10 ms).
    SETTLE_S = 0.05
    POSITION_NAMES = {'A': 'Hall', 'B': 'DLTS', 'C': 'AUX'}
    POSITION_ALIASES = {'HALL': 'A', 'DLTS': 'B', 'AUX': 'C'}
    # (K1 level, K2 level) for each position, in "energized" terms.
    POSITION_RELAYS = {'A': (0, 0), 'B': (1, 0), 'C': (1, 1)}
    MODES = {'hall': 'A', 'dlts': 'B', 'aux': 'C'}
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

    # ---- mode table -----------------------------------------------------------
    def configurations(self, mode):
        """Position of each contact for `mode` ('hall', 'dlts' or 'aux')."""
        mode = str(mode).lower()
        if mode not in self.MODES:
            raise ValueError("Unsupported selector mode (use 'hall', 'dlts' or 'aux')")
        return dict.fromkeys(self.CONTACTS, self.MODES[mode])

    def _position(self, pos):
        pos = str(pos).upper()
        pos = self.POSITION_ALIASES.get(pos, pos)
        if pos not in self.POSITION_NAMES:
            raise ValueError(f"Unknown position {pos!r} (use 'A' = Hall, 'B' = DLTS or 'C' = AUX)")
        return pos

    def set_pins(self, P):
        """Pin levels for positions P ({'P1': 'A'|'B'|'C', ...}; contacts left out keep
        their current position). Returns (pinsDict {pin: level}, pinMap {contact: position})."""
        pinMap = dict(self.positions)
        for contact, pos in P.items():
            contact = str(contact).upper()
            if contact not in self.CONTACTS:
                raise ValueError(f"Unknown contact {contact!r} (use P1-P4)")
            pinMap[contact] = self._position(pos)
        off = 1 - self.RELAY_ON_LEVEL
        pinsDict = {}
        for c in self.CONTACTS:
            k1, k2 = self.POSITION_RELAYS[pinMap[c]]
            pinsDict[self.K1_PINS[c]] = self.RELAY_ON_LEVEL if k1 else off
            pinsDict[self.K2_PINS[c]] = self.RELAY_ON_LEVEL if k2 else off
        return pinsDict, pinMap

    def _write_order(self, pinsDict):
        """Split the writes into two steps. Step 1: K2 of every contact whose K1
        will be energized (K2 is then still off the stage or only flips
        DLTS <-> AUX), and K1 of every contact going to Hall. Step 2: the rest."""
        first, second = {}, {}
        for c in self.CONTACTS:
            p1, p2 = self.K1_PINS[c], self.K2_PINS[c]
            k1 = pinsDict.get(p1)
            if k1 is None:   # caller left K1 out: it keeps its current level
                k1 = self.RELAY_ON_LEVEL if self.POSITION_RELAYS[self.positions[c]][0] else 1 - self.RELAY_ON_LEVEL
            if k1 == self.RELAY_ON_LEVEL:
                if p2 in pinsDict:
                    first[p2] = pinsDict[p2]
                if p1 in pinsDict:
                    second[p1] = pinsDict[p1]
            else:
                if p1 in pinsDict:
                    first[p1] = pinsDict[p1]
                if p2 in pinsDict:
                    second[p2] = pinsDict[p2]
        for pin, level in pinsDict.items():   # pins that are not relay lines
            if pin not in first and pin not in second:
                first[pin] = level
        return first, second

    def set_state(self, pinsDict, pinMap=None):
        """Write the pin levels to the board in the safe order, then the front LEDs."""
        if not self.connected or self.board is None:
            raise RuntimeError("Hall/DLTS selector is not connected")
        first, second = self._write_order(pinsDict)
        for pin, level in first.items():
            self.board.digital[pin].write(level)
        if second:
            self.sleep(self.SETTLE_S)
            for pin, level in second.items():
                self.board.digital[pin].write(level)
        if pinMap is not None:
            self.positions = dict(pinMap)
        used = set(self.positions.values())
        for name, pos in (('hall', 'A'), ('dlts', 'B'), ('aux', 'C')):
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
        self.board = self.boardFactory(port)
        self.port = port
        self.connected = True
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
        """'hall', 'dlts' or 'aux' for all four contacts. Switch only with the
        instrument outputs off."""
        return self.set_state(*self.set_pins(self.configurations(mode)))

    def set_channel(self, contact, position):
        """One contact: contact 1-4 or 'P1'-'P4'; position 'A'/'hall', 'B'/'dlts' or 'C'/'aux'."""
        contact = str(contact).upper()
        if not contact.startswith('P'):
            contact = 'P' + contact
        return self.set_state(*self.set_pins({contact: position}))

    def get_state(self):
        """Positions last written {'P1': 'A'|'B'|'C', ...}."""
        return dict(self.positions)

    def get_mode(self):
        """'hall', 'dlts', 'aux' or 'mixed', from the positions last written."""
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
            else:
                to = self.AUX_CABLING[c]
            lines.append(f'{c:<9}{p + " (" + self.POSITION_NAMES[p] + ")":<11}{to}')
        return '\n'.join(lines)


selector = HallDltsSelector()
CONTACTS = HallDltsSelector.CONTACTS
K1_PINS = HallDltsSelector.K1_PINS
K2_PINS = HallDltsSelector.K2_PINS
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
