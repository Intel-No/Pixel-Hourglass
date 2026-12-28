语言：[中文](DECISIONS.md) | **English** | [日本語](DECISIONS.ja.md)

# Project Decision Record

## D-001: Visual Version Lock
- Decision: V10.1 is the single current visual baseline.
- Requirement: Do not change the left/right layout, hourglass dot positions, pixel glyphs, or the hierarchy and content of the date and time display.

## D-002: Date and Time Display
- Time: 24-hour `HH:MM`, no seconds.
- Date: English weekday abbreviation + `YY-MM-DD`.
- Day of year: day number within the year / total days in the year.
- Keep the full year internally so leap years and year rollovers are handled correctly.

## D-003: Hourglass
- 24 pixel grains, with one grain changing per hour.
- Grains disappear from the top layer downward; they accumulate at the bottom starting from the lowest layer.
- Each layer uses a predefined pseudo-random order. No live randomness and no falling animation.
- Reset at midnight.

## D-004: Refresh Strategy (Pending Hardware Verification)
- Time updates every minute.
- Initial plan: full refresh every 5 minutes, partial refresh attempted on the other minutes.
- Merge state changes at the top of the hour and at midnight into the current refresh to avoid duplicate refreshes.
- If the hardware does not support partial refresh, or power consumption/ghosting is unacceptable, report the measurements first and then discuss adjustments.

## D-005: Hardware Connection Safety
- The 2.54 mm single-row 5P connector and SWD wiring were confirmed by the seller.
- DAPLink 3V3 and target board 3V are not connected for now.
- Any target board erase, flash, unlock, or protection configuration change requires separate, explicit user authorization.

## D-006: Date Boundaries and Visual Verification (2026-12-12)

- Keep the existing `PH_Time`, date query, rectangle callback, and single-refresh check. Move the font, hourglass, UI, and refresh logic into separate files. Weekday calculation starts from Saturday, 2000-01-01, and uses a simplified formula within the current range only. If the range extends to 2100 or later, the algorithm and its tests must be updated together. Day-of-year still uses the full Gregorian rules.
- `ph_next_minute` performs exactly one step. If it would pass 2099-12-31 23:59, it returns failure and leaves the input unchanged. Avoid silently wrapping back to the year 2000. After waking on real hardware, read a complete RTC snapshot instead of counting wakeups to track time.
- The prototype is unchanged. Node runs the original rendering script in a minimal DOM environment, keeps the SVG translation, strokes, and glyphs, drops the preview frame, and rasterizes with sharp / librsvg. The C black-and-white bitmap is mapped to the prototype's two colors and checked pixel by pixel for RGB equality. The result only confirms that the logical canvas matches.

## D-007: Low-Memory Output (2026-12-12)

- At the current logical resolution, a full frame at 1 bpp needs 10,000 bytes, one row needs 50 bytes, and 7 rows need 350 bytes. The firmware keeps the rectangle callback and additionally accepts a caller-provided line buffer. A black dot is 1, the most significant bit is on the left, and writes are rejected when capacity is insufficient. Board-level adaptation must confirm orientation, bit order, polarity, partial-refresh alignment, old-frame requirements, and available RAM.
- Tiling recomputes the picture and trades CPU time for a smaller buffer. The font and coordinates live in read-only constant tables, and fixed-format numbers are converted directly to characters. The byte counts above cover pixel data only, not the stack, driver, or other state. The final scheme depends on measured power consumption and the resource budget.

## D-008: Display Events and Fault Handling (2026-12-12)

- `ph_refresh` keeps the old single-minute check. The actual asynchronous flow uses `ph_scheduler_init`, `ph_step`, and `ph_recovery_complete`. The default full-refresh interval constant `PH_FULL_INTERVAL` is 5. A full refresh runs after a normal start or after a valid time-setting commit; the time-setting signal is delivered only once. If a full-refresh minute is missed or the time moves backward, merge into one full refresh of the latest frame; do not replay old frames.
- Only call it on RTC, key, display-complete, or timer events. A BUSY return at startup means the request was not accepted; keep the wait start point. STARTED means accepted; while waiting, only poll the completion status. The driver must keep a time snapshot. Commit that snapshot only after DONE, and handle newer time at the same time. Invalid time does not start a new refresh.
- Both waits must set a deadline wakeup using the 32-bit millisecond counter that keeps advancing in sleep. Compute elapsed time as an unsigned difference, and time out when the deadline is reached. The timeout value is passed in by the future driver based on measurements; the 10 and 100 ms values in tests are simulation parameters only. Continuous polling is not needed.
- On the first timeout or I/O error, record it in memory and enter RECOVER. Only after the driver confirms it is idle and has cleared the old completion event is one full-refresh retry allowed for the next event. If recovery fails, the retry fails, the parameters are wrong, or the feature is unsupported, enter STOPPED and report. Faults and the last success time are not saved across power loss. This retry applies to screen refresh only.
- When partial refresh is unavailable, do not silently substitute a different refresh strategy. There is currently only a HAL contract and a host simulation; neither can be used to infer BUSY polarity, recovery commands, power draw, or partial-refresh capability.

## D-009: Development Environment and Access Boundaries (2026-12-12)

- The user authorized only this one download of a portable Zig from PyPI for in-project host compilation and testing. Use a separate build directory; no PATH changes, no system driver installation, and no administrator rights. Confirm first before adding new tool or SDK downloads.
- The seller confirmed the pin pitch and recommended SWD, but that does not determine supply voltage or signal levels. Pages 4–5 of the debugger manual contain examples that include pre-debug option updates and a full-chip erase log. Verify connection behavior separately before identification; do not apply the examples directly.

## D-010: Physical Evidence First and the Boundary of Inference (2026-12-14)

