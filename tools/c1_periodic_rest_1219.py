"""Single separately approved cold-clock restart after the 20:45 interruption.
Do not program, change RAM, issue a second reset or re-open the same log.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack
from time import sleep, monotonic

from . import c1_periodic_sync_1219 as sync, c1_time as rtc
from .c1_periodic_watch import RAM, PANEL, identify, sample
from .c1_time import SYS, RTC, BJ, ROOT, word, require
from .c1_periodic_load_1219 import check_idle
from .c1_periodic_sync_1219 import DHCSR, words

PERMIT = '24ec12e3-rest-clock-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
HALT, RUN, OFF = 0xa05f0003, 0xa05f0001, 0xa05f0000


def check(p):
    sync.idle(p)
    check_idle(p)
    require(words(p, RTC, 20, 24) == (0x6261219, 0x284502) and
            words(p, PANEL, 84, 264, 268, 272, 276) == (6, 2, 6, 1, 451327)
            and words(p, 0x48000000, 0, 28) == (0x183, 0x181) and
            word(p, SYS+44) == 0x7e7, 'Prior state changed')


def rest_then_start(p):
    identify(p)
    status = word(p, DHCSR)
    p.trace('precheck', dhcsr=hex(status))
    require(not status & 0xa000f, 'Unexpected debug state')
    _, state = sample(p)
    require(state['state'] == 4 and state['fault'] == 2 and state['elapsed_ms'] >= 759327,
            'Not the observed stop')
    check(p)
    sleep(4.5)
    check(p)
    require(word(p, RAM+16)-state['elapsed_ms'] in (4000, 8000), 'Clock discontinuity')

    def control(value):
        require(value in (HALT, RUN, OFF), 'Unexpected debug control')
        rtc.select(p, DHCSR)
        p._request(pack('<BBBBI', 5, 0, 1, 0x0d, value))
        p._status()

    p.trace('halt_submit')
    try:
        control(HALT)
        end = monotonic()+1
        while True:
            status = word(p, DHCSR)
            require(status & 0x02080001 == 1 and monotonic() < end, 'Halt not confirmed')
            if status & 0x20000:
                break
        frozen = word(p, RAM+16)
        p.trace('halted', dhcsr=hex(status), elapsed_ms=frozen)
        sleep(45)
        require(word(p, DHCSR) & 0x020a0001 == 0x20001 and word(p, RAM+16) == frozen,
                'Core state changed')
        p.trace('rest_complete', elapsed_ms=frozen)
    finally:
        control(RUN)
        control(OFF)
        status = word(p, DHCSR)
        p.trace('released', dhcsr=hex(status))
        require(not status & 0x20a000f, 'Resume not confirmed')
    check(p)
    sync._start_and_observe(p)


def once(exchange, info, permit):
    require(permit == PERMIT and info['product'] == 'CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat() == sync.DAY, 'Wrong request')
    previous = ROOT/'docs/SWD-C1-24ec12e3-watch-20261219-205841.jsonl'
    require(sha256(previous.read_bytes()).hexdigest() ==
            '268558aa93af7e4ff6f204c8e7b3f5cf73d714c7a4a2bcbe4964fd8a802540f0',
            'Precheck record mismatch')
    sync._session(exchange, info, LOG, rest_then_start)
