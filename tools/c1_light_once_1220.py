"""One guarded screen request with less scheduler work during POWER_WAIT."""
from datetime import datetime
from hashlib import sha256
from struct import pack, unpack
from time import sleep, monotonic
from . import c1_single_frame_1220 as prior, c1_sleep_recover_1220 as view
from . import c1_periodic_watch as watch, c1_periodic_sync_1219 as sync
from . import c1_time as rtc
from .c1_time import ROOT, BJ, require, word

PERMIT = '45d4b676-light-frame-once-20261220'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
DETACH = '45d4b676-detached-frame-once-20261220'
DETACH_LOG = ROOT/'docs'/('SWD-C1-'+DETACH+'.jsonl')
STATUS, TRACE, POWER = 0x20000240, 0x20000500, 0x200003a4
CODE = '4b86c1a0fe7842adec0dabb7043b2b5b940ab65594969615486bd9e3efb9331d'


def inputs():
    prior.inputs()
    require(sha256(prior.LOG.read_bytes()).hexdigest() ==
            '19e84e77066a68908d4c84963b4feb5eaf0f41aa372640a40465d3909ba22ac3',
            'Prior screen evidence changed')
    code = (view.guard.OUT/'guard-light-once.bin').read_bytes()
    require(len(code)==504 and sha256(code).hexdigest()==CODE and
            0x20000200+60<=STATUS<POWER<STATUS+len(code)<=TRACE and
            TRACE+64==0x20000540,'RAM build or bounds changed')
    return {STATUS:code,TRACE:bytes(64)}


def checks(p,installed=0,*,detached=False):
    view.checks(p,light=True,live=True,hook=installed>=1,detached=detached)
    require(sync.words(p,watch.APP,72,80)==(watch.PANEL,POWER+1 if installed==2 else 0x34d),
            'Unexpected power callback')


def idle(p,*,detached=False):
    stamp,s=watch.sample(p,sleep_profile=True)
    view.verify_time(stamp)
    checks(p,detached=detached)
    offset=80000 if detached else 0
    require(s['state']==4 and s['fault']==2 and s['pending']==(2026,12,20,21,55 if detached else 24)
            and not any(s['last_success']) and s['since_ms']==782364+offset and s['command']=='0x4'
            and s['wait_ms']==782440+offset and s['elapsed_ms']>=794472+offset and not s['spi']
            and s['guard']==dict(active=0,start=782374+offset,samples=62,completed=0,reason=1,
                stage=6,command=4,sr=2,at=782472+offset,cr0=0x121,cr1=0x100,site=3,
                reserved_hits=1,first_sr=2,first_stage=6),'Not the observed stopped panel')
    return stamp,s['elapsed_ms']


def install(p,*,detached=False):
    blocks=inputs()
    for base,data in blocks.items():
        checks(p,detached=detached)
        for i,w in enumerate(unpack('<%dI'%(len(data)//4),data)):
            view.store_word(p,base+4*i,w,blocks)
        copy=b''.join(pack('<I',word(p,base+i)) for i in range(0,len(data),4))
        require(copy==data,'RAM mismatch')
        p.trace('ram_verified',address=hex(base),size=len(data),sha256=sha256(copy).hexdigest())


def queue_after_tick(p):
    # The unmodified sleep_event loop checks edge after waking from WFI.
    # Queue immediately after a 4 s tick, then release the port without polling.
    require(p.restore_power is not None, 'Cannot release a pre-existing debug request')
    begin=last=monotonic()
    first=word(p,watch.RAM+16)
    while True:
        sleep(0.05)
        before=monotonic()
        current=word(p,watch.RAM+16)
        require(monotonic()-begin<5.0,'Idle tick timeout')
        if current!=first:
            break
        last=before
    require(current-first==4000 and monotonic()-last<0.4,'Missed idle tick')
    require(sync.words(p,watch.RAM,12,20,48,52)==(4000,0,0,0)
            and word(p,sync.DHCSR)&0x20e000f==0x40000 and
            not word(p,rtc.SYS+56)&4 and word(p,0x48000150)&12==12,
            'No longer asleep or idle')
    require(monotonic()-last<0.8,'Insufficient detach margin')
    p.trace('queued_for_tick',elapsed_ms=current,next_ms=current+4000,
            observed_window_ms=round(1000*(monotonic()-last)))
    view.queue_frame(p)


def trial(p,*,detached=False):
    watch.identify(p,ordinary_sleep=True)
    state=word(p,sync.DHCSR)
    p.trace('precheck',dhcsr=hex(state))
    require(not state&0xa000f,'Unexpected core state')
    first,a=idle(p,detached=detached)
    sleep(5)
    second,b=idle(p,detached=detached)
    require(4<=(second-first).total_seconds()<=8 and b-a in (4000,8000),'Clock discontinuity')
    rtc.config(p)
    view.guard.rest(p)
    install(p,detached=detached)
    stamp=rtc.calendar(p)
    view.verify_time(stamp)
    if stamp.second>16:
        sleep(62-stamp.second)
    idle(p,detached=detached)
    rtc.config(p)
    now=rtc.calendar(p)
    view.verify_time(now)
    require(now>second and now.second<22,'No quiet interval')
    for index,(addr,entry) in enumerate(((view.CALLBACK,STATUS+1),
                                         (watch.APP+80,POWER+1)),1):
        rtc.select(p,addr)
        p._request(pack('<BBBBI',5,0,1,0x0d,entry))
        p._status()
        checks(p,index,detached=detached)
        p.trace('callback',address=hex(addr),entry=hex(entry))
    now=rtc.calendar(p)
    view.verify_time(now)
    require(now.second<24,'Missed clock window')
    if detached:
        queue_after_tick(p)
    else:
        view.request_and_observe(p)


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==prior.clock.DAY,'Wrong scope')
    inputs()
    sync._session(exchange,info,LOG,trial,ordinary_sleep=True)


def detached_inputs():
    prior.display_inputs()
    require(sha256(prior.DISPLAY_LOG.read_bytes()).hexdigest()==
            'f824c360ec6e8673fb930e467e1f7b805dc47e21c5aa4c03f061727558a0a2b5',
            'Prior stopped frame mismatch')
    return inputs()


def detached_once(exchange,info,permit):
    require(permit==DETACH and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==prior.clock.DAY,'Wrong scope')
    detached_inputs()
    sync._session(exchange,info,DETACH_LOG,lambda p:trial(p,detached=True),ordinary_sleep=True)
