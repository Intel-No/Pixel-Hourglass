"""One new, explicitly approved C1 panel attempt with contemporaneous LVD status.
Keeps the existing time, view, wait routine and previous error trace intact.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack, unpack
from time import sleep

from . import c1_sleep_recover_1220 as view, c1_guard_1220 as guard
from . import c1_periodic_watch as watch, c1_periodic_sync_1219 as sync
from . import c1_time as rtc
from .c1_time import ROOT, BJ, require, word

PERMIT='45d4b676-lvd-fields-once-20261220'
LOG=ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
STATUS, TRACE = 0x20000540, 0x20000200
CODE='d2d931beac69f110a97ad7fdc0812a7ca1220fa843a9d969f231f99667fc2208'


def inputs():
    view.inputs()
    prior=ROOT/'docs/SWD-C1-45d4b676-watch-20261220-155122.jsonl'
    require(sha256(prior.read_bytes()).hexdigest()==
            '2b57f152446b7fd2c140bb07495670bd45c36000f2750f2685af8b5478d2691a' and
            sha256(view.LOG.read_bytes()).hexdigest()==
            '89f9a8db44b64ec2d79efdb04a6af2c2672a1e6d375d903ad198a49a6857bde1',
            'Evidence mismatch')
    code=(guard.OUT/'guard-fields.bin').read_bytes()
    require(len(code)==376 and sha256(code).hexdigest()==CODE,'Guard build changed')
    return {STATUS:code, TRACE:bytes(60)}


def idle(p):
    stamp,s=watch.sample(p,sleep_profile=True)
    view.verify_time(stamp)
    view.checks(p,fields=True,live=True)
    require(s['state']==4 and s['fault']==2 and s['pending']==(2026,12,20,15,50)
            and not any(s['last_success']) and s['since_ms']==1366344 and s['command']=='0x4'
            and s['wait_ms']==1366420 and s['elapsed_ms']>=1450452 and not s['spi']
            and s['guard']==dict(active=0,start=1366354,samples=62,completed=0,reason=3,
                stage=6,command=4,sr=0,at=1366452,cr0=0x121,cr1=0x100,site=2),
            'Not the verified isolated display')
    return stamp,s['elapsed_ms']


def install(p):
    for base,blob in inputs().items():
        view.checks(p,fields=True,live=True)
        for n,value in enumerate(unpack('<%dI'%(len(blob)//4),blob)):
            rtc.select(p,base+n*4)
            p._request(pack('<BBBBI',5,0,1,0x0d,value))
            p._status()
        copy=b''.join(pack('<I',word(p,base+i)) for i in range(0,len(blob),4))
        require(copy==blob,'RAM mismatch')
        p.trace('ram_verified',address=hex(base),size=len(blob),sha256=sha256(copy).hexdigest())


def trial(p):
    watch.identify(p,ordinary_sleep=True)
    state=word(p,sync.DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f,'Core state changed')
    first,a=idle(p)
    sleep(5)
    second,b=idle(p)
    require(4<=(second-first).total_seconds()<=8 and b-a in (4000,8000),'Clock discontinuity')
    rtc.config(p)
    guard.rest(p)
    install(p)
    stamp=rtc.calendar(p)
    view.verify_time(stamp)
    if stamp.second>14 or stamp.minute==59:
        sleep(62-stamp.second)
    idle(p)
    rtc.config(p)
    now=rtc.calendar(p)
    view.verify_time(now)
    require(now>second and now.second<21,'No quiet interval')
    # Replace only the verified status pointer. The old code remains inactive.
    rtc.select(p,view.CALLBACK)
    p._request(pack('<BBBBI',5,0,1,0x0d,STATUS+1))
    p._status()
    view.checks(p,fields=True,hook=True,live=True)
    p.trace('callback',address=hex(view.CALLBACK),entry=hex(STATUS+1),rtc=now.isoformat())
    view.request_and_observe(p)


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==view.clock.DAY,'Scope mismatch')
    inputs()
    sync._session(exchange,info,LOG,trial,ordinary_sleep=True)