- All hardware has arrived. The physical board marking is C1-0266 Rev A1.4, and the CW32L010, UC8251 IC, and EPD GPIO silkscreen on the board have been re-checked. The top button is PB03 and the bottom is PB02, inferred as SET and BACK respectively. The gesture described by the user is recorded only; the time-setting field and software behavior are not decided yet.
- List CW32L010F8U6 as a candidate based on its package. Keep the existing tiling interface. Do not hard-code series capacity, panel resolution, driver timing, or pin polarity into the firmware. Full evidence is in the [physical record](hardware.md).

## D-011: Standalone Debugger and Power Supply (2026-12-14)

- In phase two, first disconnect all external jumper wires, then arrange a standalone USB enumeration based on feedback. Keep the debugger and target board separated. The manual's PCB drawing does not exactly match the physical package. The output capability of 3V3 and the SWD levels are unknown.
- Powering the target battery independently is only a candidate. The PA07/08 input limits depend on VDD; the presence of 3V or 3V3 silkscreen does not prove headroom. Pause the connection until reliable parameters and continuity verification are available. The plan and fallback conditions are in hardware.md.

## D-012: Tools and Data Preservation (2026-12-14)

- Authorization was granted to archive public documents only. Start with Windows PnP. Target compilation plans to use Arm GNU; debugging plans to evaluate pyOCD, with OpenOCD/MDK kept as alternatives. Tool and device support must each be verified separately. Pay special attention to pyOCD's automatic unlock by default and the automatic download risk in the Keil examples.
- Check the model and readable status first, then evaluate a region-by-region double read. Deep sleep can also cause connection failure. A protection downgrade may erase the factory firmware. Do not write until the recovery path has been verified. See [Materials and Versions](SOURCES.md) and [Backup Boundaries](../backup/README.md).

## D-013: Standalone DAPLink Detection (2026-12-14)

- The user confirmed twice that the jumper wires were removed and the USB was connected standalone, and authorized read-only detection. Use system PnP and Windows HID; install no additional software. Query requests are limited to the five fields of `0x00 DAP_Info`; automatic target connection is strictly forbidden. The tools and offline tests are retained, and reuse requires separate authorization.
- The [measured record](DAPLINK-2026-12-14.md) confirms the HID query and SWD capability bits. The protocol version 1.0 and the unknown product firmware version are reported separately. USB detection does not lift the electrical limitations in D-011.

## D-014: Handling While Three Wires Are Connected (2026-12-14)

- The user authorized non-destructive identification and a conditional double read, explicitly accepting the risk of unmeasured levels. USB measurements can only verify the debugger. Xinyuan datasheet tables 7-1, 7-2, and 7-4 specify the VDD-related input and injection limits. Missing are the debugger's output range for the same revision, VDD under target load, logic thresholds, back-feed, and isolation evidence. Low frequency does not reduce voltage. Under the constraint that reverse charging is forbidden, no active communication was started. The user then disconnected the USB and the battery in turn. No determinable SWD failure or protection event occurred.
- This round used Windows HID limited commands; no third-party session default configuration or flash algorithm was loaded. The separately prepared single 100 kHz DP ID read has no automatic retry and no destructive commands. Interface ID, physical signature, protection status, and backup verification are judged separately. Later, if AHBEN.FLASH is 0, do not enable the clock and do not interpret a zero CR1 read as readable.
- Evaluate connecting only when there is actual electrical evidence, the disconnected wire order and clip clamping have been verified, and the user confirms. Do not extrapolate this authorization to later work or to any write operation.

## D-015: Offline Target Build (2026-12-14)

- Under two explicit authorizations, use the in-project Arm GNU 14.3.Rel1, the Xinyuan V1.1.0 standard library, and the required CMSIS_5 5.9.0 headers and licenses. Keep the original packages and DFP; do not install them or invoke their flash algorithms. The build script produces object files only, and the header static checks are cross-checked against §4, §7, and §24. The SDK is a build input; a build result is not physical verification.
- The original library's `RTC_AWT_PSC_set` asserts that a `uint8_t` parameter is no greater than 255. For this source file only, the `type-limits` diagnostic remains a warning; other diagnostics are still governed by build parameters. Vendor code is not modified. Real hardware adaptation, startup code, and linking wait until after the backup.

## D-016: Debugger Parameters and Input Sampling (2026-12-14)

