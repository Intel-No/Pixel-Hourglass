"""One calendar restart in the existing cold, isolated C1 state. No reset."""
from datetime import datetime
from hashlib import sha256
from time import sleep
from . import c1_periodic_sync_1219 as sync, c1_periodic_watch as watch
from .c1_time import ROOT, BJ, require, word, SYS

DAY='2026-12-20'
PERMIT='45d4b676-evening-rtc-once-20261220'
LOG=ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
AFTER='45d4b676-post-rewrite-rtc-once-20261220'
AFTER_LOG=ROOT/'docs'/('SWD-C1-'+AFTER+'.jsonl')
LIGHT='45d4b676-post-light-rtc-once-20261220'
LIGHT_LOG=ROOT/'docs'/('SWD-C1-'+LIGHT+'.jsonl')
STATES={False: ((2026,12,20,16,12),'0x241220'),
        True: ((2026,12,20,21,10),'0x291055'),
        LIGHT: ((2026,12,20,21,38),'0x293858')}


def inputs():
    for filename,expected in (
        ('docs/SWD-C1-45d4b676-watch-20261220-205501.jsonl',
         'b47997c97ed7633bab9540c807c38e18c60f70237049fc6f191b90e3c6b80291'),
        ('docs/SWD-C1-45d4b676-page1-once-20261220.jsonl',
         'a28700c87693e78852994a70489aa89e32a59dbafa1d3a191e83ea72399d7e18'),
        ('build/cw32/commission/45d4b676/c1-sleep.elf',watch.SLEEP_ELF)):
        require(sha256((ROOT/filename).read_bytes()).hexdigest()==expected,'Evidence mismatch')


def isolated(p,s,after=False):
    require(s['panel_status']=='0xb81' and s['wait_entry']=='0x1fd' and
            s['reset']=='0x1' and s['editor']=='0x106' and s['diag']==5 and
            (s['state'],s['fault'],s['stage'],s['command'])==(3,2,6,'0x4') and
            (s['failures'],s['recoveries'],s['reset_phase'])==(1,0,0) and
            s['failed_at']-s['wait_ms']==10000 and
            s['pending']==STATES[after][0] and
            not any(s['last_success']) and not s['spi'] and not s['minute'] and
            s['nvic_enable']=='0x40' and not word(p,SYS+56)&4 and
            sync.words(p,0x48000000,0,28)==(0x183,0x181) and word(p,0x48000050)&12==8
            and word(p,0xe000e100)==0x40, 'Display or interrupt changed')


def calendar(p,after=False):
    watch.identify(p,ordinary_sleep=True)
    state=word(p,sync.DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f,'Unexpected core state')
    sleep(7)
    _,a=watch.sample(p)
    isolated(p,a,after)
    sync.idle(p)
    sleep(5)
    _,b=watch.sample(p)
    isolated(p,b,after)
    sync.idle(p)
    residual=STATES[after][1]
    require(a['stopped_calendar']==b['stopped_calendar']==['0x261220',residual]*2
            and b['elapsed_ms']-a['elapsed_ms'] in (4000,8000)
            and a['since_ms']==b['since_ms'], 'No stable stopped calendar')
    when,first=sync._calendar_only(p,DAY)
    sleep(5)
    now,s=watch.sample(p)
    isolated(p,s,after)
    require(now and 4<=(now-first).total_seconds()<=8 and s['since_ms']==b['since_ms']
            and abs((datetime.now(BJ)-now).total_seconds())<1.8
            and not word(p,sync.DHCSR)&0x20a000f, 'Post-check changed')
    p.trace('clock_only',target=when.isoformat(),rtc=now.isoformat(),enabled=s['nvic_enable'])


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==DAY, 'Scope mismatch')
    inputs()
    sync._session(exchange,info,LOG,calendar,ordinary_sleep=True)


def after_rewrite_inputs():
    inputs()
    for name, expected in (
        ('watch-20261220-211109','6c428e3382ad6f294054915d5012bdca2babc3b0117f6d9f7500281c9699dcac'),
        ('rewrite-page1-once-20261220','c90fd9af35f6ee40b431395ba21bd2d89ce488e7e27d2ac4394aa2c9a5c76bd3')):
        path=ROOT/'docs'/('SWD-C1-45d4b676-'+name+'.jsonl')
        require(sha256(path.read_bytes()).hexdigest()==expected,'Rewrite evidence mismatch')


def after_rewrite_once(exchange,info,permit):
    require(permit==AFTER and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==DAY, 'Scope mismatch')
    after_rewrite_inputs()
    sync._session(exchange,info,AFTER_LOG,lambda p:calendar(p,after=True),ordinary_sleep=True)


def light_inputs():
    from . import c1_sleep_rewrite_1220 as rewrite
    rewrite.AfterLight.files()
    prior=ROOT/'docs/SWD-C1-45d4b676-watch-20261220-214049.jsonl'
    require(sha256(rewrite.LIGHT_LOG.read_bytes()).hexdigest()==
            '09d7ec140ed5a569d98ab84b5fa4471687a0f8fe9429b2e18a768d46812c8513' and
            sha256(prior.read_bytes()).hexdigest()==
            '1afa8acd7f09c548a2e0e6499b818cb1628ab5815540a7d46a6f2e96cd447f7e',
            'Missing rewrite or stopped-clock evidence')


def light_once(exchange,info,permit):
    require(permit==LIGHT and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==DAY,'Scope mismatch')
    light_inputs()
    sync._session(exchange,info,LIGHT_LOG,lambda p:calendar(p,after=LIGHT),ordinary_sleep=True)
