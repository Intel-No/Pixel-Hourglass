"""One isolated recovery request. No calendar, CPU reset or Flash commands.
The guard can release the masked minute notification after the first DONE.
"""
from datetime import datetime
from hashlib import sha256
from struct import pack
from time import sleep
from . import c1_guard_1220 as guard, c1_time as rtc, c1_periodic_sync_1219 as sync
from .c1_periodic_watch import identify, sample, RAM, APP, PANEL
from .c1_periodic_sync_1219 import words, DHCSR
from .c1_time import require, word, ROOT, BJ, SYS, _AP_TAR_W

PERMIT = '268c2265-precheck-recovery-once-20261220'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
CODE = 'b377264ab9eb289dff1fc8ed9a997c5d1f468cd996c636ab9862eb680e4b211d'


def inputs():
    prior = ROOT/'docs/SWD-C1-268c2265-watch-20261220-145015.jsonl'
    require(sha256(prior.read_bytes()).hexdigest()==
            '8c36a28e461ff0859bf6cc9a6f793a3b68f5f2e0e47712e1581564d9f131ebe5' and
            sha256(guard.LOG.read_bytes()).hexdigest()==
            '266be1e81d54e8ac77c77a4340b5f32ee23507e45aa33c2114faadc622cd2537',
            'Prior observations changed')
    blocks = guard.inputs()
    code = (guard.OUT/'guard-recovery.bin').read_bytes()
    require(len(code)==308 and sha256(code).hexdigest()==CODE, 'Wrong recovery build')
    blocks[guard.STATUS] = code
    return blocks


def stable(p, *, installed=False):
    pair = (guard.WAIT+1,guard.STATUS+1) if installed else (0x1fd,0xb81)
    require((word(p,PANEL+8),word(p,APP+92))==pair and
            words(p,PANEL,0,4,84,264,268,272,276,280)==(0,0x171,6,1,6,0,10208,0) and
            words(p,SYS,48,52,56,76)==(0x30,0x102,0,0x201) and
            words(p,guard.ISER,0,256)==(0x40,4) and
            words(p,RAM,8,12,20,44,48,52,64,68,72,188)==(5,4000,0,0,0,0,0,0,0,0) and
            word(p,APP+100)&0xffff==0x101 and word(p,0x48000150)&12==12 and
            words(p,0x48000000,0,28)==(0x183,0x181) and word(p,0x48000050)&12==8 and
            not word(p,0xe000ed10) and not word(p,DHCSR)&0x20a000f,
            'Paused, isolated display and active RTC required')


def idle(p):
    stamp,s = sample(p,minute_profile=True)
    require(stamp and stamp.date().isoformat()==guard.DAY and
            abs((datetime.now(BJ)-stamp).total_seconds())<1.8 and
            s['state']==3 and s['fault']==2 and s['pending']==(2026,12,20,14,49)
            and not any(s['last_success']) and s['since_ms']==141 and
            s['wait_ms']==208 and s['command']=='0x4' and not s['spi'], 'State changed')
    stable(p)
    return stamp,s['elapsed_ms']


def trial(p):
    blocks = inputs()
    identify(p,minute=True)
    rtc.config(p)
    first,a = idle(p)
    sleep(5)
    stamp,b = idle(p)
    require(4<=(stamp-first).total_seconds()<=8 and b-a in (4000,8000) and a>70208,
            'Clock or uptime discontinuity')
    guard.load_blocks(p,blocks)
    now = rtc.calendar(p)
    if now.second>34:
        sleep(62-now.second)
    stable(p)
    guard.rest(p)
    stable(p)
    now = rtc.calendar(p)
    require(now>stamp and now.second<44 and abs((datetime.now(BJ)-now).total_seconds())<1.8
            and words(p,guard.LVD,0,4,8)==(0,0,0),'No quiet interval')
    guard.set_callbacks(p)
    stable(p,installed=True)
    # Single existing BACK_LONG event and edge notification. The firmware
    # owns its reset sequence, SPI, BUSY timeouts and the normal error exit.
    rtc.select(p,RAM+52)
    p.trace('screen_request',queued=4,edge=1,rtc=now.isoformat())
    p._request(pack('<BBBBIBIBI',5,0,3,0x0d,4,_AP_TAR_W,RAM+48,0x0d,1),3)
    p._status()
    p.trace('request_sent')


def once(exchange,info,permit):
    require(permit==PERMIT and info['product']=='CMSIS-DAP_LU'
            and datetime.now(BJ).date().isoformat()==guard.DAY,'Wrong authorization')
    inputs()
    sync._session(exchange,info,LOG,trial,minute=True)
