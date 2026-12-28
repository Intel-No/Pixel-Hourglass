语言：[中文](C1-PERIODIC.md) | **English** | [日本語](C1-PERIODIC.ja.md)

# C1 A1.4 Five-Minute Continuous Recovery Revision 24ec12e3

All times below are Beijing time. The read-only logs use the computer's local time zone +09:00 in the `time` field; the `before`, `rtc`, and `after` fields are +08:00.

## Changes

[The previous revision's stop record](C1-FIVE.md#2105-后停刷与单次恢复) and [user decision D-031](DECISIONS.md). During normal timekeeping, a full refresh occurs at minutes 00, 05, 10 through 55 of each hour. Between two full refreshes the RTC keeps running and the display retains the last completed frame. On success the time can usually differ by 0 to 4 whole minutes, plus the refresh duration. On failure it can differ by longer.

- The [main loop](../firmware/c1_bringup.c) re-enables the minute interrupt in both PH_RECOVER and PH_STOPPED. It reads the RTC when deciding a five-minute point, skipping ordinary minutes and invalid calendars. The extra sub-minute re-refresh is removed.
- The [recovery conditions](../firmware/c1_recovery.h) open the next five-minute recovery for communication failure, timeout, and reset failure. They reuse the [panel reset and idle checks](../firmware/c1_panel.c) and the timeout limits. Only a successful full refresh advances the completed frame. Consecutive failures keep waiting for the next five-minute point. Each attempt is made only once, and the main controller is not restarted. A cold start without a running RTC still follows the original time-setting flow.
- The glyphs, panel waveforms, and key behavior are unchanged. The [C test expectations](../tests/test_refresh.c) were updated; per the user's request, no host simulation or offline tests were run, and only cross-compilation and on-device verification were performed.

## Build and flashing

The [build log](C1-PERIODIC-BUILD-2026-12-18.txt) records 48 vector checks passing and 3608 bytes of margin after static allocation. The Xinyuan SDK's RTC comparison warning is retained. The archive directory is `build/cw32/commission/24ec12e3/`.

| Object | SHA-256 |
| --- | --- |
| c1-periodic.elf | `24ec12e3d8a51812b1bed82e612f609eb92fc277ac4133b7aade50d93ec71f5b` |
| 10768-byte load segment | `8475e146bfcd3eb72926602d107ddc6e4dc2e28aa27e82d9575d1d17cbe4bbbe` |
| Previous revision, 64 KiB | `ed25eaca4f71dd71cebf44d26d71ca5926de146f79f4d47077289658293fc46a` |
| New revision, 64 KiB, measured | `d66ca292e4d34fc994feb9ff7abaadda8ed34ce4d182535f0f63ffba4746b0a2` |
| Last 496 bytes of page 21 | `9c69a61784d503632235f55388f709d05b1e035d65a460059fc9c4984c770d93` |
| Flashing session log | `2f40647ca7117d8cbcd4f0f2661d0faab5a6bc6a6a60db5b59eda3cd3925b5ff` |

The [one-time write program](../tools/c1_periodic_flash.py) and the [raw log](SWD-C1-24ec12e3-pages-21-to-0-once-2026-12-18.jsonl). The user confirmed the wiring was unchanged and authorized this run separately. Starting at 21:15:43, the previous revision matched the whole chip. After halting the core, the configuration clock and the write permission for the 0–23 page groups were temporarily opened; after the RAM handshake, pages 21 to 0 were each submitted once and locked back and verified page by page. At 21:17:31 the readback of 65536 bytes matched entirely, and the 54768 bytes from offset 10768 onward were unchanged. AHBEN was restored to 0x30. Option bytes and read protection were not changed, and there were no erase/write retries. The dedicated HID entry was removed and the file hashes were restored. This authorization is used.

At 21:17:32 the retained clock read 21:16:17, about 75 seconds behind. At 21:17:34 it was set once and read back at the same second, then one software reset was issued. The readings at 21:17:43 and 21:17:46 matched the computer's Beijing time to the second. First frame 21:17, stage 17, 0 failures, SPI off. The debug session was closed at 21:17:46, with the wires still connected. These results only show that the firmware completed its first refresh.

## Automatic refresh test

[Read-only review after 21:25](SWD-C1-24ec12e3-after-2125-2026-12-18.jsonl). From exiting the session after the first refresh until reconnecting at 21:26:01, the 21:20 and 21:25 points passed. The user saw 21:17 after 21:25 and did not report the background color. The RTC readings at 21:26:08, 11, and 17 all matched the host's Beijing time to the second. Last successful frame 21:17, pending frame 21:25, 2 cumulative failures, 1 panel recovery, with the most recent failure at stage 6 (waiting for BUSY release after sending the power-on command). There was no extra re-refresh at 21:26. The scheduler state was 4 at that time, and no recovery was initiated again until 21:29:51.

| Beijing time | Session status | Firmware observation and real screen |
| --- | --- | --- |
| 21:20, 21:25 | Exited | Judging from the two failures and the pending frame of 21:25, neither completed. The user saw 21:17. |
| 21:30:03 | Read-only connection | The recovery count went from 1 to 2, the pending frame became 21:30, stage 10, SPI on, transmitting the new image |
| 21:30:16 | Read-only connection | Last completed frame 21:30, idle, stage 17, SPI off, failure count still 2. The user confirmed 21:30 was displayed. |

This read-only session injected no events, halted the core, reset, changed the clock, or wrote Flash; it ended at 21:30:16. The log SHA-256 is `91ad79401e29f1f0905ac1394fe134b5e376673e3b86a4ad8a9c024c654be29b`. The retained fault and failed_stage are the information from the last failure. This run verified automatic recovery from PH_STOPPED after two consecutive failures; the background color was not separately confirmed.

### 21:35 comparison

[Read-only log](SWD-C1-24ec12e3-after-2135-2026-12-18.jsonl). After exiting the session at 21:30:16, the 21:35 five-minute point failed again. Reconnected at 21:35:38; readings at 21:35:45 and 21:35:48 showed last completed 21:30, pending 21:35, state PH_RECOVER, failure count 3, panel reset count 2. The data was still the same at 21:36:18, so the removal of the sub-minute re-refresh behaved as expected.

Checking against this revision's ELF and PH_C1Panel, the last command was 0x04 and BUSY low was observed. Stage 6's wait_start was 1050059 ms and failed_at was 1060059 ms, a difference of 10000 ms, equal to the firmware's power-on wait limit. The fault occurred before the 0x10 and 0x13 image data transfers. Both timestamps come from the device's millisecond counter, not from external waveform measurement of the pins.
