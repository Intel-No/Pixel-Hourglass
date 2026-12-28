"""One volatile clock-view recovery on the calibrated, isolated 45d4b676.
No halt, system reset, RTC write, Flash command or change to the wait routine.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack, unpack
from time import sleep

from . import c1_periodic_watch as watch, c1_periodic_sync_1219 as sync
from . import c1_time as rtc, c1_sleep_clock_1220 as clock, c1_guard_1220 as guard
from .c1_periodic_watch import RAM, APP, PANEL
from .c1_periodic_sync_1219 import DHCSR, words
from .c1_time import ROOT, SYS, BJ, require, word, _AP_TAR_W

PERMIT = '45d4b676-live-view-once-20261220'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
CODE = 'bfadbbc5a85a54d070a0e7568283d1c87f29b3388d30c24c24df89e792200685'
PRIOR = 'acc76a7d2ce250e2a099b463834b2f6f0e29f094c91e03253396bfe6eb701efc'
VIEW, CALLBACK = RAM+44, APP+92


def inputs():
    clock.inputs()
    prior = ROOT/'docs/SWD-C1-45d4b676-watch-20261220-153122.jsonl'
    code = (guard.OUT/'guard-detail.bin').read_bytes()
    require(sha256(prior.read_bytes()).hexdigest()==PRIOR and
            len(code)==320 and sha256(code).hexdigest()==CODE, 'Unverified inputs')
    return {guard.STATUS:code, guard.TRACE:bytes(48)}


def checks(p, *, hook=False, live=False, fields=False, single_frame=False, light=False, detached=False):
    require(not detached or light, 'Detached trial requires the light guard')
    require(words(p, SYS, 0,4,8,36,48,52,56,76)==(0,0x11,0xc00,0x1c0a24,0x30,0x102,0,1)
            and not word(p,DHCSR)&0x20a000f and not word(p,0xe000ed10)
            and not word(p,0xe000edfc), 'Reset, debug or clock changed')
    require(words(p,guard.ISER,0,256)==(0x40,4) and words(p,guard.LVD,0,4,8)==(0,0,0)
            and words(p,RAM,8,12,20,44,48,52,64,68,72,180,188)==
            (5,4000,0,0 if live else 0x106,0,0,0,0,0,0,0)
            and word(p,0x48000150)&12==12, 'IRQ, key, detector or mode changed')
    previous = (2,6,1,1366452,0) if fields else (1,6,0,10324,0)
    pointer = (0x20000541 if hook else guard.STATUS+1) if fields else (guard.STATUS+1 if hook else 0xb81)
    if single_frame:
        require(not fields, 'Conflicting prior states')
        previous = (1,6,0,10344,0)
        pointer = 0x20000541 if hook else 0xb81
    if light:
        require(live and not fields and not single_frame, 'Unexpected light wait profile')
        previous = (2,6,1,862472 if detached else 782472,0)
        pointer = 0x20000241 if hook else 0x20000541
    require(word(p,APP+100)&65535==0x101 and word(p,CALLBACK)==pointer
            and words(p,PANEL,0,4,8,84,92,264,268,272,276,280)==(0,0x171,0x1fd,6,0)+previous
            and words(p,0x48000000,0,28)==(0x183,0x181) and word(p,0x48000050)&12==8,
            'Screen not isolated')


def verify_time(stamp):
    require(stamp and stamp.date().isoformat()==clock.DAY and
            abs((datetime.now(BJ)-stamp).total_seconds())<1.8, 'RTC not on Beijing time')


def idle(p):
    stamp,s = watch.sample(p, sleep_profile=True)
    verify_time(stamp)
    clock.isolated(p,s)
    checks(p)
    require(s['since_ms']==261 and s['elapsed_ms']>=246324, 'Unexpected boot')
    return stamp,s['elapsed_ms']


def store_word(p, address, value, blocks):
    # One exact image and a cleared trace, then two verified RAM fields.
    if (address,value) not in ((CALLBACK,guard.STATUS+1),(VIEW,0)):
        require(address%4==0 and any(base<=address<base+len(blob) and
                blob[address-base:address-base+4]==pack('<I',value)
                for base,blob in blocks.items()), 'Out of scope')
    rtc.select(p,address)
    p._request(pack('<BBBBI',5,0,1,0x0d,value))
    p._status()


def install(p):
    blocks = inputs()
    for base,data in blocks.items():
        checks(p)
        for i,w in enumerate(unpack('<%dI'%(len(data)//4),data)):
            store_word(p,base+4*i,w,blocks)
        copy = b''.join(pack('<I',word(p,base+i)) for i in range(0,len(data),4))
        require(copy==data,'RAM mismatch')
        p.trace('ram_verified',address=hex(base),size=len(data),sha256=sha256(copy).hexdigest())


def trial(p):
    watch.identify(p,ordinary_sleep=True)
    state = word(p,DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f, 'Core state')
    first,a = idle(p)
    sleep(5)
    second,b = idle(p)
    require(4<=(second-first).total_seconds()<=8 and b-a in (4000,8000),'Clock discontinuity')
    rtc.config(p)
    guard.rest(p)
    install(p)
    stamp = rtc.calendar(p)
    verify_time(stamp)
    # Leave enough time to finish or to stop before the next minute.
    if stamp.second>15:
        sleep(62-stamp.second)
    checks(p)
    rtc.config(p)
    now = rtc.calendar(p)
    verify_time(now)
    require(now>second and now.second<20,'Outside quiet window')
    store_word(p,CALLBACK,guard.STATUS+1,{})
    checks(p,hook=True)
    p.trace('callback',address=hex(CALLBACK),entry=hex(guard.STATUS+1))
    # One aligned word: field=PH_CLOCK, cold=false, two padding bytes.
    # The discarded cold draft is never saved to the calendar.
    store_word(p,VIEW,0,{})
    checks(p,hook=True,live=True)
    now = rtc.calendar(p)
    verify_time(now)
    require(now.second<23,'Missed clock window')
    p.trace('clock_view',editor=hex(word(p,VIEW)),rtc=now.isoformat())
    request_and_observe(p)


def queue_frame(p):
    rtc.select(p,RAM+52)
    p.trace('screen_request',queued=4,edge=1)
    p._request(pack('<BBBBIBIBI',5,0,3,0x0d,4,_AP_TAR_W,RAM+48,0x0d,1),3)
    p._status()
    p.trace('request_sent')


def request_and_observe(p):
    queue_frame(p)
    # No traffic during the normal startup, panel transfer or power timeout.
    sleep(16)
    watch.sample(p,sleep_profile=True)


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==clock.DAY,'Scope mismatch')
    inputs()
    sync._session(exchange,info,LOG,trial,ordinary_sleep=True)
