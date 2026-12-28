语言：[中文](C1-FIVE.md) | **English** | [日本語](C1-FIVE.ja.md)

# C1 A1.4 Five-Minute Version fa27056f

**Historical version fa27056f, later replaced by [24ec12e3](C1-PERIODIC.md). Flashing, full verification, and Beijing time calibration on 2026-12-18 are all complete.** The previous session log ended at read-only verification; the actual write is at the end of this document.

## Build and Authorization Scope

Per the user's choice, normal timekeeping keeps the per-minute RTC event and performs a full refresh only when crossing into the next exact five-minute mark. The interface, glyphs, editing, startup, and display timeout recovery strategy remain unchanged. See [D-028](DECISIONS.md) and the [build record](C1-FIVE-BUILD-2026-12-17.txt). The scheduler, interface notes, test expectations, and build output name were updated. Per the user's request, no simulation or host tests were run.

The local archive is in `build/cw32/commission/fa27056f/`. The original dual backup, old image, load segment, vectors, page count, and RAM routines were checked. The following are planned values and must not be treated as on-board verification results.

| Content | SHA-256 |
| --- | --- |
| Old version f5a8c0e7 64 KiB | `0afb7c8ceb386f081e332362e0b1a1913aaf3cecdedab591aa7ad397e5a79cb2` |
| c1-five.elf | `fa27056f9e95a79c2708875dc3102a54f86545c35b129749328ff0a68d2d0721` |
| 10,732-byte load segment | `d66d60d8eb5f911954dbdc7c1dc7bb09ab82ad5dcce0f6f75380ec5be6aed290` |
| 21-page RAM routine | `a47ce28fe94c74c96d55fcadb966f0192a52e2810b556f5aa1cc0b95e2b93239` |
| Last 20 bytes preserved on page 20 | `765a5196fa05fdec28a3ae3aec5dd9a7eb92985958548a37745169c2dd06496c` |
| Target 64 KiB | `ed25eaca4f71dd71cebf44d26d71ca5926de146f79f4d47077289658293fc46a` |

The user authorized this version once only. Halting the core, temporarily enabling the Flash configuration clock and page 0–23 group write permission, and erasing/writing pages 20 through 0 exactly once each are allowed. The 54,804 bytes from offset 10732 onward are preserved, including the tail of page 20 and all later pages. Lock back and verify each page; after the full read-back verification, perform one soft reset, correct Beijing time once more if necessary, and verify. Read protection and option bytes must not be touched, and erase/write must not be retried. On interruption, keep the log; resuming requires separate authorization.

## 2026-12-18 Beijing Time, Before the Write

