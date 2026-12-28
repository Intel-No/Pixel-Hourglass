"""Authorized 2026-12-28 build: minute updates plus a full refresh every 5 min.

268c2265 -> new minute image, pages 0..21. Reuses the reviewed writer, LVD
checks and verification. The Reset_Handler moved because the five-minute
policy made the code slightly larger, so the ELF differs from the old slot.
No CLI, no automatic retry.
"""
from datetime import datetime
from hashlib import sha256
from unittest.mock import patch

from . import c1_time as rtc
from . import c1_minute_flash as minute
from . import c1_periodic_flash as periodic
from . import c1_periodic_watch as watch
from .c1_commission import (ROOT, AIRCR, BUF, CMD, DHCSR, HALT, RAM, REGS,
                            SDKCFR, digest, inspect, require)
from .c1_minute_flash import WRITER
from .c1_minute_flash_1227 import MinuteUpdate1227
from .c1_periodic_sync_1219 import _session
from .c1_time import BJ
from .cw32_session import AHBEN as AHBEN_CONST
from .dap_info_windows import observe_minute_once

DAY = "2026-12-28"
PERMIT = "fivefull-pages-0-21-once-20261228"
NEW_ELF = "bab4942fe36eda6b7ec467142a1d554f44c5bf16e2a8ac574d2bb93f595ddf1c"
NEW_LOAD = "0694a06b262d1e5bd4cc86f1782fbb9ff06ac49039d92a97c3242864d4ef0181"
NEW_FINAL = "1a622a5be6861989f23090c1d31499c07e81f907b1ef0661c7799561e1058d20"
BOARD = "190067742f99803e6716182f27363f2d29c1f505c9914e511eea643a015810ba"


def _load(raw):
    """Same PT_LOAD walk as build_arm.py."""
    import struct
    if raw[:6] != b"\x7fELF\x01\x01":
        raise ValueError("Not ELF32 LE")
    offset = struct.unpack_from("<I", raw, 28)[0]
    stride, count = struct.unpack_from("<HH", raw, 42)
    load = bytearray()
    for i in range(count):
        kind, start, _, addr, size = struct.unpack_from("<5I", raw, offset + i * stride)
        if kind != 1 or size == 0:
            continue
        if addr != len(load) or start + size > len(raw) or addr + size > 0xFE00:
            raise ValueError("Unexpected load span")
        load.extend(raw[start:start + size])
    return bytes(load)


