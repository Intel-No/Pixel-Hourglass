"""Explicit, bounded SWD observation of C1 24ec12e3, 268c2265 or 45d4b676.
No target writes, core halt, reset, clock switching, retries or CLI.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from struct import unpack
from time import sleep, monotonic

from . import c1_time as rtc
from .c1_time import BJ, RTC, SYS, ROOT, word, require
from .cw32_memap import _Port
from .swd_id import active_port

RAM, APP, PANEL = 0x20000000, 0x2000004c, 0x200000cc
LOAD = '8475e146bfcd3eb72926602d107ddc6e4dc2e28aa27e82d9575d1d17cbe4bbbe'
ELF = '24ec12e3d8a51812b1bed82e612f609eb92fc277ac4133b7aade50d93ec71f5b'
MINUTE_LOAD = '00c870c6c2c498e95891db76f00c453d9dba82a679a65e6096d21db3909d7f19'
MINUTE_ELF = '268c2265f5507fe64804ac1664e6f7b87a7d8d80a438faa0179c94faef6b34a5'
SLEEP_LOAD = 'd9383c76358743ecc702dcfaa4142917549b69c58d743dd9e57bab7345b9524b'
SLEEP_ELF = '45d4b676f8114d3eab14a52c69e66212e668427c5ad724efee65b885c313fba8'


def identify(p, *, minute=False, ordinary_sleep=False):
    require(not (minute and ordinary_sleep), 'Select exactly one build')
    for addr, expected in ((rtc.PRODUCT, rtc.MODEL.encode().ljust(16, bytes(1))),
                           (rtc.FLASH_SIZE, (65536).to_bytes(4, 'little')),
                           (rtc.RAM_SIZE, (4096).to_bytes(2, 'little')),
                           (rtc.PINS, bytes([20])), (0xe000ed08, bytes(4))):
        require(p.read_region(addr, len(expected)) == expected, 'Chip or mapping changed')
    p._configure_size(4, increment=False)
    p.trace('early', model=rtc.MODEL, raw=unpack('<4I', rtc.block(p, RAM+8, 4)),
            reset=hex(word(p, SYS+76)), apben2=hex(word(p, SYS+52)))
    # Compare the installed executable, not a new factory dump. No Flash clock writes.
    h = sha256()
    for address in range(0, 10768, 1024):
        h.update(p.read_region(address, 1024)[:10768-address])
    expected = SLEEP_LOAD if ordinary_sleep else MINUTE_LOAD if minute else LOAD
    require(h.hexdigest() == expected, 'Installed build changed')
    p.trace('image', sha256=h.hexdigest())
    p._configure_size(4, increment=False)


def sample(p, *, minute_profile=False, sleep_profile=False):
    diag, tick, elapsed, minute = unpack('<4I', rtc.block(p, RAM+8, 4))
    s = rtc.decode_scheduler(rtc.block(p, APP, 12))
    s.update(diag=diag, tick=tick, elapsed_ms=elapsed, minute=minute,
             nvic_enable=hex(word(p, 0xe000e100)), nvic_pending=hex(word(p, 0xe000e200)),
             reset=hex(word(p, SYS+76)), lse=hex(word(p, SYS+36)),
             editor=hex(word(p, RAM+44)), saving=word(p, RAM+188),
             rtc_check=word(p, RAM+180), spi=bool(word(p, SYS+56) & 4),
             wait_entry=hex(word(p, PANEL+8)), panel_status=hex(word(p, APP+92)),
             stage=word(p, PANEL+84),
             mode=word(p, PANEL+68) & 255,
             command=hex(word(p, PANEL+104) & 255), wait_ms=word(p, PANEL+76),
             failures=word(p, PANEL+264), failed_stage=word(p, PANEL+268),
             recoveries=word(p, PANEL+272), failed_at=word(p, PANEL+276),
             reset_phase=word(p, PANEL+280) & 255)
    fields = sleep_profile and s['panel_status'] == '0x20000541'
    light = sleep_profile and s['panel_status'] == '0x20000241'
    if light or fields or ((minute_profile or sleep_profile) and s['panel_status'] == '0x20000301'):
        names = ('active','start','samples','completed','reason','stage','command','sr','at')
        if sleep_profile:
            names += ('cr0','cr1','site')
        if fields or light:
            names += ('reserved_hits','first_sr','first_stage')
        if light:
            names += ('power_checks',)
            s['power_wait'] = hex(word(p,APP+80))
        trace = RAM + (0x200 if fields else 0x500)
        s['guard'] = {name:word(p,trace+4*i) for i,name in enumerate(names)}
        s['lvd'] = [hex(word(p,0x400000d0+i)) for i in (0,4,8)]
    elif not minute_profile and s['wait_entry'] == '0x20000201':
        trial_log = ROOT/'docs/SWD-C1-24ec12e3-ram-config-once-20261219.jsonl'
        if trial_log.is_file() and '"event": "config_ready"' in trial_log.read_text(encoding='utf8'):
            s['config_bytes'] = word(p, RAM+0x500)
    require(word(p, SYS+52) & 2, 'RTC gated')
    clock = tuple(word(p, RTC+i) for i in (4, 8, 48, 64))
    s['clock'] = list(map(hex, clock))
    now = None
    if clock == (0x8b, 0, 64, 0x3fff):
        s['before'] = datetime.now(BJ).isoformat()
        now = rtc.calendar(p)
        s.update(rtc=now.isoformat(), after=datetime.now(BJ).isoformat())
    elif clock == (0, 0, 0, 0x3fff):
        s['stopped_calendar'] = [hex(word(p, RTC+i)) for i in (20, 24, 20, 24)]
    else:
        p.trace('unexpected', **s)
        raise rtc.TransferError('Unknown RTC state')
    require(word(p, SYS+52) & 2, 'RTC gate changed')
    p.trace('sample', **s)
    return now, s


def watch(p, boundary, *, minute=False, ordinary_sleep=False):
    identify(p, minute=minute, ordinary_sleep=ordinary_sleep)
    first, a = sample(p, minute_profile=minute, sleep_profile=ordinary_sleep)
    sleep(5)
    now, b = sample(p, minute_profile=minute, sleep_profile=ordinary_sleep)
    require(0 < (b['elapsed_ms']-a['elapsed_ms']) % 2**32 < 11000, 'Uptime discontinuity')
    if first is None and now is None:
        require(a['stopped_calendar'] == b['stopped_calendar'], 'Stopped calendar changed')
        p.trace('clock_stopped')
        return
    require(first and now and 4 <= (now-first).total_seconds() <= 7, 'Check clock continuity')
    if not boundary:
        return
    target = now.replace(second=0) + timedelta(minutes=5-now.minute % 5)
    deadline = monotonic() + (target-now).total_seconds()
    for offset in (-5, 2, 7, 16):
        wait = deadline + offset - monotonic()
        if offset < 0 and wait <= 0:
            continue
        if wait > 0:
            sleep(wait)
        stamp, s = sample(p)
        require(stamp and abs((stamp-target).total_seconds()-offset) <= 3,
                'RTC discontinuity')


def observe(exchange, info, *, boundary, minute=False, ordinary_sleep=False):
    require(info['product'] == 'CMSIS-DAP_LU' and type(boundary) is bool, 'Invalid request')
    require(type(minute) is bool and not (minute and boundary), 'Invalid profile')
    require(type(ordinary_sleep) is bool and not (ordinary_sleep and (minute or boundary)),
            'Sleep observations are short and exclusive')
    version, name, digest = (('45d4b676','c1-sleep.elf',SLEEP_ELF) if ordinary_sleep else
                             ('268c2265', 'c1-minute.elf', MINUTE_ELF) if minute else
                             ('24ec12e3', 'c1-periodic.elf', ELF))
    elf = ROOT/'build/cw32/commission'/version/name
    require(sha256(elf.read_bytes()).hexdigest() == digest, 'Local ELF changed')
    path = ROOT/'docs'/datetime.now(BJ).strftime(f'SWD-C1-{version}-watch-%Y%m%d-%H%M%S.jsonl')
    with path.open('x', encoding='utf8') as f:
        def trace(event, **kw):
            row = dict(beijing=datetime.now(BJ).isoformat(), event=event, **kw)
            f.write(json.dumps(row)+'\n')
            f.flush()
            print(event, kw, flush=True)
        trace('probe', info=info, requested_hz=100000, retries=0, boundary=boundary)
        try:
            with active_port(exchange) as ident:
                trace('dp_id', value=hex(ident))
                p = _Port(exchange, trace)
                try:
                    p.begin()
                    watch(p, boundary, minute=minute, ordinary_sleep=ordinary_sleep)
                finally:
                    p.release()
        except Exception as exc:
            trace('stopped', error=str(exc))
            raise
        trace('disconnected')
        return path
