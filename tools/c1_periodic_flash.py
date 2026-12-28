"""One authorized C1 A1.4 periodic screen recovery upgrade. No CLI."""
from datetime import datetime, timedelta
from struct import pack, unpack_from
from time import monotonic, sleep
from . import c1_display_flash as display, c1_time as rtc, c1_five_flash as prior
from .c1_commission import ROOT, RAM, DHCSR, DEBUG, DEMCR, inspect, digest, require

ELF = '24ec12e3d8a51812b1bed82e612f609eb92fc277ac4133b7aade50d93ec71f5b'
WRITER = '65186cb4c6dc1160a261b9bfbdd769c506ee0fb5278158702bf8dba00fa4926b'
FINAL = 'd66ca292e4d34fc994feb9ff7abaadda8ed34ce4d182535f0f63ffba4746b0a2'
LOAD = '8475e146bfcd3eb72926602d107ddc6e4dc2e28aa27e82d9575d1d17cbe4bbbe'
TAIL = '9c69a61784d503632235f55388f709d05b1e035d65a460059fc9c4984c770d93'
PERMIT = '24ec12e3-pages-21-to-0-once'
DAY = '2026-12-18'
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-'+DAY+'.jsonl')


def sources():
    _, old, prev_writer = prior.sources()
    folder = ROOT/'build/cw32/commission/24ec12e3'
    elf = (folder/'c1-periodic.elf').read_bytes()
    writer = (folder/'page.bin').read_bytes()
    require(digest(elf) == ELF and len(writer) == 276 and digest(writer) == WRITER
            and [(i, a, b) for i, (a, b) in enumerate(zip(prev_writer, writer)) if a != b]
            == [(14, 21, 22), (60, 21, 22)], 'Build or page limit mismatch')
    load = elf[0x1000:0x3a08]+elf[0x4000:0x4008]
    require(len(load) == 10768 and unpack_from('<II', load) == (0x20001000, 0x158d)
            and digest(load) == LOAD, 'Load mismatch')
    new = load+old[len(load):]
    require(len(new) == 65536 and digest(new) == FINAL and digest(new[10768:11264]) == TAIL
            and new[10768:] == old[10768:], 'Image or tail mismatch')
    return old, new, writer


