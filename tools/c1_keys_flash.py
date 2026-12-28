"""C1 A1.4, one specific d327f95e -> 4fa40001 update. No CLI."""
from struct import unpack_from
from . import c1_display_flash as display, c1_time as rtc
from .c1_commission import ROOT, RAM, DHCSR, digest, require

ELF = '4fa40001a3f3cd226db33259f958837468a6446ce6690dd2ba4c44b7f6b00288'
WRITER = 'e6cae21e373b3b4e1e0572fe5620b30638253e2c12aa53aea5e99551eebb2695'
FINAL = '13c342948ab76bb85779f0af6018db4c4c8a24e0e42523d2fcd171db109bb08c'
PERMIT = '4fa40001-pages-19-to-0-once'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-15.jsonl')


def sources():
    _, old, _ = display.sources()
    folder = ROOT/'build/cw32/commission/4fa40001'
    elf = (folder/'c1-keys.elf').read_bytes()
    writer = (folder/'page.bin').read_bytes()
    require(digest(elf)==ELF and len(writer)==276 and digest(writer)==WRITER, 'Build mismatch')
    load = elf[0x1000:0x3600]+elf[0x4000:0x4008]
    require(len(load)==9736 and unpack_from('<II',load)==(0x20001000,0x13f1),'Load mismatch')
    new = load+old[9736:]
    require(digest(new)==FINAL and len(new)==65536 and old[9736:]==new[9736:],'Tail mismatch')
    return old,new,writer


class KeyUpdate(display.DisplayUpdate):
    files = staticmethod(sources)
    previous, elf, writer, final = display.FINAL, ELF, WRITER, FINAL
    pages, image_size, previous_size = 20,9736,7572
    verify_limit = 10240
    stop_address, park_address = RAM+256,RAM+258
    revised = True

    def diagnostics(self):
        status = self.word(DHCSR)
        require(not status & 0x20a000f,'Unexpected reset or debug state')
        start = dict(dhcsr=hex(status),diagnostic=rtc.word(self.p,RAM+8),
                     first=rtc.word(self.p,RAM+0xb8),last=rtc.word(self.p,RAM+0xb4))
        self.trace('startup',**start)
        require(start['diagnostic']==3 and start['last']==0,'RTC/application not ready')
        rtc.config(self.p)
        require(rtc.word(self.p,0x40004030)&32,'GPIOB gated')
        keys = {name:rtc.word(self.p,0x48000100+off)&12 for name,off in
                [('dir',0),('pull',16),('analog',28),('rise',36),('fall',40),('released',80)]}
        self.trace('buttons',**keys)
        require(keys==dict(dir=12,pull=12,analog=0,rise=12,fall=12,released=12),'Key state')
        rtc.calibrate(self.p,display_fix='4fa40001')


def session(exchange,info,operation):
    display._once(exchange,info,operation,KeyUpdate,LOG,PERMIT)
