"""One calendar restart in the existing cold, isolated C1 state. No reset."""
from datetime import datetime
from hashlib import sha256
from time import sleep
from . import c1_periodic_sync_1219 as sync, c1_periodic_watch as watch
from .c1_time import ROOT, BJ, require, word, SYS

DAY='2026-12-20'
PERMIT='45d4b676-calendar-only-once-20261220'
LOG=ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')


def inputs():
    for filename,expected in (
        ('docs/SWD-C1-45d4b676-watch-20261220-152726.jsonl',
         '273da72e7fd9a4041fc22eb318af0403e5685133ee1fa6cddc551bb7a21f44e8'),
        ('docs/SWD-C1-45d4b676-page1-once-20261220.jsonl',
         'a28700c87693e78852994a70489aa89e32a59dbafa1d3a191e83ea72399d7e18'),
        ('build/cw32/commission/45d4b676/c1-sleep.elf',watch.SLEEP_ELF)):
        require(sha256((ROOT/filename).read_bytes()).hexdigest()==expected,'Evidence mismatch')


def isolated(p,s):
    require(s['reset']=='0x1' and s['editor']=='0x106' and s['diag']==5 and
            (s['state'],s['fault'],s['stage'],s['command'])==(3,2,6,'0x4') and
            (s['failures'],s['recoveries'],s['reset_phase'])==(1,0,0) and
            s['failed_at']-s['wait_ms']==10000 and s['pending']==(2026,12,20,15,22) and
            not any(s['last_success']) and not s['spi'] and not s['minute'] and
            s['nvic_enable']=='0x40' and not word(p,SYS+56)&4 and
            sync.words(p,0x48000000,0,28)==(0x183,0x181) and word(p,0x48000050)&12==8
            and word(p,0xe000e100)==0x40, 'Display or interrupt changed')


def calendar(p):
    watch.identify(p,ordinary_sleep=True)
    state=word(p,sync.DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f,'Unexpected core state')
    sleep(6)
    _,a=watch.sample(p)
    isolated(p,a)
    sync.idle(p)
    sleep(5)
    _,b=watch.sample(p)
    isolated(p,b)
    sync.idle(p)
    require(a['stopped_calendar']==b['stopped_calendar']==['0x261220','0x232253']*2
            and b['elapsed_ms']-a['elapsed_ms'] in (4000,8000)
            and a['since_ms']==b['since_ms'], 'No stable stopped calendar')
    when,first=sync._calendar_only(p,DAY)
    sleep(5)
    now,s=watch.sample(p)
    isolated(p,s)
    require(now and 4<=(now-first).total_seconds()<=8 and s['since_ms']==b['since_ms']
            and abs((datetime.now(BJ)-now).total_seconds())<1.8
            and not word(p,sync.DHCSR)&0x20a000f, 'Post-check changed')
    p.trace('clock_only',target=when.isoformat(),rtc=now.isoformat(),enabled=s['nvic_enable'])


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==DAY, 'Scope mismatch')
    inputs()
    sync._session(exchange,info,LOG,calendar,minute=True)