class PeriodicUpdate(display.DisplayUpdate):
    isolated_stage = 6
    clock_day = DAY
    files = staticmethod(sources)
    previous, elf, writer, final = prior.FINAL, ELF, WRITER, FINAL
    pages, image_size, previous_size = 22, 10768, 10732
    verify_limit = 11264
    stop_address, park_address = RAM+256, RAM+258
    words = prior.FiveUpdate.words
    elapsed = prior.FiveUpdate.elapsed

    def prior_sample(self):
        return rtc.sample(self.p, display_fix='fa27056f')

    def ready(self):
        inspect(self.p)
        start = monotonic()
        first = self.elapsed()
        rtc.config(self.p)
        old = self.files()[0]
        for address in range(0, 65536, 1024):
            require(self.p.read_region(address, 1024) == old[address:address+1024],
                    f'Prior image differs at block {address}')
            if (address+1024) % 16384 == 0:
                ms = self.elapsed()
                require(abs(ms-first-(monotonic()-start)*1000) < 4700, 'Uptime discontinuity')
        self.trace('prior_complete', sha256=digest(old), full_bytes=len(old))
        require(ms > first, 'Counter stopped')
        deadline = monotonic()+65
        while True:
            now, s = self.prior_sample()
            require(s['diag'] in (3, 5) and abs((datetime.now(rtc.BJ)-now).total_seconds()) < 2,
                    'Prior clock changed')
            if (s['state'] in (0, 3, 4) and not s['reset_phase'] and
                    not s['spi'] and s['tick'] == 4000 and 5 <= now.second <= 50):
                self.profile = s
                break
            require(monotonic() < deadline, 'No idle interval')
            sleep(2)

    def idle(self):
        require(self.word(DEBUG) == 0x7e7 and not self.word(DEMCR)
                and not self.word(0xe000ed08), 'Debug or mapping changed')
        require(self.words(rtc.SYS, 0, 4, 8, 36, 48, 52, 56, 76)
                == (0, 0x11, 0xc00, 0x1c0a24, 0x30, 0x102, 0, 0x201),
                'Clock or reset changed')
        require(self.words(rtc.RTC, 4, 8, 48, 64) == (0x8b, 0, 64, 0x3fff), 'RTC changed')
        require(self.words(RAM, 12, 20, 44, 48, 52, 180, 188) == (4000, 0, 0, 0, 0, 0, 0)
                and not rtc.word(self.p, RAM+204+280) & 255, 'Pending work')
        require(self.words(0x48000100, 28, 36, 40) == (0x73, 12, 12)
                and rtc.word(self.p, 0x48000150) & 12 == 12, 'Input change')
        s = rtc.decode_scheduler(rtc.block(self.p, RAM+0x4c, 12))
        require(all(v == self.profile[k] for k,v in s.items()), 'Display changed')
        if not s['state']:
            require(self.profile['diag'] == 3 and self.profile['stage'] == 17
                    and self.words(0x48000000, 28) == (0x1ff,), 'Panel not asleep')
        else:
            require(s['state'] in (3, 4) and s['fault'] == 2 and self.profile['stage'] == self.isolated_stage
                    and self.words(0x48000000, 0, 28) == (0x183, 0x181)
                    and rtc.word(self.p, 0x48000050) & 12 == 8, 'Panel not isolated')
        if self.owned:
            require(self.reg(15) in (0x250, 0x252, 0x254, 0x280, 0x282, 0x284, 0x286,
                                     0x288, 0x292, 0x294) and self.reg(20) == 0, 'Not idle')
        else:
            self.elapsed()

    def release_core(self):
        super().release_core()
        if not self.started:
            return
        require(self.last == self.final_page and not self.clock.restore_needed and
                not self.word(DHCSR) & 0x20a000f, 'Unexpected state before RTC check')
        rtc.config(self.p)
        t = rtc.calendar(self.p)
        delta = (datetime.now(rtc.BJ)-t).total_seconds()
        self.trace('retained_clock', rtc=t.isoformat(), host_minus_rtc=round(delta, 3))
        if abs(delta) < 1.6:
            self.trace('calibration_not_needed')
            return
        # Running calendar only. Apply the same limited access window as
        # c1_time.calibrate while in the SRAM park loop before the single reset.
        require(t.date().isoformat() == self.clock_day and 0 < delta < 180, 'Unexpected clock change')
        def send(seq):
            req = bytearray((5, 0, 2*len(seq)))
            for offset, value in seq:
                require(offset in (0, 8, 20, 24), 'RTC address out of scope')
                req.extend(pack('<BIBI', rtc._AP_TAR_W, rtc.RTC+offset, 0x0d, value))
            self.p._request(bytes(req), 2*len(seq))
            self.p._status()
        when = datetime.now(rtc.BJ).replace(microsecond=0)+timedelta(seconds=2)
        require(when.date().isoformat() == self.clock_day, 'Expired')
        date, time = rtc.packed(when)
        sleep(max(0, (when-datetime.now(rtc.BJ)).total_seconds()-0.16))
        require(self.words(rtc.RTC, 4, 8) == (0x8b, 0), 'RTC busy')
        start = monotonic()
        try:
            send(((0, 0xca), (0, 0x53), (8, 1)))
            while True:
                gate = rtc.word(self.p, rtc.RTC+8)
                require(gate in (1,3) and monotonic()-start < 0.55, 'RTC access window')
                if gate == 3:
                    break
            sleep(max(0, (when-datetime.now(rtc.BJ)).total_seconds()))
            require(abs((when-datetime.now(rtc.BJ)).total_seconds()) < 0.4
                    and monotonic()-start < 0.65, 'RTC time limit')
            self.trace('clock_submit', target=when.isoformat())
            send(((20, date), (24, time)))
        finally:
            send(((8, 0), (0, 0xca), (0, 0x55)))
        self.trace('rtc_lock_sent')
        sleep(0.25)
        rtc.config(self.p)
        first = rtc.calendar(self.p)
        require(first >= when and abs((datetime.now(rtc.BJ)-first).total_seconds()) < 1.6,
                'Calendar readback mismatch')
        self.trace('clock_set_once', readback=first.isoformat())

    def diagnostics(self):
        require(not self.word(DHCSR) & 0x20a000f, 'Unexpected reset or debug state')
        rtc.config(self.p)
        for _ in range(4):
            now, s = rtc.sample(self.p, display_fix='24ec12e3')
            delta = (datetime.now(rtc.BJ)-now).total_seconds()
            self.trace('normal_clock', rtc=now.isoformat(), host_minus_rtc=round(delta, 3),
                       frame=s['last_success'], phase=s['state'], failures=s['failures'],
                       stage=s['stage'], mode=s['mode'], attempts=s['attempts'])
            require(abs(delta) < 1.6 and s['diag'] in (3, 5), 'Clock verification failed')
            if not s['spi'] and s['state'] in (0, 3, 4) and _ > 0:
                return
            sleep(2)


def session(exchange, info, operation):
    display._once(exchange, info, operation, PeriodicUpdate, LOG, PERMIT)
