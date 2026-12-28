"""One C1-0266 A1.4 update. Page command 11 is handshake only.
Exactly 10 then 9. No CLI, automatic retry, option or protection writes.
"""
from datetime import datetime, timedelta
from struct import pack
from time import monotonic, sleep
from . import c1_time as rtc, c1_periodic_flash as prev, c1_minute_archive as archive
from . import c1_periodic_sync_1219 as session
from .c1_commission import (ROOT, DHCSR, AIRCR, HALT, REGS, RAM, CMD, BUF, digest, require)
from .cw32_session import AHBEN, SDKCFR

DAY = '2026-12-19'
PERMIT = '268c2265-pages-10-9-once-20261219'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'.jsonl')
ELF = '268c2265f5507fe64804ac1664e6f7b87a7d8d80a438faa0179c94faef6b34a5'
WRITER = '5cc1fe0c44986b09f12da5c60ab88a945c3bc0eb5ad1a945f402a58c0a76556f'
FINAL = '49a055e9a4d456877db96d2355c2368bf741fe57474f54930971d5f292bfae85'
LVD = 0x400000d0


def sources():
    folder = archive.DIRECTORY
    elf = (folder/'c1-minute.elf').read_bytes()
    writer = (folder/'page.bin').read_bytes()
    require(digest(elf)==ELF and len(writer)==276 and digest(writer)==WRITER,
            'Unreviewed ELF or writer')
    old,new = archive.images(elf)
    require(digest(old)==prev.FINAL and digest(new)==FINAL and
            old[:4608]==new[:4608] and old[5632:]==new[5632:] and
            (folder/'previous-9-10.bin').read_bytes()==old[4608:5632],
            'Page plan or rollback mismatch')
    return old,new,writer


