"""Restricted CMSIS-DAP packet transport for tools.cw32_session.

No USB discovery, CLI or physical supply control. Target read only by default.
Separate one-session permission can temporarily gate SYSCTRL_AHBEN.FLASH.
No Flash controller writes, reset, CPU halt or programming commands.
See backup/README.md. Never reuse a port after an error or disconnect.

CW32L010 UM 1.2 sections 2, 4, 7, 23 and 24; Arm IHI 0031G B2/C2.
"""
from datetime import datetime
import json
from pathlib import Path
from struct import pack, unpack_from

from . import cw32_session as session
from .swd_id import active_port

# No DP ABORT, reset, banked data write, core debug write or Flash algorithm.
# The only AP DRW write is a fenced clock change below.
_DP_ID, _DP_STATUS, _DP_SELECT = 0x02, 0x06, 0x08
_AP_CSW_R, _AP_CSW_W, _AP_TAR_W = 0x03, 0x01, 0x05
_AP_CFG_R, _AP_IDR_R, _AP_DRW_R = 0x07, 0x0F, 0x0F
_AP_TAR_R = 0x07  # AP bank 0, unlike CFG in bank F
_FIELDS = (
    (session.PRODUCT, 16), (session.FLASH_SIZE, 4), (session.RAM_SIZE, 2),
    (session.PINS, 1), (session.AHBEN, 4), (session.CR1, 4), (session.SDKCFR, 4),
)
_VTOR = 0xe000ed08  # CW32L010 __VTOR_PRESENT, CMSIS SCB_BASE + 8
_MAX_WORDS = (64 - 4) // 4


class TransferError(RuntimeError):
    """Any protocol or state error terminates the session, with no automatic retry."""