def sources():
    current = (ROOT / "build/cw32/board_current.bin").read_bytes()
    _, _, writer = periodic.sources()
    require(len(current) == 65536 and digest(current) == BOARD
            and digest(writer) == periodic.WRITER, "Current build changed")
    elf = (ROOT / "build/cw32/obj-minute/c1-minute.elf").read_bytes()
    require(digest(elf) == NEW_ELF, "New ELF changed")
    load = _load(elf)
    require(len(load) == 10768 and digest(load) == NEW_LOAD, "Load mismatch")
    new = load + current[len(load):]
    require(len(new) == 65536 and digest(new) == NEW_FINAL, "Image mismatch")
    diff = [i for i in range(65536) if new[i] != current[i]]
    pages = sorted({i // 512 for i in diff})
    require(pages == [0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
                      16, 17, 18, 19, 20, 21], f"Unexpected page plan {pages}")
    return current, new, writer


class FiveFullUpdate(MinuteUpdate1227):
    files = staticmethod(sources)
    previous, elf, writer, final = BOARD, NEW_ELF, periodic.WRITER, NEW_FINAL
    pages, final_page, clock_day = 22, 0, DAY
    image_size, previous_size, verify_limit = 10768, 10768, 11264
    plan = tuple(range(21, -1, -1))

    def run_page(self, page, data):
        from struct import pack
        require(0 <= page <= self.pages and page + 1 == self.last, "Sequence violation")
        self.halted()
        if page < self.pages:
            self.block(BUF, 512, data)
        cmd = pack("<III", page, 0xFFFFFFFF ^ page, 0x5C)
        if page == self.pages:
            cmd += pack("<II", self.pages + 1, 0)
        self.block(CMD, len(cmd), cmd)
        require(self.block(CMD, 20)[:16] == cmd[:12] + pack("<I", page + 1),
                "Command mismatch")
        self.reg(15, RAM)
        require(self.reg(20) == 1, "Interrupts not masked")
        if page < self.pages:
            self.trace("page_submit", page=page, sha256=digest(data))
            self.started = True
        self.debug(DHCSR, 0xA05F0001)  # RUN
        self.wait()
        address = self.reg(15)
        words = __import__("struct").unpack_from("<5I", self.block(CMD, 20))
        self.trace("writer_stop", page=page, pc=hex(address), result=words[4])
        self.locked()
        require(address in (self.stop_address, self.park_address)
                and words == (page, 0xFFFFFFFF ^ page, 0, page, 0xA5),
                "RAM routine failed")
        if page < self.pages:
            require(self.block(page * 512, 512) == data, f"Page {page} verify failed")
            self.trace("page_verified", page=page, locked=True)
        self.last = page

    def execute(self):
        # Same as DisplayUpdate.execute but allows this reviewed ELF.
        original, expected, loader = self.files()
        end = self.image_size
        limit = self.pages * 512
        require(digest(expected) == self.final and digest(original) == self.previous
                and digest(loader) == self.writer, "Unexpected plan")
        self.trace("files", previous=self.previous, elf=self.elf, writer=self.writer,
                   expected=self.final, plan=list(self.plan))
        self.ready()
        self.idle()
        require(not self.word(DHCSR) & 0x0A000F, "Target already under debug or locked up")
        self.debug(DHCSR, HALT)
        self.wait()
        self.owned = True
        self.trace("halted")
        try:
            self.idle()
            self.clock.first_sample(self.p.read_region(AHBEN_CONST, 4))
            self.locked()
            require(self.word(SDKCFR) == 0x7F, "Unexpected SDK configuration")
            before = b"".join(self.p.read_region(i, 1024) for i in range(0, self.verify_limit, 1024))
            require(before == original[:self.verify_limit], "Live source pages differ")
            require(self.p.read_region(64512, 1024) == original[-1024:], "Last page changed")
            self.trace("prior_match", bytes_checked=self.verify_limit + 1024, level=0,
                       tail=digest(before[end:limit]))
            self.saved = {i: self.reg(i) for i in REGS}
            self.trace("context", pc=hex(self.saved[15]), xpsr=hex(self.saved[16]),
                       special=hex(self.saved[20]))
            require(self.saved[16] & 0x010001FF == 0x01000000
                    and self.saved[20] in (0, 1) and self.saved[15] < self.previous_size,
                    "Expected previous image in privileged thread mode")
            self.ram_copy = {a: self.block(a, n) for a, n in
                             ((RAM, 276), (CMD, 20), (BUF, 512))}
            self.block(RAM, 276, loader)
            self.reg(20, 1)
            self.reg(16, 0x01000000)
            self.run_page(self.pages, None)
            self.trace("handshake_verified")
            for i in self.plan:
                self.run_page(i, expected[512 * i:512 * (i + 1)])
            self.halted()
            self.locked()
            require(self.word(SDKCFR) == 0x7F, "SDK configuration changed")
            after = bytearray()
            for offset in range(0, 65536, 1024):
                chunk = self.p.read_region(offset, 1024)
                require(chunk == expected[offset:offset + 1024], f"Flash mismatch at {offset}")
                after.extend(chunk)
                if len(after) % 16384 == 0:
                    self.trace("readback", size=len(after))
            require(digest(after) == self.final and after[end:] == original[end:],
                    "Overall verify failed")
            self.trace("image_verified", sha256=digest(after), tail=digest(after[end:limit]),
                       prior_from=end, unchanged_bytes=65536 - end)
            self.halted()
            self.locked()
            self.clock.restore()
            self.reg(15, self.park_address)
            require(self.reg(20) == 1, "Not masked at reset")
            self.release_core()
            self.trace("sysresetreq_submit")
            self.debug(AIRCR, 0x05FA0004)
            import time
            time.sleep(0.7)
            status = self.word(DHCSR)
            self.trace("after_reset", dhcsr=hex(status))
            require(status & 0x2000000 and not status & 0x0A000F, "Reset or run unconfirmed")
            time.sleep(8)
            self.diagnostics()
        finally:
            if not self.started and self.owned:
                self.restore_unwritten()
            elif self.started and self.owned:
                self.trace("abort_no_retry", last_complete=self.last,
                           halt_and_clock_unconfirmed=True)


def operation(p):
    rtc.word(p, DHCSR)
    FiveFullUpdate(p).execute()


def main():
    log = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-" + PERMIT + "-%Y%m%d-%H%M%S.jsonl")
    require(datetime.now(BJ).date().isoformat() == DAY, "Authorization expired")
    FiveFullUpdate.files()

    def dispatch(exchange, info, *, minute=False, boundary=False):
        require(minute is True and boundary is False
                and info["product"] == "CMSIS-DAP_LU", "Unexpected probe or mode")
        _session(exchange, info, log, operation, minute=True)

    with patch.object(watch, "observe", dispatch):
        observe_minute_once()


if __name__ == "__main__":
    main()
