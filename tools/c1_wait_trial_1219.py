"""One user-authorized stopped-clock restart and volatile wait trial.
No CLI, Flash commands, debugger halt, hardware resets or retries.
"""
from datetime import datetime, timedelta
from hashlib import sha256
from struct import pack, unpack
from time import sleep

from . import c1_time as rtc, c1_periodic_sync_1219 as sync
from .c1_periodic_watch import identify, sample, APP, PANEL, RAM
from .c1_periodic_sync_1219 import words, DHCSR
from .c1_time import ROOT, BJ, SYS, RTC, require, word
from .build_c1_wait import ADDRESS, OUT

PERMIT = '24ec12e3-ram-sleep-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
BLOB = 'cc759c4700d52b4a7b183809dee66f12eafc438a07d90d308eb3e595611784b9'
CALLBACK = PANEL+8


def inputs():
    prior = ROOT/'docs/SWD-C1-24ec12e3-watch-20261219-211232.jsonl'
    require(sha256(prior.read_bytes()).hexdigest() ==
            '3aef188b2de389157b10df9afa0f149414ced10a7a35bcbf1e8beed9bb9bb207',
            'Review prior observation')
    code = (OUT/'wait.bin').read_bytes()
    require(ADDRESS == RAM+512 and len(code)==240 and sha256(code).hexdigest()==BLOB,
            'Wrong RAM build')
    return code


def cold(p):
    sync.idle(p)
    require(words(p, RTC, 20, 24)==(0x6261219,0x291003) and
            words(p, RAM, 8,44)==(5,0x106) and
            words(p,PANEL,84,264,268,272)==(6,1,6,0) and
            words(p,0x48000000,0,28)==(0x183,0x181) and
            word(p,0x48000050)&12==8 and word(p,0xe000ed10)==0,
            'Cold display or residual calendar changed')


def clean(p):
    require(not word(p,DHCSR)&0x20a000f and not word(p,0xe000ed10) and
            words(p,SYS,48,52,56,76)==(0x30,0x102,0,0x201) and
            words(p,RAM,8,12,20,44,48,52,64,68,72,188)==(3,4000,0,0,0,0,0,0,0,0)
            and word(p,APP+100)&65535==0x101 and
            words(p,PANEL,0,4,8,84,264,272)==(0,0x171,0x1fd,17,0,0) and
            word(p,0x4800001c)==0x1ff and word(p,0x48000150)&12==12,
            'Display, callback or IRQ state changed')


def write_word(p, addr, value):
    require((ADDRESS <= addr < ADDRESS+240 and addr%4==0) or
            (addr==CALLBACK and value==ADDRESS+1), 'Invalid trial destination')
    rtc.select(p, addr)
    p._request(pack('<BBBBI', 5,0,1,0x0d,value))
    p._status()


def trial(p):
    code = inputs()
    identify(p)
    status = word(p, DHCSR)
    p.trace('debug_status',value=hex(status))
    require(not status & 0xa000f,'Unexpected core state')
    sleep(6)
    _, a = sample(p)
    require((a['state'],a['fault'],a['spi'])==(3,2,False),'Cold wait required')
    cold(p)
    # Leave enough room for startup, RAM verification and disconnect before
    # the next minute. At least one non-boundary minute should follow.
    start = datetime.now(BJ)+timedelta(seconds=6)
    if start.second>23:
        start = start.replace(second=2)+timedelta(minutes=1)
    if start.minute%5==4:
        start = start.replace(second=2)+timedelta(minutes=1)
    p.trace('idle_window',start=start.isoformat())
    sleep(max(0,(start-datetime.now(BJ)).total_seconds()))
    cold(p)
    _, b = sample(p)
    require(0 < b['elapsed_ms']-a['elapsed_ms'] < 135000 and
            b['stopped_calendar']==a['stopped_calendar'] and
            datetime.now(BJ).second<=28 and datetime.now(BJ).minute%5!=4,
            'No stable window')
    when, _ = sync._start_and_reset(p)
    now, s = sample(p)
    require(now and s['last_success']==when.timetuple()[:5] and
            (s['state'],s['failures'],s['spi'],s['stage'])==(0,0,False,17)
            and 0 <= (datetime.now(BJ)-now).total_seconds()<1.8,
            'First full frame or RTC not verified')
    clean(p)
    p.trace('trial_copy',address=hex(ADDRESS),size=len(code))
    for i,w in enumerate(unpack('<60I',code)):
        write_word(p,ADDRESS+4*i,w)
    verify = b''.join(pack('<I',word(p,ADDRESS+i)) for i in range(0,len(code),4))
    require(verify==code,'RAM verify failed, callback unchanged')
    p.trace('trial_verified',sha256=sha256(verify).hexdigest())
    clean(p)
    current = rtc.calendar(p)
    require(current > now and current.minute==when.minute and current.second<47 and
            abs((datetime.now(BJ)-current).total_seconds())<1.7, 'No safe idle margin')
    p.trace('trial_enable',rtc=current.isoformat(),callback=hex(CALLBACK))
    write_word(p,CALLBACK,ADDRESS+1)
    ptr = word(p,CALLBACK)
    require(ptr==ADDRESS+1,'Wait callback readback mismatch')
    p.trace('trial_ready',entry=hex(ptr),first_boundary=(
        when.replace(second=0)+timedelta(minutes=5-when.minute%5)).isoformat())


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU' and
            datetime.now(BJ).date().isoformat()==sync.DAY,'Wrong authorization')
    inputs()
    sync._session(exchange,info,LOG,trial)
