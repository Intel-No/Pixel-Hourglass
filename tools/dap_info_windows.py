"""Windows HID. The CLI only queries probe information. No implicit SWD session."""
import ctypes as c
from ctypes import wintypes as w
import json
import sys

# Report ID 0, command DAP_Info 0x00, then one permitted ID. No serial number.
FIELDS = {0x04: "protocol", 0xF0: "capabilities", 0xFF: "packet_bytes",
          0xFE: "packet_count", 0x09: "firmware"}
TIMEOUT_MS = 2000


def report(field, size):
    if field not in FIELDS or size != 65:
        raise ValueError("Unexpected info ID or output report length")
    return bytes((0, 0, field)).ljust(size, b"\0")


def parse(field, data):
    if field not in FIELDS or len(data) != 65 or data[:2] != b"\0\0":
        raise ValueError("Unexpected HID or DAP header")
    length = data[2]
    if length > len(data) - 3:
        raise ValueError("Truncated DAP_Info")
    value = data[3:3+length]
    if not value:
        return None
    if field in (0x04, 0x09):
        return value.rstrip(b"\0").decode("utf-8")
    if field == 0xF0:
        if length not in (1, 2):
            raise ValueError("Invalid capability length")
        return {"raw": value.hex(), "swd": bool(value[0] & 1), "jtag": bool(value[0] & 2)}
    if length != (2 if field == 0xFF else 1):
        raise ValueError("Invalid packet limits")
    return int.from_bytes(value, "little")


class Overlapped(c.Structure):
    _fields_ = [("internal", c.c_size_t), ("count", c.c_size_t),
                ("offset", w.DWORD), ("offset_hi", w.DWORD), ("event", w.HANDLE)]


def query():
    return _session(identify=False)


def read_dp_id_once():
    """For a separately verified electrical setup only. Not invoked by the CLI."""
    return _session(identify=True)


def configure_probe_only():
    """Set volatile probe parameters. No SWD port initialization or target command."""
    return _session(identify=False, configure=True)


def _set_parameters(exchange):
    # DAP_SWJ_Clock 100,000 Hz LE and DAP_TransferConfigure with all retries zero.
    replies = []
    for request in (b'\x11\xa0\x86\x01\x00', b'\x04' + bytes(5)):
        reply = exchange(request.ljust(64, b'\0'))
        if len(reply) != 64 or reply[:2] != request[:1] + b'\0':
            raise RuntimeError(f"Probe refused {request.hex()}: {reply[:2].hex()}")
        replies.append({'request': request.hex(' '), 'response_header': reply[:2].hex(' ')})
    return replies


def sample_pins_only():
    """Read one digital sample at the probe, never select any output for change."""
    return _session(identify=False, sample=True)


def _sample_inputs(exchange):
    # DAP_SWJ_Pins: output=0, select=0 (no outputs modified), wait=0.
    reply = exchange(b'\x10' + bytes(63))
    if len(reply) != 64 or reply[0] != 0x10:
        raise RuntimeError('Invalid DAP_SWJ_Pins response')
    return {'response_header': reply[:2].hex(' '), 'swclk': reply[1] & 1,
            'swdio': (reply[1] >> 1) & 1}


def read_factory_once(directory, *, backup=False, temporary_clock=False):
    """Explicit Python-only entry. No default destination and no automatic retry."""
    if __package__ != 'tools' or type(backup) is not bool or directory is None:
        raise ValueError('Call from the project package with an explicit destination')
    if type(temporary_clock) is not bool or (temporary_clock and not backup):
        raise ValueError('Clock permission is separate and only valid for a backup')
    return _session(identify=False, capture=(directory, backup, temporary_clock))


def observe_board_once(logfile):
    """Explicit one-shot C1-0266 configuration read. No CLI or clock writes."""
    if __package__ != 'tools' or logfile is None:
        raise ValueError('Requires an explicit new log path')
    return _session(identify=False, observation=logfile)


