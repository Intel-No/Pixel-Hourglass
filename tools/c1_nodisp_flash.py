"""One authorized 2026-12-27 verification update.

268c2265 -> no-display RTC-only build, pages 10 and 9. The panel is never
driven, so the RTC keeps time while the screen stays frozen. Reuses the
reviewed page writer and LVD checks. No CLI, no automatic retry.
"""
from datetime import datetime
from unittest.mock import patch

from . import c1_time as rtc
from . import c1_minute_flash as minute
from . import c1_periodic_watch as watch
from .c1_commission import ROOT, DHCSR, digest, require
from .c1_minute_flash import WRITER
from .c1_minute_flash_1227 import MinuteUpdate1227
from .c1_periodic_sync_1219 import _session
from .c1_time import BJ
from .dap_info_windows import observe_minute_once

DAY = "2026-12-27"
PERMIT = "nodisp-pages-10-9-once-20261227"
NODISP_ELF = "529f964725e72be4ce1e57fbe833b36a8709e7910897d3fe5dd32f21de29fb27"
NODISP_LOAD = "7fb4741fcdd1657ab43521f14c64dd98af60dad43ea775add465e017cbfd02cf"
NODISP_FINAL = "17d0dc6b8060f0ae6a83640302029f14a750e1cbcef5d76cb16f38580b3f3b74"


def sources():
    _, current, writer = minute.sources()
    require(digest(current) == minute.FINAL and digest(writer) == WRITER,
            "Current build changed")
    elf = (ROOT / "build/cw32/obj-nodisp/c1-nodisp.elf").read_bytes()
    require(digest(elf) == NODISP_ELF, "No-display ELF changed")
    load = elf[0x1000:0x3a08] + elf[0x4000:0x4008]
    require(len(load) == 10768 and digest(load) == NODISP_LOAD, "Load mismatch")
    new = load + current[len(load):]
    require(len(new) == 65536 and digest(new) == NODISP_FINAL, "Image mismatch")
    diff = [i for i in range(65536) if new[i] != current[i]]
    require(sorted({i // 512 for i in diff}) == [9, 10], "Unexpected page plan")
    return current, new, writer


class NoDispUpdate(MinuteUpdate1227):
    files = staticmethod(sources)
    previous, elf, writer, final = minute.FINAL, NODISP_ELF, WRITER, NODISP_FINAL
    pages, final_page, clock_day = 11, 9, DAY
    plan = (10, 9)


def operation(p):
    rtc.word(p, DHCSR)
    NoDispUpdate(p).execute()


def main():
    log = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-" + PERMIT + "-%Y%m%d-%H%M%S.jsonl")
    require(datetime.now(BJ).date().isoformat() == DAY, "Authorization expired")
    NoDispUpdate.files()

    def dispatch(exchange, info, *, minute, boundary):
        require(minute is True and boundary is False
                and info["product"] == "CMSIS-DAP_LU", "Unexpected probe or mode")
        _session(exchange, info, log, operation, minute=True)

    with patch.object(watch, "observe", dispatch):
        observe_minute_once()


if __name__ == "__main__":
    main()
