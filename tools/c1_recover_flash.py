"""C1 A1.4 only. 24a4db5e stopped before 20:45 transfer. Single-use, no CLI."""
from struct import unpack_from
from time import sleep
from . import c1_display_flash as display, c1_cold_flash as prior, c1_time as rtc
from .c1_cold_save import match
from .c1_commission import ROOT, RAM, DHCSR, DEBUG, DEMCR, digest, require, inspect

ELF = '7870ab48187c8364296318d6b14e69b682ec688c01a6648ae14c91abaef139c1'
WRITER = 'a47ce28fe94c74c96d55fcadb966f0192a52e2810b556f5aa1cc0b95e2b93239'
FINAL = '825c89c59587d961e6cd313fa48d7fa9404b2c9bc0f3e875c942600672da8fe1'
PERMIT = '7870ab48-pages-20-to-0-once'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-16.jsonl')


def sources():
    _,old,prev_writer=prior.sources()
    folder=ROOT/'build/cw32/commission/7870ab48'
    elf=(folder/'c1-recover.elf').read_bytes()
    writer=(folder/'page.bin').read_bytes()
    require(digest(elf)==ELF and len(writer)==276 and digest(writer)==WRITER
            and [(i,a,b) for i,(a,b) in enumerate(zip(prev_writer,writer)) if a!=b]
            ==[(14,20,21),(60,20,21)],'Build or page limit mismatch')
    load=elf[0x1000:0x38fc]+elf[0x4000:0x4008]
    require(len(load)==10500 and unpack_from('<II',load)==(0x20001000,0x14c5),'Load mismatch')
    new=load+old[len(load):]
    require(digest(new)==FINAL and len(new)==65536 and old[10500:]==new[10500:], 'Tail mismatch')
    return old,new,writer


class RecoverUpdate(display.DisplayUpdate):
    files=staticmethod(sources)
    previous,elf,writer,final=prior.FINAL,ELF,WRITER,FINAL
    pages,image_size,previous_size=21,10500,9916
    verify_limit=11264
    stop_address,park_address=RAM+256,RAM+258

    def ready(self):
        inspect(self.p)
        match(self.p)
        rtc.config(self.p)
        t=rtc.calendar(self.p)
        if t.second>38 or t.second<5:
            sleep((6-t.second)%60)
        at,state=rtc.sample(self.p,display_fix='4fa40001')
        require(state['diag']==5 and state['state']==3 and state['fault']==2 and
                state['stage']==6 and state['pending']==(2026,12,16,20,45)
                and state['last_success']==(2026,12,16,20,44) and 4<=at.second<=42,
                'Not captured panel timeout')
        self.trace('matched_panel_stop',clock=at.isoformat())

    def idle(self):
        require(self.word(DEBUG)==0x7e7 and self.word(DEMCR)==0 and
                self.word(0xe000ed08)==0,'Debug or mapping changed')
        def at(base, offsets):
            return tuple(rtc.word(self.p,base+o) for o in offsets)
        require(at(rtc.SYS,(0,4,8,36,48,52,56,76))==(0,0x11,0xc00,0x1c0a24,0x30,0x102,0,0x201),
                'Clock or reset state changed')
        require(at(rtc.RTC,(4,8,48,64))==(0x8b,0,64,0x3fff), 'RTC changed')
        require(at(0x48000000,(0,28))==(0x183,0x181) and
                rtc.word(self.p,0x48000050)&12==8 and rtc.word(self.p,0x48000150)&12==12,
                'Panel not isolated or buttons active')
        require(at(RAM,(8,16,44,188,204+84,204+76))==(5,39108,0,0,6,29108),'Wrong stop')
        if self.owned:
            require(self.reg(15) in (0xcc,0xce) and self.reg(20)==1,'Unexpected stop PC/state')

    def diagnostics(self):
        status=self.word(DHCSR)
        require(not status & 0x20a000f,'Unexpected debug state')
        d=rtc.word(self.p,RAM+8)
        last=rtc.word(self.p,RAM+180)
        self.trace('startup',diagnostic=d,first=rtc.word(self.p,RAM+184),last=last)
        require(d==3 and not last,'Startup incomplete')
        rtc.config(self.p)
        rtc.calibrate(self.p,display_fix='7870ab48')


def session(exchange,info,operation):
    display._once(exchange,info,operation,RecoverUpdate,LOG,PERMIT)
