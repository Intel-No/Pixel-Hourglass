"""Single 2026-12-19 calibration for C1 A1.4 in cold startup.
No Flash operation, CPU halt, RAM write or GPIO change. No CLI or retries.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from struct import pack
from time import monotonic, sleep

from . import c1_time as rtc
from .c1_periodic_watch import identify, sample, RAM, PANEL, ELF
from .c1_time import require, SYS, RTC, BJ, ROOT, word
from .cw32_memap import _Port, _AP_TAR_W
from .swd_id import active_port

DAY = '2026-12-19'
PERMIT = '24ec12e3-start-stopped-rtc-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
AIRCR, DHCSR = 0xe000ed0c, 0xe000edf0


def words(p, base, *offsets):
    return tuple(word(p, base+i) for i in offsets)


def idle(p):
    require(words(p, SYS, 0, 4, 8, 36, 48, 52, 56, 76)
            == (0, 0x11, 0xc00, 0x1c0a24, 0x30, 0x102, 0, 1), 'Clock or reset changed')
    require(words(p, RTC, 4, 8, 48, 64) == (0, 0, 0, 0x3fff), 'Not a stopped RTC')
    require(words(p, RAM, 12, 20, 48, 52, 64, 68, 180, 188) ==
            (4000, 0, 0, 0, 0, 0, 0, 0) and word(p, 0x48000150) & 12 == 12,
            'Not idle or key activity')
    require(not word(p, DHCSR) & 0x20a000f and not word(p, 0xe000edfc)
            and not word(p, 0xe000ed08), 'Unexpected debug state')
    require(not word(p, PANEL+280) & 255 and
            (word(p, RAM+8), word(p, RAM+44), word(p, PANEL+84)) in
            ((5, 0x106, 6), (3, 0x101, 17)), 'Not in cold startup')


def calibrate(p):
    identify(p)
    status = word(p, DHCSR)
    p.trace('precheck', dhcsr=hex(status))
    require(not status & 0xa000f, 'Unexpected core state')
    # A first screen attempt can still be running while the image is checked.
    sleep(11)
    _, a = sample(p)
    idle(p)
    sleep(5)
    _, b = sample(p)
    idle(p)
    require(a['stopped_calendar'] == b['stopped_calendar'] and
            a['stopped_calendar'][:2] == a['stopped_calendar'][2:] and
            b['elapsed_ms']-a['elapsed_ms'] in (4000, 8000) and
            (a['state'], a['fault']) == (b['state'], b['fault']) and
            (b['state'], b['fault'], b['editor']) in ((3, 2, '0x106'), (0, 0, '0x101')),
            'Stopped calendar or display not stable')
    if b['state'] == 3:
        require(words(p, 0x48000000, 0, 28) == (0x183, 0x181)
                and word(p, 0x48000050) & 12 == 8, 'Display not isolated')
    else:
        require(word(p, 0x4800001c) == 0x1ff, 'Panel not idle')

    _start_and_observe(p)


def _start_and_reset(p):
    return _start_stopped_once(p, DAY)


def _calendar_only(p, authorized_day):
    # CW32L010 UM 10.3.4-6. Only these exact stopped-clock transactions.
    def send(seq):
        req = bytearray((5, 0, 2*len(seq)))
        for offset, value in seq:
            require(offset in (0, 4, 8, 20, 24, 48), 'Not a calendar register')
            req.extend(pack('<BIBI', _AP_TAR_W, RTC+offset, 0x0d, value))
        require(len(req) <= 64, 'Packet length')
        p._request(bytes(req), 2*len(seq))
        p._status()

    when = datetime.now(BJ).replace(microsecond=0)+timedelta(seconds=3)
    if when.second > 43:
        when = when.replace(second=0)+timedelta(minutes=1, seconds=1)
    date, time = rtc.packed(when)
    require(when.date().isoformat() == authorized_day and rtc.unpacked(date, time) == when,
            'Expired or invalid calendar')
    p.trace('target', beijing_target=when.isoformat(), date=hex(date), clock=hex(time))
    sleep(max(0, (when-datetime.now(BJ)).total_seconds()-1))
    idle(p)
    sleep(max(0, (when-datetime.now(BJ)).total_seconds()))
    require(abs((datetime.now(BJ)-when).total_seconds()) < 0.15, 'Missed target')
    p.trace('clock_submit', target=when.isoformat())
    try:
        send(((0, 0xca), (0, 0x53), (4, 0x0b), (8, 0)))
        send(((20, date), (24, time), (48, 64), (4, 0x8b)))
    finally:
        send(((0, 0xca), (0, 0x55)))
    p.trace('rtc_lock_sent')
    rtc.config(p)
    stamp = rtc.calendar(p)
    p.trace('readback', rtc=stamp.isoformat())
    require(stamp >= when and abs((datetime.now(BJ)-stamp).total_seconds()) < 1.6,
            'Calibration failed')
    return when, stamp


def _start_stopped_once(p, authorized_day):
    when, stamp = _calendar_only(p, authorized_day)
    require(not word(p, DHCSR) & 0x20a000f and not word(p, SYS+56) & 4
            and not word(p, RAM+188) and word(p, RAM+44) in (0x101, 0x106)
            and word(p, 0x48000150) & 12 == 12, 'Busy before reset')
    rtc.select(p, AIRCR)
    p.trace('sysresetreq_submit')
    p._request(pack('<BBBBI', 5, 0, 1, 0x0d, 0x05fa0004))
    sleep(0.8)
    status = word(p, DHCSR)
    p.trace('after_reset', dhcsr=hex(status))
    require(status & 0x2000000 and not status & 0xa000f, 'Reset not confirmed')
    sleep(5)
    rtc.config(p)
    return when, stamp


def _start_and_observe(p):
    when, stamp = _start_and_reset(p)
    boundary = when.replace(second=0) + timedelta(minutes=5-when.minute%5)
    limit = monotonic() + 330
    prev = stamp
    while monotonic() < limit:
        require(not word(p, DHCSR) & 0x20a000f, 'Reset during observation')
        now, s = sample(p)
        require(now and now > prev and abs((datetime.now(BJ)-now).total_seconds()) < 1.7
                and s['diag'] in (3, 5) and s['editor'] == '0x0', 'Clock check failed')
        prev = now
        remaining = (boundary-now).total_seconds()
        if remaining <= -16:
            p.trace('observation_end', boundary=boundary.isoformat())
            return
        sleep(min(30, max(2, remaining - 5)) if remaining > 0 else 3)
    raise rtc.TransferError('Observation expired')


def once(exchange, info, permit):
    require(permit == PERMIT and info['product'] == 'CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat() == DAY, 'Wrong request')
    _session(exchange, info, LOG, calibrate)


def _session(exchange, info, path, operation, *, minute=False, ordinary_sleep=False):
    from .c1_periodic_watch import MINUTE_ELF, SLEEP_ELF
    require(not (minute and ordinary_sleep), 'Conflicting images')
    name,digest = (('45d4b676/c1-sleep.elf', SLEEP_ELF) if ordinary_sleep else
                   ('268c2265/c1-minute.elf', MINUTE_ELF) if minute else
                   ('24ec12e3/c1-periodic.elf', ELF))
    elf = ROOT/'build/cw32/commission'/name
    require(sha256(elf.read_bytes()).hexdigest() == digest,
            'ELF mismatch')
    with path.open('x', encoding='utf8') as f:
        def trace(event, **fields):
            f.write(json.dumps(dict(beijing=datetime.now(BJ).isoformat(),
                                    event=event, **fields))+'\n')
            f.flush()
            print(event, fields, flush=True)
        trace('probe', info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as ident:
                trace('dp_id', value=hex(ident))
                p = _Port(exchange, trace)
                try:
                    p.begin()
                    operation(p)
                finally:
                    p.release()
        except Exception as error:
            trace('stopped', error=str(error))
            raise
        trace('disconnected')
