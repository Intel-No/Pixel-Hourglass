"""One authorized 2026-12-27 update: 24ec12e3 -> 268c2265, pages 10 then 9.

Reuses the reviewed minute-update mechanism (SRAM writer, LVD check, page
verify, RTC correction, one reset). No CLI, no automatic retry, no option or
protection writes. The idle gate is the running-clock profile, not the
2026-12-19 paused-clock profile.
"""
from datetime import datetime
from unittest.mock import patch

from . import c1_time as rtc
from . import c1_periodic_flash as prev
from . import c1_periodic_watch as watch
from .c1_commission import ROOT, DEBUG, DEMCR, DHCSR, digest, inspect, require
from .c1_minute_flash import MinuteUpdate, ELF, WRITER, FINAL
from .c1_periodic_sync_1219 import _session
from .c1_time import BJ
from .dap_info_windows import observe_minute_once

DAY = "2026-12-27"
PERMIT = "268c2265-pages-10-9-once-20261227"


class MinuteUpdate1227(MinuteUpdate):
    DAY = DAY
    PERMIT = PERMIT

    def prior_sample(self):
        return rtc.sample(self.p, display_fix="24ec12e3")

    def ready(self):
        """Identity plus the full 64 KiB comparison. The running-clock profile
        is not required: the device may be looping an editor refresh."""
        inspect(self.p)
        old = self.files()[0]
        for address in range(0, 65536, 1024):
            require(self.p.read_region(address, 1024) == old[address:address + 1024],
                    f"Current Flash changed at {address:#x}")
        self.trace("prior_complete", sha256=digest(old), full_bytes=len(old))

    def idle(self):
        rtc.word(self.p, DHCSR)  # clear sticky S_RESET_ST
        require(self.word(DEBUG) == 0x7E7 and not self.word(DEMCR)
                and not self.word(0xE000ED08), "Debug or mapping changed")
        require(self.words(rtc.SYS, 0, 4, 8, 36, 48, 52, 56, 76)[:7]
                == (0, 0x11, 0xC00, 0x1C0A24, 0x30, 0x102, 0), "Clock changed")


def operation(p):
    # Reading DHCSR clears the sticky S_RESET_ST left by the last POR.
    rtc.word(p, DHCSR)
    MinuteUpdate1227(p).execute()


def main():
    log = ROOT / "docs" / datetime.now(BJ).strftime(
        "SWD-C1-" + PERMIT + "-%Y%m%d-%H%M%S.jsonl")
    require(datetime.now(BJ).date().isoformat() == DAY, "Authorization expired")
    MinuteUpdate1227.files()

    def dispatch(exchange, info, *, minute, boundary):
        require(minute is True and boundary is False
                and info["product"] == "CMSIS-DAP_LU", "Unexpected probe or mode")
        _session(exchange, info, log, operation, minute=True)

    with patch.object(watch, "observe", dispatch):
        observe_minute_once()


if __name__ == "__main__":
    main()
