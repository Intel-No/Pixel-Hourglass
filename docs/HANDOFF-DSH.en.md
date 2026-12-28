语言：[中文](HANDOFF-DSH.md) | **English** | [日本語](HANDOFF-DSH.ja.md)

# Pixel Hourglass Handoff (DSH)

**Updated 2026-12-27.** Waiting for the user's new CR2032 to arrive before continuing.

## Current Status

- On the board is the **minute build 268c2265** (partial refresh every minute; pages 10 and 9 programmed and full-image verification `49a055e9` passed).
- **Fault**: the screen POR-resets as soon as it refreshes, and it stays on an old frame (once stuck at 14:55). The RTC stops with it.
- **Root cause confirmed**: **the old battery cannot handle the current spike when the e-paper display refreshes**. The display cannot be stable until the battery is replaced.
  - Evidence: the no-refresh verification build (`PH_NO_DISPLAY`, does not drive the screen) ran for over 10 minutes with **zero resets** and the RTC kept time normally; as soon as it refreshes it resets, regardless of full or partial refresh.
  - Re-seating the FPC cable had no effect; during programming the 2.6 V low-voltage check returned 176 zeros (the screen was not refreshing during programming).
- The user has ordered a new battery, **not yet arrived**.

## Steps After the New Battery Arrives

1. Install the new battery (remove the old one first).
2. Write the RTC to the current Beijing time, enable the minute interrupt, and do one soft reset, then watch across a full minute:
   `python -B -m tools.c1_battery_verify_1227` (one-shot: write RTC + reset + sample across 3 full minutes and summarize reset counts).
   Alternatively use only `tools/c1_clock_resume_1227.py` (write RTC + reset) and then run `build/observe_1415.py`.
3. Read-only observation across several full minutes (e.g. `build/observe_1415.py`): confirm elapsed is continuous, there are no new PORs, the RTC is running, and `last_success` advances every minute.
4. If it still resets, check the screen FPC cable (mainboard end) and the on-board capacitors.

## Tools and Switches

- `tools/c1_clock_resume_1227.py`: write RTC + one soft reset (relaxed idle, adapted to the current state).
- `tools/c1_minute_flash_1227.py`: 24ec12e3 → 268c2265 (pages 10, 9).
- `tools/c1_nodisp_flash.py`: 268c2265 → no-refresh verification build (pages 10, 9).
- `tools/c1_minute_restore_1227.py`: no-refresh build → 268c2265.
- `PH_NO_DISPLAY` (`firmware/refresh.c`) + `build_arm.py --bringup --minute --nodisp`.

## Boundaries

- Programming, unlock, option bytes, and protection configuration each require separate authorization; automatic retry is forbidden. Writing the RTC/reset counts as changing device state, so confirm first.
- Read-only diagnostic path: `_Port` only configures DP SELECT/CSW/TAR and reads AP DRW.
- Full evidence is in the top of [PROGRESS](PROGRESS.md) and [DECISIONS](DECISIONS.md) D-054～D-058.
