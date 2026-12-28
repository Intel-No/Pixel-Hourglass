"""Single, hash-pinned update of the first bench build, C1 A1.4.
No CLI, no restore path or automatic retry. See docs/C1-DISPLAY-FIX.md.
"""
from datetime import datetime
from struct import pack, unpack_from
from time import sleep, monotonic
import json

from . import c1_commission as first, c1_time as rtc
from .c1_commission import (ROOT, DHCSR, DEBUG, DEMCR, HALT, RUN, AIRCR,
                           REGS, CMD, BUF, RAM, STOP, PARK, digest, require)
from .cw32_memap import _Port
from .cw32_session import AHBEN, SDKCFR
from .swd_id import active_port

ELF = 'd327f95e3bed835f9c15642e1edbdffbcfae7de0e703d8e93be63402caed22e7'
WRITER = 'b311829bad90313951c332298487af18f42d831ac6999f7326c4c53e7d802d49'
FINAL = 'ef3f880a2eede5c63359726d958bfb2837f8f1743818e918c540b0992785567f'
PERMIT = 'd327f95e-pages-14-to-0-once'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-2026-12-15.jsonl')


def sources():
    _, old, first_writer = first.sources()
    directory = ROOT/'build/cw32/commission/d327f95e'
    elf = (directory/'c1-display-fix.elf').read_bytes()
    require(digest(elf) == ELF, 'Unreviewed build')
    # Verified PT_LOAD physical addresses 0, 0x1d8c. Keep 108 bytes and all
    # pages from 15 onward exactly as they were after first commissioning.
    load = elf[0x1000:0x2d8c]+elf[0x3000:0x3008]
    require(len(load)==7572 and unpack_from('<II',load)==(0x20001000,0x11b5), 'ELF layout')
    expected = load+old[7572:]
    require(digest(expected)==FINAL and expected[7572:]==old[7572:], 'Image/tail mismatch')
    loader = (directory/'page.bin').read_bytes()
    require(len(loader)==276 and digest(loader)==WRITER and
            [(i,a,b) for i,(a,b) in enumerate(zip(first_writer,loader)) if a!=b]
            == [(14,16,15),(60,16,15)], 'Loader limit mismatch')
    return old,expected,loader


