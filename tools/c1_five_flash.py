"""C1 A1.4 five-minute bench image. Pinned files, no CLI or auto-connect."""
from datetime import datetime, timedelta
from struct import pack, unpack_from
from time import monotonic, sleep
from . import c1_display_flash as display, c1_time as rtc
from .c1_commission import RAM, DHCSR, DEBUG, DEMCR, inspect
from . import c1_resume_flash as prior
from .c1_commission import ROOT, digest, require

ELF = 'fa27056f9e95a79c2708875dc3102a54f86545c35b129749328ff0a68d2d0721'
WRITER = 'a47ce28fe94c74c96d55fcadb966f0192a52e2810b556f5aa1cc0b95e2b93239'
FINAL = 'ed25eaca4f71dd71cebf44d26d71ca5926de146f79f4d47077289658293fc46a'
LOAD = 'd66d60d8eb5f911954dbdc7c1dc7bb09ab82ad5dcce0f6f75380ec5be6aed290'
TAIL = '765a5196fa05fdec28a3ae3aec5dd9a7eb92985958548a37745169c2dd06496c'


def sources():
    _, old, prev_writer = prior.sources()
    folder = ROOT/'build/cw32/commission/fa27056f'
    elf = (folder/'c1-five.elf').read_bytes()
    writer = (folder/'page.bin').read_bytes()
    require(digest(elf) == ELF and len(writer) == 276 and digest(writer) == WRITER
            and [(i, a, b) for i, (a, b) in enumerate(zip(prev_writer, writer)) if a != b]
            == [(14, 22, 21), (60, 22, 21)], 'Build or page limit mismatch')
    load = elf[0x1000:0x39e4]+elf[0x4000:0x4008]
    require(len(load) == 10732 and unpack_from('<II', load) == (0x20001000, 0x158d)
            and digest(load) == LOAD, 'Load mismatch')
    new = load+old[len(load):]
    require(len(new) == 65536 and digest(new) == FINAL and digest(new[10732:10752]) == TAIL
            and new[10732:] == old[10732:], 'Image or tail mismatch')
    return old, new, writer

PERMIT = 'fa27056f-pages-20-to-0-once'
DAY = '2026-12-18'
PRECHECK = ROOT/'docs'/('SWD-C1-'+PERMIT+'-'+DAY+'.jsonl')
LOG = ROOT/'docs'/('SWD-C1-'+PERMIT+'-write-'+DAY+'.jsonl')


