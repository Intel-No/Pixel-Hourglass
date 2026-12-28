语言：[中文](requirements.md) | **English** | [日本語](requirements.ja.md)

# V10.1 Finalized Requirements and Acceptance

## Display Reference

The [final HTML](../prototype/day-progress-v10.1.html) defines the glyphs, coordinates, layout, and order. It uses a landscape 400×200 logical canvas, split 200 on each side, independently centered, with no center line. The e-paper display is black-and-white binary; the prototype preview colors are `#111111` and `#F2F2EE`. Rounded outer frames, input boxes, toggle buttons, and hints are for prototype preview only. Adapt to the landscape 296×152 panel according to the [factory firmware for this unit](C1-DISPLAY.md). Physical acceptance checks integer pixels, overlap, clipping, and blur, avoiding anti-aliasing.

| Area | Content | Logical position and glyph |
| --- | --- | --- |
| Left half | Stepped hourglass | Center x=100; follow the HTML offsets, strokes, and dot positions |
| Top right | `21:09` | 24-hour HH:MM, centered at x=300, y=34, 9× |
| Middle right | `FRI 26-12-11` | English weekday and YY-MM-DD, centered at x=300, y=105, 3× |
| Bottom right | `345/365` | Day-of-year / total days in year, no leading zeros, centered at x=300, y=145, 4× |

Characters are spaced one glyph column apart. M/W are 5×5, N is 4×5; see the prototype for the rest. The date line for all seven weekdays must fit within the width of the large time. Do not rely on system fonts, and do not show seconds, Chinese text, percentages, progress bars, hour counts, or add decoration. The rows of N are as follows:

```text
1001
1101
1011
1001
1001
```

The panel adaptation chosen on 2026-12-16 uses a uniform 7×7 pixel grid for all four large time digits, keeping the original slanted join on 7 and the other glyphs. The date and year progress are unchanged.

## Hourglass and Gregorian Calendar

- Each side has 24 candidate dots, layered 9, 7, 5, 3. At each hour mark, one grain is removed from the top starting at the highest layer, and one is added at the bottom starting at the lowest layer. Each layer uses its own independent preset shuffle, reproducible every time. No live randomness, animation, or continuous blinking.
- At 00:00, 06:00, 12:00, and 23:59, the top/bottom grain counts are 24/0, 18/6, 12/12, and 1/23 respectively. The total is always 24, resetting at midnight.
- Internally use the full Gregorian year, month, day, hour, and minute. 2000–2099 for now, with the RTC as the final authority. Leap years, weekdays, day-of-year, total days, and the hourglass are all derived from the time snapshot. Recompute across day, month, and year boundaries and after time adjustments. 2026-12-11 is Friday 345/365; 2028-02-29 is 60/366.
- The user only needs to set the date and time. On 2026-12-14 the user relayed the factory manual: hold SET to edit the time, short-press to move up; hold BACK to force a refresh, short-press to move down. On 2026-12-15 we measured the up key on PB03 and the down key on PB02, active low. The user confirmed the up key is SET and the down key is BACK. Beijing time is the reference.

## Editing and Power-On Guidance

- A 1-second long press triggers once; releasing does not produce a short press. In normal mode, long-press the up key to enter the year, keep long-pressing to advance through month, day, hour, and minute, then long-press the up key again to save and zero the seconds. Long-press the down key to cancel editing. Outside editing, long-press the down key to force a full refresh.
- While editing, only the selected field gets a short underline. Short-press up to increment and down to decrement; values wrap within the field, and nonexistent dates are not kept when switching month or year. Editing the draft updates the weekday, day-of-year, and hourglass accordingly. Editing uses partial refresh; a full refresh follows save or cancel. The normal timekeeping screen follows V10.1.
- On a true power-up with the RTC lost, show a centered round pixel smiley, then move into time setting. When timing is stopped and the control register is in the reset state, use the residual date and hour/minute as the draft if they pass validation of date, weekday, and hour/minute/second; if invalid, start from 26-12-15 00:00. Cancel only resets the draft; timing does not start before saving. A normal soft reset that keeps the clock goes straight to timekeeping. After the only power source is suddenly removed there is no energy for a sad-face refresh; no low-battery threshold was added and power loss is not inferred.

## Refresh and Power

**Latest choice, 2026-12-19**　The user confirmed that normal timekeeping shows the current Beijing time every minute and that the normal five-minute full refresh is dropped. See [D-036](DECISIONS.md). The temporary pause in failure experiments is recorded separately and does not change the normal timekeeping target.

Do a full refresh at startup and when a valid time adjustment is committed. Normal timekeeping follows Beijing time: the RTC wakes every minute, and within the same hour only the minute area is partially refreshed; even at five-minute marks such as 05 and 10 there is no extra full refresh. At the top of the hour do a full refresh and update the hourglass, merged into one at midnight. A delayed wake only commits the current time, and duplicate minutes are deduplicated. Do a full refresh when the time moves backward or the date changes. BUSY waits must have a timeout, with fault traces, bounded recovery, and no success record written on failure. Driver completion and physical panel acceptance are recorded separately.

Prefer RTC minute wakeups, key interrupts, and sleep. The release build should evaluate debug-interface power draw, avoid busy-waiting and unevaluated full-frame RAM allocation. Measure partial-refresh usability, ghosting, full-refresh power draw, and battery life. If partial refresh is unsupported or the timing is unsuitable, provide measured results and alternatives, and change only after the user confirms.

On 2026-12-18 the user confirmed: during normal timekeeping, after a screen communication failure, timeout, or failed recovery, keep the RTC and retry once whenever the minute ends in 0 or 5. Reset the screen first and confirm it is idle, then commit a full refresh with the current time. The extra catch-up refresh in the next minute is dropped, and consecutive failures do not stop refreshing permanently. Do not retry in a loop within the same five-minute mark. Do not attempt automatically without a valid minute event; configuration errors and unsupported operations still stop. Keep the long-press down-key manual recovery, and never blindly change the date or time while the display is abnormal. Automatic retry applies only to the screen and must not be extended to erase/write, protection configuration, or similar operations.

## Acceptance Boundaries

Offline coverage includes the full-day hourglass, all weekdays, year boundaries, leap days, invalid input, time setting, refresh deduplication, and failure scenarios. On real hardware, also verify actual pixels, RTC accuracy, keys, partial-refresh window, BUSY, abnormal recovery, sleep/wake, power supply, battery life, and the factory backup/restore materials. Any hardware operation follows the [safety constraints](../AGENTS.md).
