"""One RAM-only C1 A1.4 startup framing comparison on a scheduled refresh.
No CLI. No panel trigger, reset, core halt, calendar, clock or Flash writes.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack, unpack
from time import sleep

from . import c1_time as rtc, c1_periodic_sync_1219 as sync
from .c1_periodic_watch import identify, sample, APP, PANEL, RAM
from .c1_periodic_sync_1219 import words, DHCSR
from .c1_time import ROOT, BJ, SYS, require, word
from .build_c1_wait import OUT
from .c1_wait_trial_1219 import BLOB as SLEEP_HASH

PERMIT = '24ec12e3-ram-config-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
CONFIG_HASH = '377646387a8c7d72afabf05e02b1e629d1ec0ce1aa8c0429838dc0705c04af14'
CODE, COUNT, CALLBACK = RAM+0x300, RAM+0x500, APP+92


def inputs():
    prior = ROOT/'docs/SWD-C1-24ec12e3-watch-20261219-213101.jsonl'
    require(sha256(prior.read_bytes()).hexdigest() ==
            'be5cdca9c8ea5bc730543d61603f54b708bde5bfd79eeec036a556ec6bbb1d9e',
            'Prior observation changed')
    code = (OUT/'config.bin').read_bytes()
    require(len(code)==272 and sha256(code).hexdigest()==CONFIG_HASH and
            CALLBACK==0x200000a8 and CODE==0x20000300 and COUNT==0x20000500,
            'Trial mismatch')
    return code


def put(p, addr, value):
    require((CODE <= addr < CODE+272 and addr%4==0) or (addr==COUNT and value==0)
            or (addr==CALLBACK and value==CODE+1),'RAM field out of scope')
    rtc.select(p,addr)
    p._request(pack('<BBBBI',5,0,1,0x0d,value))
    p._status()


def readback(p, addr, n):
    require((addr,n) in ((RAM+512,240),(CODE,272)), 'Unexpected region')
    return b''.join(pack('<I',word(p,addr+i)) for i in range(0,n,4))


def check(p):
    now,s = sample(p)
    require(now and abs((datetime.now(BJ)-now).total_seconds()) < 1.8 and
            now.date().isoformat()==sync.DAY, 'RTC unavailable or time changed')
    require(s['last_success']==(2026,12,19,21,23) and s['pending']==(2026,12,19,21,35)
            and (s['state'],s['fault'],s['failed_stage'],s['failures'],s['recoveries'])
            == (4,2,6,3,2) and not s['spi'] and not s['reset_phase'] and
            s['failed_at']-s['wait_ms']==10000 and s['elapsed_ms']>483642,
            'Not the expected isolated screen after the next scheduled failure')
    require(not word(p,DHCSR)&0x20a000f and not word(p,0xe000ed10) and
            words(p,SYS,48,52,56,76)==(0x30,0x102,0,0x201) and
            words(p,RAM,8,12,20,44,48,52,64,68,72,188)==(5,4000,0,0,0,0,0,0,0,0)
            and words(p,APP,84,88,92)==(PANEL,0x62d,0xb81) and
            words(p,PANEL,0,4,8,84,92)==(0,0x171,0x20000201,6,0) and
            words(p,0x48000000,0,28)==(0x183,0x181) and
            word(p,0x48000050)&12==8 and word(p,0x48000150)&12==12,
            'Prior runtime, button, callback or board state changed')
    return now,s


def trial(p):
    code = inputs()
    identify(p)
    initial = word(p,DHCSR)
    p.trace('debug_status',value=hex(initial))
    require(not initial & 0xa000f, 'Unexpected debug state')
    if initial & 0x2000000:
        sleep(6)
        sample(p)
        raise rtc.TransferError('Core reset observed, no trial write')
    first, a = check(p)
    rtc.config(p)
    require(sha256(readback(p,RAM+512,240)).hexdigest()==SLEEP_HASH, 'Prior RAM mismatch')
    sleep(4.2)
    current,b = check(p)
    require(b['elapsed_ms']-a['elapsed_ms'] in (4000,8000,12000)
            and 4 <= (current-first).total_seconds() < 13 and
            current.hour==21 and 35<=current.minute<=39 and
            (current.minute!=39 or current.second<34),'No quiet interval')
    p.trace('config_copy',address=hex(CODE),size=len(code))
    for i,w in enumerate(unpack('<68I',code)):
        put(p,CODE+4*i,w)
    put(p,COUNT,0)
    require(readback(p,CODE,272)==code and word(p,COUNT)==0,'RAM verification failed')
    p.trace('config_verified',sha256=sha256(code).hexdigest())
    now,s = check(p)
    boundary = now.replace(hour=21,minute=40,second=0)
    require((boundary-now).total_seconds()>12 and now>current, 'No margin for disconnect')
    p.trace('config_enable',rtc=now.isoformat(),callback=hex(CALLBACK))
    put(p,CALLBACK,CODE+1)
    require(word(p,CALLBACK)==CODE+1, 'Callback readback mismatch')
    p.trace('config_ready',entry=hex(CODE+1),boundary=boundary.isoformat())


def once(exchange,info,permit):
    now = datetime.now(BJ)
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            now.date().isoformat()==sync.DAY and now.hour==21 and
            35<=now.minute<=39 and (now.minute!=39 or now.second<12),
            'Wrong authorization or outside observation window')
    inputs()
    sync._session(exchange,info,LOG,trial)
