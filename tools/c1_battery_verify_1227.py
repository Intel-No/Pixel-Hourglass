"""Post-battery verification for the C1 clock.

One authorized run after a fresh CR2032 is fitted:
  1. write the stopped RTC to current Beijing time, start it, one soft reset;
  2. observe across at least three minute boundaries, reporting elapsed
     continuity, RTC advance, scheduler last_success and any new POR.

Read-only apart from the single RTC write and single reset. No retry.
Run:  python -B -m tools.c1_battery_verify_1227
"""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from struct import pack
from time import monotonic, sleep
from unittest.mock import patch

from . import c1_time as rtc
from . import c1_periodic_sync_1219 as sync
from . import c1_periodic_watch as watch
from .c1_commission import ROOT, DHCSR, AIRCR, digest, require
from .c1_time import BJ
from .cw32_memap import _Port, _AP_TAR_W, _AP_DRW_R
from .swd_id import active_port

DAY = "2026-12-28"
EXPECTED_ELF = "529f964725e72be4ce1e57fbe833b36a8709e7910897d3fe5dd32f21de29fb27"
SAMPLES = 22
GAP = 20.0
MINUTES = 3


def word(p, address):
    p._status()
    p._configure_size(4, increment=False)
    p._setup_reg(_AP_TAR_W, address)
    value = p._read_reg(_AP_DRW_R)
    p._status()
    return value


def block(p, address, length):
    p._status()
    p._configure_size(4)
    p._setup_reg(_AP_TAR_W, address)
    data = p._request(bytes((6, 0, length // 4, _AP_DRW_R)), length // 4)[:length]
    p._status()
    p._configure_size(4, increment=False)
    return data


def observe(exchange, info, *, boundary=False, minute=False, ordinary_sleep=False):
    log = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-battery-verify-%Y%m%d-%H%M%S.jsonl")
    with log.open("x", encoding="utf8") as f:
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
                    elf = ROOT / "build/cw32/obj-nodisp/c1-nodisp.elf"
                    require(sha256(elf.read_bytes()).hexdigest() == EXPECTED_ELF,
                            "Local reference ELF changed")
                    rtc.word(p, DHCSR)
                    sync.idle = lambda p: None
                    when, stamp = sync._calendar_only(p, DAY)
                    require(stamp is not None and stamp.date().isoformat() == DAY,
                            "Calibration failed")
                    rtc.select(p, AIRCR)
                    p.trace("sysresetreq_submit")
                    p._request(pack("<BBBBI", 5, 0, 1, 0x0D, 0x05FA0004))
                    sleep(0.8)
                    require(word(p, DHCSR) & 0x2000000, "Reset unconfirmed")
                    sleep(4)

                    start = datetime.now(BJ)
                    end = start + timedelta(minutes=MINUTES, seconds=30)
                    last_elapsed = None
                    last_rtc = None
                    last_frame = None
                    resets = 0
                    while datetime.now(BJ) < end:
                        elapsed = word(p, 0x20000010)
                        diag = word(p, 0x20000008)
                        reset = word(p, 0x4000404C)
                        cr0 = word(p, rtc.RTC + 4)
                        ier = word(p, rtc.RTC + 0x30)
                        date = word(p, rtc.RTC + 0x14)
                        timev = word(p, rtc.RTC + 0x18)
                        ls = tuple(word(p, 0x2000004C + 4 * i) for i in range(5))
                        state = word(p, 0x2000004C + 40)
                        fault = word(p, 0x2000004C + 41)
                        now = None
                        if cr0 == 0x8b:
                            now = rtc.calendar(p)
                        if last_elapsed is not None and elapsed < last_elapsed:
                            resets += 1
                        trace("tick", elapsed_ms=elapsed, diag=diag, reset=hex(reset),
                              rtc_cr0=hex(cr0), rtc_ier=hex(ier), rtc_date=hex(date),
                              rtc_time=hex(timev), rtc=now.isoformat() if now else None,
                              last_success=ls, state=state, fault=fault)
                        last_elapsed = elapsed
                        if now is not None:
                            last_rtc = now
                        if any(ls):
                            last_frame = ls
                        sleep(GAP)
                    trace("summary", minutes=MINUTES, resets=resets,
                           last_rtc=last_rtc.isoformat() if last_rtc else None,
                           last_frame=last_frame)
                finally:
                    p.release()
        except Exception as exc:
            trace("stopped", error=str(exc))
            raise
        trace("disconnected")
        return log


def main():
    require(datetime.now(BJ).date().isoformat() == DAY, "Authorization expired")
    def dispatch(exchange, info, *, minute=False, boundary=False):
        require(minute is False and boundary is False
                and info["product"] == "CMSIS-DAP_LU", "Unexpected probe or mode")
        observe(exchange, info)
    from . import dap_info_windows as hid
    with patch.object(watch, "observe", dispatch):
        hid.observe_periodic_once(boundary=False)


if __name__ == "__main__":
    main()
