"""One authorized in-app cold save via the RAM editor in f5a8c0e7. No CLI.
No code injection, direct RTC register writes, halt, Flash or reset commands.
"""
from datetime import datetime, timedelta
import json
from struct import pack
from time import sleep, monotonic
from . import c1_time as rtc
from .cw32_memap import _Port, _AP_TAR_W
from .swd_id import active_port
from .c1_time import ROOT, BJ, require, word, SYS, RTC, sha256
from .cw32_session import PRODUCT, FLASH_SIZE, RAM_SIZE, PINS, MODEL

RAM=0x20000000
PERMIT='f5a8c0e7-cold-save-once'
LOG=ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-17.jsonl')


def match(p):
    for a,data in ((PRODUCT,MODEL.encode().ljust(16,bytes(1))),
                   (FLASH_SIZE,(65536).to_bytes(4,'little')),
                   (RAM_SIZE,(4096).to_bytes(2,'little')),(PINS,bytes([20])),
                   (0xe000ed08,bytes(4))):
        require(p.read_region(a,len(data))==data,'Target mismatch')
    code=b''.join(p.read_region(a,1024) for a in range(0,11264,1024))
    require(sha256(code[:10796]).hexdigest()=='bc622c3a7900cb835c2e8de8ee96e64170b5be3b1950ff3d6a4607f95d26d1cd',
            'Image mismatch')
    p.trace('matched',model=MODEL,load=sha256(code[:10796]).hexdigest())
    p._configure_size(4,increment=False)


def check(p):
    def ram(a): return word(p,RAM+a)
    require(word(p,SYS+52)&2 and word(p,SYS+48)&32 and word(p,SYS+36)&0x40000
            and not word(p,SYS+56)&4, 'Clocks or SPI changed')
    require(tuple(word(p,RTC+a) for a in (4,8,20,24,48,64))==
            (0,0,0x4261217,0x83508,0,0x3fff), 'Stopped calendar changed')
    s=rtc.decode_scheduler(rtc.block(p,RAM+0x4c,12))
    require(not s['state'] and not s['fault'] and s['last_success']==(2026,12,17,8,35)
            and ram(0xcc+260)>>8==0x010101, 'Not on the initial year screen')
    require([ram(i) for i in (8,12,20,180,188)]==[3,4000,0,0,0], 'Not idle')
    require([ram(i) for i in range(24,76,4)]==[2026,12,17,8,35,0x101]+[0]*7
            and word(p,0x48000150)&12==12,'Draft changed or button activity')


def save(p):
    match(p)
    check(p)
    now=datetime.now(BJ)
    dest=now.replace(second=0,microsecond=0)+timedelta(minutes=1)
    if (dest-now).total_seconds()<6: dest+=timedelta(minutes=1)
    require(dest.date().isoformat()=='2026-12-17','Expired calibration')
    p.trace('waiting_for_minute',target=dest.isoformat())
    sleep(max(0,(dest-datetime.now(BJ)).total_seconds()-3))
    check(p)
    draft=dest.timetuple()[:5]+(0x105,) # minutes, cold, padding preserved
    require(1 < (dest-datetime.now(BJ)).total_seconds() < 4,'Missed preparation window')
    p._configure_size(4)
    rtc.select(p,RAM+24)
    p.trace('draft_submit',target=dest.isoformat())
    p._request(pack('<BBHB6I',6,0,6,0x0d,*draft),6)
    p._status()
    p._configure_size(4,increment=False)
    require(tuple(word(p,RAM+a) for a in range(24,48,4))==draft,'Draft readback failed')
    # No pending event, no physical keys. Only queue SET_LONG then wake the loop.
    require(not any(word(p,RAM+a) for a in (48,52,188)) and word(p,0x48000150)&12==12
            and word(p,RAM+12)==4000,'No longer idle')
    rtc.select(p,RAM+52)
    sleep(max(0,(dest-datetime.now(BJ)).total_seconds()))
    require(abs((dest-datetime.now(BJ)).total_seconds())<0.15,'Missed boundary')
    p.trace('save_submit',target=dest.isoformat())
    p._request(pack('<BBBBIBIBI',5,0,3,0x0d,3,_AP_TAR_W,RAM+48,0x0d,1),3)
    p._status()
    sleep(1.25)
    p.trace('after_save',diag=word(p,RAM+8),saving=word(p,RAM+188),field=word(p,RAM+44),
            cr0=hex(word(p,RTC+4)),cr1=hex(word(p,RTC+8)),ier=hex(word(p,RTC+48)),
            date=hex(word(p,RTC+20)),rtc_time=hex(word(p,RTC+24)))
    require(word(p,RAM+8)==3 and not word(p,RAM+188) and not word(p,RAM+44),'Save failed')
    rtc.config(p)
    a=rtc.calendar(p)
    sleep(1.65)
    b=rtc.calendar(p)
    delta=(datetime.now(BJ)-b).total_seconds()
    p.trace('verify_time',first=a.isoformat(),second=b.isoformat(),host_minus_rtc=round(delta,3))
    require(b>a>=dest and abs(delta)<1.6,'Clock verification failed')
    # f5a8c0e7 has exactly the 7870ab48 RAM layout.
    rtc.observe(p,display_fix='7870ab48')


def session(exchange,info,operation):
    require(operation==PERMIT and info['product']=='CMSIS-DAP_LU','Unexpected request')
    with LOG.open('x',encoding='utf8') as f:
        def trace(event,**kw):
            row=dict(beijing=datetime.now(BJ).isoformat(),event=event,**kw)
            f.write(json.dumps(row)+'\n')
            f.flush()
            if event!='display': print(event,kw,flush=True)
        trace('probe',info=info,hz=100000,retries=0)
        try:
            with active_port(exchange) as identity:
                trace('dp_id',value=hex(identity))
                p=_Port(exchange,trace)
                try:
                    p.begin()
                    save(p)
                finally:
                    p.release()
        except Exception as e:
            trace('stopped',error=str(e))
            raise
        trace('disconnected')