def observe_periodic_once(*, boundary=False):
    """Read-only 24ec12e3 diagnostics. Explicit call after checking the setup."""
    if __package__ != 'tools' or type(boundary) is not bool:
        raise ValueError('Requires the project package and a boolean')
    return _session(identify=False, periodic=boundary)


def observe_minute_once():
    """Read two clock and display samples from 268c2265, without halting."""
    if __package__ != 'tools':
        raise ValueError('Requires the project package')
    return _session(identify=False, periodic='268c2265')


def observe_sleep_once():
    """Read-only post-detach check of the C1 45d4b676 build, no SWD retry."""
    if __package__ != 'tools':
        raise ValueError('Requires the project package')
    return _session(identify=False, periodic='45d4b676')


def _session(*, identify, configure=False, sample=False, capture=None, observation=None,
             clock_check=False, periodic=None):
    if clock_check and observation is None:
        raise ValueError('Clock check requires an explicit observation log')
    targeted = capture is not None or periodic is not None
    if capture is not None and periodic is not None:
        raise ValueError('Do not combine probe actions')
    if sum(bool(x) for x in (identify, configure, sample, targeted, observation is not None)) > 1:
        raise ValueError('Do not combine probe actions')
    # Load only Windows system libraries. No third-party driver or SDK.
    cfg, hid, kernel = [c.WinDLL(name, use_last_error=True, winmode=0x800)
                        for name in ("cfgmgr32", "hid", "kernel32")]

    def api(dll, name, result, *args):
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
        return fn

    ptr, handle, dword = c.c_void_p, w.HANDLE, w.DWORD
    hid_guid = c.create_string_buffer(16)
    api(hid, "HidD_GetHidGuid", None, ptr)(hid_guid)
    count = dword()
    size = api(cfg, "CM_Get_Device_Interface_List_SizeW", dword, ptr, ptr, w.LPCWSTR, dword)
    listing = api(cfg, "CM_Get_Device_Interface_ListW", dword, ptr, w.LPCWSTR, ptr, dword, dword)
    if size(c.byref(count), hid_guid, None, 0) or count.value < 2:
        raise RuntimeError("No present HID interface list")
    paths = c.create_unicode_buffer(count.value)
    if listing(hid_guid, None, paths, count.value, 0):
        raise RuntimeError("HID list changed or unavailable")
    selected = [p for p in paths[:].split("\0")
                if p.lower().startswith(r"\\?\hid#vid_c251&pid_f001&mi_02#")]
    if len(selected) != 1:
        raise RuntimeError(f"Expected one C251:F001 MI_02 HID, found {len(selected)}")

    open_hid = api(kernel, "CreateFileW", handle, w.LPCWSTR, dword, dword, ptr, dword, dword, handle)
    close = api(kernel, "CloseHandle", w.BOOL, handle)
    # HID query transport needs output reports for requests and input reports for replies.
    dev = open_hid(selected[0], 0xC0000000, 0 if identify or configure or sample or targeted or observation is not None else 3, None, 3, 0x40000000, None)
    if dev == handle(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        name = c.create_unicode_buffer(120)
        get_name = api(hid, "HidD_GetProductString", c.c_ubyte, handle, ptr, dword)
        if not get_name(dev, name, c.sizeof(name)) or name.value != "CMSIS-DAP_LU":
            raise RuntimeError("Unexpected HID product, no command sent")
        preparsed = ptr()
        if not api(hid, "HidD_GetPreparsedData", c.c_ubyte, handle, ptr)(dev, c.byref(preparsed)):
            raise c.WinError(c.get_last_error())
        try:
            caps = (w.USHORT * 32)()  # HIDP_CAPS, first fields include input/output lengths.
            if api(hid, "HidP_GetCaps", w.LONG, ptr, ptr)(preparsed, caps) != 0x110000:
                raise RuntimeError("Missing HID capabilities")
            if caps[2:4] != [65, 65]:
                raise RuntimeError(f"Unrecognized input/output sizes: {caps[2:4]}")
        finally:
            api(hid, "HidD_FreePreparsedData", c.c_ubyte, ptr)(preparsed)

        send = api(kernel, "WriteFile", w.BOOL, handle, ptr, dword, ptr, ptr)
        receive = api(kernel, "ReadFile", w.BOOL, handle, ptr, dword, ptr, ptr)
        event = api(kernel, "CreateEventW", handle, ptr, w.BOOL, w.BOOL, w.LPCWSTR)
        wait = api(kernel, "WaitForSingleObject", dword, handle, dword)
        cancel = api(kernel, "CancelIoEx", w.BOOL, handle, ptr)
        result = api(kernel, "GetOverlappedResult", w.BOOL, handle, ptr, ptr, w.BOOL)

        def transfer(fn, buf):
            op = Overlapped()
            op.event = event(None, True, False, None)
            if not op.event:
                raise c.WinError(c.get_last_error())
            n = dword()
            try:
                if not fn(dev, buf, len(buf), c.byref(n), c.byref(op)):
                    code = c.get_last_error()
                    if code != 997:  # ERROR_IO_PENDING
                        raise c.WinError(code)
                    if wait(op.event, TIMEOUT_MS) != 0:
                        cancel(dev, c.byref(op))
                        result(dev, c.byref(op), c.byref(n), True)
                        raise TimeoutError("HID query timed out. No retry.")
                    if not result(dev, c.byref(op), c.byref(n), False):
                        raise c.WinError(c.get_last_error())
                if n.value != len(buf):
                    raise RuntimeError("Incomplete HID report")
            finally:
                close(op.event)

        def exchange(payload):
            if len(payload) != 64:
                raise ValueError("Bad CMSIS-DAP packet size")
            transfer(send, c.create_string_buffer(b'\x00' + payload, 65))
            response = c.create_string_buffer(caps[2])
            transfer(receive, response)
            if response.raw[0] != 0:
                raise RuntimeError("Unexpected HID report ID")
            return response.raw[1:]

        info = {"product": name.value, "interface": "C251:F001 MI_02 HID"}
        for field, key in FIELDS.items():
            reply = exchange(report(field, caps[3])[1:])
            info[key] = parse(field, b'\x00' + reply)
        if identify or configure or sample or targeted or observation is not None:
            if (info["protocol"] != "1.0" or info["packet_bytes"] != 64
                    or info["packet_count"] != 32 or not info["capabilities"]
                    or info["capabilities"]["raw"] != "03"):
                raise RuntimeError("Probe has changed. SWD disabled.")
        if observation is not None:
            from .c1_snapshot import observe
            return observe(observation, exchange, info, clock_check=clock_check)
        if periodic is not None:
            from .c1_periodic_watch import observe
            if periodic == '45d4b676':
                return observe(exchange, info, boundary=False, ordinary_sleep=True)
            if periodic == '268c2265':
                return observe(exchange, info, boundary=False, minute=True)
            return observe(exchange, info, boundary=periodic)
        if targeted:
            from .cw32_memap import capture_once
            directory, backup, temporary_clock = capture
            return capture_once(directory, exchange, info, backup=backup,
                                temporary_clock=temporary_clock)
        if configure:
            info["probe_parameters"] = _set_parameters(exchange)
        elif sample:
            info['digital_sample'] = _sample_inputs(exchange)
        elif identify:
            if __package__:
                from .swd_id import identify_once
            else:
                from swd_id import identify_once
            info["dp_id"] = f"0x{identify_once(exchange):08x}"
        return info
    finally:
        close(dev)


if __name__ == "__main__":
    if sys.platform != "win32" or sys.argv[1:] not in (["--isolated"], ["--info-only"]):
        sys.exit("Requires Windows, explicit permission and --info-only (or --isolated for a bare probe).")
    print(json.dumps(query(), indent=2))