- Old session records do not represent the current wiring. The user confirmed that 3V3 was unplugged, the battery was reinstalled, the USB was reconnected, the wiring was re-checked without error, and the factory clock has advanced a minute. Windows losing the device node is not proof of an unplugged wire or a power-off.
- On the debugger side, take pin snapshots in three separate modes: low speed, zero retries, and a read with an all-zero output select mask. The three modes (parameters, sampling, target identification) are mutually exclusive. The command line still queries information only. Only the current protocol response is verified; actual communication levels, wire order, or chip protection status cannot be inferred. See [this round's record](SWD-2026-12-14.md).

## D-017: Application Events and Partial Output (2026-12-14)

- Continue using the D-008 scheduler. The platform merges events outside interrupts, scheduling the next-minute wakeup before reading the RTC. An invalid snapshot does not commit a new frame, and the pending BUSY deadline is not cleared. Use the same monotonic time base for pre-start busy waits and in-flight waits; account for processing time and wraparound before sleeping. The exception handling interval is provided by the platform. Hardware recovery must be confirmed by the driver.
- Partial refresh is guaranteed by `ph_step` to be used only for minute updates within the same hour, without crossing a full-refresh boundary. In V10.1 the two minute digits fall in the horizontal half-open interval [314,377); the left and right extents are expanded to [312,384) for byte-aligned output, and the vertical extent is [34,79). The full-width drawing interface is retained. Only host tests hold a full-screen pixel array. Physical resolution, partial-refresh capability, old-frame handling, ghosting, and power consumption are unverified.
- The cross-compiled build produces a static library and relocatable check objects, without specifying MCU startup, memory regions, or entry points, and without loading development-pack algorithms. Runtime library dependencies are checked separately. Prototype comparison uses the previous frame retained by the simulated screen and verifies the result after each actual overwrite.

## D-018: Factory Data Read-Only Flow (2026-12-14)

- Data checking and actual USB transfer are separated. The default session does not read the main region; only the established signature and security status checks are allowed. Any anomaly in model, capacity, pin count, configuration clock, read mode, security runtime library, or mapping stops immediately. Session directories must not be reused, and logs must not record firmware contents or arbitrary backend exception text.
- The two main-region reads each start from zero, with the check result re-verified before and after. Success is marked only when length, content plausibility, SHA-256, and a byte-by-byte comparison all pass. This round validated the interface with synthetic data only; there is no MEM-AP implementation. Real hardware clock, main-region mapping, and read authorization cannot be replaced by simulation results.

## D-019: Physical Identification and One-Time Clock Authorization (2026-12-15)

- The user with three wires connected explicitly requested real-hardware SWD this time. The chip signature was confirmed as CW32L010F8U6. The measured clock bit was 0, and the first session stopped there per the original rules; a possibly invalid all-zero read must not be treated as unprotected.
- The basis is Xinyuan user manual pages 54, 78, 108, 113, and 117. The user separately agreed to temporarily enable the Flash configuration clock this time, check, double-read if permitted, and restore. Operate bit 1 of SYSCTRL_AHBEN only after identity, capacity, and pin count all match. Verify the address and original value before writing, and read back after writing. Perform the restore before leaving the debug domain. The read-back was 0x30 this time, and the authorization is used up. Temporary clock writes are forbidden by default in the future and are not inherited automatically.
- The two physical main Flash reads agree. Range and verification are in the [full record](SWD-2026-12-14.md). The local ZIP is archival only; whole-device recovery was not verified. No backup failure condition was triggered, and this does not imply any other flash authorization. The V10.1 design and wiring were not changed.

## D-020: Factory Configuration and Debug Build Boundary (2026-12-15)

- The factory physical sampling the user permitted this time is finished; SPI was clock-gated at the time and was not enabled without authorization. Cross-check against the verified local firmware parameters and the [sampling record](SWD-BOARD-2026-12-15.jsonl), and keep the evidence levels. The previously backed-up script hashes correspond to the version at that time; later additions only add read-only sampling entry points and do not alter historical manifests.
- Keep the V10.1 logical canvas, scan at the native 152×296, 8 rows per block, and rebuild both planes for partial refresh without allocating a full-frame RAM buffer. Only the factory white-background branch is selected; no new features are added. Waveform data is used for debug builds of the specified board revision only after local double-backup verification agrees.
- The [debug ELF](C1-DISPLAY.md) must keep the running RTC, keep SWD, not execute WFI/WFE, and stop on exceptions for debugging. The release version must adopt a verified low-power wakeup scheme. The current code contains no download algorithm or flash entry point.

## D-021: First Flash and Clock Check Re-entry (2026-12-15)

- Under this separate authorization, only the first 16 pages were written, with the original page tail included in read-back verification. The session was closed after the log was fully written to disk; an interrupted UI must not be used as a reason to flash again. See [physical evidence](C1-FIRST-FLASH.md).
- After two more confirmations, first verify RTC timekeeping read-only, then restore to the original check entry at an exactly matching stop point and stack frame, without changing protection, the calendar, or writing Flash again. The user confirmed the direction and the minute advance. All physical authorizations are used up.
- The first-version one-shot check cannot trace a momentary failure condition. The candidate version adds a bounded wait and first/last cause recording without relaxing the checks. The first-version file is retained, the new version is named independently, and only local cross-compilation is done. LTO is applied to project modules only during board-level linking to reduce footprint; the first-version addresses must not be reused. Later, use the actual ELF and compile-time structure offsets to verify diagnostic reads.

## D-022: Beijing Time and the Factory Partial-Refresh Window (2026-12-15)

- The user specified UTC+8. The RTC stores Beijing time calendar fields. Normal minutes crop only the landscape X axis; the native source columns stay 0–151. The grains on the physical center axis are padded to 3×3. The image landing position must be accepted on the screen. See [measurements](C1-DISPLAY-FIX.md).
- d327f95e was written and verified, and the RTC soft reset succeeded. Accept it separately from a cold start. The ELF that was written is archived separately; during debugging, read according to each layout.
- Top-then-bottom measurement gives PB03 and PB02, active low. Time setting uses an independent draft and writes the RTC only at final confirmation. After a sudden power loss, the screen must not be actively driven again.

## D-023: Button Editing and Cold Start Boundary (2026-12-15)

- Use GPIOB interrupts on both edges: stabilize for 30 ms first, then trigger once after holding for 1 s. Factory behavior is up increments and down decrements. Before saving, only the draft is displayed. Button positions and the confirmation order are in the [requirements](requirements.md).
- The draft uses the partial-refresh waveform. The right side uses native rows 0–151; when the hour changes, the hourglass must also be updated, extending to rows 0–295. The controller's old and new frames each store their field index, and neither may be drawn from the same live edit state. Exiting edit performs a full refresh.
- Cold-start boot runs only when the POR flag and an RTC that has not yet been started in reset state are both true. Follow the Xinyuan manual LSE crystal mode and the board's stabilized drive values 4 and the 0x3FFF divider. After power loss there is no power available, so the sad face is not implemented for now. Battery removal testing was not approved.

## D-024: Real-Screen Grid and Screen Recovery (2026-12-16)

- The large time digits are unified into a 7×7 dot grid, keeping V10.1's 7 corners. Normal timekeeping does a full refresh every five minutes and partial refresh on the other minutes. Partial and full refresh each use their respective factory waveforms.
- The user agreed to isolate the screen after a power-on wait timeout, do one full refresh the next minute after confirming idle, and pause if it fails again. A long press of the down key can recover manually; blind changes are forbidden during a fault. This applies to display operations only.
- If the failure occurs before sending the refresh command, the last completed old frame can still be rebuilt. If the refresh command is queued and then fails, the old image is unknown. Recovery always does a full refresh, and keys pressed during recovery must not delay entering edit or saving. Controller completion, correct picture, and key function are each accepted separately.

## D-025: Clock Stops and Drafts Judged Separately (2026-12-17)

- Measurement shows the date and the hour/minute fields can still be non-zero when the clock stops. The user chose to enter time setting on power-on reset when the control registers and divider are in their reset configuration, using the valid residual date and hour/minute as the draft. If invalid, return to 26-12-15 00:00. Cancelling resets the draft and does not publish the old calendar. A normally running RTC does not take this branch.
- This round compiled, wrote, read back, and accepted on real hardware directly per the user's instruction, with no new voltage grading or simulated debugging. Evidence is in the [physical record](C1-RESUME.md).

## D-026: Display Confirmation and Actual Picture Recorded Separately (2026-12-17)

- In the [measurements](C1-RESUME.md), the controller flow ended and the scheduler recorded 20:58, but the user still saw a gray background showing 20:43. `last_success` only means the driver finished; it cannot replace real-screen acceptance. When the two disagree, first stop triggering further test refreshes, and later re-confirm the old frame with a visible full refresh.
- Keep the BUSY timeout, the single automatic recovery limit, and the key protection during screen anomalies. No measure was introduced to automatically reset the main controller. Debugger-requested save and restore are recorded separately from physical button acceptance.

## D-027: Pausing Button Debugging (2026-12-17)

- The user narrowed this phase to normal Beijing time display and continuous timekeeping. The button code and the existing refresh cycle are retained, and no further button testing is done. The program record after the 21:13 soft reset still does not match the physical board; see [restore normal timekeeping only](C1-RESUME.md#仅恢复正常走时). Stop triggering refreshes, and do not maintain the display by repeated resets.

## D-028: Full Refresh Every Five Minutes During Normal Timekeeping (2026-12-17)

- The user selected [fa27056f](C1-FIVE.md). Normal timekeeping updates at every exact five-minute mark in Beijing time, with no partial refresh in between. Startup, time-setting commit, manual forced refresh, and one full refresh the next minute after a fault are retained. The original edit logic is also retained; buttons are not tested in this phase.
- Minute events and display frequency are separated. When the time crosses a five-minute boundary, only the current frame is committed. On real hardware, compare the RTC and the actual screen; recovery cannot be declared from the scheduler flag alone.

## D-029: This Flash Stopped Before Halting the Core (2026-12-18)

- The user confirmed running the five-minute version directly and stopped investigating the battery or buttons. The old image passed a full comparison, but several session starts coincided with a main-controller cold start, and the first display timed out. A continuously increasing counter during debug communication does not prove the device keeps running after the debugger is disconnected. The [measured record of this round](C1-FIVE.md) is retained, and timekeeping is not maintained by repeated resets or periodic computer connections.

## D-030: Actual Write and Time Setting of the Five-Minute Version (2026-12-18)

- The previous stop happened before halting the core. The user explicitly asked to continue. Check the old firmware's state while waiting for screen recovery and the continuity of operation inside the main-controller session separately. The first counter reading after this connection already reached 486324 ms, and the old image matched completely. Exactly one write was performed; see [measurements and verification](C1-FIVE.md).
- The stopped RTC was calibrated before the Flash full verification, the lock-back, and the single soft reset, so the new firmware takes the startup branch that keeps the retained time. Time calibration did not depend on button operations. Normal timekeeping was observed in the same debug session; whether the screen actually refreshed is determined by physical feedback.

## D-031: Retry at Every Exact Five Minutes After a Screen Fault (2026-12-18)

- The [previous version](C1-FIVE.md) failed to complete full refreshes twice, at 21:05 and 21:06; the RTC kept time, but the screen entered a permanent wait for manual recovery. The user chose to cancel the sub-minute compensating refresh and still attempt at exact five-minute marks after consecutive failures. This replaces D-028's fault compensating-refresh rule.
- [24ec12e3](C1-PERIODIC.md) re-enables the next minute event in both wait states. It judges only from a valid live minute and, when the condition holds, attempts one screen reset and full refresh. The display timeout, operation protection, and existing UI are retained. On continuous failure there are at most 12 automatic attempt points per hour. No automatic main-controller restart and no firmware erase/write retry was introduced.
- End the write session first, then observe the following minutes. Distinguish the actual screen feedback, the firmware completion count, and the RTC; the end of the debug session and the physical disconnection are also recorded separately.

## D-032: Verifying Clock, Real Screen, and Loaded Supply Separately (2026-12-19)

- The [measured record of this round](C1-CLOCK-2026-12-19.md) found that the RTC had already stopped and the cold-start screen was stuck in a 0x04 wait timeout. Without a running minute source, D-031 cannot start the RTC automatically. Keep the constraint that an accurate time source is required; do not treat residual registers, a fixed time, or the previous picture as the current Beijing time.
- Under the user's staged authorizations, two stopped-clock calibrations were completed, plus one soft reset, one screen recovery, and one low-voltage comparison at the 2.6 V level. After the recovery request, the low voltage appeared concentrated in the screen power-on wait period; the battery terminal voltage and the specific circuit fault point were not obtained. For now, keep the original firmware, UI, waveforms, timeouts, and exact-five-minute full refresh; do not maintain operation by repeated resets or scheduled computer operations.
- The larger tiling is confined to a separate `--bringup --batch` experimental build to make transfer time easier to check. The low voltage occurred before image transfer, and this build was not used to replace supply troubleshooting. The default build and the archived 24ec12e3 have byte-identical actual load segments.

## D-033: Using Temporary Normal Sleep to Separate Main-Controller Idling from Screen Load (2026-12-19)

- The user asked to continue physical debugging, with no spare battery or measurement instrument. Under separate authorization, the [21:23 RAM comparison](C1-CLOCK-2026-12-19.md) replaced the platform wait callback only once. The original firmware still idles during normal standby and while waiting for the screen. The experiment switches to normal sleep only when the clock is normal and there is no edit or button task, keeping interrupts, timeouts, waveforms, and the refresh schedule. A reset returns automatically to the original program.
- After clock calibration, read back the first frame and the temporary program, and exit debugging before the next minute event. Xinyuan manual §23.8 warns that WFI during debugging may affect the connection, so two exact five-minute periods were waited independently before rechecking. The sampling also recorded the wait callback address to distinguish an experiment remnant from a reset. The program counter itself cannot prove sleep duration or a current change.

## D-034: Verifying Startup Parameter Chip Select Separately (2026-12-19)

- At 21:25 and 21:30 the real screen showed no update. The 21:31 register check confirmed the RTC had passed two exact five-minute marks, the screen had failed twice consecutively, and the most recent failure was during the power-on phase. The state at the third failure at 21:35 was also recorded. The clock is kept and is not recalibrated.
- Based on the factory backup command order, the first nine configuration commands were compared byte by byte. Under separate user authorization, one [temporary chip-select comparison](C1-CLOCK-2026-12-19.md#2138-启动参数传输对照) was performed. Voltage parameters, waveform tables, images, and retry strategy are unchanged. Only the intended full refresh of the experiment runs; if the driver reports an error, it returns to the original state callback. The full panel model is not inferred from this experiment.

## D-035: Pausing Automatic Refresh, Keeping Beijing Time (2026-12-19)

- The user confirmed keeping only the internal RTC running for now, pausing automatic refresh, and not flashing further. The screen time and hourglass may stay on the previous picture. This temporary choice takes precedence over D-031's physical automatic recovery verification. The original firmware and design are kept; a restart does not preserve this interrupt masking.
- The [actual operation](SWD-C1-24ec12e3-clock-only-once-20261219.jsonl) disabled only `RTC_IRQn` in the NVIC, while the clock matched Beijing time, the display had exited transfer, and the buttons were idle. The Xinyuan SDK's `cw32l010.h` defines `RTC_IRQn` as 2 and `GPIOB_IRQn` as 6. The CMSIS `core_cm0plus.h` NVIC base address is 0xE000E100, the ICER offset is 0x80, and only the mask 4 was written. The RTC peripheral, calendar, and clock source were not changed, and pending flags were not cleared. The buttons can still trigger manual display operations. Re-enabling the minute interrupt may immediately handle a previously pending event; automatic refresh must not be restored without confirmation.

## D-036: Partial Refresh Every Minute During Normal Timekeeping (2026-12-19)

- After D-035, the user explicitly chose to restore the per-minute Beijing time display and cancel the daily exact-five-minute full refresh. Startup, the top of the hour, and date changes do a full refresh; the hourglass still moves one grain per hour; recovery at an exact five-minute mark after a fault follows D-031. V10.1 and the screen waveforms are kept. Build separately with `--minute`; the old scheme can be reproduced offline.
- The [minute version 268c2265](C1-MINUTE-2026-12-19.md) changed only pages 10 and 9. Full-image verification, time setting, and the soft reset completed. At 22:10 and 22:11 the firmware reported partial refresh complete, but the real screen's minute digits showed ghosting. After exiting debugging the clock stopped; the two completion records cannot be used as continuous display acceptance.

## D-037: Detect Low Voltage Before Screen Recovery (2026-12-20)

- After a separately authorized time setting and one soft reset, the first screen timed out. Automatic refresh was paused and Beijing time was kept. The user then separately authorized loading a temporary detection program before power-on and requesting one recovery. On low voltage or failure, stay paused; restore the minute notification only on success. No additional time setting, main-controller reset, or flashing was done.
- Based on the CW32L010 user manual §22 and the SDK, the VDD comparison setting with a nominal 2.6 V is reused; low-voltage reset and low-voltage interrupt are not enabled. Panel parameters and the BUSY timeout are kept. The detection result is recorded; a threshold comparison must not be converted into a battery terminal voltage. The experiment is a temporary state and is not preserved across a restart.

## D-038: Minute Version Enters Normal Sleep While Waiting (2026-12-20)

- The user confirmed keeping the original wiring and separately authorized the [45d4b676 single-page update](C1-SLEEP-2026-12-20.md). Normal sleep replaces main-controller idling, covering startup, panel waiting, idle, and fault waiting. SysTick, the minute interrupt, and the button interrupt are kept. Normal per-minute partial refresh, full refresh and hourglass update at the top of the hour. After a soft reset the original RAM constraint no longer applies, and screen faults attempt recovery at exact five-minute marks per D-031.
- Per the Xinyuan manual §3.3 and §23.8, deep sleep is not enabled. The core clock during waiting may affect debugging; after time setting and lock-back, only one soft reset was done, and the debug session was released immediately. On site, the screen and the subsequent read-only results are accepted separately. The previously unexplained temporary comparator program was not written into the firmware.

## D-039: After the Clock Stops, Restart Only the Calendar (2026-12-20)

- After the [single-page upgrade](C1-SLEEP-2026-12-20.md) the program is complete, but a new power-on reset was observed, the clock stopped, and the screen startup timed out. The user authorized only one more time setting and lock-back, keeping the screen isolated and not resetting. The disabled main-controller minute notification is kept, and the cold-start wait continues. The real screen was not restored this round; loaded supply verification is the next priority.

## D-040: Restoring the Live View from a Cold Start, Staying Paused on Loaded Low Voltage (2026-12-20)

- The user authorized [memory recovery and re-check](C1-SLEEP-2026-12-20.md) in two steps. Switch back to the clock view only when the RTC is accurate and the screen is isolated, keeping the original interface and refresh rules. Automatic minute notification is allowed only after the first frame succeeds. The first detection hit CR1 bit 8; the valid-bit check was then corrected per manual §22.7, and the real status word was saved in the same call. The threshold was not lowered, the screen driver parameters were not changed, and no additional flashing was done.
- After the correction, low VDD was detected during the 0x04 wait stage, and the run stopped per the agreement, keeping the internal Beijing time. The fault occurred before image transfer. The next step is an independent supply comparison; the phenomenon must not be masked by repeated forced refreshes, debugger power, or a long-lived communication session. The specific faulty component was not identified.

## D-041: After the Same Battery Stops the Clock Again, Restore Internal Timekeeping First (2026-12-20)

- The user prioritized Beijing time timekeeping, did not force a refresh, and separately authorized one RTC time setting and lock-back. The D-039 isolation method is followed. The on-board load segment matches, the screen startup timed out again, and no reset or flashing was done; the minute notification that could immediately trigger recovery was not enabled. The existing UI and refresh strategy are kept. Short-term timing is verified from readings taken after disconnecting the debugger, and the real screen is accepted separately. See the [evening record](C1-SLEEP-2026-12-20.md).

## D-042: Same Version Found Before Flashing, Supply Issue Not Ruled Out (2026-12-20)

- The [comparison this round](SWD-C1-45d4b676-watch-20261220-210250.jsonl) confirmed that the current program matches the rebuilt load segment. The old single-page write tool only applies when upgrading from 268c2265 and cannot be used on the current version. Given the loaded low voltage observed in D-040 and the clock stopping again, the running RTC was kept this round and the same content was not erased or written. The user has no spare battery, and normal screen startup and the minute advance have not been verified yet.

## D-043: At the User's Explicit Request, Actually Rewrite Page 1 of the Same Version (2026-12-20)

- After D-042, the user separately confirmed one erase/write of page 1, lock-back, full-image verification, time setting if needed, and one soft reset. The [version-specific check](../tools/c1_sleep_rewrite_1220.py) was used, keeping the original single-page write limit and the low-voltage check. Program content, UI, and normal refresh strategy are unchanged. No forced refresh was triggered separately.
- After the [reset](C1-SLEEP-2026-12-20.md) the clock stopped again, and the user separately authorized restoring only the RTC. There was no further flashing, reset, or display enabling. Both authorizations are used up.

## D-044: Request One Frame Only, Do Not Automatically Restore Minute Notification (2026-12-20)

- Within the single-shot scope the user confirmed, the [temporary RAM program](../tools/c1_single_frame_1220.py) switches from the cold-start draft back to the clock view and submits only one screen recovery. Even on success, the pending minute event is not released. The 2.6 V level detection and existing timeouts are kept; persistent firmware and the normal refresh strategy were not changed. The [measurement](SWD-C1-45d4b676-single-frame-once-20261220.jsonl) exited on low voltage before sending the image and did not retry.

## D-045: Single-Shot Comparison of Main-Controller Workload During Screen Startup Wait (2026-12-20)

- The user asked to keep trying. Only during the screen power-on wait, each round processes at most 16 expired checks, reducing how often the full calendar and scheduling flow run. The D-044 single-frame scope, low-voltage check, and original screen parameters are kept. The [measurement](SWD-C1-45d4b676-light-frame-once-20261220.jsonl) again reported low voltage at 32 ms. Without current measurement, the power saving or the faulty component cannot be asserted.

## D-046: Single Rewrite and Post-Reset Conditional Time Setting Authorized Separately (2026-12-20)

- The user confirmed the original wiring and the scope of this page-1 rewrite. The [write tool](../tools/c1_sleep_rewrite_1220.py) checked the D-045 state, callback, low-voltage record, and the full old image. Only page 1 of 45d4b676 was written once. The reset cleared the temporary callback; firmware content, interface, and refresh strategy were unchanged.
- Separate authorization was granted to restore the internal clock only after the reset, once the clock was confirmed stopped again and the screen had stopped transferring. The [measurement met the condition](SWD-C1-45d4b676-watch-20261220-214049.jsonl), and the [time-setting tool](../tools/c1_evening_clock_1220.py) executed once after checking two stable stopped-clock residual values and screen isolation. Both authorizations are used up. No extra forced refresh or automatic retry.

## D-047: Submitting Screen Content Separately at the User's Request (2026-12-20)

- After D-046, the user explicitly asked to update the screen content. Following the D-044 single-frame scope and low-voltage protection, the [tool this round](../tools/c1_single_frame_1220.py) separately verified this round's stopped clock, time setting, and recheck records. It only switched back to the live clock and requested one display; the MCU firmware was not rewritten again. Driver progress distinguishes requested, image transferred, and real-screen acceptance.

## D-048: Delaying Refresh Past the Next Wakeup in Normal Sleep (2026-12-20)

- The user authorized [one delayed submission](../tools/c1_light_once_1220.py). Queue only after a full 4-second counter change has been observed and the main controller has slept again with no key or transfer activity and the debug domain can be released. It follows the D-045 callback, executes independently after communication ends, and does not lower the low-voltage threshold or change the waveform. Low voltage was detected before 0x04; a single experiment cannot determine the specific supply effect. No conditional time setting was triggered, and this is not carried over to the next round.

## D-049: New Battery Still Triggers Low Voltage at Screen Startup (2026-12-21)

- The user limited the exception for unmeasured SWD levels to the read-only check on the same wiring that session, then separately authorized one time setting and one protected refresh. This time setting completed the lock-back and the measurement crossed a minute. Only one screen request detected low voltage at 32 ms of the 0x04 wait, and refresh stayed paused after the failure. Electrical compatibility was not confirmed, and the normal refresh strategy was not changed. Both authorizations were executed in full.
- First investigate the battery terminal to the on-board supply path under load, then evaluate real-screen recovery. This round does not use repeated refreshes, resets, or flashing in place of supply verification. See the [measured record of this round](SWD-C1-45d4b676-new-battery-clock-frame-20261221.jsonl).

## D-050: Same-Version Rewrite Succeeded This Time, Clock Still Stops and Screen Times Out After Reset (2026-12-21)

- First confirm there is no difference in the load segment, then perform one same-version erase/write of page 1 of 45d4b676 under the user's explicit approval. The full image matched before writing, the standby and pre-write low-voltage checks passed, and the post-write lock-back and full-image comparison passed. The necessary RTC time setting and one soft reset are complete. See the [flash log](SWD-C1-45d4b676-rewrite-page1-once-20261221.jsonl).
- An [independent re-check](SWD-C1-45d4b676-watch-20261221-205528.jsonl) found the clock stopped and the screen startup timed out. This rewrite verified Flash writing and read-back but did not restore the real screen. Work stopped at the boundary of this authorization; loaded supply comparison is the next priority.

## D-051: After Another Same-Version Rewrite, Move to Screen Supply Troubleshooting (2026-12-21)

- The user separately authorized one more erase/write of page 1 of 45d4b676. Pre-write verification, the low-voltage check, post-write lock-back, and the 64 KiB read-back all passed. The RTC clock stop is kept and the calendar is not written. One soft reset was done, then communication was released. See the [flash log](SWD-C1-45d4b676-repeat-page1-once-20261221.jsonl).
- The user reported that the screen still had not refreshed and confirmed switching to screen power-on supply troubleshooting. Start with a standalone supply comparison for the target. There are no new on-board register reads and the actual loaded voltage has not been measured.

## D-052: Roll Back to 268c2265 to Compare Normal Sleep (2026-12-21)

- The user explicitly chose to try the old version and authorized a restricted single-page rollback. The archived old page is reused, and only page 1 is erased and written once. Full-image verification, time-setting lock-back, and one soft reset all completed. V10.1, minute refresh, and the top-of-hour strategy were not changed. If 45d4b676 is returned to in the future, the on-board full image and supply must be confirmed again before a separately authorized write-back of the verified current-version page 1. See the [rollback log](SWD-C1-268c2265-rollback-page1-once-20261221.jsonl).
- The [re-check](SWD-C1-268c2265-watch-20261221-211211.jsonl) confirmed that the old version also shows RTC stopping and screen startup timeout. The loaded supply comparison is the direction going forward. This authorization has been executed in full.

## D-062: Open-Source Release and Documentation Details (2026-12-28)

- The project is open source under GPL-3.0 (original code only); third-party components and the factory firmware each keep their original licenses. See [NOTICE.md](../NOTICE.md).
- GitHub Release v1.0.0 provides two packages: a **pre-flashed firmware package** (64 KiB main Flash image `1a622a5b…` + ELF, for flashing after download following the repository procedure) and a **factory backup restore package** (two 64 KiB factory Flash images double-read on 2026-12-15, `0f92f366…`, for restoring a board that has been flashed badly).
- The README adds a download section, the Pinduoduo store (暖风家), and real product photos; the title drops V10.1.
- Per the user's preference, project documentation uniformly omits sentence-ending periods.

## D-061: Full Refresh Every 2 Minutes + Dropping the Smiley/Frowny Animation (2026-12-28)

- The user asked to change the full-refresh interval from 5 minutes to 2 minutes: **force a full screen refresh every 2 minutes (without changing the time), and update with partial refresh on the other minutes**. Implemented (`PH_FULL_INTERVAL=2`), C tests show 720 full refreshes + 720 partial refreshes, pages 0–21 were flashed and verified as `1a622a5b…`, RTC calibrated at 21:28:21, and the screen refreshed successfully.
- Because the code grew, [c1_0266.ld](firmware/c1_0266.ld) removed the fixed `Reset_Handler` slot and places it immediately after `.text`; the flash range was expanded.
- The user confirmed the smiley/frowny boot animation will **not** be done. The existing cold-start smiley (`PH_SMILE` in `ui.c`) is retained; the frowny face and the animation are not implemented.
- Partial-refresh ghosting and color shift may still occur and are cleared by the full refresh every 2 minutes; the manual full refresh (long press BACK) is retained.

## D-060: Button Time Setting Passed Physical Testing (2026-12-28)

- Tested on a new battery with minute version 268c2265: long-press SET enters/switches fields (year→month→day→hour→minute), short-press SET increments, short-press BACK decrements, long-press SET saves, long-press BACK cancels, all effective; the user confirmed that both long-press keys work normally. **The button time-setting feature works; no firmware reflash is needed.**
- The final RTC write calibrated to 19:47:30 and the RTC is running.
- Known design: the edit draft is a snapshot of the moment editing began; saving writes the snapshot back, so it may be a few minutes behind the current time; write an RTC calibration to make up the difference when needed.

## D-059: New Battery Resolves Refresh-Induced Resets (2026-12-28)

- After the user installed a new CR2032, the RTC was written to 19:30:39 and soft-reset. A read-only observation across 3 exact minutes: elapsed went from 3.5 s to a continuous 206.7 s, **zero resets**, the RTC advanced minute by minute from 19:30:44 to 19:34:09, and `last_success` advanced minute by minute from 19:30 to 19:34.
- **Root cause confirmed: the old battery could not handle the e-paper display refresh current**, unrelated to firmware, the FPC cable, or the refresh method. After the battery swap, the reset behavior of D-056 through D-058 disappeared.
- Real-screen acceptance is pending user confirmation. The button time-setting feature (the original PB03/PB02 edit logic) is evaluated separately.

## D-058: No-Refresh Verification Build: POR Is Caused by Screen Refresh (2026-12-27)

- Added the `PH_NO_DISPLAY` switch; `ph_refresh` returns `PH_NONE` directly. Built `c1-nodisp.elf` and flashed pages 10 and 9 (user-authorized).
- A 10-minute read-only observation of the no-refresh version: elapsed ran continuously from 62.9 s to 609.0 s, no new reset, and the RTC went from 15:07:07 to 15:16:10. **Stable with refresh stopped.**
- Conclusion: **POR is caused by screen refresh**, triggered by both full and partial refresh. The battery, wiring, and the low-voltage check at flash time have all been ruled out. Software cannot work around it; the screen FPC cable, on-board capacitors, or the screen itself need to be checked. The no-refresh version is for verification only, not a usable product (the screen freezes).

## D-057: Flashing Minute Version 268c2265 and Restoring Timekeeping (2026-12-27)

- The user authorized one flash each of pages 10 and 9, upgrading from 24ec12e3 to 268c2265 (the per-minute partial-refresh version). During flashing, the 2.6 V level low-voltage check ran 176 times and returned 0 every time; the full-image verification passed and the 64,512 bytes outside the pages were unchanged.
- After flashing, the RTC was written to 14:51:01 and soft-reset. The minute version ran: the RTC kept time and the screen refreshed successfully at 14:51 with failures=0. **But at 14:52:00, the exact minute, POR happened again** (elapsed=131 ms, RTC stopped at 14:52:00). **Partial refresh also triggers the reset**, independent of the refresh method.
- Conclusion revised: **any screen refresh causes POR**. Full refresh (14:15/14:20/14:30) and partial refresh (14:52) both trigger it. The root cause is the screen or the on-board supply, not the refresh method, and not the battery (the user has already replaced it). The next step is to check the screen FPC cable and on-board capacitors, or replace the screen.

## D-056: Repeated POR Triggered by Exact-Five-Minute Full Refresh (2026-12-27)

- The three exact-five-minute full refreshes at 14:15, 14:20, and 14:30 all coincided exactly with POR resets; at 14:26 there was no reset but a 0x04 BUSY timeout. In edit mode the firmware also immediately does a full refresh of the draft, forming a "refresh → POR" loop.
- A single RTC write only restores temporarily, and the screen display lasts until the next exact five-minute mark. The user replaced the battery and confirmed the SWD wires were normal, but resets continued, ruling out the battery and wiring.

## D-055: Writing RTC + Soft Reset Restores Timekeeping (2026-12-27)

- After user authorization, one RTC write (startup + calibration to 14:10:40 + enabling the minute interrupt) and one soft reset were performed, with no Flash erase/write. After the reset the RTC ran, the firmware entered normal timekeeping, the screen completed one full refresh (last_success 14:10, failures 0), and the RTC crossed the minute in the same second as the host. The first attempt was blocked by a safety gate and nothing was written.
- This recovery is **temporary**: after the next POR, the RTC control registers reset to 0 and the firmware enters cold-start edit mode again. Long-term continuous timekeeping requires modifying the firmware to start the RTC automatically on a cold start when the residual calendar is valid (changing D-025's button confirmation), which requires user confirmation.
- The screen timeout was lifted as the minute event recovery resumed, but the loaded supply has still not been measured, and long-term reliability and the exact-five-minute automatic refresh remain to be observed.

## D-054: DSH Read-Only Takeover: Stopped Clock and Frozen Screen Share a Root Cause (2026-12-27)

- A read-only re-check confirmed 24ec12e3 on the board, the main controller running continuously, and the RTC stopped at the residual value 2026-12-21 21:18:17; RESETFLAG showed POR only, LVD was off with no flag, and no new reset was seen.
- The firmware's `c1_stopped_clock()` enters cold-start edit mode to wait for a key when POR is set and the control registers are in reset state; while button development is paused the RTC does not start on its own and time does not advance.
- The screen was stuck in 0x04 POWER_WAIT during the full refresh of the cold-start draft, timed out after 10 seconds into PH_RECOVER; recovery depends on the exact-five-minute minute event, and the stopped RTC makes it wait forever, leaving the screen in its reset state. **The stopped clock and the frozen screen share a root cause.**
- The recovery plan (one RTC write to start and calibrate + one soft reset), like any erase/write or flash, requires separate explicit user authorization and was not executed this time. The screen's loaded supply and the POR trigger conditions remain unproven; see [progress](PROGRESS.md).

## D-053: Exact-Five-Minute Version Rollback Succeeded, Screen Startup Fault Remains (2026-12-21)

- The user chose 24ec12e3 and allowed changing normal refresh to an exact-five-minute full refresh, with faults retried at the historical version's exact-five-minute points. Under authorization, pages 10 and 9 were each written once and locked back, and the full-image comparison passed. Time setting, one soft reset, and a read-only re-check are all complete. See the [rollback log](SWD-C1-24ec12e3-rollback-pages-10-9-once-20261221.jsonl).
- The [re-check](SWD-C1-24ec12e3-watch-20261221-211822.jsonl) again read a stopped clock and a power-on wait timeout. The faulty component of the screen or supply has not been identified. Returning to 268c2265 requires checking the current full image, the supply, and the verified two pages of 268c2265, then separate authorization to write.
