"""Single upgrade on C1 A1.4 from 7870ab48 with the RTC stopped on 17 Dec. No CLI."""
from struct import unpack_from
from time import sleep, monotonic
from . import c1_display_flash as display, c1_recover_flash as prior, c1_time as rtc
from .c1_commission import ROOT, RAM, DHCSR, DEBUG, DEMCR, digest, require, inspect

ELF = 'f5a8c0e7240b8bea6eb2d2a49e075a457b0b7e3788866e3f1f27c3f578fb170c'
WRITER = '65186cb4c6dc1160a261b9bfbdd769c506ee0fb5278158702bf8dba00fa4926b'
FINAL = '0afb7c8ceb386f081e332362e0b1a1913aaf3cecdedab591aa7ad397e5a79cb2'
PERMIT = 'f5a8c0e7-pages-21-to-0-once'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-17.jsonl')


def sources():
    _,old,prev_writer=prior.sources()
    folder=ROOT/'build/cw32/commission/f5a8c0e7'
    elf=(folder/'c1-resume.elf').read_bytes()
    writer=(folder/'page.bin').read_bytes()
    require(digest(elf)==ELF and len(writer)==276 and digest(writer)==WRITER
            and [(i,a,b) for i,(a,b) in enumerate(zip(prev_writer,writer)) if a!=b]
            ==[(14,21,22),(60,21,22)],'Build or page limit mismatch')
    load=elf[0x1000:0x3a24]+elf[0x4000:0x4008]
    require(len(load)==10796 and unpack_from('<II',load)==(0x20001000,0x15cd),'Load mismatch')
    new=load+old[len(load):]
    require(digest(new)==FINAL and len(new)==65536 and old[10796:]==new[10796:], 'Tail mismatch')
    return old,new,writer


class ResumeUpdate(display.DisplayUpdate):
    files=staticmethod(sources)
    previous,elf,writer,final=prior.FINAL,ELF,WRITER,FINAL
    pages,image_size,previous_size=22,10796,10500
    verify_limit=11264
    stop_address,park_address=RAM+256,RAM+258

    def ready(self):
        inspect(self.p)
        sig=digest(b''.join(self.p.read_region(i,1024) for i in range(0,11264,1024))[:10500])
        require(sig=='3b93fb6b34609291054a31ef112c3458a48157a3e1806a4cd6b449e3889b9116',
                'Prior firmware mismatch')
        self.trace('matched_stopped_clock',load=sig)

    def idle(self):
        require(self.word(DEBUG)==0x7e7 and self.word(DEMCR)==0 and
                self.word(0xe000ed08)==0,'Debug or mapping changed')
        def at(base, offsets):
            return tuple(rtc.word(self.p,base+o) for o in offsets)
        require(at(rtc.SYS,(0,4,8,36,48,52,56,76))==(0,1,0xc00,0xa22,0x30,0x102,0,1),
                'Clock or reset state changed')
        require(at(rtc.RTC,(4,8,20,24,48,64))==(0,0,0x4261217,0x83508,0,0x3fff),
                'Stopped calendar changed')
        require(at(0x48000000,(28,))==(0x1ff,) and at(0x48000100,(28,36,40))==(0x7f,0,0),
                'GPIO state changed')
        require(at(RAM,(8,16,44,180,184,188))==(2,2000,0,2,2,0), 'Wrong stop')
        if self.owned:
            require(self.reg(15) in (0xcc,0xce) and self.reg(20)==1, 'Unexpected stop PC/state')

    def diagnostics(self):
        status=self.word(DHCSR)
        require(not status & 0x20a000f,'Unexpected debug state')
        def read(a):
            return rtc.word(self.p,RAM+a)
        self.trace('startup',diagnostic=read(8),first=read(184),last=read(180),
                   lse=hex(rtc.word(self.p,rtc.SYS+36)))
        deadline=monotonic()+35
        while True:
            s=rtc.decode_scheduler(rtc.block(self.p,RAM+0x4c,12))
            flags=read(44)
            self.trace('cold_screen',editor=hex(flags),stage=read(0xcc+84),failures=read(0xcc+264),
                       failed_stage=read(0xcc+268),**s)
            require(read(8)==3 and read(180)==0 and flags in (0x106,0x101)
                    and not s['fault'] and s['state']<3,'Cold screen or startup incomplete')
            if flags==0x101 and s['state']==0 and not rtc.word(self.p,rtc.SYS+56)&4:
                break
            require(monotonic()<deadline,'No stable year screen')
            sleep(1)
        require(s['last_success']==(2026,12,17,8,35) and read(188)==0 and
                tuple(read(i) for i in range(24,44,4))==s['last_success'],'Unexpected draft')
        require(rtc.word(self.p,rtc.SYS+48)&32,'GPIOB gated')
        keys={k:rtc.word(self.p,0x48000100+a)&12 for k,a in
              [('dir',0),('pull',16),('analog',28),('rise',36),('fall',40),('released',80)]}
        self.trace('buttons',**keys)
        require(keys==dict(dir=12,pull=12,analog=0,rise=12,fall=12,released=12),'Key state')
        self.trace('cold_editor_ready')


def session(exchange,info,operation):
    display._once(exchange,info,operation,ResumeUpdate,LOG,PERMIT)
