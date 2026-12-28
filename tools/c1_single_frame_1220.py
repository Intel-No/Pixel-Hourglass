"""C1 45d4b676: one guarded frame per separately authorized cold draft."""
from datetime import datetime
from hashlib import sha256
from struct import pack, unpack
from time import sleep

from . import c1_sleep_recover_1220 as view, c1_sleep_fields_1220 as fields
from . import c1_evening_clock_1220 as clock, c1_periodic_watch as watch
from . import c1_time as rtc, c1_periodic_sync_1219 as sync
from .c1_time import ROOT, BJ, require, word

PERMIT = '45d4b676-single-frame-once-20261220'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
DISPLAY = '45d4b676-display-after-2138-once-20261220'
DISPLAY_LOG = ROOT/'docs'/('SWD-C1-'+DISPLAY+'.jsonl')
CODE = 'f5fff83582f544dd48f5d92fbea6eceff4bde2357563f1a9b3e313fc09ba792f'


def inputs():
    clock.after_rewrite_inputs()
    prior = ROOT/'docs/SWD-C1-45d4b676-watch-20261220-211537.jsonl'
    require(sha256(prior.read_bytes()).hexdigest() ==
            'b05a8b0503226bf7eae54c49abb04d4f0eb4c9196399d24936a15288cd87b6b6' and
            sha256(clock.AFTER_LOG.read_bytes()).hexdigest() ==
            '5c6f08a75a2fb9d33e471d1686e18825cd604709285b4023d07f282e4b710527',
            'Calendar evidence mismatch')
    code = (view.guard.OUT/'guard-once.bin').read_bytes()
    require(len(code)==356 and sha256(code).hexdigest()==CODE and
            (fields.STATUS,fields.TRACE)==(0x20000540,0x20000200),'Guard mismatch')
    return {fields.STATUS:code,fields.TRACE:bytes(60)}


def idle(p, *, post=False):
    stamp,s = watch.sample(p,sleep_profile=True)
    view.verify_time(stamp)
    clock.isolated(p,s,after=clock.LIGHT if post else True)
    view.checks(p,single_frame=True)
    require(s['since_ms']==281 and s['wait_ms']==344 and s['elapsed_ms']>=(170344 if post else 278344),
            'Boot or screen changed')
    return stamp,s['elapsed_ms']


def install(p):
    blocks = inputs()
    for base,data in blocks.items():
        view.checks(p,single_frame=True)
        for i,w in enumerate(unpack('<%dI'%(len(data)//4),data)):
            view.store_word(p,base+4*i,w,blocks)
        copy = b''.join(pack('<I',word(p,base+i)) for i in range(0,len(data),4))
        require(copy==data,'RAM readback mismatch')
        p.trace('ram_verified',address=hex(base),size=len(data),sha256=sha256(copy).hexdigest())


def trial(p, *, post=False):
    watch.identify(p,ordinary_sleep=True)
    state = word(p,sync.DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f,'Core state changed')
    first,a = idle(p,post=post)
    sleep(5)
    second,b = idle(p,post=post)
    require(4<=(second-first).total_seconds()<=8 and b-a in (4000,8000),'Clock discontinuity')
    rtc.config(p)
    view.guard.rest(p)
    install(p)
    stamp = rtc.calendar(p)
    view.verify_time(stamp)
    if stamp.second>16:
        sleep(62-stamp.second)
    idle(p,post=post)
    rtc.config(p)
    now = rtc.calendar(p)
    view.verify_time(now)
    require(now>second and now.second<22,'No quiet interval')
    rtc.select(p,view.CALLBACK)
    p._request(pack('<BBBBI',5,0,1,0x0d,fields.STATUS+1))
    p._status()
    view.checks(p,single_frame=True,hook=True)
    p.trace('callback',address=hex(view.CALLBACK),entry=hex(fields.STATUS+1))
    view.store_word(p,view.VIEW,0,{})
    view.checks(p,single_frame=True,hook=True,live=True)
    now = rtc.calendar(p)
    view.verify_time(now)
    require(now.second<24,'Missed clock window')
    p.trace('clock_view',editor=hex(word(p,view.VIEW)),rtc=now.isoformat())
    view.request_and_observe(p)


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==clock.DAY,'Wrong scope')
    inputs()
    sync._session(exchange,info,LOG,trial,ordinary_sleep=True)


def display_inputs():
    clock.light_inputs()
    prior = ROOT/'docs/SWD-C1-45d4b676-watch-20261220-214331.jsonl'
    require(sha256(prior.read_bytes()).hexdigest() ==
            'a1d0dffa1221440bdd95f654e586f70ee0892f409e63098f9348ff2ac545cefe' and
            sha256(clock.LIGHT_LOG.read_bytes()).hexdigest() ==
            'a0fb0ef85b55aa3b769554516f6682bacd6834461b17c73826a92564e972e3d1',
            'Post-reset clock evidence mismatch')
    return inputs()


def display_once(exchange,info,permit):
    require(permit==DISPLAY and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==clock.DAY,'Wrong scope')
    display_inputs()
    sync._session(exchange,info,DISPLAY_LOG,lambda p:trial(p,post=True),ordinary_sleep=True)
