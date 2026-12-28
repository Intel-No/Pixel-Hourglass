"""Only C1-0266 A1.4. No CLI or auto-connect. Every hardware session requires permission."""
from datetime import datetime
from hashlib import sha256
from time import monotonic, sleep
import json
from pathlib import Path
from struct import pack, unpack_from
from .cw32_memap import _Port, _FlashClock, _AP_TAR_W, _AP_TAR_R, _AP_DRW_R, TransferError
from .cw32_session import AHBEN, CR1, SDKCFR
from .swd_id import active_port
from . import c1_snapshot
from .c1_status import decode_scheduler

ROOT = Path(__file__).resolve().parent.parent
DEBUG = 0x4000402c
DHCSR, DCRSR, DCRDR, DEMCR = 0xe000edf0, 0xe000edf4, 0xe000edf8, 0xe000edfc
AIRCR = 0xe000ed0c
IWDT = 0x40005000
RAM = 0x20000000


def require(ok, label):
    if not ok:
        raise TransferError(label)


def inspect(port):
    c1_snapshot._read(port)
    def read(address):
        port._setup_reg(_AP_TAR_W, address)
        value = port._read_reg(_AP_DRW_R)
        port._status()
        return value
    port.trace('debug', SYSCTRL_DEBUG=hex(read(DEBUG)), DHCSR=hex(read(DHCSR)),
               DEMCR=hex(read(DEMCR)), VTOR=hex(read(0xe000ed08)))
    if read(0x40004034) & 16:
        port.trace('iwdt', **{name: hex(read(IWDT + offset)) for name, offset in
                    [('CR',4),('ARR',8),('SR',12),('WINR',16),('CNT',36)]})