class _Port:
    def __init__(self, exchange, trace):
        self.exchange = exchange
        self.trace = trace
        self.restore_power = None

    def _request(self, payload, count=1):
        response = self.exchange(payload.ljust(64, b'\0'))
        if not isinstance(response, bytes) or len(response) != 64 or response[0] != payload[0]:
            raise TransferError('Invalid CMSIS-DAP envelope')
        header = 4 if payload[0] == 6 else 3
        actual = int.from_bytes(response[1:header-1], 'little')
        ack = response[header-1]
        if actual != count or ack != 1:
            self.trace('error', header=response[:header].hex(), request=payload[:5].hex())
            raise TransferError(f'DAP count {actual}/{count}, status {ack:#04x}')
        return response[header:]

    def _read_reg(self, request):
        if request not in (_DP_ID, _DP_STATUS, _AP_CSW_R, _AP_IDR_R, _AP_CFG_R):
            raise TransferError('Invalid register read')
        return unpack_from('<I', self._request(bytes((5, 0, 1, request))))[0]

    def _setup_reg(self, request, value):
        if request not in (_DP_SELECT, _AP_CSW_W, _AP_TAR_W):
            raise TransferError('Only SELECT, CSW and TAR may be configured')
        if request == _DP_SELECT and value not in (0, 0xf0):
            raise TransferError('Unexpected AP or bank')
        self._request(pack('<BBBBI', 5, 0, 1, request, value))

    def _status(self):
        value = self._read_reg(_DP_STATUS)
        # Require both power acknowledgments. Reject sticky errors and reset.
        if (value & 0xf0000000) != 0xf0000000 or value & ~0xf0000f40:
            raise TransferError(f'Unready DP CTRL/STAT {value:#010x}')

    def _power(self, value):
        # ADIv5 B2.3: request both system and debug domains together, or
        # release our pair. No reset bit, no write-one-to-clear bits.
        if value & ~0x50000f00 or (value & 0x50000000) not in (0, 0x50000000):
            raise TransferError('Forbidden DP CTRL/STAT value')
        self._request(pack('<BBBBI', 5, 0, 1, 0x04, value))

    def release(self):
        if self.restore_power is not None:
            self._power(self.restore_power)
            self.trace('power_request_released')

    def begin(self):
        self._setup_reg(_DP_SELECT, 0)
        previous = self._read_reg(_DP_STATUS)
        self.trace('dp_status', value=hex(previous))
        if previous & ~0xf0000f40 or (previous >> 28) not in (0, 15):
            raise TransferError('DP unavailable or pre-existing error')
        if not previous >> 28:
            self.restore_power = previous & 0xf00
            self._power(0x50000000 | self.restore_power)
            self.trace('power_requested')
        self._status()
        self._setup_reg(_DP_SELECT, 0xf0)
        ap = self._read_reg(_AP_IDR_R)
        # Ignore revision and variant, require Arm, MEM-AP, AHB-AP type 1.
        self.trace('ap_idr', value=hex(ap))
        if (ap & 0x0fff000f) != 0x04770001:
            raise TransferError(f'Unrecognized MEM-AP IDR {ap:#010x}')
        cfg = self._read_reg(_AP_CFG_R)
        self.trace('ap_cfg', value=hex(cfg))
        if cfg & 7:
            raise TransferError('Require little-endian, basic 32-bit MEM-AP')
        self._setup_reg(_DP_SELECT, 0)
        self._status()

    def _configure_size(self, size, *, increment=True):
        before = self._read_reg(_AP_CSW_R)
        # Basic transfer mode only, DeviceEn=1 and TrInProg=0.
        if (before & 0xfc0) != 0x40:
            self.trace('csw_unavailable', value=hex(before))
            raise TransferError('MEM-AP disabled, busy or in unsupported mode')
        value = (before & ~0x37) | (0x10 if increment else 0) | {1: 0, 2: 1, 4: 2}[size]
        if value != before:
            self._setup_reg(_AP_CSW_W, value)
        if self._read_reg(_AP_CSW_R) != value:
            raise TransferError('Unsupported MEM-AP size or address increment')

    def read_region(self, address, length):
        if (address, length) not in _FIELDS + ((_VTOR, 4),) and not (
                length == session.CHUNK and address % session.CHUNK == 0
                and 0 <= address <= session.FLASH_BYTES - session.CHUNK):
            raise TransferError('Address outside the CW32L010 read list')
        size = min(4, length)
        if (size not in (1, 2, 4) or address % size or length % size or
                (address & 1023) + length > 1024):
            raise TransferError('Unaligned access or TAR wrap')
        self._status()
        self._configure_size(size)
        self._setup_reg(_AP_TAR_W, address)
        result = bytearray()
        while len(result) < length:
            words = min(_MAX_WORDS, (length - len(result)) // size)
            # DAP_TransferBlock handles posted AP reads. There are no write
            # values and no host-side RDBUFF read to shift the result by one.
            data = self._request(pack('<BBHB', 6, 0, words, _AP_DRW_R), words)
            if size == 4:
                result.extend(data[:words*4])
            else:
                # Exactly one byte or halfword, in the addressed little-endian lane.
                lane = address & 3
                result.extend(data[lane:lane+size])
        self._status()
        return bytes(result)


class _FlashClock:
    """One authorized clock window. UM 4.7.11, 32-bit AHBEN, no flash writes."""
    def __init__(self, port, authorized):
        self.port = port
        self.authorized = authorized
        self.checked = False
        self.restore_needed = False

    def _read(self):
        return int.from_bytes(self.port.read_region(session.AHBEN, 4), 'little')

    def _toggle(self, *, restore):
        p = self.port
        if not self.authorized or restore != self.restore_needed or session.AHBEN != 0x40004030:
            raise TransferError('Unexpected clock transition')
        p._status()
        p._setup_reg(_DP_SELECT, 0)
        p._configure_size(4, increment=False)
        p._setup_reg(_AP_TAR_W, session.AHBEN)
        if p._read_reg(_AP_TAR_R) != session.AHBEN:
            raise TransferError('Clock register address mismatch')
        # Re-sample live AHBEN with increment disabled immediately before writing.
        before = p._read_reg(_AP_DRW_R)
        if before & ~0x36 or (not restore and before != 0x30):
            raise TransferError(f'Unexpected current AHBEN {before:#x}')
        if restore and not before & 2:
            return before
        after = before & ~2 if restore else before | 2
        if after ^ before != 2 or p._read_reg(_AP_TAR_R) != session.AHBEN:
            raise TransferError('Unsafe AHBEN transaction')
        # Mark rollback due before USB submission, including ambiguous HID failures.
        self.restore_needed = True
        p._request(pack('<BBBBI', 5, 0, 1, 0x0D, 0x5a5a0000 | after))
        p._status()
        actual = self._read()
        if actual != after:
            raise TransferError(f'AHBEN verify error: {actual:#x}, expected {after:#x}')
        return actual

    def first_sample(self, raw):
        self.checked = True
        initial = int.from_bytes(raw, 'little')
        self.port.trace('ahben_before', value=hex(initial))
        if not self.authorized or initial & 2:
            return raw
        if initial != 0x30:
            raise TransferError('Clock differs from the authorized baseline')
        active = self._toggle(restore=False)
        self.port.trace('ahben_enable_verified', value=hex(active))
        return active.to_bytes(4, 'little')

    def restore(self):
        if self.restore_needed:
            try:
                value = self._toggle(restore=True)
            except Exception:
                self.port.trace('ahben_restore_unconfirmed')
                raise
            self.restore_needed = False
            self.port.trace('ahben_restore_verified', value=hex(value))


def _capture(directory, port, identity, probe, backup, clock):
    """Only reachable inside active_port after a correct DPIDR."""

    class Reader:
        field = 0
        allowed = False
        next_offset = 0
        passes = 0

        def dp_id(self):
            port.begin()
            return identity

        def read(self, address, count):
            if (address, count) in _FIELDS:
                if self.field == 0:
                    self.allowed = False
                if self.field >= len(_FIELDS) or (address, count) != _FIELDS[self.field]:
                    raise TransferError('Unexpected evidence sequence')
                self.field += 1
            else:
                if (backup is not True or not self.allowed or self.field or self.passes >= 2
                        or count != session.CHUNK or address != self.next_offset
                        or address + count > session.FLASH_BYTES):
                    raise TransferError('Main Flash access outside approved sequence')
                self.next_offset += count
                if self.next_offset == session.FLASH_BYTES:
                    self.next_offset = 0
                    self.passes += 1
                    self.allowed = False
            raw = port.read_region(address, count)
            # Called only after the same session checked model, capacities and pins.
            if address == session.AHBEN and not clock.checked:
                return clock.first_sample(raw)
            return raw

        def main_mapping_verified(self):
            if self.field != len(_FIELDS) or self.next_offset:
                raise TransferError('Incomplete evidence or Flash pass')
            self.field = 0
            # UM table 2-1 and section 2.4 fix the main region at address 0
            # for the exact validated 64 KiB model. Additionally require that
            # vectors are at this base. VTOR alone does not identify Flash.
            vtor = int.from_bytes(port.read_region(_VTOR, 4), 'little')
            port.trace('vtor', value=hex(vtor))
            self.allowed = vtor == 0
            return self.allowed

    return session.run_session(directory, Reader(), board='C1-0266 Rev A1.4', probe=probe,
                               tool='Pixel Hourglass CW32 read 1.1 / 100 kHz / 0 retries',
                               backup=backup)


def capture_once(directory, exchange, info, *, backup=False, temporary_clock=False):
    if type(temporary_clock) is not bool or (temporary_clock and not backup):
        raise ValueError('Invalid clock authorization')
    if type(backup) is not bool:
        raise ValueError('Explicit boolean required')
    folder = Path(directory)
    folder.mkdir(exist_ok=False)
    with (folder / 'transport.jsonl').open('x', encoding='utf8') as out:
        def trace(event, **data):
            row = dict(time=datetime.now().astimezone().isoformat(), event=event, **data)
            out.write(json.dumps(row) + '\n')
            out.flush()

        probe = json.dumps(info, sort_keys=True)
        trace('probe', info=info, backup=backup, temporary_clock=temporary_clock)
        try:
            with active_port(exchange) as identity:
                port = _Port(exchange, trace)
                clock = _FlashClock(port, temporary_clock)
                try:
                    result = _capture(folder / 'target', port, identity, probe, backup, clock)
                finally:
                    try:
                        clock.restore()
                    finally:
                        port.release()
        except Exception as exc:
            trace('stopped', error=type(exc).__name__)
            raise
        trace('disconnected')
        return result
