"""Single C1 A1.4 load observation. No CLI. No MCU reset, RTC or Flash writes.
CW32L010 UM 22.3-7. Only CR0, no IRQ, reset source, GPIO or filter settings.
"""
from datetime import datetime
from hashlib import sha256
import json
from struct import pack
from time import sleep, monotonic

from . import c1_time as rtc
from .c1_periodic_watch import identify, sample, RAM, PANEL, ELF
from .c1_time import require, word, SYS, RTC, ROOT, BJ
from .cw32_memap import _Port, _AP_TAR_W, _AP_DRW_R
from .swd_id import active_port

LVD = 0x400000d0
DHCSR = 0xe000edf0
PERMIT = '24ec12e3-load-2600-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')


def check_idle(p):
    require(not word(p, DHCSR) & 0x20a000f and word(p, SYS+76) == 1
            and word(p, SYS+52) == 0x102 and word(p, SYS+48) == 0x30
            and not word(p, SYS+56), 'Clock, debug or reset change')
    require(tuple(word(p, RTC+i) for i in (4, 8, 48, 64)) == (0, 0, 0, 0x3fff),
            'Unexpected clock state')
    require(tuple(word(p, RAM+i) for i in (8, 12, 20, 44, 48, 52, 64, 68, 72, 188))
            == (5, 4000, 0, 0x106, 0, 0, 0, 0, 0, 0) and
            word(p, 0x48000150) & 12 == 12 and word(p, 0x48000050) & 12 == 8,
            'Not the isolated screen or key activity')


def compare(p):
    identify(p)
    status = word(p, DHCSR)
    p.trace('initial_debug', value=hex(status))
    require(not status & 0xa000f, 'Not running')
    sleep(6)
    _, a = sample(p)
    require((a['state'], a['fault'], a['failed_stage'], a['failures'], a['recoveries'])
            == (3, 2, 6, 1, 0) and a['reset_phase'] == 0 and not a['spi']
            and a['pending'] == (2026,12,19,20,45), 'Not at observed cold wait')
    check_idle(p)
    sleep(4.2)
    check_idle(p)
    require(word(p, RAM+16)-a['elapsed_ms'] in (4000, 8000), 'Uptime changed')
    require(tuple(word(p, LVD+i) for i in (0, 4, 8)) == (0, 0, 0), 'LVD already in use')
    p.trace('baseline', cr0=0, cr1=0, sr=0)

    def control(value):
        require(value in (0, 0x121), 'Unexpected control value')
        rtc.select(p, LVD)
        p._request(pack('<BBBBI', 5, 0, 1, 0x0d, value))
        p._status()
        cr0, cr1 = word(p, LVD), word(p, LVD+4)
        p.trace('lvd', requested=hex(value), cr0=hex(cr0), cr1=hex(cr1))
        require(cr0 == value and cr1 == 0, 'LVD control mismatch')

    def series(count):
        rtc.select(p, LVD+8)
        raw = []
        for _ in range(count):
            sr = p._read_reg(_AP_DRW_R)
            require(sr in (0, 2), 'Unexpected status')
            raw.append(sr >> 1)
        p._status()
        return raw

    try:
        control(0x121)  # SYSCLK, VTH=010, VDD, ACTION=0, EN. CR1 remains zero.
        sleep(0.05)
        before = series(32)
        p.trace('rest', samples=len(before), low=sum(before))
        if any(before):
            p.trace('skip_screen_low_at_rest')
            return
        check_idle(p)
        require(word(p, LVD) == 0x121 and not word(p, LVD+4)
                and word(p, LVD+8) == 0, 'Not ready at rest')
        # One existing BACK_LONG recovery event, only on the cold smile wait.
        rtc.select(p, RAM+52)
        p.trace('screen_request', queued=4, edge=1)
        start = monotonic()
        p._request(pack('<BBBBIBIBI', 5, 0, 3, 0x0d, 4, _AP_TAR_W, RAM+48, 0x0d, 1), 3)
        p._status()
        while monotonic()-start < 18:
            stage = word(p, PANEL+84)
            begin = monotonic()
            data = series(40)
            end = monotonic()
            state = word(p, RAM+0x4c+40) & 255
            p.trace('load', start_ms=round(1000*(begin-start)), end_ms=round(1000*(end-start)),
                    stage=stage, state=state, samples=len(data), low=sum(data),
                    first_low=data.index(1) if any(data) else None)
            require(not word(p, DHCSR) & 0x20a000f and word(p, LVD)==0x121,
                    'Reset or LVD change')
            if end-start > 1 and state in (0, 3, 4) and not word(p, SYS+56) & 4:
                break
    finally:
        control(0)
        p.trace('lvd_restored')
    sample(p)


def once(exchange, info, permit):
    require(permit == PERMIT and info['product'] == 'CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat() == '2026-12-19', 'Wrong request')
    elf = ROOT/'build/cw32/commission/24ec12e3/c1-periodic.elf'
    require(sha256(elf.read_bytes()).hexdigest() == ELF, 'ELF mismatch')
    with LOG.open('x', encoding='utf8') as f:
        def trace(event, **fields):
            f.write(json.dumps(dict(beijing=datetime.now(BJ).isoformat(),
                                    event=event, **fields))+'\n')
            f.flush()
            if event != 'load' or fields['low']:
                print(event, fields, flush=True)
        trace('probe', info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as ident:
                trace('dp_id', value=hex(ident))
                p = _Port(exchange, trace)
                try:
                    p.begin()
                    compare(p)
                finally:
                    p.release()
        except Exception as error:
            trace('stopped', error=str(error))
            raise
        trace('disconnected')