class DisplayUpdate(first.Commission):
    files = staticmethod(sources)
    previous, elf, writer, final = first.FINAL, ELF, WRITER, FINAL
    pages, image_size, previous_size = 15,7572,8076
    revised = False
    stop_address = STOP

    def __init__(self,port):
        super().__init__(port)
        self.last = self.pages + 1  # top command can only handshake

    def ready(self):
        rtc.match(self.p,revised=self.revised)
        rtc.config(self.p)
        until = monotonic()+24
        while True:
            at, state = rtc.sample(self.p,display_fix=self.revised)
            require(state['diag']==3 and not state['fault'] and state['state']<3,
                    'Existing application fault')
            if (rtc.healthy(state) and 5<=at.second<=52
                    and state['last_success']==at.timetuple()[:5]):
                break
            require(monotonic()<until,'No idle display interval')
            sleep(2)
        first.inspect(self.p)

    def idle(self):
        require(self.word(DEBUG) == 0x7e7 and self.word(DEMCR) == 0
                and self.word(0xe000ed08) == 0, 'Unexpected debug state or mapping')
        require(self.word(0x40004034) == 0x102 and self.word(0x40004038) == 0
                and self.word(AHBEN) == 0x30 and self.word(0x4800001c) & 0x7e == 0x7e,
                'Board not idle')
        require(self.word(0x40004000) == 0 and self.word(0x40004004) & 16 and
                self.word(0x40004024) & 0x40000 and not self.word(0x40004008) & 128
                and self.word(0x40004404) & 0x8f == 0x8b and not self.word(0x40004408) & 0x700
                and self.word(0x40004440) == 0x3fff, 'Retained RTC/clock condition failed')

    def run_page(self, page, data):
        require(0 <= page <= self.pages and page+1 == self.last, 'Sequence violation')
        self.halted()
        if page < self.pages:
            self.block(BUF, 512, data)
        cmd = pack('<III', page, 0xffffffff ^ page, 0x5c)
        if page == self.pages:
            cmd += pack('<II', self.pages+1, 0)
        self.block(CMD, len(cmd), cmd)
        require(self.block(CMD, 20)[:16] == cmd[:12]+pack('<I',page+1), 'Command mismatch')
        self.reg(15, RAM)
        require(self.reg(20) == 1, 'Interrupts not masked')
        if page < self.pages:
            self.trace('page_submit', page=page, sha256=digest(data))
            self.started = True
        self.debug(DHCSR, RUN)
        self.wait()
        address = self.reg(15)
        words = unpack_from('<5I', self.block(CMD, 20))
        self.trace('writer_stop', page=page, pc=hex(address), result=words[4])
        self.locked()
        require(address in (self.stop_address,self.park_address) and words == (page, 0xffffffff ^ page, 0, page, 0xa5),
                'RAM routine failed')
        if page < self.pages:
            require(self.block(page*512,512) == data, f'Page {page} verify failed')
            self.trace('page_verified', page=page, locked=True)
        self.last = page

    def execute(self):
        original, expected, loader = self.files()
        end = self.image_size
        limit = self.pages*512
        require((self.elf,self.pages,end,self.verify_limit) in
                ((ELF,15,7572,8192),('4fa40001a3f3cd226db33259f958837468a6446ce6690dd2ba4c44b7f6b00288',20,9736,10240),
                 ('24a4db5ea5ec140429e56e37b6d85cf1fdc21212dd160a3526af9fe11058a439',20,9916,10240),
                 ('7870ab48187c8364296318d6b14e69b682ec688c01a6648ae14c91abaef139c1',21,10500,11264),
                 ('f5a8c0e7240b8bea6eb2d2a49e075a457b0b7e3788866e3f1f27c3f578fb170c',22,10796,11264),
                 ('fa27056f9e95a79c2708875dc3102a54f86545c35b129749328ff0a68d2d0721',21,10732,11264),
                 ('24ec12e3d8a51812b1bed82e612f609eb92fc277ac4133b7aade50d93ec71f5b',22,10768,11264))
                and digest(expected)==self.final and digest(original)==self.previous
                and digest(loader)==self.writer and expected[end:]==original[end:], 'Unexpected plan')
        self.trace('files', previous=self.previous, elf=self.elf, writer=self.writer, expected=self.final)
        self.ready()
        self.idle()
        require(not self.word(DHCSR) & 0xa000f, 'Target already under debug or locked up')
        self.debug(DHCSR, HALT)
        self.wait()
        self.owned = True
        self.trace('halted')
        try:
            self.idle()
            self.clock.first_sample(self.p.read_region(AHBEN, 4))
            self.locked()
            require(self.word(SDKCFR) == 0x7f, 'Unexpected SDK configuration')
            before = b''.join(self.p.read_region(i,1024) for i in range(0,self.verify_limit,1024))
            require(before == original[:self.verify_limit], 'Live source pages differ from prior image')
            require(self.p.read_region(64512,1024) == original[-1024:], 'Last page changed')
            self.trace('prior_match', bytes_checked=self.verify_limit+1024, level=0,
                       tail=digest(before[end:limit]))
            self.saved = {i: self.reg(i) for i in REGS}
            self.trace('context', pc=hex(self.saved[15]), xpsr=hex(self.saved[16]),
                       special=hex(self.saved[20]))
            require(self.saved[16] & 0x010001ff == 0x01000000 and
                    self.saved[20] in (0, 1) and self.saved[15] < self.previous_size,
                    'Expected previous image in privileged thread mode')
            self.ram_copy = {a:self.block(a,n) for a,n in ((RAM,276),(CMD,20),(BUF,512))}
            self.block(RAM, 276, loader)
            self.reg(20, 1)
            self.reg(16, 0x01000000)
            self.run_page(self.pages, None)  # SRAM handshake, no Flash mode or data writes
            self.trace('handshake_verified')
            for i in range(self.pages-1, -1, -1):
                self.run_page(i, expected[512*i:512*(i+1)])
            self.halted()
            self.locked()
            require(self.word(SDKCFR) == 0x7f, 'SDK configuration changed')
            after = bytearray()
            for offset in range(0, 65536, 1024):
                chunk = self.p.read_region(offset, 1024)
                require(chunk == expected[offset:offset+1024], f'Flash mismatch at block {offset}')
                after.extend(chunk)
                if len(after) % 16384 == 0:
                    self.trace('readback', size=len(after))
            require(digest(after) == self.final and after[end:] == original[end:],
                    'Overall verify failed')
            self.trace('image_verified', sha256=digest(after), tail=digest(after[end:limit]),
                       prior_from=end, unchanged_bytes=65536-end)
            self.halted()
            self.locked()
            self.clock.restore()
            self.reg(15, self.park_address)
            require(self.reg(20) == 1, 'Not masked at reset')
            self.release_core()
            self.trace('sysresetreq_submit')
            self.debug(AIRCR, 0x05fa0004)
            sleep(0.7)
            status = self.word(DHCSR)
            self.trace('after_reset', dhcsr=hex(status))
            require(status & 0x2000000 and not status & 0xa000f, 'Reset or run unconfirmed')
            sleep(8)
            self.diagnostics()
        finally:
            if not self.started and self.owned:
                self.restore_unwritten()
            elif self.started and self.owned:
                self.trace('abort_no_retry', last_complete=self.last, halt_and_clock_unconfirmed=True)

    def diagnostics(self):
        status = self.word(DHCSR)
        require(not status & 0x20a000f, 'Unexpected reset or debug state')
        self.trace('startup',dhcsr=hex(status),diagnostic=rtc.word(self.p,RAM+8),
                   first=rtc.word(self.p,RAM+0x84),last=rtc.word(self.p,RAM+0x80))
        require(rtc.word(self.p,RAM+8)==3 and rtc.word(self.p,RAM+0x80)==0,
                'New image did not enter RUNNING')
        rtc.config(self.p)
        rtc.calibrate(self.p,display_fix=True)


