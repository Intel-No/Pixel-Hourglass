"""One authorized C1 RAM trial. Calendar once, reset once, no Flash or retries."""
from datetime import datetime, timedelta
from hashlib import sha256
from struct import pack, unpack
from time import sleep
from . import c1_periodic_sync_1219 as sync, c1_time as rtc
from .c1_periodic_watch import identify, sample, RAM, APP, PANEL, MINUTE_ELF
from .c1_periodic_sync_1219 import words, DHCSR
from .c1_time import ROOT, BJ, RTC, SYS, word, require
from .c1_wait_trial_1219 import clean, BLOB
from .build_c1_wait import OUT

DAY = '2026-12-20'
PERMIT = '268c2265-guard-once-20261220'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
LVD, ISER, ICER = 0x400000d0, 0xe000e100, 0xe000e180
WAIT, STATUS, TRACE = RAM+512, RAM+768, RAM+1280
GUARD = 'e80f8c035ae1f549a8244a300244932a799e42ad4051deb16eb4883e6d9dfd28'
PRIOR = '21d78fe69a187d91c4df87cc6c9fc689a2011264fcd7da0111dedd9445700d01'


def inputs():
    elf = ROOT/'build/cw32/commission/268c2265/c1-minute.elf'
    prior = ROOT/'docs/SWD-C1-268c2265-watch-20261220-144041.jsonl'
    require(sha256(elf.read_bytes()).hexdigest()==MINUTE_ELF and
            sha256(prior.read_bytes()).hexdigest()==PRIOR, 'Evidence mismatch')
    wait, guard = [(OUT/name).read_bytes() for name in ('wait.bin','guard.bin')]
    require(len(wait)==240 and sha256(wait).hexdigest()==BLOB and
            len(guard)==248 and sha256(guard).hexdigest()==GUARD, 'RAM builds changed')
    return {WAIT:wait, STATUS:guard, TRACE:bytes(36)}


def write(p, address, value, blocks):
    region = next(((a,data) for a,data in blocks.items()
                   if a<=address<a+len(data) and address%4==0),None)
    if region:
        base,data = region
        require((base,len(data)) in ((WAIT,240),(STATUS,248),(STATUS,308),(TRACE,36)) and
                pack('<I',value)==data[address-base:address-base+4],'Unexpected RAM data')
    else:
        require((address,value) in ((APP+92,STATUS+1),(PANEL+8,WAIT+1),
                                      (LVD,0x121),(LVD,0),(ICER,4)), 'Invalid write')
    rtc.select(p,address)
    p._request(pack('<BBBBI',5,0,1,0x0d,value))
    p._status()


def cold(p):
    sync.idle(p)
    require(words(p,RTC,20,24)==(0x6261219,0x301201) and
            words(p,RAM,8,44)==(5,0x106) and word(p,ISER)==0x40 and
            words(p,PANEL,8,84,264,268,272)==(0x1fd,6,1,6,0) and
            word(p,APP+92)==0xb81 and words(p,0x48000000,0,28)==(0x183,0x181)
            and word(p,0x48000050)&12==8 and not word(p,0xe000ed10),
            'Not the observed inactive clock and isolated screen')


def rest(p):
    require(words(p,LVD,0,4,8)==(0,0,0), 'Detector busy')
    try:
        write(p,LVD,0x121,{})
        sleep(0.05)
        require(words(p,LVD,0,4)==(0x121,0), 'Detector control')
        for i in range(32):
            raw = word(p,LVD+8)
            if raw:
                p.trace('rest_stop',index=i,sr=raw)
                raise rtc.TransferError('Low or unexpected indication at rest')
        p.trace('rest',samples=32,low=0)
    finally:
        write(p,LVD,0,{})
        require(words(p,LVD,0,4)==(0,0),'Detector release')
        p.trace('detector_off')


