"""Restore the minute build 268c2265 from the no-display verification build.

Pages 10 and 9 only, reusing the reviewed writer and LVD checks. No CLI, no
automatic retry.
"""
from datetime import datetime
from unittest.mock import patch

from . import c1_time as rtc
from . import c1_minute_flash as minute
from . import c1_nodisp_flash as nodisp
from . import c1_periodic_watch as watch
from .c1_commission import ROOT, DHCSR, digest, require
from .c1_minute_flash import WRITER
from .c1_minute_flash_1227 import MinuteUpdate1227
from .c1_periodic_sync_1219 import _session
from .c1_time import BJ
from .dap_info_windows import observe_minute_once

DAY = "2026-12-27"
PERMIT = "minute-restore-pages-10-9-once-20261227"
NODISP_FINAL = nodisp.NODISP_FINAL


def sources():
    _, target, writer = minute.sources()          # 268c2265
    _, previous, _ = nodisp.sources()            # no-display build
    require(digest(previous) == NODISP_FINAL and digest(target) == minute.FINAL,
            "Unexpected images")
    diff = [i for i in range(65536) if target[i] != previous[i]]
    require(sorted({i // 512 for i in diff}) == [9, 10], "Unexpected page plan")
    return previous, target, writer


class MinuteRestore(MinuteUpdate1227):
    files = staticmethod(sources)
    previous, elf, writer, final = NODISP_FINAL, minute.ELF, WRITER, minute.FINAL
    pages, final_page, clock_day = 11, 9, DAY
    plan = (10, 9)


def operation(p):
    rtc.word(p, DHCSR)
    MinuteRestore(p).execute()


def main():
    log = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-" + PERMIT + "-%Y%m%d-%H%M%S.jsonl")
    require(datetime.now(BJ).date().isoformat() == DAY, "Authorization expired")
    MinuteRestore.files()

    def dispatch(exchange, info, *, minute, boundary):
        require(minute is True and boundary is False
                and info["product"] == "CMSIS-DAP_LU", "Unexpected probe or mode")
        _session(exchange, info, log, operation, minute=True)

    with patch.object(watch, "observe", dispatch):
        observe_minute_once()


if __name__ == "__main__":
    main()