def session(exchange,info,operation):
    require(operation==PERMIT,'Wrong display session')
    _once(exchange,info,operation,DisplayUpdate,LOG,PERMIT)


def _once(exchange,info,operation,update,log,permit):
    require(operation==permit and info['product']=='CMSIS-DAP_LU','Probe or operation mismatch')
    day = '2026-12-16' if permit in ('24a4db5e-pages-19-to-0-once','7870ab48-pages-20-to-0-once') else '2026-12-15'
    if permit=='f5a8c0e7-pages-21-to-0-once':
        day='2026-12-17'
    if permit in ('fa27056f-pages-20-to-0-once', '24ec12e3-pages-21-to-0-once'):
        day='2026-12-18'
    require(datetime.now(rtc.BJ).date().isoformat()==day,'Expired')
    update.files()
    with log.open('x',encoding='utf8') as stream:
        def trace(event,**kw):
            row = dict(beijing=datetime.now(rtc.BJ).isoformat(),event=event,**kw)
            stream.write(json.dumps(row)+'\n')
            stream.flush()
            if event not in ('display','page_submit','writer_stop'):
                print(event,kw,flush=True)
        trace('probe',info=info,requested_hz=100000,retries=0)
        try:
            started = monotonic()
            with active_port(exchange) as identity:
                trace('dp_id',value=hex(identity))
                port = _Port(exchange,trace)
                try:
                    port.begin()
                    job = update(port)
                    job.probe_started = started
                    job.execute()
                finally:
                    port.release()
        except Exception as error:
            trace('stopped',error=str(error))
            raise
        trace('disconnected')
