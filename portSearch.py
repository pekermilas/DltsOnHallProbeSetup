# -*- coding: utf-8 -*-
"""
Start-up search for the instrument ports, as in HallProbe_Software/portSearch.py.

Each instrument is recognised by the USB vendor/product ID (VID:PID) that
Windows or VISA reports. No port or instrument is opened by the search.

    Temperature controller  Instec mK2000B, STM32 virtual COM port  0483:5740  serial
    Light source AWG        Agilent/Keysight 33220A                 0957:0407  VISA (USB)

The MFIA needs no search: zurichInstruments_Control finds DEV32271 by its
serial through Zurich Instruments' discovery. The HDS-4 selector is not built
and is not searched for yet.

A device not found keeps its default (DEFAULT_PORTS; the AWG box is left as is).
"""

import re

import dltsConfig as dltsc
import instecTempStage_Control as tsC
import agilent33220A_Control as awgC

# Default serial ports (the same as HallProbe_Software's hallProbeConfig.DEFAULT_PORTS
# for the shared devices). Used when a device is not found.
DEFAULT_PORTS = {'tController': tsC.DEFAULT_PORT}

# device -> (name in messages, accepted (VID, PID) pairs (PID None: any),
#            description fragments used when the port reports no USB IDs)
SERIAL_DEVICE_IDS = {
    'tController': ('Temperature controller', [(0x0483, 0x5740)], ['STM32', 'STMicroelectronics']),
}

# (VID, PID) pairs of the light-source AWG on a USB VISA resource
# ('USB0::0x0957::0x0407::MY44036454::INSTR').
AWG_USB_IDS = [(0x0957, 0x0407)]
_USB_RESOURCE = re.compile(r'^USB\d*::(0x[0-9A-Fa-f]+|\d+)::(0x[0-9A-Fa-f]+|\d+)::', re.IGNORECASE)


def _matches(port, ids, descriptions):
    if port.vid is not None:
        return any(port.vid == vid and (pid is None or port.pid == pid) for vid, pid in ids)
    text = f'{port.description or ""} {port.manufacturer or ""}'.lower()
    return any(d.lower() in text for d in descriptions)


def list_ports():
    """The serial ports present now (pyserial ListPortInfo objects); [] on error."""
    try:
        import serial.tools.list_ports
        return list(serial.tools.list_ports.comports())
    except Exception as exc:
        dltsc.log_to_textbox(f'Port search: could not list the serial ports: {exc}')
        return []


def find_ports(ports=None):
    """{device: port or None} for the devices of SERIAL_DEVICE_IDS, plus a list
    of messages. When a device matches several ports its default port is
    preferred, otherwise the lowest-numbered one (with a warning)."""
    if ports is None:
        ports = list_ports()
    found, notes = {}, []
    for device, (name, ids, descriptions) in SERIAL_DEVICE_IDS.items():
        candidates = sorted((p.device for p in ports if _matches(p, ids, descriptions)),
                            key=lambda d: (len(d), d))
        if not candidates:
            found[device] = None
            continue
        default = DEFAULT_PORTS.get(device)
        found[device] = default if default in candidates else candidates[0]
        if len(candidates) > 1:
            notes.append(f'Port search: {name} matches {", ".join(candidates)}; '
                         f'{found[device]} is used (check the Input Parameters tab).')
    return found, notes


def find_port(device):
    """The port of one device (a SERIAL_DEVICE_IDS key), or None when not found."""
    return find_ports()[0].get(device)


def is_awg_resource(resource):
    """True when a VISA resource name carries the 33220A's USB IDs."""
    m = _USB_RESOURCE.match(str(resource or '').strip())
    if not m:
        return False
    vid, pid = (int(x, 0) for x in m.groups())
    return (vid, pid) in AWG_USB_IDS


def find_awg_resource(resources=None):
    """The 33220A's VISA resource (the first USB one with its IDs), or None.
    Another USB instrument on the bench (e.g. the Hall Keithley 2450) is not taken."""
    if resources is None:
        resources = awgC.list_resources()
    return next((r for r in resources if is_awg_resource(r)), None)


def apply_port_search():
    """Tk main thread, at start-up: search the ports and set the Input
    Parameters boxes to what was found -- the temperature controller's Serial
    Port and the light source's AWG VISA Resource. A device not found keeps the
    box as it was (the default port). Returns {device: port or None}."""
    summary = []
    found, notes = find_ports()

    port = found.get('tController')
    box = (dltsc.t_param_inputField or {}).get('Serial Port')
    var = getattr(dltsc, 't_portVar', None)
    if port:
        if box is not None and port not in box.cget('values'):
            box.config(values=list(box.cget('values')) + [port])
        if var is not None:
            var.set(port)
        summary.append(f'temperature controller {port}')
    else:
        current = var.get() if var is not None else DEFAULT_PORTS['tController']
        summary.append(f'temperature controller not found (default {current} kept)')

    resources = awgC.list_resources()
    awg = find_awg_resource(resources)
    found['awg'] = awg
    field = (dltsc.l_param_inputField or {}).get('AWG VISA Resource')
    awgVar = (dltsc.l_params_vars or {}).get('AWG VISA Resource')
    if field is not None:
        field['values'] = resources
    if awg:
        if awgVar is not None:
            awgVar.set(awg)
        summary.append(f'light source 33220A {awg}')
    else:
        summary.append('light source 33220A not found')

    dltsc.log_to_textbox('Port search: ' + ', '.join(summary) + '.')
    for note in notes:
        dltsc.log_to_textbox(note)
    return found
