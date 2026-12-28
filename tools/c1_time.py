"""One-machine C1 commissioning evidence. Not a CLI. No reset or flash commands.
UM 1.2 10.3.5-6 and 10.5.1-8. MCU calendar in Beijing local civil time.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
from struct import pack, unpack_from
from time import monotonic, sleep

from .c1_status import decode_scheduler
from .cw32_memap import _Port, _AP_TAR_W, _AP_TAR_R, _AP_DRW_R, TransferError
from .cw32_session import PRODUCT, FLASH_SIZE, RAM_SIZE, PINS, MODEL
from .swd_id import active_port

ROOT = Path(__file__).resolve().parent.parent
BJ = timezone(timedelta(hours=8))
RTC = 0x40004400
SYS = 0x40004000
APP = 0x20000120
PANEL = 0x20000018


def require(condition, reason):
    if not condition:
        raise TransferError(reason)


def bcd(n):
    return (n//10)*16 + n%10


def packed(t):
    require(2000 <= t.year < 2100 and t.tzinfo == BJ, 'Calendar range')
    date = t.isoweekday()%7 << 24 | bcd(t.year-2000) << 16 | bcd(t.month)<<8 | bcd(t.day)
    time = bcd(t.hour)<<16 | bcd(t.minute)<<8 | bcd(t.second)
    return date,time


def unpacked(date,time):
    def field(v,n):
        b = (v >> (8*n)) & 255
        require((b & 15)<10 and b<0xa0, 'Invalid BCD')
        return (b>>4)*10+(b&15)
    t = datetime(2000+field(date,2),field(date,1),field(date,0),
                 field(time,2),field(time,1),field(time,0),tzinfo=BJ)
    require(packed(t)==(date,time), 'Calendar weekday or flags mismatch')
    return t


def match(p, *, revised=False):
    for a, raw in ((PRODUCT, MODEL.encode().ljust(16,bytes(1))),
                   (FLASH_SIZE,(65536).to_bytes(4,'little')),
                   (RAM_SIZE,(4096).to_bytes(2,'little')), (PINS,bytes([20]))):
        require(p.read_region(a,len(raw)) == raw,'Target mismatch')
    require(p.read_region(0xe000ed08,4) == bytes(4),'Not booted from main')
    digest = sha256(b''.join(p.read_region(i,1024) for i in range(0,8192,1024))).hexdigest()
    expected='52720562d4d7dc2e90e9af5539dfada015627fcc0f8954528e8ce10df649d28f' if revised else 'f197c835a540e9608ea0d3247986f4eb40dfdc24ac71554d914cea09a6f383db'
    require(digest==expected,'ELF mismatch')
    p.trace('matched',model=MODEL,flash8192=digest)
    p._configure_size(4,increment=False)


def select(p,a):
    p._setup_reg(_AP_TAR_W,a)
    require(p._read_reg(_AP_TAR_R)==a, 'TAR mismatch')


def word(p,a):
    select(p,a)
    value=p._read_reg(_AP_DRW_R)
    p._status()
    return value


def block(p,a,n):
    require((a,n) in ((APP,12),(0x20000018,12),(0x2000004c,12),(0x20000008,4)), 'Unknown runtime field')
    p._configure_size(4)
    select(p,a)
    data=p._request(pack('<BBHB',6,0,n,_AP_DRW_R),n)[:4*n]
    p._status()
    p._configure_size(4,increment=False)
    return data


def config(p):
    require(word(p,SYS+52)&2, 'RTC gated')
    state = dict(cr0=word(p,RTC+4), cr1=word(p,RTC+8), prescale=word(p,RTC+64),
                 ier=word(p,RTC+48), lse=word(p,SYS+36), sys1=word(p,SYS+4), sys2=word(p,SYS+8))
    p.trace('configuration',**{k:hex(v) for k,v in state.items()})
    require(state['cr0']==0x8b and state['cr1']==0 and state['ier']==64 and
            state['prescale']==0x3fff and state['lse']&0x40000 and
            state['sys1']&16 and not state['sys2']&128, 'Unexpected RTC configuration')


def calendar(p):
    require(word(p,SYS+52)&2 and not word(p,RTC+8)&5,'RTC not readable')
    date=word(p,RTC+20)
    a=word(p,RTC+24)
    b=word(p,RTC+24)
    end=word(p,RTC+20)
    if a!=b or date!=end:
        # Distinguish an observed rollover from a transport fault.
        delta=(unpacked(end,b)-unpacked(date,a)).total_seconds()
        require(delta==1,'Inconsistent calendar')
        require(word(p,RTC+24)==b and word(p,RTC+20)==end,'Unstable calendar')
    return unpacked(end,b)


def sample(p, *, display_fix=False):
    # Symbol order differs between reviewed ELF 041a3e35 and d327f95e.
    d,m,t,elapsed=unpack_from('<4I',block(p,0x20000008,4))
    app,panel=APP,PANEL
    if display_fix:
        d,t,elapsed,m=d,m,t,elapsed
        app,panel=0x20000018,0x20000088
        if display_fix in ('4fa40001','7870ab48','fa27056f','24ec12e3'):
            app,panel=0x2000004c,0x200000cc
            require(word(p,0x2000002c)==0 and word(p,0x200000bc)==0,'Editing or RTC write in progress')
    frame=decode_scheduler(block(p,app,12))
    flags=word(p,app+100)
    frame.update(diag=d,minute_event=m,tick=t,elapsed_ms=elapsed,
                 armed=flags&255, valid=(flags>>8)&255,mode=word(p,panel+68)&255,
                 stage=word(p,panel+84), spi=bool(word(p,SYS+56)&4))
    now=calendar(p)
    if display_fix in ('7870ab48','fa27056f','24ec12e3'):
        frame.update(failures=word(p,panel+264),failed_stage=word(p,panel+268),
                     attempts=word(p,panel+272),reset_phase=word(p,panel+280)&255)
    p.trace('display',rtc=now.isoformat(),**frame)
    return now,frame


def session(exchange,info,operation):
    require(operation in ('inspect','sync') and info['product']=='CMSIS-DAP_LU','Unsupported session')
    path=ROOT/'docs'/('SWD-C1-Beijing-'+operation+'-2026-12-15.jsonl')
    with path.open('x',encoding='utf8') as f:
        def trace(event,**kw):
            row=dict(beijing=datetime.now(BJ).isoformat(),event=event,**kw)
            f.write(json.dumps(row)+'\n')
            f.flush()
            print(row,flush=True)
        try:
            with active_port(exchange) as did:
                trace('dp_id',value=hex(did),hz=100000,retries=0)
                p=_Port(exchange,trace)
                try:
                    p.begin()
                    match(p)
                    config(p)
                    if operation=='inspect':
                        sample(p)
                        sleep(2.3)
                        sample(p)
                    elif operation=='sync':
                        calibrate(p)
                finally:
                    p.release()
        except Exception as e:
            trace('stopped',error=str(e))
            raise
        trace('disconnected')

def healthy(state):
    return (state['diag']==3 and state['fault']==0 and state['state']==0 and
            state['armed']==state['valid']==1 and not state['spi'] and
            not state['minute_event'])


def calibrate(p, *, display_fix=False):
    # Exact verified image, RTC+LSE running. Stay away from the minute interrupt.
    deadline=monotonic()+22
    while True:
        old,s=sample(p,display_fix=display_fix)
        require(s['diag']==3 and not s['fault'] and s['state']<3, 'Application stopped')
        if healthy(s) and 5<=old.second<=53:
            break
        require(monotonic()<deadline,'No idle window')
        sleep(2)
    require(s['last_success']==old.timetuple()[:5], 'Last committed frame stale')
    if display_fix and abs((datetime.now(BJ)-old).total_seconds())<1.6:
        p.trace('calibration_not_needed',rtc=old.isoformat())
        return observe(p,display_fix=display_fix)
    # C1 code reads the RTC only on wake, and never writes CR1 while idle.
    # Send each short ordered list as a single DAP_Transfer at 100 kHz.
    # Only RTC_KEY, CR1.ACCESS, DATE and TIME are written. No reset/halt.
    def transfer(seq):
        req=bytearray((5,0,2*len(seq)))
        for offset,value in seq:
            require(offset in (0,8,20,24),'Bad RTC field')
            req.extend(pack('<BIBI',_AP_TAR_W,RTC+offset,0x0d,value))
        p._request(bytes(req),2*len(seq))
        p._status()

    p._configure_size(4,increment=False)
    for offset in (0,8,20,24):
        select(p,RTC+offset)
    t0=datetime.now(BJ)
    boundary=t0.replace(microsecond=0)+timedelta(seconds=1)
    if (boundary-t0).total_seconds()<0.22:
        boundary+=timedelta(seconds=1)
    sleep(max(0,(boundary-datetime.now(BJ)).total_seconds()-0.14))
    require(word(p,RTC+8)==0 and word(p,RTC+4)==0x8b and
            word(p,0x20000008)==3 and not word(p,SYS+56)&4,'RTC busy or panel active')
    if display_fix in ('4fa40001','7870ab48'):
        require(word(p,0x2000002c)==0 and word(p,0x200000bc)==0 and
                word(p,0x48000150)&12==12,'Key or editor active')
    # UM 10.3.6. Always close ACCESS and restore RTC write lock, no data retry.
    close=((8,0),(0,0xca),(0,0x55))
    p.trace('calibration_begin',source='Windows UTC +08:00')
    start=monotonic()
    try:
        transfer(((0,0xca),(0,0x53),(8,1)))
        while True:
            gate=word(p,RTC+8)
            require(gate in (1,3) and monotonic()-start<0.55,'Access window unavailable')
            if gate==3:
                break
        delay=(boundary-datetime.now(BJ)).total_seconds()
        if 0<delay<0.25:
            sleep(delay)
        now=datetime.now(BJ)
        target=now.replace(microsecond=0)
        date,time=packed(target)
        require(monotonic()-start<0.65 and now.microsecond<450000 and
                target.date().isoformat()==('2026-12-16' if display_fix=='7870ab48' else '2026-12-15'),'Stale calibration window')
        transfer(((20,date),(24,time)))
    finally:
        transfer(close)
        duration=monotonic()-start
        p.trace('access_closed_key_sent',duration_ms=round(duration*1000,1))
    require(duration<1.0,'RTC window exceeded 1 second')
    sleep(0.25)
    require(word(p,RTC+8)==0,'RTC access did not close')
    p.trace('set_once',target=target.isoformat(),date=hex(date),time=hex(time))
    config(p)
    first=calendar(p)
    sleep(1.65)
    second=calendar(p)
    delta=(datetime.now(BJ)-second).total_seconds()
    p.trace('verify_time',first=first.isoformat(),second=second.isoformat(),host_minus_rtc=round(delta,3))
    require(first>=target and second>first and abs(delta)<1.6,'RTC verification failed')
    observe(p,display_fix=display_fix)


def observe(p, *, display_fix=False):
    # Observe only. The released firmware redraws on its next real RTC interrupt.
    due=monotonic()+(205 if display_fix=='7870ab48' else 135)
    confirmed=[]
    while monotonic()<due:
        current,s=sample(p,display_fix=display_fix)
        if display_fix=='7870ab48':
            # last_fault is deliberately sticky after a successful retry.
            require(s['diag'] in (3,5) and s['state']!=4,'Display needs manual recovery')
            idle=(s['diag']==3 and s['state']==0 and s['stage']==17 and
                  s['armed']==s['valid']==1 and not s['spi'] and not s['minute_event'])
        else:
            require(s['diag']==3 and not s['fault'] and s['state']<3,'Application stopped')
            idle=healthy(s)
        if idle and s['last_success']==current.timetuple()[:5]:
            if not confirmed or s['last_success']!=confirmed[-1]:
                confirmed.append(s['last_success'])
                p.trace('frame_agrees',frame=confirmed[-1],mode=s['mode'])
            if len(confirmed)>=2:
                return
        sleep(min(12,max(2,62-current.second)) if current.second<59 else 3)
    p.trace('observation_end',count=len(confirmed))