class FiveUpdate(display.DisplayUpdate):
    files = staticmethod(sources)
    previous, elf, writer, final = prior.FINAL, ELF, WRITER, FINAL
    pages, image_size, previous_size = 21, 10732, 10796
    verify_limit = 11264
    stop_address, park_address = RAM+256, RAM+258

    def words(self, base, *offsets):
        return tuple(rtc.word(self.p, base+i) for i in offsets)

    def elapsed(self):
        self.p._configure_size(4, increment=False)
        ms = rtc.word(self.p, RAM+16)
        status = self.word(DHCSR)
        self.trace('continuity', elapsed_ms=ms, dhcsr=hex(status))
        require(not status & 0x20a000f, 'Reset or debug state changed')
        return ms

    def ready(self):
        # inspect checks part number and memory sizes and reads the sticky reset flag.
        inspect(self.p)
        start = monotonic()
        first = self.elapsed()
        old = self.files()[0]
        for address in range(0, 65536, 1024):
            require(self.p.read_region(address, 1024) == old[address:address+1024],
                    f'Prior image differs at block {address}')
            if (address+1024) % 16384 == 0:
                ms = self.elapsed()
                require(abs(ms-first-(monotonic()-start)*1000) < 4700, 'Uptime discontinuity')
        self.trace('prior_complete', sha256=digest(old), full_bytes=len(old))
        require(ms > first, 'Counter stopped')
        self.stopped = self.words(rtc.RTC, 4, 8, 20, 24, 48, 64)
        self.draft = self.words(RAM, 24, 28, 32, 36, 40)
        self.profile = self.words(RAM, 8, 44, 204+84, 204+264)
        self.trace('prior_status', profile=self.profile, draft=self.draft,
                   rtc=[hex(i) for i in self.stopped],
                   scheduler=rtc.decode_scheduler(rtc.block(self.p, RAM+0x4c, 12)))
        require(self.stopped[:2] == (0, 0) and self.stopped[-2:] == (0, 0x3fff),
                'Not the stopped RTC. Preserve live calendar')
        require(self.profile in ((3, 0x101, 17, 0), (5, 0x106, 6, 1)),
                'Unexpected prior startup state')
        # The prior image can wait indefinitely for the display with a
        # stopped calendar. Check progress in THIS connection, independent
        # of that display's success. Keep checking DHCSR through the halt.
        self.trace('attachment', initial_ms=first,
                   connected_ms=round((start-self.probe_started)*1000))
        self.idle()
        baseline = self.elapsed()
        begin = monotonic()
        for _ in range(3):
            sleep(4.2)
            current = self.elapsed()
            require(current > baseline and (current-baseline) % 4000 == 0 and
                    abs(current-baseline-(monotonic()-begin)*1000) < 4400,
                    'Idle tick stopped or reset')
        self.trace('idle_progress', start_ms=baseline, end_ms=current)

    def idle(self):
        require(self.word(DEBUG) == 0x7e7 and not self.word(DEMCR)
                and not self.word(0xe000ed08), 'Debug or mapping changed')
        require(self.words(rtc.SYS, 0, 4, 8, 36, 48, 52, 56, 76)
                == (0, 0x11, 0xc00, 0x1c0a24, 0x30, 0x102, 0, 1), 'Clock or reset changed')
        require(self.words(rtc.RTC, 4, 8, 20, 24, 48, 64) == self.stopped, 'Calendar changed')
        require(self.words(RAM, 8, 44, 204+84, 204+264) == self.profile and
                self.words(RAM, 24, 28, 32, 36, 40) == self.draft and
                self.words(RAM, 12, 20, 48, 52, 180, 188, 204+272) == (4000, 0, 0, 0, 0, 0, 0)
                and not rtc.word(self.p, RAM+204+280) & 255, 'Unexpected work or draft')
        require(self.words(0x48000100, 28, 36, 40) == (0x73, 12, 12)
                and rtc.word(self.p, 0x48000150) & 12 == 12, 'Input change')
        s = rtc.decode_scheduler(rtc.block(self.p, RAM+0x4c, 12))
        if self.profile[0] == 3:
            require(s['state'] == s['fault'] == 0 and s['last_success'] == self.draft
                    and self.words(0x48000000, 28) == (0x1ff,), 'Panel not asleep')
        else:
            require((s['state'], s['fault']) == (3, 2) and s['pending'] == self.draft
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
            return  # unrelated rollback before erase
        # After verified 64 KiB readback, locks restored and the core parked in
        # SRAM with IRQs masked. Set this stopped clock ONCE before SYSRESETREQ
        # so the new application takes the retained-time branch without keys.
        require(self.last == 0 and not self.clock.restore_needed and
                not self.word(DHCSR) & 0x20a000f and
                self.words(rtc.SYS, 4, 8, 36, 48, 52, 56, 76)
                == (0x11, 0xc00, 0x1c0a24, 0x30, 0x102, 0, 1)
                and self.words(rtc.RTC, 4, 8, 20, 24, 48, 64) == self.stopped,
                'Unexpected state before RTC start')
        self.start_clock()

    def start_clock(self):
        # UM 10.3.4-6. Stopped RTC only, LSE already stable. Identical
        # configuration and lock sequence to firmware/c1_bringup.c save_done.
        def send(seq):
            packet = bytearray((5, 0, 2*len(seq)))
            for offset, value in seq:
                require(offset in (0, 4, 8, 20, 24, 48), 'RTC address out of scope')
                packet.extend(pack('<BIBI', rtc._AP_TAR_W, rtc.RTC+offset, 0x0d, value))
            require(len(packet) <= 64, 'RTC packet length')
            self.p._request(bytes(packet), 2*len(seq))
            self.p._status()

        now = datetime.now(rtc.BJ)
        when = now.replace(microsecond=0) + timedelta(seconds=2)
        require(when.date().isoformat() == DAY, 'Expired')
        date, time = rtc.packed(when)
        require(rtc.unpacked(date, time) == when, 'Calendar conversion')
        self.trace('clock_target', target=when.isoformat())
        sleep(max(0, (when-datetime.now(rtc.BJ)).total_seconds()-0.3))
        require(not self.word(DHCSR) & 0x20a000f and
                self.words(rtc.RTC, 4, 8, 48, 64) == (0, 0, 0, 0x3fff), 'RTC changed')
        sleep(max(0, (when-datetime.now(rtc.BJ)).total_seconds()))
        require(abs((datetime.now(rtc.BJ)-when).total_seconds()) < 0.15, 'Missed clock target')
        self.trace('clock_submit', target=when.isoformat())
        try:
            send(((0, 0xca), (0, 0x53), (4, 0x0b), (8, 0)))
            send(((20, date), (24, time), (48, 64), (4, 0x8b)))
        finally:
            send(((0, 0xca), (0, 0x55)))
        self.trace('rtc_lock_sent')
        rtc.config(self.p)
        first = rtc.calendar(self.p)
        require(first >= when and abs((datetime.now(rtc.BJ)-first).total_seconds()) < 1.6,
                'Calendar readback mismatch')
        self.trace('clock_set_once', readback=first.isoformat())

    def diagnostics(self):
        require(not self.word(DHCSR) & 0x20a000f, 'Unexpected reset or debug state')
        rtc.config(self.p)
        last = None
        end = monotonic()+370
        while True:
            require(not self.word(DHCSR) & 0x20a000f, 'Reset while observing')
            now, s = rtc.sample(self.p, display_fix='fa27056f')
            delta = (datetime.now(rtc.BJ)-now).total_seconds()
            self.trace('normal_clock', rtc=now.isoformat(), host_minus_rtc=round(delta, 3),
                       frame=s['last_success'], phase=s['state'], failures=s['failures'],
                       stage=s['stage'], mode=s['mode'], attempts=s['attempts'])
            require(abs(delta) < 1.6 and s['diag'] in (3, 5), 'Clock verification failed')
            if last:
                require(now > last, 'Calendar stopped')
            last = now
            if s['state'] == 4:
                self.trace('screen_stopped', failed_stage=s['failed_stage'])
                break
            if monotonic() >= end:
                break
            sleep(min(20, max(2, 65-now.second)))


def session(exchange, info, operation):
    # Pinned read-only precheck, which ended before even a halt request.
    require(digest(PRECHECK.read_bytes()) ==
            '9f23a631453313792e54a7bd5468694cdb180a4f8c718df178454042abf14f84',
            'Prior operation record changed')
    display._once(exchange, info, operation, FiveUpdate, LOG, PERMIT)
