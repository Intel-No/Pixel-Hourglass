"""Single C1 A1.4 update from the observed 4fa40001 cold-stop. No CLI."""
from struct import unpack_from
from time import monotonic, sleep
from . import c1_display_flash as display, c1_keys_flash as prior, c1_time as rtc
from .c1_commission import ROOT, RAM, DHCSR, DEBUG, DEMCR, digest, require, inspect

ELF = '24a4db5ea5ec140429e56e37b6d85cf1fdc21212dd160a3526af9fe11058a439'
FINAL = '126aca4e7bc6553d52d89974a98eef567ee4ec0e96f9c46c73fdaac76229f434'
PERMIT = '24a4db5e-pages-19-to-0-once'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-16.jsonl')


def sources():
    _, old, writer = prior.sources()
    folder = ROOT/'build/cw32/commission/24a4db5e'
    elf = (folder/'c1-cold.elf').read_bytes()
    require(digest(elf)==ELF and writer==(folder/'page.bin').read_bytes(), 'Build mismatch')
    load = elf[0x1000:0x36b4]+elf[0x4000:0x4008]
    require(len(load)==9916 and unpack_from('<II',load)==(0x20001000,0x147d),'Load mismatch')
    new = load+old[9916:]
    require(digest(new)==FINAL and len(new)==65536 and old[9916:]==new[9916:], 'Tail mismatch')
    return old,new,writer


class ColdUpdate(display.DisplayUpdate):
    files = staticmethod(sources)
    previous, elf, writer, final = prior.FINAL, ELF, prior.WRITER, FINAL
    pages, image_size, previous_size = 20,9916,9736
    verify_limit = 10240
    stop_address, park_address = RAM+256,RAM+258

    def ready(self):
        inspect(self.p)
        require(self.word(0xe000ed08)==0, 'Not booted from main')
        sig = digest(b''.join(self.p.read_region(i,1024) for i in range(0,8192,1024)))
        require(sig=='de350ca4491b2bd1c4f06d3633ef0d4dc41df6f29604f79f17bf59fa15e6dd13',
                'Prior firmware mismatch')
        self.trace('matched_cold_stop',flash8192=sig)

    def idle(self):
        # No retained RTC. Accept only the captured stopped image and clocks.
        require(self.word(DEBUG)==0x7e7 and self.word(DEMCR)==0 and
                self.word(0xe000ed08)==0, 'Debug or mapping changed')
        def at(base, offsets):
            return tuple(rtc.word(self.p,base+o) for o in offsets)
        require(at(rtc.SYS,(0,4,8,36,48,52,56,76))==(0,1,0xc00,0xa22,0x30,0x102,0,1),
                'Clock or reset state changed')
        require(at(rtc.RTC,(4,8,20,24,48,64))==(0,0,0x1000,0x120000,0,0x3fff),
                'Calendar changed')
        require(at(0x48000000,(28,))==(0x1ff,) and at(0x48000100,(28,36,40))==(0x7f,0,0),
                'GPIO state changed')
        require(at(RAM,(8,16,44,180,184,188))==(2,2000,0,2,2,0), 'Wrong stop')
        if self.owned:
            require(self.reg(15) in (0xcc,0xce) and self.reg(20)==1, 'Unexpected stop PC/state')

    def diagnostics(self):
        status=self.word(DHCSR)
        require(not status & 0x20a000f, 'Unexpected reset or debug state')
        def read(a):
            return rtc.word(self.p,RAM+a)
        self.trace('startup',dhcsr=hex(status),diagnostic=read(8),
                   first=read(184),last=read(180),lse=hex(rtc.word(self.p,rtc.SYS+36)))
        deadline=monotonic()+35
        while True:
            s=rtc.decode_scheduler(rtc.block(self.p,RAM+0x4c,12))
            flags=read(44)
            self.trace('cold_screen',editor=hex(flags),stage=read(0xcc+84),**s)
            require(read(8)==3 and read(180)==0 and flags in (0x106,0x101)
                    and not s['fault'] and s['state']<3,'Unexpected cold boot')
            if flags==0x101 and s['state']==0 and not rtc.word(self.p,rtc.SYS+56)&4:
                break
            require(monotonic()<deadline,'No stable Year screen')
            sleep(1)
        require(s['last_success']==(2026,12,15,0,0) and read(188)==0,'Unexpected draft')
        require(rtc.word(self.p,rtc.SYS+48)&32,'GPIOB gated')
        keys={k:rtc.word(self.p,0x48000100+a)&12 for k,a in
              [('dir',0),('pull',16),('analog',28),('rise',36),('fall',40),('released',80)]}
        self.trace('buttons',**keys)
        require(keys==dict(dir=12,pull=12,analog=0,rise=12,fall=12,released=12),'Key state')
        self.trace('cold_editor_ready')


def session(exchange,info,operation):
    display._once(exchange,info,operation,ColdUpdate,LOG,PERMIT)