def trial(p):
    blocks = inputs()
    identify(p,minute=True)
    status = word(p,DHCSR)
    p.trace('debug_status',value=hex(status))
    require(not status & 0xa000f,'Core state')
    sleep(6)
    _,a = sample(p)
    cold(p)
    # Let the isolated board rest. Leave time before the next real minute
    # for the first frame, complete RAM readback, pointer checks and detach.
    target = datetime.now(BJ)+timedelta(seconds=14)
    if target.second>13:
        target = target.replace(second=2)+timedelta(minutes=1)
    if target.minute==59:
        target = target.replace(second=2)+timedelta(minutes=1)
    p.trace('idle_window',until=target.isoformat())
    sleep(max(0,(target-datetime.now(BJ)).total_seconds()))
    _,b = sample(p)
    cold(p)
    require(0<b['elapsed_ms']-a['elapsed_ms']<150000 and
            all(s['state']==3 and s['fault']==2 and not s['spi'] and
                s['pending']==(2026,12,19,22,12) for s in (a,b)),
            'Screen state or uptime changed')
    rest(p)
    cold(p)
    require(datetime.now(BJ).second<=20 and datetime.now(BJ).minute!=59,'No idle margin')
    when,_ = sync._start_stopped_once(p,DAY)
    now,s = sample(p)
    if s['spi'] and s['state']==2:
        sleep(5)
        now,s = sample(p)
    require(now and 0<=(datetime.now(BJ)-now).total_seconds()<1.8 and
            now.minute==when.minute and now.second<40 and not s['spi'] and
            s['editor']=='0x0' and s['reset']=='0x201' and word(p,ISER)==0x44
            and not word(p,DHCSR)&0x20a000f and not word(p,SYS+56)&4,
            'Startup or RTC not stable')
    if s['state']==3 and s['failures']==1 and s['fault']==2:
        require(not s['reset_phase'] and word(p,0x48000050)&12==8, 'Not isolated')
        p.trace('startup_failure_pause',stage=s['stage'])
        write(p,ICER,4,{})
        require(word(p,ISER)==0x40,'Pause not verified')
        sleep(5)
        stamp,t = sample(p)
        require(stamp>now and t['nvic_enable']=='0x40' and not t['spi'],'Pause changed')
        p.trace('paused',rtc=stamp.isoformat())
        return
    require(s['last_success']==when.timetuple()[:5] and
            (s['state'],s['failures'],s['stage'])==(0,0,17),'First frame failed')
    clean(p)
    require(words(p,LVD,0,4,8)==(0,0,0) and word(p,APP+92)==0xb81,'Callback mismatch')
    load_blocks(p,blocks)
    clean(p)
    current = rtc.calendar(p)
    require(current>now and current.minute==when.minute and current.second<48 and
            abs((datetime.now(BJ)-current).total_seconds())<1.8 and word(p,ISER)==0x44
            and word(p,APP+92)==0xb81 and word(p,PANEL+8)==0x1fd, 'Lost idle window')
    set_callbacks(p)
    p.trace('trial_ready',rtc=current.isoformat(),next_minute=(
        when.replace(second=0)+timedelta(minutes=1)).isoformat())


def load_blocks(p,blocks):
    for base,data in blocks.items():
        require(not word(p,DHCSR)&0x20a000f,'Reset during copy')
        for i,w in enumerate(unpack('<%dI'%(len(data)//4),data)):
            write(p,base+i*4,w,blocks)
        readback = b''.join(pack('<I',word(p,base+i)) for i in range(0,len(data),4))
        require(data==readback,'RAM mismatch, no callback enabled')
        p.trace('ram_verified',address=hex(base),size=len(data),sha256=sha256(data).hexdigest())


def set_callbacks(p):
    for address,value in ((APP+92,STATUS+1),(PANEL+8,WAIT+1)):
        require(not word(p,DHCSR)&0x20a000f and not word(p,SYS+56)&4,'Core change')
        p.trace('callback',address=hex(address),entry=hex(value))
        write(p,address,value,{})
        require(word(p,address)==value,'Callback readback mismatch')


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==DAY,'Wrong authorization')
    inputs()
    sync._session(exchange,info,LOG,trial,minute=True)
