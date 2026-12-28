"""One C1 A1.4 volatile debug session on the first, exact 041a3e35 ELF.
Only at NO_RETAINED_RTC in park(). No reset, Flash or peripheral writes.
Not a general-purpose debug command. No automatic repeat, including on errors.
"""
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
from .c1_status import decode_scheduler
from time import monotonic, sleep
from .cw32_memap import _Port, _AP_TAR_W, _AP_TAR_R, _AP_DRW_R, TransferError
from .cw32_session import PRODUCT, FLASH_SIZE, RAM_SIZE, PINS, MODEL
from .swd_id import active_port

ROOT = Path(__file__).resolve().parent.parent
DHCSR, DCRSR, DCRDR = 0xe000edf0, 0xe000edf4, 0xe000edf8
HALT, RUN, OFF = 0xa05f0003, 0xa05f0001, 0xa05f0000
# 0x196 re-loads SystemCoreClock directly after SystemInit in Reset_Handler.
# 0x174 push {r4-r7,lr}, sub sp,#68. park() is stackless, preserves r4.
CHECK = 0x196
REGS = (4, 13, 15, 16, 20)


def check(ok, message):
    if not ok:
        raise TransferError(message)


def revisit(port):
    for addr, data in ((PRODUCT, MODEL.encode().ljust(16, bytes(1))),
                       (FLASH_SIZE, (65536).to_bytes(4, 'little')),
                       (RAM_SIZE, (4096).to_bytes(2, 'little')), (PINS, bytes([20]))):
        check(port.read_region(addr, len(data)) == data, 'Identity mismatch')
    elf = (ROOT / 'build/cw32/obj/c1-retained-rtc.elf').read_bytes()
    check(sha256(elf).hexdigest() == '041a3e35935a757c19905fd5cde5a680b2680ebe65e2673e95563e70b2fd19ce',
          'Local executable changed')
    check(port.read_region(0xe000ed08, 4) == bytes(4), 'Unexpected mapping')
    live = b''.join(port.read_region(i, 1024) for i in range(0,8192,1024))
    check(live[:8076] == elf[4096:0x2f84] + elf[0x3000:0x3008] and
          sha256(live).hexdigest() == 'f197c835a540e9608ea0d3247986f4eb40dfdc24ac71554d914cea09a6f383db',
          'Live executable mismatch')
    port.trace('match', model=MODEL, sha256_8192=sha256(live).hexdigest())
    port._configure_size(4, increment=False)

    def select(addr):
        port._setup_reg(_AP_TAR_W, addr)
        check(port._read_reg(_AP_TAR_R) == addr, 'TAR mismatch')

    def word(addr):
        select(addr)
        val = port._read_reg(_AP_DRW_R)
        port._status()
        return val

    def debug(addr, value):
        check((addr == DHCSR and value in (HALT, RUN, OFF)) or
              (addr == DCRSR and value in (*REGS, 0x1000f)) or
              (addr == DCRDR and value == CHECK), 'Out of scope')
        select(addr)
        port._request(pack('<BBBBI', 5, 0, 1, 0x0d, value))
        port._status()

    def halted():
        status = word(DHCSR)
        check(status & 0x020b0001 == 0x30001, f'Core not ready {status:#x}')

    def reg(i):
        debug(DCRSR, i)
        halted()
        return word(DCRDR)

    check(word(0x20000008) == 2 and word(0x20000000) == 4000000 and
          not word(DHCSR) & 0xa000f and not word(0xe000edfc), 'Unexpected runtime state')
    check(word(0x40004034) & 2 and word(0x40004004) & 16 and word(0x40004024) & 0x40000
          and not word(0x40004008) & 128 and word(0x40004404) & 0x8f == 0x8b
          and word(0x40004408) == 0 and word(0x40004440) == 0x3fff
          and word(0x40004430) == 0x40, 'RTC not ready')
    debug(DHCSR, HALT)
    halted()
    state = {i:reg(i) for i in REGS}
    port.trace('context', **{f'r{i}':hex(v) for i,v in state.items()})
    # Privileged Thumb thread with PRIMASK=1 and no IT state. No stack
    # relocation. If the state does not match, simply resume the old loop.
    valid = (state[4] == 0x20000008 and state[13] == 0x20001000-88 and
             state[15] in (0xcc,0xce) and state[16] & 0x0700fdff == 0x01000000 and
             state[20] == 1 and word(0x20000008) == 2)
    if valid:
        debug(DCRDR, CHECK)
        debug(DCRSR, 0x1000f)
        halted()
        check(reg(15) == CHECK, 'PC transfer unconfirmed')
        port.trace('pc_verified', pc=hex(CHECK))
    debug(DHCSR, RUN)
    debug(DHCSR, OFF)
    port.trace('released', check_started=valid)
    check(valid, 'Unexpected halt context')
    deadline = monotonic() + 110
    first = None
    while monotonic() < deadline:
        sleep(3)
        status = word(DHCSR)
        check(not status & 0x20a000f, f'Unexpected processor state {status:#x}')
        diagnostic = word(0x20000008)
        # One bounded block of scheduler state. No command, GPIO or FIFO access.
        port._configure_size(4)
        select(0x20000120)
        values = decode_scheduler(port._request(pack('<BBHB',6,0,12,_AP_DRW_R),12)[:48])
        port._status()
        port._configure_size(4, increment=False)
        last = values['last_success']
        port.trace('sample', diagnostic=diagnostic, elapsed_ms=word(0x20000014), **values)
        if diagnostic != 3 or values['state'] in (3,4) or values['fault']:
            port.trace('observation_stopped', diagnostic=diagnostic)
            return
        if last[0] and not values['state']:
            if first is None:
                first = last
            elif first != last:
                port.trace('display_advanced', before=first, after=last)
                return
    port.trace('observation_window_ended')


def check_once(exchange, info):
    check(info['product'] == 'CMSIS-DAP_LU', 'Probe mismatch')
    with (ROOT / 'docs/SWD-C1-recheck-041a3e35-2026-12-15.jsonl').open('x',encoding='utf8') as f:
        def trace(event, **fields):
            item = dict(time=datetime.now().astimezone().isoformat(),event=event,**fields)
            f.write(json.dumps(item)+'\n')
            f.flush()
            print(event, fields, flush=True)
        trace('probe', info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as ident:
                trace('dp_id', value=hex(ident))
                p = _Port(exchange,trace)
                try:
                    p.begin()
                    revisit(p)
                finally:
                    p.release()
        except Exception as exc:
            trace('stopped',error=str(exc))
            raise
        trace('disconnected')