- The [previous night's 21:36:11](SWD-C1-f5a8c0e7-five-check-2026-12-17.jsonl) RTC agreed with Beijing time to the second, the firmware was in the refresh-stopped state, and the last completion marker was still 21:27.
- The [first read-only pass](SWD-C1-f5a8c0e7-five-preflight-2026-12-18.jsonl) and the [continuity recheck](SWD-C1-f5a8c0e7-five-stability-2026-12-18.jsonl) both matched the original f5a8c0e7 load segment. The elapsed_ms of the first samples at 20:18:02 and 20:18:34 was 6001 in both cases. The final sample of the first run was 8441 and of the second run 10344. The user did not touch the device between the two. The power-up flag can be retained; that bit alone cannot distinguish the number of resets.
- In both runs the RTC had not started: CR0, CR1, and IER were all 0, PSC was 0x3fff, and the date and time words were 0x02041108 and 0x120002. Cold start entered the smiley stage with a default draft of 26-12-15 00:00. In the second run, display power-up stage 6 timed out and no successful frame appeared. Both sessions are closed, with no core halt, Flash write, MCU reset, or time change.
- The user confirmed a brand-new CR2032 was fitted with the positive terminal facing outward as before, and no refresh was observed with only the new battery installed. Both power pins and RST were disconnected. The battery was removed after the debugger USB was disconnected and its LED went out, then the clip was moved away. No voltage check was performed, so the battery, connector, or display cannot be judged at fault from this.

## New Battery Standalone Start and Reconnection

After the user confirmed the clip and USB were both separated, the day's new CR2032 was reinstalled and refresh was still not seen. The user then reconnected and confirmed only GND, CLK, and DIO are connected; the power and RST pins are not connected. It is confirmed to continue with the exact-five-minute full refresh as the goal, without testing the buttons.

The [20:31:07 early sample](SWD-C1-f5a8c0e7-five-refit-2026-12-18.jsonl) moved the first counter read before the load-segment check. At about 0.23 seconds into the debug session, 233 ms was read, the power-up flag was 1, and DHCSR was 0x03000000. The load segment then matched f5a8c0e7, the run counter was 6111 ms, still in the power-up wait on the smiley screen, and the RTC had not started. That run released the debug request and disconnected without waiting for the timeout, so it cannot be counted as another confirmed display timeout. No reset command was sent to the MCU. There is no evidence of sustained independent running yet, and erase/write has not begun.

The user then added IMG_6042.jpeg and IMG_6043.jpeg. On the debugger side, RST and 3V3 are not connected, while GND, SCK, and SWD have connectors. The back of the clock shows the battery's marked side facing outward. Photos cannot verify electrical continuity. The user asked to stop investigating the battery and proceed directly with this flash.

## 20:45:56 to 20:46:28 Bench Flash Flow

The `files.expected` in the [exclusive session log](SWD-C1-fa27056f-pages-20-to-0-once-2026-12-18.jsonl) is the expected value. What was actually read was the old version hash in `prior_complete`.

- CW32L010F8U6 was identified. The first counter at 20:45:57 was 667 ms. More than 14 minutes had passed since the last reading of 6111 ms, and no MCU reset was sent in between. Only about 701 ms elapsed from the start of this debug connection to the first sample log write. During the full 64 KiB check, the last four counters were 8530, 14324, 22324, and 30324 ms, and no further reset was observed in the session. Every 1 KiB block of the original image matched.
- The RTC was still in the not-started control state, edit flag 0x106, display state 3, fault 2, first display power-up stage 6 timeout, and no completion frame. Same symptoms as before. The existing program waits for recovery at this stage; cold start has no timing interrupt to advance automatically to time-save.
- The [dedicated tool for this run](../tools/c1_five_flash.py) stopped before sending the halt command. The basis for stopping was that every connection showed the counter starting from power-up together with the first display power-up failure. This is a software check added for this run and cannot diagnose the specific electrical cause. No Flash read-back differences or chip write rejections occurred. The session was released with no core halt and no change to the Flash configuration clock, write permission, read protection, option bytes, RAM, or calendar, and no software reset was sent. Erase and write were both 0 pages, with no retries. The dedicated HID entry was removed and the original file hash restored.
- The plan was to set the RTC once after image verification and lock-back but before the single soft reset, following ChipSource user manual sections 10.3.4–6, to avoid relying on the buttons and the cold-start draft. That branch was not executed. The new version, Beijing time, physical display, and five-minute period have not yet been verified. This exclusive log is retained; clearing the log and rerunning is prohibited.
- When resuming, evidence is needed that the MCU can run continuously outside the debug connection. After reviewing the on-board version and idle state and confirming it remains within the authorized scope, writing may proceed. Acceptance should compare the RTC time, one non-five-minute event and the following exact-five-minute full refresh, and check the physical display separately.

## Actual Write and Acceptance from 20:54

[Write and time-setting log](SWD-C1-fa27056f-pages-20-to-0-once-write-2026-12-18.jsonl). The user again explicitly requested execution. The previous read-only log is kept, its SHA-256 is checked, and a separate exclusive log is used. No erase or write command was submitted previously.

- The old tool's joint judgment of the first counter and the display power-up result was changed to verifying the run counter and reset state in the same session, checking separately whether the old display fault is isolated. Connected at 20:54:03, first counter 486324 ms, with no power-up-on-connect behavior as last time. The original 64 KiB matched f5a8c0e7, SPI was closed after the display power-up timeout, and the RTC was still stopped. The last counter before the core halt was 534324 ms.
- The core was halted at 0x284. The configuration clock was temporarily enabled, and read protection, locks, the original page, and the last page were checked first. The RAM handshake does not erase or write. Pages 20 through 0 were each committed once, locked back page by page, and compared. At 20:56:04, 65536 bytes were read back, and the block contents and full SHA-256 matched the table above. The preserved segment and the end of page 20 were consistent. AHBEN was restored to 0x30. Option bytes, read protection, and other pages were unchanged, with no retries.
- The clock stop and oscillator stabilization were checked, the RTC was written once at 20:56:07 Beijing time on this machine, and the same second was read back after the RTC lock-back sequence was sent. Then only one SYSRESETREQ was sent, preserving the time setting, and the buttons were not touched. The temporary HID entry was removed, and the SHA-256 after restoration matched the pre-change value.
- At 20:56:16 the 20:56 full refresh was read as complete. Samples from 20:57 to 20:59 kept the same frame and commit count 141 ms. At 21:00:05 the 21:00 full refresh was read as complete, and the commit count became 233729 ms. The user confirmed the display showed 21:00 with a normal background.
- The session held 20 display and time records from 20:56:16 to 21:02:26, with the clock incrementing. The maximum difference between the host sample end time and the RTC whole-second reading was 1.095 seconds, which includes communication delay and RTC whole-second rounding and cannot be used as long-term accuracy. No display fault or supplementary refresh was seen during this period. At 21:02:26 the debug domain request was released and the session closed; the physical wires were not removed. The write session log SHA-256 is `d57400212096a7f66fa0467ad166328509ce4fb03fa75133fd627f3723eb6b5c`.

## Refresh Stop After 21:05 and Single Recovery

After 21:05 the user reported the display was still the old image or abnormal. During the [read-only recheck](SWD-C1-fa27056f-after-2105-2026-12-18.jsonl), the RTC at 21:08:24 and 21:08:27 both matched the host Beijing time to the second. The last completed frame was 21:00, the pending frame was 21:06, there were 2 failures and 1 reset attempt, and it stopped at display power-up wait stage 6. This matches both the 21:05 full refresh and the 21:06 automatic supplementary refresh failing, with state PH_STOPPED.

The user separately authorized [one RAM display recovery](SWD-C1-fa27056f-panel-once-2026-12-18.jsonl). At 21:10:29 the original firmware recovery flow was requested, and at 21:10:35 it returned idle with completion frame 21:10, stage 17, and the cumulative failure count still at 2. No time setting, MCU reset, or erase/write was performed. There is no physical display confirmation. Following the user's choice, the approach then changed to [exact-five-minute continuous recovery](C1-PERIODIC.md).