def dispatch(operation, exchange, info):
    require(operation in ('preflight', PERMIT), 'Unknown session')
    require(info['product'] == 'CMSIS-DAP_LU', 'Probe mismatch')
    log = ROOT / 'docs' / ('SWD-C1-' + operation + '-2026-12-15.jsonl')
    with log.open('x', encoding='utf8') as stream:
        def trace(event, **fields):
            row = dict(time=datetime.now().astimezone().isoformat(), event=event, **fields)
            stream.write(json.dumps(row) + '\n')
            stream.flush()
            print(event, fields, flush=True)
        trace('probe', info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as identity:
                trace('dp_id', value=hex(identity))
                port = _Port(exchange, trace)
                try:
                    port.begin()
                    inspect(port)
                    if operation == PERMIT:
                        Commission(port).execute()
                finally:
                    port.release()
        except Exception as error:
            trace('stopped', error=str(error))
            raise
        trace('disconnected')

FACTORY = '0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71'
ELF = '041a3e35935a757c19905fd5cde5a680b2680ebe65e2673e95563e70b2fd19ce'
WRITER = '0456aec2a3c61734ff84f8478f18172b767b19d381e6cf373dfd4d6fad55bc7f'
FINAL = '652a86846f155a8eade61ed874befd387029442b5469b8b49070d6e31e5edb79'
CMD, BUF, STOP, PARK = RAM+512, RAM+1024, RAM+254, RAM+256
HALT, RUN, OFF = 0xa05f0003, 0xa05f0001, 0xa05f0000
REGS = (*range(8), 14, 15, 16, 20)
PERMIT = 'c1-041a3e35-pages-15-to-0-once'


def digest(data):
    return sha256(data).hexdigest()


def sources():
    main = ROOT / 'backup/C1-0266-A14-20261215-000220-741015/target/main'
    original = (main/'flash-1.bin').read_bytes()
    require(len(original) == 65536 and digest(original) == FACTORY and
            original == (main/'flash-2.bin').read_bytes(), 'Backup pair mismatch')
    require(digest((ROOT / 'backup/C1-0266-A14-20261215-000220-741015-original.zip').read_bytes()) ==
            '22cee6bf9c2381d3d4f8de387b74c7a27b7e3508404ecaf17c28e63cec43e801', 'ZIP mismatch')
    elf = (ROOT / 'build/cw32/obj/c1-retained-rtc.elf').read_bytes()
    require(digest(elf) == ELF, 'Only the reviewed executable may be used')
    # Two reviewed PT_LOAD segments by physical address, never pad BSS.
    load = elf[0x1000:0x2f84] + elf[0x3000:0x3008]
    require(len(load) == 8076 and unpack_from('<II', load) == (0x20001000, 0x175),
            'Layout mismatch')
    expected = load + original[8076:]
    require(digest(expected) == FINAL, 'Unexpected image or tail')
    loader = (ROOT / 'build/cw32/commission/page.bin').read_bytes()
    require(len(loader) == 276 and digest(loader) == WRITER, 'Page writer mismatch')
    return original, expected, loader


class Commission:
    park_address = PARK
    verify_limit = 8192
    final_page = 0

    def __init__(self, port):
        self.p = port
        self.trace = port.trace
        self.clock = _FlashClock(port, True)
        self.started = False
        self.owned = False
        self.saved = {}
        self.ram_copy = {}
        self.last = 17

    def select(self, address):
        p = self.p
        p._configure_size(4, increment=False)
        p._setup_reg(_AP_TAR_W, address)
        require(p._read_reg(_AP_TAR_R) == address, 'TAR mismatch')

    def word(self, address):
        require(address in (DHCSR, DEMCR, DCRDR, DEBUG, CR1, CR1+8, CR1+32,
                          CR1+36, SDKCFR, 0xe000ed08, AHBEN, 0x40004034,
                          0x40004038, 0x4800001c, 0x40004000, 0x40004004,
                          0x40004008, 0x40004024, 0x40004404, 0x40004408,
                          0x40004440, IWDT+4, IWDT+12), 'Read out of bounds')
        self.select(address)
        result = self.p._read_reg(_AP_DRW_R)
        self.p._status()
        return result

    def debug(self, address, value):
        require((address == DHCSR and value in (HALT, RUN, OFF)) or
                (address == AIRCR and value == 0x05fa0004 and self.last == self.final_page) or
                (address == DCRSR and (value & ~0x10000) in REGS and self.owned) or
                (address == DCRDR and self.owned), 'Unexpected control write')
        self.select(address)
        self.p._request(pack('<BBBBI', 5, 0, 1, 0x0d, value))
        if address != AIRCR:
            self.p._status()

    def halted(self):
        status = self.word(DHCSR)
        require(status & 0x020a0001 == 0x20001, f'Not halted cleanly {status:#x}')
        return status

    def wait(self):
        until = monotonic() + 1.5
        while monotonic() < until:
            value = self.word(DHCSR)
            require(value & 0x02080001 == 1, f'Debug lost/reset {value:#x}')
            if value & 0x20000:
                return
        raise TransferError('Halt timeout')

    def reg(self, index, value=None):
        if value is not None:
            require((index, value) in ((15,RAM), (15,self.park_address), (16,0x01000000), (20,1))
                    or (not self.started and self.saved.get(index) == value),
                    'Core register value not allowed')
            self.debug(DCRDR, value)
        self.debug(DCRSR, index | (0 if value is None else 0x10000))
        require(self.halted() & 0x10000, 'Core register not ready')
        if value is None:
            return self.word(DCRDR)
        require(self.reg(index) == value, f'Core register {index} mismatch')

    def block(self, address, length, data=None):
        p = self.p
        writable = (address, length) in ((RAM,276), (CMD,20), (CMD,12), (BUF,512))
        require(writable or (data is None and (
            (length == 512 and address % 512 == 0 and 0 <= address < self.verify_limit)
            or (address, length) in ((RAM,24), (RAM+0x120,48)))), 'Block out of scope')
        if data is not None:
            require(writable and len(data) == length and self.owned, 'SRAM only')
            self.halted()
        p._status()
        p._configure_size(4)
        p._setup_reg(_AP_TAR_W, address)
        require(p._read_reg(_AP_TAR_R) == address, 'Block address mismatch')
        result = bytearray()
        for offset in range(0, length, 56):
            size = min(length - offset, 56)
            n = size // 4
            if data is None:
                result.extend(p._request(pack('<BBHB', 6, 0, n, 0x0f), n)[:size])
            else:
                p._request(pack('<BBHB', 6, 0, n, 0x0d) + data[offset:offset+size], n)
        p._status()
        if data is None:
            return bytes(result)
        require(self.block(address, length) == data, 'SRAM readback failed')

    def idle(self):
        require(self.word(DEBUG) == 0x7e7 and self.word(DEMCR) == 0
                and self.word(0xe000ed08) == 0, 'Unexpected debug state or mapping')
        require(self.word(0x40004034) == 0x112 and self.word(0x40004038) == 0
                and self.word(AHBEN) == 0x30 and self.word(0x4800001c) & 0x7e == 0x7e,
                'Board not idle')
        require(self.word(0x40004000) == 0 and self.word(0x40004004) & 16 and
                self.word(0x40004024) & 0x40000 and not self.word(0x40004008) & 128
                and self.word(0x40004404) & 0x8f == 0x8b and not self.word(0x40004408) & 0x700
                and self.word(0x40004440) == 0x3fff, 'Retained RTC/clock condition failed')
        require(self.word(IWDT+4) == 0x27 and not self.word(IWDT+12) & 0xf,
                'Unexpected IWDT state')

    def locked(self):
        state = [self.word(a) for a in (CR1, CR1+8, CR1+32, CR1+36)]
        require(state == [0]*4, 'Expected Level0/read mode, closed locks, no IRQ or BUSY: '+str(state))

    def run_page(self, page, data):
        require(0 <= page <= 16 and page+1 == self.last, 'Sequence violation')
        self.halted()
        if page < 16:
            self.block(BUF, 512, data)
        cmd = pack('<III', page, 0xffffffff ^ page, 0x5c)
        if page == 16:
            cmd += pack('<II', 17, 0)
        self.block(CMD, len(cmd), cmd)
        require(self.block(CMD, 20)[:16] == cmd[:12]+pack('<I',page+1), 'Command mismatch')
        self.reg(15, RAM)
        require(self.reg(20) == 1, 'Interrupts not masked')
        if page < 16:
            self.trace('page_submit', page=page, sha256=digest(data))
            self.started = True
        self.debug(DHCSR, RUN)
        self.wait()
        address = self.reg(15)
        words = unpack_from('<5I', self.block(CMD, 20))
        self.trace('writer_stop', page=page, pc=hex(address), result=words[4])
        self.locked()
        require(address in (STOP,PARK) and words == (page, 0xffffffff ^ page, 0, page, 0xa5),
                'RAM routine failed')
        if page < 16:
            require(self.block(page*512,512) == data, f'Page {page} verify failed')
            self.trace('page_verified', page=page, locked=True)
        self.last = page

    def release_core(self):
        self.debug(DHCSR, RUN)
        self.owned = False
        self.debug(DHCSR, OFF)

    def restore_unwritten(self):
        self.halted()
        for address, data in self.ram_copy.items():
            self.block(address, len(data), data)
        if self.ram_copy:
            for i, v in self.saved.items():
                self.reg(i, v)
        self.clock.restore()
        self.release_core()
        self.trace('released_before_erase')

    def execute(self):
        original, expected, loader = sources()
        self.trace('files', factory=FACTORY, elf=ELF, writer=WRITER, expected=FINAL)
        self.idle()
        require(not self.word(DHCSR) & 0xa000f, 'Target already under debug or locked up')
        self.debug(DHCSR, HALT)
        self.wait()
        self.owned = True
        self.trace('halted')
        try:
            self.idle()
            self.clock.first_sample(self.p.read_region(AHBEN, 4))
            self.locked()
            require(self.word(SDKCFR) == 0x7f, 'Unexpected SDK configuration')
            before = b''.join(self.p.read_region(i,1024) for i in range(0,8192,1024))
            require(before == original[:8192], 'Live source pages differ from backup')
            require(self.p.read_region(64512,1024) == original[-1024:], 'Last page changed')
            self.trace('factory_match', bytes_checked=9216, level=0,
                       tail116=digest(before[8076:]))
            self.saved = {i: self.reg(i) for i in REGS}
            self.trace('context', pc=hex(self.saved[15]), xpsr=hex(self.saved[16]),
                       special=hex(self.saved[20]))
            require(self.saved[16] & 0x010001ff == 0x01000000 and
                    self.saved[20] in (0, 1) and self.saved[15] < 65536,
                    'Expected factory firmware in privileged thread mode')
            self.ram_copy = {a:self.block(a,n) for a,n in ((RAM,276),(CMD,20),(BUF,512))}
            self.block(RAM, 276, loader)
            self.reg(20, 1)
            self.reg(16, 0x01000000)
            self.run_page(16, None)  # SRAM handshake, no Flash mode or data writes
            self.trace('handshake_verified')
            for i in range(15, -1, -1):
                self.run_page(i, expected[512*i:512*(i+1)])
            self.halted()
            self.locked()
            require(self.word(SDKCFR) == 0x7f, 'SDK configuration changed')
            after = bytearray()
            for offset in range(0, 65536, 1024):
                chunk = self.p.read_region(offset, 1024)
                require(chunk == expected[offset:offset+1024], f'Flash mismatch at block {offset}')
                after.extend(chunk)
                if len(after) % 16384 == 0:
                    self.trace('readback', size=len(after))
            require(digest(after) == FINAL and after[8076:] == original[8076:],
                    'Overall verify failed')
            self.trace('image_verified', sha256=digest(after), tail116=digest(after[8076:8192]),
                       original_from=8076, unchanged_bytes=65536-8076)
            self.halted()
            self.locked()
            self.clock.restore()
            self.reg(15, PARK)
            require(self.reg(20) == 1, 'Not masked at reset')
            self.release_core()
            self.trace('sysresetreq_submit')
            self.debug(AIRCR, 0x05fa0004)
            sleep(0.7)
            status = self.word(DHCSR)
            self.trace('after_reset', dhcsr=hex(status))
            require(status & 0x2000000 and not status & 0xa000f, 'Reset or run unconfirmed')
            sleep(8)
            self.diagnostics()
        finally:
            if not self.started and self.owned:
                self.restore_unwritten()
            elif self.started and self.owned:
                self.trace('abort_no_retry', last_complete=self.last, halt_and_clock_unconfirmed=True)

    def diagnostics(self):
        status = self.word(DHCSR)
        require(not status & 0x20a000f, 'Unexpected reset or debug state')
        system, _, diagnostic, minute, tick, elapsed = unpack_from('<6I', self.block(RAM, 24))
        state = decode_scheduler(self.block(RAM+0x120,48))
        self.trace('running_sample', dhcsr=hex(status), system_hz=system, diagnostic=diagnostic,
                   minute_event=minute, tick_ms=tick, elapsed_ms=elapsed,
                   **state)
