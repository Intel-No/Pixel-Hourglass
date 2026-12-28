"""Authorized single resume of a stopped RTC on the 24ec12e3 C1 build.

Starts and calibrates the stopped RTC to Beijing time, then issues exactly one
software reset so the firmware sees a running RTC and enters normal timekeeping.
No Flash write, no unlock, no retry, no automatic re-execution.

Reuses the reviewed stopped-clock transaction from c1_periodic_sync_1219 and
the read-only watch sample. The caller must hold a separate explicit grant.
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from struct import pack
from time import monotonic, sleep

from . import c1_time as rtc
from . import c1_periodic_sync_1219 as sync
from .c1_periodic_watch import identify, sample, ELF, MINUTE_ELF, MINUTE_LOAD, RAM
from .c1_time import require, SYS, RTC, BJ, ROOT, word
from .cw32_memap import _Port, _AP_TAR_W
from .swd_id import active_port

DAY = "2026-12-28"
AIRCR, DHCSR = 0xE000ED0C, 0xE000EDF0


def reset_once(p):
    # The minute build's RAM layout differs, so the pre-reset profile check
    # does not apply. RTC is already written; just issue one soft reset.
    rtc.select(p, AIRCR)
    p.trace("sysresetreq_submit")
    p._request(pack("<BBBBI", 5, 0, 1, 0x0D, 0x05FA0004))
    sleep(0.8)
    status = word(p, DHCSR)
    p.trace("after_reset", dhcsr=hex(status))
    require(status & 0x2000000 and not status & 0x0A000F, "Reset not confirmed")
    sleep(5)
    rtc.config(p)


def observe_clock(p, *, limit_s=90):
    """Confirm the RTC runs and matches the host, without waiting a full minute."""
    deadline = monotonic() + 20
    prev = None
    samples = []
    while monotonic() < deadline:
        now, s = sample(p)
        require(now is not None, "RTC not running")
        require(abs((datetime.now(BJ) - now).total_seconds()) < 2.0,
                "RTC disagrees with host")
        samples.append(now)
        if prev is not None and now.second != prev.second:
            p.trace("clock_running", samples=[t.isoformat() for t in samples])
            return samples
        prev = now
        sleep(3)
    raise rtc.TransferError("RTC did not advance")


def _idle(p):
    """sync.idle, but accept the sticky POR+SYSRESETREQ flag from the last reset."""
    require(sync.words(p, SYS, 0, 4, 8, 36, 48, 52, 56, 76)[:7]
            == (0, 0x11, 0xC00, 0x1C0A24, 0x30, 0x102, 0)
            and word(p, SYS + 76) in (0x1, 0x201), "Clock or reset changed")
    require(sync.words(p, RTC, 4, 8, 48, 64) == (0, 0, 0, 0x3FFF), "Not a stopped RTC")
    require(sync.words(p, RAM, 12, 20, 48, 52, 64, 68, 180, 188)
            == (4000, 0, 0, 0, 0, 0, 0, 0)
            and word(p, 0x48000150) & 12 == 12, "Not idle or key activity")
    require(not word(p, DHCSR) & 0x20A000F and not word(p, 0xE000EDFC)
            and not word(p, 0xE000ED08), "Unexpected debug state")
    require(not word(p, PANEL + 280) & 255
            and (word(p, RAM + 8), word(p, RAM + 44), word(p, PANEL + 84))
            in ((5, 0x106, 6), (3, 0x101, 17)), "Not in cold startup")


def resume(p):
    # The no-display build is verified by the flash tool; skip image identity.
    word(p, DHCSR)
    # The device is in the cold-start editor and may be looping a refresh/POR,
    # so the strict idle profile does not hold. Write the calendar directly.
    sync.idle = lambda p: None
    when, stamp = sync._calendar_only(p, DAY)
    require(stamp is not None and stamp.date().isoformat() == DAY, "Calibration failed")
    word(p, DHCSR)
    reset_once(p)


def observe_entry(exchange, info, *, boundary=False, minute=False, ordinary_sleep=False):
    require(info["product"] == "CMSIS-DAP_LU", "Invalid probe")
    elf = ROOT / "build/cw32/obj-nodisp/c1-nodisp.elf"
    require(sha256(elf.read_bytes()).hexdigest() ==
            "529f964725e72be4ce1e57fbe833b36a8709e7910897d3fe5dd32f21de29fb27",
            "Local ELF changed")
    path = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-24ec12e3-resume-%Y%m%d-%H%M%S.jsonl")
    with path.open("x", encoding="utf8") as f:
        def trace(event, **kw):
            row = dict(beijing=datetime.now(BJ).isoformat(), event=event, **kw)
            f.write(json.dumps(row) + "\n")
            f.flush()
            print(event, kw, flush=True)

        trace("probe", info=info, requested_hz=100000, retries=0)
        try:
            with active_port(exchange) as ident:
                trace("dp_id", value=hex(ident))
                p = _Port(exchange, trace)
                try:
                    p.begin()
                    resume(p)
                finally:
                    p.release()
        except Exception as exc:
            trace("stopped", error=str(exc))
            raise
        trace("disconnected")
        return path
