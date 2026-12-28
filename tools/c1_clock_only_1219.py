"""One authorized temporary suppression of automatic C1 minute wakes.
No calendar or peripheral writes. No Flash, RAM, GPIO, reset or core halt.
CMSIS core_cm0plus.h __NVIC_DisableIRQ and cw32l010.h RTC_IRQn = 2.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack
from time import sleep
from . import c1_time as rtc, c1_periodic_sync_1219 as sync
from .c1_periodic_watch import identify, sample, RAM
from .c1_time import ROOT, BJ, SYS, require, word

PERMIT = '24ec12e3-clock-only-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
ISER, ICER, RTC_IRQ, KEYS_IRQ = 0xe000e100, 0xe000e180, 1<<2, 1<<6


def idle(s):
    return (s['state'] in (0,3,4) and not s['spi'] and not s['reset_phase']
            and not s['minute'] and not s['saving'] and s['tick']==4000
            and s['editor']=='0x0' and s['diag'] in (3,5)
            and s['panel_status']=='0xb81' and s['reset']=='0x201'
            and s['clock']==['0x8b','0x0','0x40','0x3fff'])


def inspect(p):
    now,s = sample(p)
    require(now and abs((datetime.now(BJ)-now).total_seconds())<1.8 and
            now.date().isoformat()==sync.DAY and idle(s),'RTC or idle check failed')
    require(sync.words(p,RAM,20,48,52,64,68,72,188)==(0,0,0,0,0,0,0)
            and word(p,0x48000150)&12==12 and not word(p,SYS+56)&4
            and not word(p,sync.DHCSR)&0xa000f,'Not idle')
    if s['state']:
        require(s['fault']==2 and s['stage']==6 and word(p,0x48000050)&12==8,
                'Unexpected failure state')
    else:
        require(s['stage']==17 and word(p,0x4800001c)==0x1ff,'Panel not asleep')
    return now, s


def pause(p):
    identify(p)
    now,a = inspect(p)
    rtc.config(p)
    enabled = word(p,ISER)
    p.trace('irq_before',enabled=hex(enabled))
    require(enabled==RTC_IRQ|KEYS_IRQ,'Unexpected IRQ enables')
    if now.second>54:
        require(now.minute%5!=4,'Too close to display boundary')
        sleep(62-now.second)
    stamp,b = inspect(p)
    require(stamp>=now and stamp.second<=56 and
            all(a[k]==b[k] for k in ('since_ms','failures','recoveries','last_success')) and
            word(p,ISER)==enabled,'No quiet interval')
    rtc.select(p,ICER)
    p.trace('disable_minute_irq',address=hex(ICER),mask=hex(RTC_IRQ))
    p._request(pack('<BBBBI',5,0,1,0x0d,RTC_IRQ))
    p._status()
    left = word(p,ISER)
    p.trace('irq_after',enabled=hex(left))
    require(left==KEYS_IRQ,'IRQ readback failed')
    sleep(5)
    current,c = inspect(p)
    require(word(p,ISER)==KEYS_IRQ and 4<=(current-stamp).total_seconds()<=8
            and c['elapsed_ms']>b['elapsed_ms'] and
            all(c[k]==b[k] for k in ('since_ms','failures','recoveries','last_success')),
            'Clock or panel changed unexpectedly')
    p.trace('clock_only',rtc=current.isoformat(),enabled=hex(left))


def once(exchange,info,permit):
    prior = ROOT/'docs/SWD-C1-24ec12e3-watch-20261219-214100.jsonl'
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==sync.DAY and
            sha256(prior.read_bytes()).hexdigest()==
            '146f8f303bed6c9f9b9a8a41ca19f0bb2ab4e496f43745e3497d17d2914f1d92',
            'Request or prior state mismatch')
    sync._session(exchange,info,LOG,pause)
