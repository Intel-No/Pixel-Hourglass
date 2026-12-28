"""One-time PB02/PB03 confirmation on the d327f95e C1. No CLI.
CW32L010 UM 1.2, pp. 124-129. Only two input pull-ups and digital input enables.
"""
from datetime import datetime
import json
from struct import pack
from time import monotonic, sleep

from . import c1_time as rtc
from .c1_display_flash import sources, digest
from .cw32_memap import _Port
from .cw32_session import AHBEN, PRODUCT, MODEL, RAM_SIZE, FLASH_SIZE, PINS
from .swd_id import active_port

B = 0x48000100
DIR, PUR, AFR, ANALOG, IDR = B, B+16, B+24, B+28, B+80
MASK = 12
LOG = rtc.ROOT/'docs/SWD-C1-keys-d327f95e-2026-12-15.jsonl'
require = rtc.require


def check(p):
    _, expected, _ = sources()
    for a, raw in ((PRODUCT, MODEL.encode().ljust(16,bytes(1))),
                   (FLASH_SIZE,(65536).to_bytes(4,'little')),
                   (RAM_SIZE,(4096).to_bytes(2,'little')), (PINS,bytes([20]))):
        require(p.read_region(a,len(raw)) == raw,'Chip mismatch')
    require(p.read_region(0xe000ed08,4)==bytes(4),'Not main Flash')
    live=b''.join(p.read_region(i,1024) for i in range(0,8192,1024))
    require(live==expected[:8192],'Unrecognized application')
    p.trace('match',sha256_8192=digest(live))
    p._configure_size(4,increment=False)
    require(rtc.word(p,AHBEN)&32 and rtc.word(p,0x20000008)==3,'GPIO or application unavailable')
    require(rtc.word(p,DIR)==255 and rtc.word(p,AFR)==0 and
            rtc.word(p,PUR)==0x80 and rtc.word(p,ANALOG)==0x7f,'Unexpected input state')

    def change(addr,before,after):
        require((addr,before,after) in ((PUR,128,140),(PUR,140,128),
                (ANALOG,127,115),(ANALOG,115,127)) and before^after==MASK,'Scope')
        require(rtc.word(p,AHBEN)&32 and rtc.word(p,DIR)==255 and rtc.word(p,AFR)==0,'Not inputs')
        require(rtc.word(p,addr)==before,'GPIO changed')
        rtc.select(p,addr)
        p._request(pack('<BBBBI',5,0,1,0x0d,after))
        p._status()
        require(rtc.word(p,addr)==after,'GPIO verify')
        p.trace('input_config',address=hex(addr),value=hex(after))

    try:
        change(ANALOG,127,115)
        change(PUR,128,140)
        sleep(0.1)
        require(all(rtc.word(p,IDR)&MASK==MASK for _ in range(4)),'Not released')
        p.trace('ready',released=MASK)
        for key in ('upper','lower'):
            start=monotonic()
            prev=MASK
            stable=0
            down=0
            while monotonic()-start < 150:
                sleep(0.035)
                bits=rtc.word(p,IDR)&MASK
                stable=stable+1 if bits==prev else 1
                prev=bits
                if stable<3:
                    continue
                if not down and bits!=MASK:
                    require(bits in (4,8),'Ambiguous simultaneous input')
                    down=bits
                    p.trace('low',requested=key,masked=bits)
                elif down and bits==MASK:
                    p.trace('release',requested=key,masked=bits)
                    break
                elif down and bits!=down:
                    raise ValueError('Unexpected transition')
            else:
                p.trace('timeout',requested=key)
                return
    finally:
        for addr,before,after in ((ANALOG,115,127),(PUR,140,128)):
            if rtc.word(p,addr)!=after:
                change(addr,before,after)
        require(rtc.word(p,PUR)==128 and rtc.word(p,ANALOG)==127 and
                rtc.word(p,DIR)==255 and rtc.word(p,AFR)==0,'Restore not confirmed')
        p.trace('restored',pur=128,analog=127,direction=255,afrl=0)


def session(exchange,info,operation):
    require(operation=='keys-d327f95e' and info['product']=='CMSIS-DAP_LU','Operation')
    with LOG.open('x',encoding='utf8') as f:
        def trace(event,**kw):
            row=dict(beijing=datetime.now(rtc.BJ).isoformat(),event=event,**kw)
            f.write(json.dumps(row)+'\n')
            f.flush()
            print(event,kw,flush=True)
        try:
            with active_port(exchange) as identity:
                trace('dp_id',value=hex(identity),hz=100000)
                p=_Port(exchange,trace)
                try:
                    p.begin()
                    check(p)
                finally:
                    p.release()
        except Exception as e:
            trace('stopped',error=str(e))
            raise
        trace('disconnected')
