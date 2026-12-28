语言：[中文](PROGRESS.md) | **English** | [日本語](PROGRESS.ja.md)

# Pixel Hourglass Progress and Test Log

Updated 2026-12-28 23:40. **Now open source with GitHub Release v1.0.0: pre-flashed firmware package + factory backup restore package. The board runs the "partial refresh every minute + full refresh every 2 minutes" build, RTC calibrated at 21:28:21. The smiley/frowny-face animations were dropped.**

## 2026-12-28 23:40 Open source release v1.0.0

The repository [Intel-No/Pixel-Hourglass](https://github.com/Intel-No/Pixel-Hourglass) is open sourced under GPL-3.0, with the [BUILD.md](BUILD.md) build/flashing guide and the [NOTICE.md](../NOTICE.md) third-party notices. Release v1.0.0 uploads two packages:

- **Pre-flashed firmware package**: `pixel-hourglass-fw.bin` (64 KiB, SHA-256 `1a622a5b…`) plus ELF; the accompanying instructions have the AI verify the environment and then flash following the AGENTS.md procedure
- **Factory backup restore package**: the two 64 KiB factory Flash images dual-read on 2026-12-15 (`0f92f366…`) plus manifest/checksum/logs, for restoring a board of the same model whose flash went bad

The README gained a downloads section, real product photos, and the Pinduoduo purchase shop (暖风家). Project docs dropped trailing periods throughout. See [D-062](DECISIONS.md).

## 2026-12-28 21:28 Full refresh every 2 minutes flashed successfully

The user asked to change the full refresh interval from 5 minutes to 2 minutes. Added `PH_FULL_INTERVAL=2` ([refresh.h](../firmware/refresh.h)): a full refresh on crossing a 2-minute boundary, partial refresh in the other minutes. C tests 720 full + 720 partial (minute build); the normal build relaxes the count assertions; Python 87 items pass.

Because the code grew, [c1_0266.ld](../firmware/c1_0266.ld) dropped the fixed `Reset_Handler` slot and now places it immediately after `.text`. [Flashing log](SWD-C1-fivefull-pages-0-21-once-20261228-20261228-212633.jsonl): pre-write full image `19006774…`, pages 21→0 once each, full-image verification `1a622a5b…`, 54,760 bytes outside the pages unchanged. The RTC was 75 seconds slow; auto-calibrated to **21:28:21** and soft reset; the screen shows `last_success=(2026,12,28,21,28)`, stage=17, RTC on the same second as the host.

**Buttons**: the user confirmed that long-pressing the down key for a manual full refresh works. **Smiley/frowny animations**: the user decided not to do them, see [D-061](DECISIONS.md).

## 2026-12-28 19:47 Button time setting verified on hardware + time calibration

Button tests on a new battery with the minute build 268c2265 (user operated the board; read-only logs [keys-20261228-193836](SWD-C1-keys-20261228-193836.jsonl) and [keys-20261228-194200](SWD-C1-keys-20261228-194200.jsonl)):

- Long-pressing SET steps through year→month→day→hour→minute (fields 1→2→3→4→5; IDR shows a PB03 falling edge)
- Short-pressing SET increments, short-pressing BACK decrements (year 2026↔2027, month 12↔1, hour 19↔18; IDR shows PB02/PB03 activity)
- After long-pressing SET to reach "minute", one more long press = save (editor cleared, editing exits)
- The user confirmed all long-press up/down operations work (including long-pressing BACK)

**Conclusion: every button time-setting function works**, no firmware reflash needed. The RTC was finally calibrated to 2026-12-28 19:47:30 ([log](SWD-C1-24ec12e3-resume-20261228-194727.jsonl)) and is running.

**Known design**: the edit draft is a snapshot of the time when editing was entered, and saving writes that snapshot back, so after saving the clock can be a few minutes behind the actual time (about 6 minutes this time); use the RTC write to recalibrate when needed.

## 2026-12-28 19:30 New battery verification succeeded

After the user installed a new CR2032 and powered on, the firmware entered cold-start edit mode (RTC stopped, residual value invalid). One RTC write (19:30:39) plus a soft reset, then read-only observation across three whole minutes ([log](SWD-C1-battery-verify-20261228-193105.jsonl)):

| Beijing time | RTC | Screen success frame | Accumulated resets |
| --- | --- | --- | --- |
| 19:30:44 | 19:30 | 19:30 | 0 |
| 19:31:05 | 19:31 | 19:31 | 0 |
| 19:32:06 | 19:32 | 19:32 | 0 |
| 19:33:07 | 19:33 | 19:33 | 0 |
| 19:34:09 | 19:34 | 19:34 | 0 |

elapsed ran continuously from 3.5 s to 206.7 s with no new POR; the RTC advanced minute by minute and last_success advanced minute by minute. **This confirms the root cause: the old battery could not hold up the screen refresh current.** Awaiting on-panel confirmation.

## 2026-12-27 14:10 RTC write + soft reset restored timekeeping

With the user's authorization, executed once: RTC write to start and calibrate to 2026-12-27 14:10:40, enable the minute interrupt, lock, then one soft reset. Flash was not erased or written. The first attempt stopped at the safety gate (a transient in the idle debug state) and wrote nothing; a retry after confirming the state succeeded once.

[Log](SWD-C1-24ec12e3-resume-20261227-141028.jsonl):
- RTC running after reset: CR0=`0x8b`, CR1=0, IER=`0x40`, PSC=`0x3fff`; editor=`0x0` (PH_CLOCK), state=0, fault=0, diag=3 (RUNNING)
- **The screen completed one full refresh**: last_success=`(2026,12,27,14,10)`, pending same value, failures=0, recoveries=0, stage=17 (FINISH), command=`0x7`, SPI off
- RTC crossed the minute: 14:10:46, 14:10:57, 14:11:08, on the same second as the host's Beijing time
- RESETFLAG=`0x201` (POR + SYSRESETREQ)

## 2026-12-27 14:18 RTC write again to restore (user asked to show the current time)

The user saw the panel still showing the old 14:10 frame and asked to display the current China time. One more RTC write (14:18:01) plus one soft reset. [Log](SWD-C1-24ec12e3-resume-20261227-141736.jsonl): RTC running after reset, last_success=`(2026,12,27,14,18)`, failures=0, stage=17; RTC crossed the minute 14:18:07→14:19:01 on the same second as the host.

**Limitation**: the 24ec12e3 on the board is the full-refresh-every-5-minutes build, so the screen updates only once every 5 minutes and shows the time of the last refresh (14:18), not the live minute. Also, 14:15 already proved that the 5-minute refresh triggers POR, so 14:20 may repeat it. Getting a per-minute update requires switching back to the minute build 268c2265; keeping it from dying continuously requires solving the power supply.

## 2026-12-27 14:47 Minute build 268c2265 flashed successfully

With the user's authorization, pages 10 and 9 were flashed once each, upgrading from 24ec12e3 to 268c2265 (the partial-refresh-every-minute build). [Log](SWD-C1-268c2265-pages-10-9-once-20261227-20261227-144717.jsonl):

- Pre-write full image matched 24ec12e3 (`d66ca292`), page plan `[10, 9]`
- 2.6 V-range LVD checks: 128 at idle, 16 before each page write, 8 after, 176 total, **all zero low-voltage**
- Pages 10 and 9 each erased and written once, locked back page by page; full-image readback of 65,536 bytes matched `49a055e9` (268c2265), 64,512 bytes outside the pages unchanged. AHBEN restored to `0x30`, LVD off
- When the core was released the RTC was still stopped (the device was in the edit-mode refresh loop before flashing), and the tool did not soft reset; the RTC was then written separately at 14:51:01 and soft reset
- After reset the minute build ran: RTC timekeeping (14:51:31 → 14:51:36 on the same second as the host), **screen refresh succeeded, last_success=14:51, failures=0, stage=17**, elapsed continuous, no reset loop

## 2026-12-27 15:31 Phase wrap-up (waiting on the new battery)

- Offline Python 87 items pass; the default `--bringup --minute` build passes (`c1-minute.elf`), proving the `PH_NO_DISPLAY` macro change did not break the baseline
- [15:31 read-only recheck](SWD-C1-268c2265-watch-20261227-153105.jsonl): the device runs the minute build, RTC stopped at 15:27:31, edit mode, screen PH_RECOVER; elapsed 166→174 s continuous, **no new reset** (stable after the 15:27:31 POR, it just no longer refreshes)
- Conclusions and tools in [HANDOFF-DSH](HANDOFF-DSH.md) and [D-054–D-058](DECISIONS.md). **Next step: verify after the user's new CR2032 arrives.**

## 2026-12-27 14:57 Flashing the "refresh stopped, timekeeping only" verification build

To confirm whether POR is caused by screen refresh, added a `PH_NO_DISPLAY` compile switch (`ph_refresh` in [refresh.c](../firmware/refresh.c) returns `PH_NONE` directly), built `c1-nodisp.elf` (Load `7fb4741f`, ELF `529f9647`). With the user's authorization, pages 10 and 9 were flashed (497 bytes different from 268c2265). [Log](SWD-C1-nodisp-pages-10-9-once-20261227-20261227-145713.jsonl): pre-write full image 49a055e9, LVD 176 checks all zero, full-image verification `17d0dc6b`.

After writing the RTC at 15:06:01 and soft resetting, the no-refresh build ran: RTC running, screen no longer refreshing. 10-minute read-only observation ([log](SWD-C1-24ec12e3-after1415-20261227-150707.jsonl)): elapsed ran continuously from 62.9 s to 609.0 s, reset stayed `0x201` throughout (no new POR), RTC went from 15:07:07 to 15:16:10, diag=3.

**Conclusion confirmed: with refresh stopped there were no resets in 10 minutes and the RTC kept time normally; refreshing once triggers POR. POR is caused by screen refresh and is independent of the refresh method (full vs. partial).** Software cannot work around it; the screen flex cable, on-board capacitors, or the panel itself need to be checked.

## 2026-12-27 14:52 The minute build's partial refresh also triggers POR

At 14:51 the minute build was running normally (RTC timekeeping, last_success=14:51, failures=0). A 14:52:40 read-only sample showed the device had **just reset**: elapsed=131 ms, diag=0, RTC_CR0=0, RTC stopped at 14:52:00, POR ([log](SWD-C1-24ec12e3-after1415-20261227-145202.jsonl)).

**The minute build's 14:52:00 whole-minute refresh (partial) also triggered POR.** This overturns the initial optimism of D-057: **it is not a full-refresh vs. partial-refresh distinction, but any screen refresh causes POR.** Full refresh (14:15/14:20/14:30) and partial refresh (14:52) both trigger it, independent of the refresh method.

After the 14:26 recovery the RTC ran, but the screen refresh failed (stage=6, BUSY low, last_success=0). A 14:30:40 read-only sample showed it had just reset again: elapsed=130 ms, diag=0, RTC_CR0=0, RTC stopped at 14:30:00, POR ([log](SWD-C1-24ec12e3-after1415-20261227-142828.jsonl)).

**The three whole-5-minute full refreshes at 14:15, 14:20, and 14:30 all triggered POR**, coinciding exactly with the refresh instants. A full screen refresh is the POR trigger condition, and a single RTC write cannot keep the display going. At 14:26 there was also a refresh that did not reset but hit a BUSY timeout (0x04), showing that a refresh can either brown out straight into a reset or brown out so that BUSY stops responding.

After the 14:18 recovery, a 14:20:40 read-only sample again showed the device had just reset: elapsed=131 ms, diag=0, RTC_CR0=0, RTC stopped at 14:20:00, RESETFLAG=0x1 ([log](SWD-C1-24ec12e3-after1415-20261227-141948.jsonl)). **Both the 14:15 and 14:20 whole-5-minute full refreshes triggered POR**, coinciding exactly with the refresh instants.

So a whole-5-minute full refresh is the POR trigger condition, and a single RTC write cannot keep the display going. To keep showing the current time, that reset must be eliminated: check the power supply (battery/contact/screen load) or switch to a refresh method with lower peak current (the minute build's partial refresh), and make cold start start the RTC automatically. All of this requires the user's confirmation and measurement conditions.

After the 14:10 recovery the RTC ran and the user confirmed the panel showed 14:10. A 14:15:40 read-only sample found the device had **just reset**: elapsed=128 ms, diag=0, RTC_CR0=0, RTC stopped at 14:15:00 ([log](SWD-C1-24ec12e3-watch-20261227-141620.jsonl)). The first sample of the [14:15 background observation](SWD-C1-24ec12e3-after1415-20261227-141540.jsonl) was likewise elapsed=128 ms, POR.

That is, the whole-5-minute (14:15) full refresh and the POR reset happened together: the refresh pulled the supply down, and with LVD off the chip reset directly, the RTC control registers cleared, the firmware returned to cold-start edit mode, and the screen got stuck on 0x04 again. **This is why the 14:10 recovery could not persist.** A single RTC write only restores things temporarily.

## 2026-12-27 13:39 Read-only diagnostics (DSH takes over)

The user confirmed USB connected, the same three wires, and the battery installed. The read-only path was checked first: `_Port` in [cw32_memap.py](../tools/cw32_memap.py) only configures DP SELECT/CSW/TAR and reads AP DRW, with no core halt, reset, or target write; offline Python 87 items and the C core tests pass.

[Read-only log](SWD-C1-24ec12e3-watch-20261227-133954.jsonl), [time series](SWD-C1-24ec12e3-timeseries-20261227-135551.jsonl), and [full register probe](SWD-C1-24ec12e3-readonly-20261227-135344.jsonl):

- The board still has 24ec12e3, load segment SHA-256 `8475e146…`, consistent with the archive
- The MCU ran continuously: elapsed_ms increased monotonically over 70 seconds, no new reset; diag=5 (DISPLAY_STOP), tick=4000
- RTC stopped: CR0=0, CR1=0, IER=0, PSC=0x3fff; DATE=`0x1261221`, TIME=`0x291817`, residual value 2026-12-21 21:18:17 (12-hour PM encoding)
- RESETFLAG=`0x1` (POR only); LVD CR0/CR1/SR all 0 (LVD off, no flags)
- editor=`0x106` (PH_SMILE, cold=1), pending=`[2026,12,21,21,18]`, last_success all 0
- Screen stage=6 (POWER_WAIT), command=`0x04`, mode=2 (FULL); GPIOA IDR=`0x188`, PA01 (BUSY) reads low, PA02 (RST) low

Source review: `c1_stopped_clock(por=1, cr0=0…)` in `minute_clock()` holds, entering cold-start edit mode to wait for a key; the screen sent 0x04 during a draft full refresh, then waited on BUSY, timed out after 10 seconds, and entered PH_RECOVER; recovery depends on the whole-5-minute minute event, and the stopped RTC means that minute event is missing, so the screen sits in the reset state. **The stopped clock and the frozen screen share one root cause.**

The photo path the user gave, `D:\yunze\LANDrop\IMG_6195.jpeg`, does not exist; the described image matches the `ph_cold_editor` default draft 2026-12-15 00:00, so it may be a leftover old frame and cannot be used to judge the current internal state.

Unverified: screen startup loaded voltage, battery terminal voltage, actual BUSY waveform, POR trigger conditions. Restoring real timekeeping requires an RTC write and a soft reset, authorized separately.

## 2026-12-21 21:18 Rollback to the whole-5-minute full refresh build

The user agreed to try 24ec12e3 and accepted a full refresh every 5 minutes with a retry at the next whole-5-minute mark after a failure. This build has real screen updates in its history and has also shown startup timeouts. Its 64 KiB image differs from 268c2265 by 286 bytes across pages 10 and 9; after the checks, the two pages were replaced under a single authorization. Offline Python 87 items pass.

The [flashing log](SWD-C1-24ec12e3-rollback-pages-10-9-once-20261221.jsonl) shows the pre-write full image matching 268c2265, the RTC still stopped, and the screen isolated. 128 samples at the nominal 2.6 V range at rest, and 16 before and 8 after each page write, reported no low voltage. Pages 10 and 9 were committed once each at 21:17:39 and 21:17:41, then locked back and verified page by page. At 21:18:13 the full 64 KiB readback matched 24ec12e3, with 64,512 bytes outside the pages unchanged. At 21:18:16 the RTC was started and calibrated, locked back and read back on the same second, and the session ended after one soft reset.

[Post-reset read-only](SWD-C1-24ec12e3-watch-20261221-211822.jsonl) matched the 24ec12e3 load segment. First run count 252 ms, power-on reset flag 0x1, RTC stopped, residual value decoded as 21:18:17. The screen waited 10 seconds on 0x04 at power-up and timed out, no frame completed, SPI off. The loaded voltage of this screen startup was not measured, the time was not recalibrated, no refresh was triggered, and communication was exited. Battery-independent startup and loaded-supply comparison to follow, see D-053.

## 2026-12-21 21:12 Rollback to the normal minute build for comparison

The user asked to switch versions for an experiment; a separate authorization rolled back from 45d4b676 to 268c2265 using the existing three wires, writing only page 1 once, then calibrating, soft resetting once, and doing a read-only recheck. The two 64 KiB images differ only in 60 bytes within page 1. The previous build keeps the V10.1 UI, partial refresh every minute, and full refresh on the hour, without entering normal sleep while waiting. The rebuilt ELF as a whole file differs from the historical archive summary, but the two PT_LOAD segments are byte-for-byte equal by physical address. The write used the verified archived old page. Offline Python 87 items pass.

[Pre-rollback read-only](SWD-C1-45d4b676-watch-20261221-210924.jsonl) showed 45d4b676 still with a stopped clock, the screen timing out after 10 seconds waiting on 0x04 at startup. In the [rollback log](SWD-C1-268c2265-rollback-page1-once-20261221.jsonl), the pre-write full image matched 45d4b676; 128, 32, and 16 samples at the nominal 2.6 V range at rest, before the write, and after reported no low voltage. Page 1 was erased and written once at 21:11:24, and the lockback and single-page readback passed. At 21:11:56 the full 65,536 bytes matched 268c2265 byte for byte, with 65,024 bytes outside the page unchanged. At 21:11:59 the RTC was calibrated and locked back, read back on the same second, one soft reset was sent, and the session ended.

[Post-rollback read-only](SWD-C1-268c2265-watch-20261221-211211.jsonl) confirmed 268c2265 was running. First count 252 ms, power-on reset flag seen, RTC stopped with the residual value decoded as 21:12:00. The old build still timed out after 10 seconds waiting on 0x04 at power-up, no frame completed, SPI off. Communication was exited without additional calibration or refresh. The loaded voltage during power-up was not measured this time; both builds reproduce the startup timeout, so the cause cannot be located from this. See D-052.

## 2026-12-21 21:01 Rewriting the same build again

The user confirmed separately to erase and write page 1 once more and write back 45d4b676. [This session's record](SWD-C1-45d4b676-repeat-page1-once-20261221.jsonl) shows the pre-write full image and the RTC stopped-clock residual value matching, with the MCU counter continuous. 128, 32, and 16 checks at the nominal 2.6 V range at rest, before the write, and after reported no low voltage. Page 1 was committed once at 21:00:28, readback succeeded, and it was locked back. At 21:01:00 the full 64 KiB readback matched, with nothing outside the page changed. The RTC was left stopped, one soft reset was sent at 21:01:01, and the session ended. The target board was not connected again, so the post-reset on-board RTC and screen registers were not read. The user reported the screen still had not refreshed, and confirmed checking the screen power-up supply first.

## 2026-12-21 20:55 Same-build single-page rewrite and post-reset recheck

The normal-sleep minute build was rebuilt, 48 vectors passed, and the CW32 SDK RTC comparison warning remains. The ELF is byte-for-byte identical to the archived 45d4b676, the 10,768-byte load segment hash matches today's on-hardware reading, and the difference is 0 pages. Offline Python 87 items pass. The user then explicitly authorized keeping the current wiring to check the power supply and actually rewriting page 1 once, with RTC recalibration as needed after verification and one soft reset.

In the [erase/write record](SWD-C1-45d4b676-rewrite-page1-once-20261221.jsonl), the pre-erase 64 KiB matched the archive. The screen was isolated; 128, 32, and 16 checks at the nominal 2.6 V range at rest, before the page erase/write, and after showed no low voltage. The samples did not cover the erase/write pulse or the screen startup. Page 1 (0x200 to 0x3FF) was committed once at 20:53:18, and readback and lockback passed. At 20:53:50 the full 65,536 bytes verified consistent, with 65,024 bytes outside the page unchanged. No configuration or protection bits were written. The Flash clock configuration was restored and low-voltage detection disabled. Halting the core left the RTC about 40 seconds behind; at 20:53:53 it was recalibrated, locked back, and read back on the same second, then one soft reset was sent and the session ended.

[20:55 read-only recheck](SWD-C1-45d4b676-watch-20261221-205528.jsonl) matched the firmware load segment after flashing. First count 252 ms, power-on reset flag seen, RTC stopped, residual value decoded as 20:55:02. The screen timed out after 10 seconds waiting on 0x04, no new frame completed, SPI off. The cause of the power-on reset and the stopped clock could not be determined, and the loaded voltage was not measured during this startup. The recheck session was exited with no further erase/write, calibration, reset, or proactive refresh. Next, check the loaded supply first, see D-050.

## 2026-12-21 20:47 New battery: single calibration and on-panel attempt

The user confirmed keeping the original three wires and powering the clock from the new CR2032 only; this session was limited to one SWD read-only authorization, then a separate authorization for one RTC calibration and one low-voltage-protected on-panel refresh. The [read-only record](SWD-C1-45d4b676-watch-20261221-204325.jsonl) matched the 10,768-byte load segment of 45d4b676. Two samples confirmed the calendar had stopped. The cold-start screen's 0x04 power-up wait ran from device count 344 to 10344 ms, then timed out with SPI off and no frame completed. The low voltage at first startup was not measured.

The [first pre-calibration check](SWD-C1-45d4b676-new-battery-clock-frame-once-20261221.jsonl) treated the historical reset indication of the first DHCSR as a new reset and exited before writing. This was corrected to combine the absence of a reset in the following DHCSR with the continuity of the run counter. The [formal session](SWD-C1-45d4b676-new-battery-clock-frame-20261221.jsonl) wrote the RTC once at 20:46:36 and locked back, reading back on the same second. The RTC subsequently crossed into 20:47, and 20:47:03 and 20:47:52 were read, both matching the host's Beijing time.

The screen reported no low voltage in 32 samples at rest. Readback confirmed a 356-byte guard program and a 60-byte record area; at 20:47:12 it switched to the real-time clock view and committed once. While the screen waited on 0x04 from 230440 to 230472 ms, the MCU VDD low voltage at the nominal 2.6 V range was detected, SR=2, reason=1. No image was transferred and the success frame count was zero. SPI and low-voltage detection were off, the minute notification was still masked, and communication was exited. No erase/write, reset, or refresh retry.

Offline Python 87 items pass, and three session logs from this run were also reviewed. Loaded low voltage still occurs after the battery swap; the actual battery terminal or board voltage was not measured, so the battery holder, power path, or screen load cannot be isolated. Long-term timekeeping and continuous on-panel minute updates remain to be accepted. Next, check the loaded supply at screen startup, see D-049.

## 2026-12-21 Post-battery-swap connection precheck

The user reported swapping in a new battery and keeping the SWD, SCK, and GND wires, with the goal of restoring the on-panel Beijing time and continuous minute updates; buttons are on hold for now. IMG_6064.jpeg shows `00:00`, `TUE 26-12-15`, `349/365`, and the year underline, consistent with the firmware cold-start calibration screen. The photo records only the visible frame and was not used to judge the RTC or the loaded voltage.

Windows's HID interface list shows one expected C251:F001 MI_02. No HID device was opened and no SWD was initiated at this stage; there were no on-board register readings, and no calibration, refresh, or erase/write. The user then confirmed that USB connects only to the PC and the DAPLink, that the clock board is powered by the new CR2032 alone, and that 3V, 3V3, and RST are left empty. The user finally asked to keep the wiring and continue PC debugging. Reviewing the included manual and public material still leaves no basis for the actual SWD signal levels and target-board compatibility of this unit, so proactive communication is paused. No independent calibration was performed. Once the conditions are met, check the RTC, screen state, and firmware identity read-only. The new battery's loaded behavior and continuous minute updates remain to be verified.

Offline Python baseline 87 items pass; the local 45d4b676 ELF and the factory backup ZIP SHA-256 both match their respective records.

## 2026-12-20 22:02 One-frame attempt after communication ended

The user had no new battery, authorized one delayed refresh and a read-only recheck, and separately authorized calibration only after confirming the clock had stopped and the screen had stopped transmitting. The [single request](SWD-C1-45d4b676-detached-frame-once-20261220.jsonl) ran 32 checks at screen rest, all normal; the 504-byte temporary program and the 64-byte record area were checked, and the wait that reduces scheduling overhead was reused. Committed at 22:01:07.361, communication exited at 22:01:07.379. The device counter was then 1222472 ms, and the expected next 4-second wake was 1226472 ms. The physical wiring was not removed.

In the [read-only recheck](SWD-C1-45d4b676-watch-20261220-220152.jsonl), wait_ms matched the expected wake count, target 22:01, low-voltage detection from 1226502 to 1226553 ms, stopped at CONFIGURE, command field 0, SR=2, reason=1, power_checks=0. No 0x04 or image had been sent yet, and completed frames were zero. 22:01:58 and 22:02:04 were both on the same second as the host's Beijing time; conditional calibration was not performed. SPI and low-voltage detection off, minute notification still off, debugging exited, and the temporary HID entry withdrawn. The MCU was not reset, nothing was erased or written, the calendar was not changed, and no automatic retry occurred. The temporary callback is lost on reset.

Python test baseline 85 items, with added delayed-timing and on-hardware record assertions. Next, compare the power supply or check the battery holder contact, confirming power-off step by step before any operation. The actual battery terminal voltage was not measured, and the faulty part and the panel were not confirmed. See D-048.

## 2026-12-20 21:55 Request to display the current Beijing time

The [on-hardware record](SWD-C1-45d4b676-display-after-2138-once-20261220.jsonl) shows no low voltage in 32 samples at rest. At 21:55:05 it switched from the cold-start draft back to the clock view and committed one full-screen display. Target 21:55, 0x04 power-up wait count from 862440 to 862472 ms, SR=2, reason=1. OLD_FRAME and NEW_FRAME had not been reached, and completed frames were zero. At 21:55:22 the RTC matched the PC's Beijing time to the second; SPI and low-voltage detection were off, minute notification was not enabled, communication was disconnected, and the temporary HID entry was withdrawn. No erase/write, MCU reset, calibration, or automatic retry. The temporary state is lost on reset.

Using c1_pixels, a [296×152 preview](../build/c1-20261220-2155.png) was generated on the PC from this session's pending data, showing SUN 26-12-20, 354/365, for offline checking only. Python test baseline 83 items. Power-supply comparison, on-panel verification, and long-term timekeeping acceptance are still needed. See D-047.

## 2026-12-20 21:43 Another single-page rewrite and stopped-clock recovery

The user confirmed the original three wires and separately authorized a single rewrite and a conditional post-reset RTC recovery. The [flashing log](SWD-C1-45d4b676-after-light-page1-once-20261220.jsonl) shows page 1 written and verified by lockback at 21:38:18, the full image consistent at 21:38:49, and 65,024 bytes outside the page unchanged. 128, 32, and 16 low-voltage checks at rest, before the write, and after reported no alarms, and the samples did not cover transients or screen startup. After halting the core there was a 39.446-second difference; at 21:38:52 it was recalibrated and locked back and one soft reset was sent, ending communication.

The [21:40:49 read-only recheck](SWD-C1-45d4b676-watch-20261220-214049.jsonl) confirmed the load segment matched, first count 255 ms, power-on reset flag 0x1, RTC stopped, residual value 21:38:58. The screen timed out after 10 seconds waiting on 0x04, SPI off. The second authorization's condition was met, and [at 21:42:16 the RTC was started and locked back only](SWD-C1-45d4b676-post-light-rtc-once-20261220.jsonl). After exiting debugging it crossed 21:43, and [21:43:37 and 21:43:43](SWD-C1-45d4b676-watch-20261220-214331.jsonl) were both on the same second as the host's Beijing time. Cold-start waiting, no success frames, minute notification off. Debugging communication ended and both temporary entries were withdrawn. Python baseline 81 items, rising to 83 after added state checks and on-hardware record assertions. Long-term timekeeping, the panel, and the cause of the stopped clock were not verified. Next, prioritize a power-supply comparison. See D-046.

## 2026-12-20 21:31 Fewer calendar reads during the wait, still low voltage at 32 ms

Tried once more at the user's new request. The [temporary program](../tools/c1_light_once_1220.py) reused the previous low-voltage detection. It only reduces repeated scheduling inside POWER_WAIT, keeping the original check interval, timeout, and sleep. Temporary RAM code 504 bytes, record area 64 bytes, both read back and checked. All of build_c1_wait.build's guard, recovery, detail, fields, light, and once parameters are True. 0/32 low voltage at rest.

The [on-hardware record](SWD-C1-45d4b676-light-frame-once-20261220.jsonl) shows one commit at 21:31:11, display target 21:31. The new wait function ran 32 checks, the 0x04 wait count from 1206569 to 1206601 ms, SR=2, reason=1, completed frames zero. SPI and detection off, minute notification still masked. At 21:31:28 the RTC matched to the second, communication was exited, and the temporary HID entry was withdrawn. No calibration, flashing, MCU reset, or automatic retry. The temporary callback is lost on reset. Python baseline 79 items, with added simulation and on-hardware record tests; the single-shot mode C screen simulation passed. A power-supply comparison is needed next; the actual current, battery voltage, and the failed part were not determined. See D-045.

## 2026-12-20 21:24 Single screen recovery stopped by low voltage

The user confirmed the original three wires unchanged and only one refresh was attempted. The [on-hardware log](SWD-C1-45d4b676-single-frame-once-20261220.jsonl) shows 32 normal samples at rest; after switching back to the clock view, one commit at 21:24:05, and MCU low voltage detected at the 32nd ms of the 0x04 wait. No success frames, SPI and low-voltage detection off, minute notification not enabled. At 21:24:22 the clock matched to the second, communication was exited, and the temporary entry withdrawn. No flashing, MCU reset, calibration, or retry. See D-044. The next step is still an independent power-supply comparison; the panel, long-term timekeeping, and the faulty part were not verified.

Offline baseline 77 items; after adding single-shot triggering, precheck abort, and on-hardware record assertions, Python passes 79 items. Both the normal minute build and single-shot mode screen C simulation tests pass. All of [the build script's](../tools/build_c1_wait.py) guard, recovery, detail, fields, and once are True, producing guard-once.bin. Only temporary state callbacks were used, and both the 356-byte code and the 60-byte record area were read back and verified. The temporary callback and the refresh-stopped state are lost on reset.

## 2026-12-20 21:15 Same-build single-page flash completed, RTC restored separately after reset

The user then confirmed that the same build should actually be written. The [on-hardware record](C1-SLEEP-2026-12-20.md) shows page 1 erased and written once, lockback and full-image comparison passing. After the 21:10:49 recalibration and soft reset, the power-on reset flag, stopped clock, and screen power-up timeout appeared again. Under a further authorization, at 21:14:28 the RTC was started and locked back only; after exiting, it crossed a minute independently, and 21:15:43 and 21:15:49 matched the Beijing time converted on the PC. Communication was exited and both temporary entries withdrawn. No forced refresh and no erase/write retry. With no new battery, a power-supply comparison, long-term timekeeping, and on-panel verification remain. See D-043.

## 2026-12-20 21:03 Pre-flashing comparison, program unchanged

The user asked to start flashing. Re-ran `python -B tools/build_arm.py --bringup --minute --sleep`; 48 vector checks passed and the ELF matched the archived 45d4b676. The 10,768-byte load segment matched the archive byte for byte, the SHA-256 matched [this session's on-hardware reading](SWD-C1-45d4b676-watch-20261220-210250.jsonl), and 0 of the 22 involved pages needed updating. The rest of Flash was not re-read. Python tests 75 items pass.

The RTC advanced from 21:02:56 to 21:03:01, with the second read crossing a second. The cold-start display was still stuck after the 0x04 timeout, SPI off, minute notification not enabled. Communication was exited at 21:03:02. No erase/write, reset, further calibration, or forced-refresh request. The user confirmed there is no new battery, so an independent power-supply comparison and on-panel verification remain. See D-042.

## 2026-12-20 21:00 Clock stopped again; calibration only

The user confirmed keeping the original wiring and the same CR2032, prioritizing restoring Beijing time, with no forced refresh. The [on-hardware record](C1-SLEEP-2026-12-20.md) shows the clock's residual value stopped at 16:12:20 and the cold-start screen timing out at power-up. A single calibration and lockback at 20:57:22; after exiting communication it crossed two minute boundaries, and the 21:00:02 and 21:00:08 readings were both on the same second as the Beijing time converted on the PC. The screen still showed the old image and the app was in cold-start waiting. Communication was disconnected and the temporary entry withdrawn. No firmware flashing or forced refresh. Python baseline 74 items, rising to 75 after an added on-hardware log test. Long-term timekeeping and the panel were not accepted. Next, compare the power supply with an unused CR2032, confirming power-off step by step before any operation. See D-041.

## 2026-12-20 16:00 Low voltage measured at screen power-up

[The two separately authorized memory experiments](C1-SLEEP-2026-12-20.md) have ended. At 15:50 it switched from the cold-start draft back to the real-time clock; the first attempt exited because the detection program compared reserved bits. After the fix, the 15:59 retest found MCU VDD low voltage at the nominal 2.6 V range about 32 ms into the screen's 0x04 power-up wait, and refresh stopped before any image was transferred. At 16:00:16 and 16:00:22 the RTC was rechecked and matched Beijing time to the second, with no refresh retry. The calendar, MCU reset, and flashing were untouched. Both temporary write entries were removed and debugging exited. The refresh stop is lost on reset. The user has no spare battery or meter, so the next step is a power-supply comparison with an unused CR2032 to separate the battery, the contact, and the screen load. See D-040.

## 2026-12-20 15:31 Single-page update and final calibration

[Full record](C1-SLEEP-2026-12-20.md). The normal-sleep minute build changes only page 1, which was locked back and verified over 64 KiB. After the 15:22:50 recalibration, one soft reset was sent. The user saw the old image. The 15:27 recheck found a power-on reset, a stopped clock, and a screen power-up timeout. Under a further authorization, at 15:30:01 the RTC was restarted and locked back only, with no reset or refresh triggered. After exiting debugging it crossed 15:31, and 15:31:28 and 15:31:34 matched the host's Beijing time to the second. The screen was still isolated and minute notification not enabled. Long-term timekeeping, on-panel minute updates, the on-the-hour hourglass, and battery life were not verified. Next, check the loaded voltage and power-supply contact first. See D-038 and D-039.

## 2026-12-20 Beijing time restored, screen experiments stopped

[On-hardware record](C1-MINUTE-2026-12-19.md) and [decision D-037](DECISIONS.md). In the user's photo the hourglass, date, and hour are still visible, with ghosting on the minutes. At 14:40 the connection found the clock still stopped since the previous night. At 14:49:16, under a single authorization, it was calibrated and locked back and soft reset once; the first screen timed out at power-up and minute notification was paused. After exiting, the times read at 14:50 and 14:56 matched the host's Beijing time.

Under a further authorization, a normal wait and precheck were loaded into RAM, and at 14:56:22 a single screen recovery was requested. The detection program reported an anomaly during configuration, before the power-up command, so no conclusion about this loaded voltage was reached. At 14:57:29 the clock matched to the second, the display was stopped, detection was off, and the debug session had exited. No further calibration, reset, or Flash write. This refresh stop is not retained after a restart. The added detailed diagnostics were verified offline only; the hardware still needs its loaded supply and detector configuration checked separately. Python 61 items, with two minute builds and the historical optimized build core regressions passing.

## 2026-12-19 Minute build write and recheck

After the pause, the user chose the minute build instead. Pages 10 and 9 were each erased and written once, full-image verification passed, and the original pages were kept. Recalibrated at 22:09:13; at 22:10 and 22:11 the controller reported partial refresh complete. After exiting debugging the panel misbehaved, the clock control reset, and the residual time decoded as 22:12:01. See [program and on-hardware verification](C1-MINUTE-2026-12-19.md). The original normal full-refresh-every-5-minutes policy was dropped; the 5-minute mark in the firmware is now used only for fault-recovery timing.

## 2026-12-19 Auto-refresh paused

**Verified and exited at 21:52:48.** In the [post-pause read-only recheck](SWD-C1-24ec12e3-watch-20261219-215236.jsonl), two RTC samples matched the host's Beijing time to the second, it had independently crossed 21:50, and the screen's commit start, counter, and pending frame were unchanged. The temporary goal of keeping only internal timekeeping was achieved, and long-term drift was not measured. The wiring is treated as live.

The user confirmed first letting the RTC keep Beijing time while the screen and hourglass keep the old image. At 21:47:35, [only the RTC minute notification was paused in the MCU's interrupt controller](C1-CLOCK-2026-12-19.md#2147-只保留内部走时), keeping the buttons; at 21:47:41 the clock matched the host's Beijing time to the second. No further calibration, refresh, reset, or flashing. The original firmware behavior returns after a restart. See [decision D-035](DECISIONS.md).

## 2026-12-19 White screen, stopped clock, and loaded low voltage

**21:41:12 phase record.** The RTC matched the host's Beijing time to the second, and it had crossed four whole-5-minute marks (21:25, 21:30, 21:35, 21:40), with none of the four refreshes completing. The user last saw 21:23. Under a further authorization at 21:38, byte-by-byte sending of startup parameters was tried in RAM; by 21:40 all 27 bytes had been sent, the 0x04 power-up still timed out, and it automatically fell back to the original send method. [This session's record](C1-CLOCK-2026-12-19.md#2140-传输对照结果). The wait callback is still in RAM and is lost on restart. All one-off operations have ended; the debug session is disconnected but the physical wires are still treated as live. There is no spare battery or meter. If screen debugging resumes later, the screen's loaded supply and the debugger's influence should be checked first. On-panel whole-5-minute, on-the-hour hourglass, and long-term standalone timekeeping acceptance remain incomplete.

**21:23 temporary normal-sleep trial.** The user had no spare battery or meter and kept the original wiring. Under a separate authorization, calibration, lockback, and a soft reset were each performed once again according to Beijing time; after the first refresh completed, a [240-byte in-memory wait program](C1-CLOCK-2026-12-19.md#2123-临时普通休眠对照) was loaded. Debugging exited at 21:23:20, and after 21:25 the user saw 21:23. The first whole-5-minute attempt did not pass. Flash was unchanged.

Before exiting at 21:12:44, the user saw 21:02, and the 21:05 completion mark failed on-panel acceptance. There was no debug session from 21:05:19 to 21:12:32. The [read-only recheck](SWD-C1-24ec12e3-watch-20261219-211232.jsonl) first sample showed a run count of 252 ms, the RTC stopped, and the residual time corresponding to 21:10:03. The second cold start timed out during the screen's power-up wait, and the session was released. Continuous timekeeping and a successful full refresh every five minutes both fell short. Check the screen's startup power first.

See [the full record and on-hardware logs](C1-CLOCK-2026-12-19.md) and [decision D-032](DECISIONS.md). The user confirmed keeping the original three wires, battery, and USB. After calibration at 20:37 and a whole-5-minute full refresh at 20:40, debugging exited; the user reported a white screen, and at 20:46 the RTC was found stopped with a startup count of only 253 ms. At 20:53 one screen power-up comparison found no low voltage in 32 samples at rest, but 1394 of 1440 samples after the recovery request showed low voltage. At 21:02, under a separate authorization, a brief core halt and calibration restored the panel. At 21:05 the firmware reported a completed full refresh. Firmware was not erased or written and protection was not modified.

Both host renderings of 1510 frames each had zero pixel differences, and the clock scheduling produced 288 full refreshes. The host screen comparison was corrected, log checks and an optional 48-row chunked experimental build were added, and the default load segment matches the archived on-board version. Long-term battery life, crystal deviation, running with the wires removed, and standalone battery voltage were not measured on hardware.

## 2026-12-18 Continuing recovery at the whole-5-minute mark after a screen timeout

The [previous build's](C1-FIVE.md) 21:05 full refresh and 21:06 supplementary refresh did not complete; at 21:10, under a single user authorization, a RAM recovery was requested and the firmware recorded completion. The screen fault scheduling was changed per the user's new choice, dropping the sub-minute supplementary refresh. Cross-compilation passed and no simulation was run. [This session's record](C1-PERIODIC.md) includes the build and on-hardware logs. Pages 21 through 0 were each written once, 54768 bytes from offset 10768 were unchanged, Beijing time was recalibrated at 21:17:34, one soft reset, and the first full refresh completion mark was 21:17. Buttons and voltage were not tested.

After the write session ended, the 21:20 and 21:25 attempts did not complete, and the user saw 21:17. After reconnecting read-only without intervening with the MCU, it automatically recovered from the previous stopped state at 21:30, and the user confirmed 21:30 was displayed. The session was exited at 21:30:16.

## 2026-12-18 Five-minute build written successfully

See [the five-minute build record](C1-FIVE.md) and the [flashing and calibration log](SWD-C1-fa27056f-pages-20-to-0-once-write-2026-12-18.jsonl). On reconnecting at 20:54 the run count had reached 486324 ms. Pages 20 through 0 were each written once, with 54804 bytes unchanged from offset 10732. At 20:56:07 the RTC was started and Beijing time written, then one soft reset. The first refresh recorded 20:56, then held for three minutes, and at 21:00 a full refresh happened automatically; the user confirmed the panel's time and background color were normal. No button or voltage tests were done.

## 2026-12-18 Pre-write check for the five-minute build

[On-hardware record and image verification](C1-FIVE.md). The normal timekeeping refresh policy was changed at the user's request, cross-compilation completed, and no simulation run. On two read-only occasions the run counter went backwards and the RTC stopped; the second time the screen power-up timeout was seen. The session was released with no core halt, calibration, reset, or erase/write. The new battery's standalone startup showed no refresh. After the user reconnected the three wires and USB, the first on-hardware measurement of the MCU count was only 233 ms and the RTC had not started. At 20:45:56 the [five-minute build on-hardware flashing session](SWD-C1-fa27056f-pages-20-to-0-once-2026-12-18.jsonl) began, and the old firmware's full 64 KiB comparison passed. The MCU ran from power-on again, the screen's first power-up timed out, and the tool stopped and exited before halting the core. Nothing was erased or written and no calibration was done. That session did not change the on-board program or the backup. The successful write is described above.

## 2026-12-17 Recheck after reconnecting

[This session's on-hardware record](C1-RESUME.md#重新连接后的普通走时). At 21:23, Beijing time was kept with one soft reset; the firmware recorded the first refresh, the 21:24 partial refresh, and the 21:25 full refresh as complete, the 21:26 attempt failed, and the 21:27 automatic supplementary refresh completed. After consecutive failures at 21:28 and 21:29, refresh stopped again. At 21:29:18 the RTC matched the host's Beijing time to the second; no reflashing or calendar change, and no button tests. The most recent firmware completion record cannot serve as on-panel acceptance.

## 2026-12-17 Normal timekeeping restored only

Button testing stopped at the user's request. After [keeping the RTC with one soft reset](SWD-C1-f5a8c0e7-clock-resume-2026-12-17.jsonl), the firmware marked the 21:13 first refresh complete, but the panel photo IMG_6032.jpeg was still the gray-background 20:43. The [21:15:16 readback](SWD-C1-f5a8c0e7-clock-minutes-2026-12-17.jsonl) matched Beijing time, and auto-refresh had been paused again by the power-up wait timeout. The calendar was not rewritten and nothing was flashed. SWD was released and the session ended. Next, verify normal display and continuous minute updates first; see the [on-hardware record](C1-RESUME.md) for details.

## 2026-12-17 Beijing time and on-panel verification

- Beijing time saved at the 20:35 whole minute. The user confirmed the 20:36 minute update succeeded, and after 20:43 the panel kept that time with a grayish background. The firmware-marked 20:58 full refresh did not match the hardware. The [21:08:19 actual read](SWD-C1-f5a8c0e7-glass-check-2026-12-17.jsonl) matched the host's Beijing time to the second. The RTC kept running, auto-refresh had stopped, and the calibration and SWD sessions were exited.
- [Buttons and refresh record](C1-RESUME.md). There is evidence that long-pressing SET enters editing and long-pressing BACK triggers recovery, but visual button acceptance is incomplete. Partial refresh, editing, and the on-the-hour supplementary refresh all showed power-up wait timeouts. Forced refreshing is stopped for now; verify the panel under controllable conditions, and avoid blindly changing the time while the image is not updating. No new flashing or voltage detection was added.

## 2026-12-17 Stopped-clock calibration

- [On-hardware record and logs](C1-RESUME.md). At reset the counter had stopped while the date remained, the old build halted 2 seconds after startup, and the buttons were not yet initialized. The new build can enter calibration from the residual valid date plus hour and minute; after a soft reset the year draft was actually read as 26-12-17 08:35.
- On [sampling again](SWD-C1-f5a8c0e7-year-2026-12-17.jsonl) the run count was 229,658 ms, still in calibration and not yet committed, and the screen failure count was zero. At the user's request, this session's voltage detection and offline debugging were omitted. The host-side calibration cases were synced to the new function signature, and the new-build simulation tests were not run.
- Later calibration and panel results are in the section above. An actual power-cycle restart and long-term power consumption were not accepted.

## 2026-12-16 Glyphs, buttons, and screen recovery

- [Cold start and white bar record](C1-COLD.md). The two writes 24a4db5e and 7870ab48 were each authorized and both verified over the full 64 KiB. The four digits share one grid, the corner of the 7 is preserved, and the physical minutes have returned to position. The actual screen power-up wait still timed out, and there were background-color and ghosting anomalies during recovery.
- While the screen is faulty, the RTC and button handling keep running; if recovery still fails, auto-refresh stops. The previous build e243aedd was compiled but never put on a board, and its fix was merged into the December 17 build.

## 2026-12-15 20:43 Beijing time button build

- [This session's on-hardware logs and notes](C1-KEYS.md). Pages 0–19 were each authorized separately, once each, with 504 bytes kept at the end. The full 64 KiB region verified, was locked back, and soft reset, and the LSE wait passed. PB02 and PB03 pull-ups and both edges were checked, Beijing time was recalibrated, and both the 20:42 and 20:43 normal minutes have completion records. The factory dual backup was not modified. 10 log and image tests pass.
- Latest user feedback: during a partial refresh, the white of one vertical band is inconsistent with the rest of the screen, and the last digit looks like several blocks joined together. The transient during refresh, the local residual after refresh, and the glyph connections need to be distinguished. A short confirmation on the previous build cannot be expanded into long-term optical acceptance.
- Real cold start, button saving, power consumption, and battery life acceptance are not yet complete. A cold-start check must not be done by pulling the battery while SWD is connected and live.

## 2026-12-15 20:18 Partial refresh fix and on-hardware button tests

- [Fix, build, and on-hardware evidence](C1-DISPLAY-FIX.md). Pages 0–14 were actually written once, the 64 KiB readback matched, and the soft reset ran on its own after the crystal stabilized. The middle column of grains is uniformly 3×3. The up key PB03 and down key PB02 are both active low, and sampling was restored and read back afterward.
- The user chose long-pressing the up key to step through year, month, day, hour, and minute and save, short presses to increment/decrement, long-pressing the down key to cancel, and long-pressing the down key outside editing for a full refresh. Short underscores are used only in editing. The on-board d327f95e does not yet have these button functions.
- The earlier first-build minute-update confirmation is not enough to verify where a normal minute lands. Everything below is historical; read the versions and to-dos in it according to their own times.

## 2026-12-15 On-hardware flashing, diagnostics, and display confirmation

- See [the first flashing record and raw evidence](C1-FIRST-FLASH.md). The first-build ELF 041a3e35 was written, pages 0–15 once each, the full 64 KiB comparison passed, including the 116 bytes at the end of page 15. After restoring the page lock and configuration clock, one soft reset, diagnostic code 2. After the session was interrupted, completion was verified from the saved logs, with no rewrite.
- Under a further authorization, the retained RTC was verified to still be counting. A single debug session at 20:09 returned to the original clock check start point and then showed diagnostic code 3, recording the first frame success. The user confirmed the direction and the minute update. The date the device reported, 2027-01-01, differs from the PC date; no calibration was done this time. The debug-side parsing was corrected to the first-build ELF's short enum layout, and 4 on-hardware evidence checks pass.
- The [candidate build](C1-RTC-WAIT-BUILD-2026-12-15.txt) was cross-compiled with a time-limited RTC ready check and failure-reason recording, loading 7,564 bytes with 400 bytes of static RAM. The board still has the first build, and it cannot be assumed that a reset recovers on its own. The local archive is at build/cw32/commission/041a3e35. The UI and refresh policy were not changed.
- Next, confirm the date, time, and time zone the user needs. Later, verify autonomous startup, partial refresh and ghosting, low power, buttons, and cold-start time setting. Actual supply and signal margins still need measurement. Do not reset, power-cycle, change the time, or reflash on your own for testing.

The following are early records; old stop points and authorizations do not represent the current state.

## 2026-12-15 After 00:15: hardware checks and display development

- The user confirmed keeping the three wires and separately authorized this read-only sampling. The [on-hardware record](SWD-BOARD-2026-12-15.jsonl) shows LSE, 24-hour mode, the minute period, and PB02/PB03 pull-ups high. The SPI clock-off was not read. No peripheral clock, reset, pause, or flashing was changed. This authorization has been used.
- [Board-level evidence](C1-DISPLAY.md) records the 152×296 configuration, full and partial refresh timing, old/new planes, SPI multiplexing, active-low BUSY, and the source of the local waveforms in the factory firmware. The originals and ZIP hash checks are consistent.
- Implemented 152-byte chunk encoding, SPI output, partial-refresh reconstruction, BUSY timeout, screen deep sleep, the RTC minute IRQ, the startup vector, and the linker script. The encoder was verified directly on the host: 1,449 frames compared bit for bit and 1,152 partial-refresh comparisons passed. No device simulation was run, and the UI and refresh policy were not changed.
- The [build record](C1-BUILD-2026-12-15.txt) covers two ARM builds, 48 vector-table checks, ELF waveform inspection, and address coverage. The link dependency of the Thumb jump-table helper was fixed. Static RAM use is 392 bytes and load data 8,076 bytes. The original CW32 RTC source warnings are kept.
- Next, review recovery feasibility, page erase boundaries, and the power supply first. The 116 bytes at the end of page 15 are not in the new image and contain non-empty factory data. No actual erase/write authorization yet. The first on-board run must verify RTC retention conditions, direction and polarity, partial-refresh consistency, power consumption, and exception handling. Button operation and cold-start time setting are still to be implemented. The earlier backup operations and tests are historical records.

## 2026-12-15 On-hardware backup and board-level driver preparation

- [On-hardware evidence and timing](SWD-2026-12-14.md) · [local archive and recovery boundary](../backup/README.md). DPIDR 0x0BC11477, AP IDR 0x04770031. The factory fields confirm CW32L010F8U6, 20 pins, 64 KiB Flash, and 4 KiB SRAM. The debugger was set to 100 kHz with zero retries. At the first identification on 2026-12-14 23:59 the Flash configuration clock was off and no attempt was made to read the main region.
- At 2026-12-15 00:02 the user explicitly authorized turning the clock on temporarily for this session and restoring it. Measured AHBEN 0x30 → 0x32 → 0x30, CR1 0 (Level0), SDKCFR 0x7F. Two reads from 0 to 0xFFFF, 65,536 bytes each. SHA-256, byte-for-byte saved-file comparison, and an independent Windows recheck passed. The debug request was withdrawn and the session disconnected at 00:03:24. The local ZIP recheck passed, and no off-site copy was made. Nothing was erased, flashed, unlocked, protected-modified, reset, or UID-read. No simulation was run.
- [HID](../tools/dap_info_windows.py), [SW-DP](../tools/swd_id.py), [MEM-AP](../tools/cw32_memap.py), and the existing session and archive programs are connected. Writing the clock is forbidden by default. This authorization has been used and is not repeated automatically. The identification phase and the backup phase are kept in separate directories.
- Added the [C1-0266 input code](../firmware/c1_0266.c) and header. It uses the CW32 headers to read the already-enabled 24-hour RTC, dual-reads per manual §10.3.6 with rollover detection, and checks BCD, seconds, and the full date. It reads PA01, PB02, and PB03 configured as digital inputs without inferring active levels. The project's 2000–2099 year convention applies. No GPIO, clock, or RTC writes were configured.
- [Arm cross-compilation](ARM-2026-12-15.txt) and relocatable linking succeeded, adding 332 bytes of board-level object text, linked with the app to 3,925 bytes. This figure excludes startup and the full runtime library. The CW32 original RTC library's uint8_t range warning remains. No custom code was run on the MCU and no flashable image was generated. The prototype, UI, and refresh policy are unchanged.

### Next steps

1. Keep the originals and assess the configuration, calibration items, and tools needed for independent storage and recovery. The two existing reads cover only the main Flash and do not constitute a verified recovery. Later access should also check the actual supply and signal conditions.
2. Approve the panel part number, resolution, waveforms, BUSY polarity, physical-key mapping, and RTC clock source before proceeding with startup, linking, RTC wakeup, display, and low power. The existing GPIO reads do not mean the buttons and screen are already usable.
3. The user's condition for reflashing after a failed backup was not triggered. The first actual flash needs a clear usable image, recovery plan, and authorization.

## 2026-12-14 23:49 On-hardware request and the blockers at the time (historical)

- [The latest record](SWD-2026-12-14.md) contains this round's real HID replies and Arm tool output. The user asked to back up directly and to use the tested custom firmware if the backup failed. The debugger is online and the user confirmed there is no new electrical basis. The target was not connected proactively. The backup did not start, and there are no failure or protection conclusions.
- The project has only the application library and relocatable objects, lacking startup, board-level drivers, final linking, and a tested custom image that can boot on this unit. Nothing was erased or unlocked. The conditional request above cannot be used for other images or to lift protection.
- Added the [MEM-AP read module](../tools/cw32_memap.py), completing the restricted packet format, checks, and chunked read logic. Only syntax and static checks were done; it was not simulated, run, or connected. This module requires a continuously valid, verified debug session and independent mapping checks; it is not currently wired to real HID calls. The previous 21 tests do not include this new module.
- Next, resolve the electrical compatibility issue in section 4 of [hardware.md](hardware.md) first, then approve the persistent session, debug-domain state, main-region mapping, and disconnect procedure. Do not use a single DP query made with pins released as a persistent session.

## 2026-12-14 23:44 Application layer and backup flow (offline only)

- The [application entry](../firmware/app.c) is wired to the existing RTC, screen, and sleep contracts. Minute wakeup, forced refresh, and time-setting commits can be handled together. On RTC read or alarm failure it chooses a time-limited sleep, and the screen wait deadline takes priority when it expires earlier. The bug where an RTC read failure cancelled the BUSY wait start point is fixed. No new button gestures and no physical driver assumptions.
- [Logical pixel output](../firmware/ui.c) supports row-by-row drawing by refresh mode. Full frame 400×200, 50 bytes per row. A normal minute outputs only the x=312, y=34, 72×45 region, 9 bytes per row. The actual panel window is to be confirmed. The V10.1 prototype, glyphs, hourglass, and refresh period are unchanged.
- The [backup flow](../tools/cw32_session.py) chains the read-only interface, model and protection checks, main-region mapping proof, two chunked reads, and the existing archive verification. It checks only by default. Simulated data passes and there is no actual target memory access backend. The factory firmware was not read out.
- The [test record](APP-TESTS-2026-12-14.txt) lists the normal and optimized host test sets, 21 Python tests, and cross-compilation results. The calendar spans 36,525 days, each set simulates 1,440 minutes, with 288 full refreshes and 1,152 partial refreshes. The row-composited results were first compared against rectangle drawing and then checked against the HTML prototype, with zero pixel differences in 1,510 frames per set.
- Arm compilation of 6 application modules and 6 vendor modules passed header and relocatable link checks. The static library is at build/cw32/obj/libpixel_hourglass.a. The merged application object text is 3,593 bytes; the runtime library, HAL implementation, stack, and runtime state are not counted. The known vendor RTC range warning remains. There was no startup, board-level linking, flashing, or USB operation.
- File changes include firmware's app.c, app.h, core.h, hal.h, ui.c, refresh.c; tools' build_arm.py, cw32_session.py, flash_archive.py; tests' run.cjs, test_app.c, render.c, check_cw32_headers.c, test_cw32_session.py; plus README, backup notes, progress, decisions, and test output. The next step still requires meeting the on-hardware prerequisites in "continue from here next time" below.

## 2026-12-14 23:25 Measurements after reinstalling the battery

- The [latest measurement log](SWD-2026-12-14.md) records this round's user feedback and the debugger's raw replies. The four Windows nodes are normal, the protocol reports 1.0 and capabilities 03. The debugger accepted the 100 kHz limit and zero-retry parameters. The SWJ_Pins zero output select mask was sampled once, returning 10 8f, with both SWCLK and SWDIO at logic high. This does not prove actual voltage, continuity, or a successful SWD connection.
- Updated tools/dap_info_windows.py and tests/test_swd_offline.py; reran the Python offline tests, all 16 pass. No DAP_Connect or target access command was sent. The prototype, firmware, and debugger firmware were not modified.
- The user has again checked the wiring themselves and confirmed it is correct, with no new photos, measurements, or same-unit electrical specifications. The wiring check is recorded per the user's confirmation. The electrical compatibility basis is still missing; adjusting while live is forbidden, and logic-level sampling must not replace voltage verification.

## 2026-12-14 23:23 Wiring update (historical)

- At 23:21:27 Windows had no matching node, but the user reported the USB plug was still attached. System records show the device reappearing at 23:21:31 and being removed at 23:23:02. The timestamps cannot determine the cause or the board's supply state; see the [measurement log](SWD-2026-12-14.md).
- After receiving the user's addition about the 3V wire, USB unplugging was confirmed first, and the battery stayed out. Only Windows history was checked; no command was sent to the debugger or the clock.

## 2026-12-14 23:19 USB reconnected (earlier information)

- The user confirmed the clock had no battery and that only GND, CLK, and DIO connected the debugger and the clock, lacking normal target power. The initial Windows check found four normal nodes, and the current HID tool successfully measured DAP_Info. The user was asked to unplug only USB, and the 23:21 recheck showed zero nodes. System state alone cannot confirm electrical disconnection. See the [end of the measurement log](SWD-2026-12-14.md).
- No DAP_Connect, SWD, unlock, erase/write, or chip read was performed. This round produced no target communication results. Do not drive the debug port proactively before a supply and level basis exists.

## 2026-12-14 Checks after wiring (earlier record)

- [This round's log](SWD-2026-12-14.md) covers the user's wiring, Windows enumeration, HID replies, the reason for stopping, and the power-down state. The user reported GND to the second GND, SCK to CLK, and SWD to DIO. RST, 3V3, and 3V are empty. The Windows recheck found four normal nodes, and C251:F001 MI_02 replied to DAP_Info, protocol 1.0, capabilities 03. No product firmware version. After unplugging, the corresponding Windows node was 0.
- Risk acceptance and authorization are recorded. The user has no multimeter and no additional electrical documentation. USB cannot determine signal voltage, bidirectional compatibility, or whether current could back-feed the CR2032. No SWD clock was sent to the target, so a failed connection or a protected chip cannot be determined. No automatic unlock, erase/write, download, or reset flow was run.
- The [target build tools](SOURCES.md) were prepared under authorization. Added tools/build_arm.py and tests/check_cw32_headers.c; Arm GNU 14.3.Rel1 compiled 5 application modules, 6 CW32 library modules, and header checks. The application and library objects were confirmed as v6S-M / Thumb-1. The 5 application objects total 2,789 bytes of text, excluding startup, linking, stack, libraries, and board-level drivers. Only the vendor RTC file retains one range-check warning, see D-015. No firmware image was generated.
- Modified tools/dap_info_windows.py and added tools/swd_id.py, tools/flash_archive.py, and tests/test_swd_offline.py. A 100 kHz single DP identification function and dual-read archive logic with prechecks are ready. Target MEM-AP transport is not implemented. The hardware has only run the entry that queries debugger info. Later changes are tested with simulated data. The entry, hardware, materials, backup, decisions, and ignore rules were updated.
- The [test output](TESTS-2026-12-14.txt) records the normal and optimized host test sets, both passing, with 1,510 V10.1 comparison frames each and 0 pixels of difference. 14 Python tests pass, covering simulated SWD responses, protection conditions, archive overwrite prevention, first-read failure, and dual-read mismatch. Synthetic data was not placed in backup. The V10.1 prototype, board-level interfaces, core code, and refresh policy are unchanged.

### The continuation plan at the time (superseded by the update at the top)

1. Check the [power supply and signal requirements](hardware.md) and the user's latest state first. Treat the setup as live and do not adjust while live. Prioritize obtaining the same-unit debugger output, the target VDD, and the back-feed prevention basis, or choose an SWD interface with a clear reference voltage and power-loss isolation specification. Also check the power-down clip wiring and ground wire. Do not clear the way based on protocol capability bits or by lowering the frequency.
2. Once the conditions are met and confirmed, review the first SWD operation, reading only the DP ID. Approve the subsequent AP read path, and check the signature, capacity, clock, protection, and mapping per the [backup plan](../backup/README.md). Stop on protection or any anomaly. Perform the independent dual read and verification only when all evidence is complete.
3. After the factory backup is complete, prepare startup, linking, RTC, SPI/screen, buttons, and low-power implementation, keeping the factory recovery assessment. Each write is authorized separately.

## 2026-12-14 Hardware handover (earlier phase-two record)

- The clock, debugger, and test clip all arrived. The user reported the factory clock powered by the CR2032 works normally and the clip fits mechanically. No multimeter. The DAPLink and the clock were not connected. Nothing was erased, unlocked, configured, or updated.
- Two hardware photos were checked and archived as-is, and the debugger's 5-page manual was reviewed. README, hardware, requirements, DECISIONS, PROGRESS, and the backup notes were updated, with [SOURCES](SOURCES.md) added along with 16 document copies and a hash manifest. The V10.1 HTML, firmware, and original tests are unchanged.
- The [hardware record](hardware.md) distinguishes on-board markings, enclosure inference, and measurements. PB03 (up key) is suspected to be SET and PB02 (down key) is suspected to be BACK. The full part number, actual screen, buttons, and clock source remain to be verified. Even connecting the three wires is paused without a reliable electrical basis.
- Local checks confirmed Windows 11 23H2, Node 24.20.0, Python 3.14.9, the project's Zig 0.13.0, Get-PnpDevice, Get-PnpDeviceProperty, and pnputil are available. No usable Arm GNU, Keil, CW32 SDK/DFP, pyOCD, OpenOCD, probe-rs, or other target tools were found in PATH, common directories, the uninstall list, or the current Python environment. No software was installed or downloaded and no system configuration was changed.
- Before the changes, the full normal-compilation test suite was rerun on the host. 36,525 days, 168 frame chunks/grains, a full day of 1,440 minutes, and fault simulation passed. The HTML comparison showed zero differences in 1,510 frames. Also, 5 sets of [HID tool offline tests](../tests/test_dap_info.py) pass, and running with no arguments by default refuses the query. SWD target communication and the target firmware were not measured.
- The user first confirmed the five-pin header was cleared, then confirmed connecting only USB and authorized Windows enumeration and independent debugger info detection. Added the [Windows query tool](../tools/dap_info_windows.py) and the [measurement results](DAPLINK-2026-12-14.md). All four relevant Windows device nodes were OK with problem code 0. CMSIS-DAP_LU (C251:F001) replied via HID MI_02, and CDC is COM6. Protocol version 1.0, capabilities 0x03 supporting SWD/JTAG, 64 bytes, 32 packets, with no product firmware version returned. No serial port was opened, no target connected, and no firmware changed. The current USB cable is verified.
- At the time the user confirmed the DAPLink USB had been unplugged from the PC, the LED was off, the header pins were empty, and the clock was powered independently. Phase-two detection had ended and is not revisited automatically. With no multimeter and no reliable level evidence, connecting the target is forbidden. Next, add vendor documentation and wiring evidence first.

## 2026-12-12 Phase-one record (historical)

The project root is the directory containing AGENTS.md, locally `D:\yunze\Documents\Codex\project\Pixel-Hourglass`. No .git was found in the directory. The old documentation already recorded the seller's confirmation of the pin pitch and SWD advice; this round checked and completed the purchasing, source attribution, and tool risks, and corrected the paths in the old progress table.

- The clock, the 鹿小班／绿深 black Type-C DAPLink, and the 2.54 mm I-header single-row 5P spring probe clip were all ordered and none had arrived. A USB-A to Type-C cable was on hand, awaiting data-capability verification. The seller confirmed the pad pitch and recommended SWD. The 5-page debugger PDF and 6 reference images were reviewed; see the [hardware record](hardware.md).
- The original project and backup notes were reviewed. The original C basic assertions and the 1,510-frame visual comparison passed. The main gaps are the missing minute-carry interface, asynchronous refresh result management, timeout recovery, and adequate regression tests.
- The prototype, PDF, and original images are kept. The HTML SHA-256 is `7a8b4d9b261011034174b9bba59c0e45f7ac244b885d0afef5138ef76a7fefe6`, consistent before and after the work.

## File changes

| Scope | Files and content |
| --- | --- |
| Handover | AGENTS.md, README.md, backup/README.md, and docs' requirements.md, hardware.md, PROGRESS.md, DECISIONS.md |
| Calendar and drawing | Modified firmware/core.c, core.h; added draw_internal.h, font.c, hourglass.c, ui.c. Kept the original glyphs and dot positions, added minute carry and row-by-row output |
| Scheduling and hardware interface | Added firmware/refresh.c, refresh.h, hal.h. Asynchronous commit, success snapshot, busy wait, timeout, limited recovery, stop on unavailable partial refresh |
| Tests | Extended tests/test_core.c; added test_refresh.c, render.c, compare.cjs, run.cjs. Added .gitignore to isolate local artifacts |
| Local artifacts | build contains the verified compiler package, unpacked directory, cache, test programs, a [sample image](../build/preview.png), and [this round's two test output sets](../build/test-results.txt). Another machine can retest per the README |

## Actual verification

Compiled with C99 on a Windows host. Before the changes, the original tests ran with `-Wall -Wextra -Werror`. After the changes, `node tests/run.cjs` and `node tests/run.cjs --optimized` both pass. Added `-pedantic -Wconversion -Wshadow`. On the first optimization attempt, NDEBUG was detected disabling assertions, and the tests aborted the build. `-UNDEBUG` and a compile-time check were added, and the normal and -O2 sets were rerun.

| Test item | Measured result |
| --- | --- |
| Date | Iterated all 36,525 days from 2000–2099 for weekday, day-of-year, midnight carry, and end-of-range rejection. Leap years, month ends, invalid year/month/day/hour/minute, and the day counts of 1900/2000/2100/2400 all pass |
| Drawing | 7 weekdays × 24 hours, checking grain distribution, totals, duplicate points, boundaries, date width, and 1-row or 7-row chunk assembly. The widest date is 144 and the time width is 153 logical pixels |
| HTML comparison | All 1,440 minutes of 2026-12-11 plus 5 times on each of 14 dates. 1,510 frames per set, with 0 pixels of difference after removing the preview border. SVGs were generated with the original script and rendered with librsvg; no browser or real-device screenshots |
| Static recheck | A separate one-off local script compared against the source tables: all 30 glyphs and the 24 candidate points above and below each matched in order, including entries not used in normal display |
| Normal scheduling | Simulated 1,440 continuous minutes from 00:00 with no faults and no time changes. 288 full refreshes, 1,152 partial refreshes. A repeated wakeup does not refresh again; a separate test verified only one full refresh at the New Year midnight |
| Async and recovery | Simulated time setting, time going backwards, a missed full-refresh boundary, an invalid RTC, BUSY before commit, BUSY in flight, counter wrap, timeout, a failure keeping the success record, recovery and retry limits, and the pause when partial refresh is unsupported, all passing |

Counts represent simulated scheduling only and cannot be extrapolated to CR2032 battery life. Fault recovery still depends on future board-level driver confirmation; see [decision D-008](DECISIONS.md).

## Local environment

- Windows 11 23H2 x64, version 10.0.22631. Node.js 24.20.0 and Python 3.14.9 are available. Pixel tests used the local Codex runtime's sharp 0.35.6 and librsvg 2.63.4. The manual was checked with the local Poppler and pypdf.
- An initial check of PATH, the uninstall registry, common software, user, and development directories found no directly usable standalone GCC, Clang, MSVC, Keil MDK, Arm Compiler, Arm GNU toolchain, CW32 SDK/chip pack, OpenOCD, pyOCD, or probe-rs. This covers only the accessible scope, and there is no need to install all of these tools at once. Selection awaits confirmation of the chip and debugger.
- Under a separate authorization for this session, `ziglang-0.13.0-py3-none-win_amd64.whl` was downloaded from PyPI, 80,418,705 bytes. The file SHA-256 matches the PyPI metadata, `b64b2aa936ebbfeecfbb2611df331a5474edebe1246b98c2f56d6ae4d58b71fc`. It was unpacked to build/ziglang for host testing only. No system software, drivers, or system configuration were changed.
- In this session the terminal failed to enter the project directory correctly within a restricted environment, and Node also hit EPERM when resolving a parent path. Later sessions should verify the working directory first and use explicit project paths. The test entry determines the project root from the script location.

## Later phases

The current state follows the latest stop point at the top. Phase three separately verifies factory interaction, wiring, electrical parameters, and hardware documentation. Phase four can perform read-only identification per the [backup plan](../backup/README.md) only after a further authorization. Phase five implements the board-level project. Phase six authorizes each erase/write separately. Phase seven accepts display, buttons, clock, power consumption, and exception recovery.