class MinuteUpdate(prev.PeriodicUpdate):
    files = staticmethod(sources)
    previous, elf, writer, final = prev.FINAL, ELF, WRITER, FINAL
    pages, final_page, clock_day = 11,9,DAY
    image_size = previous_size = 10768
    plan = (10,9)

    def idle(self):
        super().idle()
        require(self.profile['state']==4 and self.profile['since_ms']==1315324 and
                self.profile['last_success']==(2026,12,19,21,23) and
                self.profile['pending']==(2026,12,19,21,45) and
                self.words(0xe000e100,0,256)==(0x40,4) and
                self.words(RAM+204,8,264,272)==(0x20000201,5,4),
                'Not the observed paused clock')

    def comparator(self, enable):
        # UM 22.7.1. VDD, 2.6 V nominal, no reset or IRQ. CR1 remains zero.
        value = 0x121 if enable else 0
        self.select(LVD)
        self.p._request(pack('<BBBBI',5,0,1,0x0d,value))
        self.p._status()
        require(self.words(LVD,0,4)==(value,0),'LVD readback')
        self.trace('lvd',cr0=hex(value))

    def power_check(self, phase, n):
        self.select(LVD+8)
        for i in range(n):
            sr = self.p._read_reg(rtc._AP_DRW_R)
            if sr:
                self.trace('power_stop',phase=phase,index=i,status=hex(sr))
                raise rtc.TransferError('Low or unexpected VDD indication')
        self.p._status()
        require(self.words(LVD,0,4)==(0x121,0) and not rtc.word(self.p,rtc.SYS+56)&4,
                'Screen or comparator changed')
        self.trace('vdd_check',phase=phase,count=n,low=0)

    def run_page(self,page,data):
        require(page in (11,10,9) and self.pages==11 and self.final_page==9
                and page+1==self.last,'Only handshake, 10, 9 once')
        if page==11:
            require(data is None,'Handshake only')
        else:
            require(data==self.expected[512*page:512*(page+1)],'Page mismatch')
            self.power_check('before_'+str(page),16)
        super().run_page(page,data)
        if page!=11:
            self.power_check('after_'+str(page),8)

    def prior_context(self, pc, special):
        return special == 0 and pc < self.previous_size

    def execute(self):
        old, self.expected, writer = self.files()
        require(self.plan in ((10,9),(1,)) and self.plan==tuple(range(self.pages-1,self.final_page-1,-1)),
                'Unreviewed page sequence')
        lo, hi = self.final_page*512, self.pages*512
        self.trace('files',previous=self.previous,elf=self.elf,writer=self.writer,
                   expected=self.final,plan=list(self.plan))
        self.ready()  # Identity, continuous uptime, entire 64 KiB, Beijing RTC.
        self.idle()
        require(self.words(LVD,0,4,8)==(0,0,0),'Detector in use')
        try:
            self.comparator(True)
            sleep(0.05)
            self.power_check('isolated',128)
            self.idle()
            require(not self.word(DHCSR)&0x20a000f,'Reset or debug state')
            self.debug(DHCSR,HALT)
            self.wait()
            self.owned = True
            self.trace('halted')
            self.idle()
            self.clock.first_sample(self.p.read_region(AHBEN,4))
            self.locked()
            require(self.word(SDKCFR)==0x7f,'Unexpected SDK configuration')
            for base in (*range(lo//1024*1024,hi,1024),64512):
                require(self.p.read_region(base,1024)==old[base:base+1024],
                        'Program page or last page changed')
            self.saved = {r:self.reg(r) for r in REGS}
            require(self.saved[16]&0x010001ff==0x01000000 and
                    self.prior_context(self.saved[15],self.saved[20]),'Not privileged thread mode')
            self.trace('prior_match',pc=hex(self.saved[15]),level=0,old_pages=digest(old[lo:hi]))
            self.ram_copy = {a:self.block(a,n) for a,n in ((RAM,276),(CMD,20),(BUF,512))}
            self.block(RAM,276,writer)
            self.reg(20,1)
            self.reg(16,0x01000000)
            self.run_page(self.pages,None)
            self.trace('handshake_verified')
            for page in self.plan:
                self.run_page(page,self.expected[page*512:page*512+512])
            self.halted()
            self.locked()
            require(self.last==self.final_page and self.word(SDKCFR)==0x7f,'Incomplete or changed SDK')
            full = bytearray()
            for addr in range(0,65536,1024):
                chunk = self.p.read_region(addr,1024)
                require(chunk==self.expected[addr:addr+1024],f'Verification failed at {addr}')
                full.extend(chunk)
                if len(full)%16384==0:
                    self.trace('readback',size=len(full))
            require(digest(full)==self.final and full[:lo]==old[:lo] and
                    full[hi:]==old[hi:],'Unexpected change')
            self.trace('image_verified',sha256=self.final,unchanged_outside_pages=65536-(hi-lo))
            self.halted()
            self.locked()
            self.clock.restore()
            self.reg(15,self.park_address)
            require(self.reg(20)==1,'Not masked in SRAM')
        except Exception:
            if self.started:
                self.trace('abort_no_retry',last_complete=self.last)
            elif self.owned:
                self.restore_unwritten()
            raise
        finally:
            self.comparator(False)
        self.release_core()  # One RTC correction only if necessary, after relocking.
        require(self.last==self.final_page and not self.clock.restore_needed and not self.owned,
                'Release not confirmed')
        self.trace('sysresetreq_submit')
        self.debug(AIRCR,0x05fa0004)
        self.post_reset()

    def post_reset(self):
        sleep(0.8)
        state = self.word(DHCSR)
        self.trace('after_reset',dhcsr=hex(state))
        require(state&0x2000000 and not state&0xa000f,'Reset unconfirmed')
        sleep(5)
        self.observe()

    def observe(self):
        rtc.config(self.p)
        end = None
        until = monotonic()+150
        while monotonic()<until:
            require(not self.word(DHCSR)&0x20a000f,'Discontinuous startup')
            now,s = rtc.sample(self.p,display_fix='24ec12e3')
            require(abs((datetime.now(rtc.BJ)-now).total_seconds())<1.8
                    and s['diag'] in (3,5),'Clock changed')
            if end is None:
                end = now.replace(second=0)+timedelta(minutes=2,seconds=12)
            if now>=end or s['failures']:
                self.trace('observation_end',rtc=now.isoformat(),frame=s['last_success'],
                           failures=s['failures'],stage=s['stage'])
                return
            sleep(2 if s['spi'] or now.second<=8 else min(20,60-now.second))
        raise rtc.TransferError('Observation deadline')


def once(exchange,info,permit):
    prior = ROOT/'docs/SWD-C1-24ec12e3-watch-20261219-215236.jsonl'
    require(permit==PERMIT and datetime.now(rtc.BJ).date().isoformat()==DAY
            and info['product']=='CMSIS-DAP_LU'
            and digest(prior.read_bytes())=='473231120f07d6f23c42c78535ab648563624fb05b95faba035777ac02c19baa',
            'Wrong operation or evidence')
    sources()
    session._session(exchange,info,LOG,lambda p:MinuteUpdate(p).execute())
