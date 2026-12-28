语言：[中文](C1-DISPLAY.md) | **English** | [日本語](C1-DISPLAY.ja.md)

# C1-0266 Rev A1.4 First Debug Firmware

> This page preserves the first implementation. The narrow window had misalignment; later revisions fixed it. See [time setting and partial refresh record](C1-DISPLAY-FIX.md).

2026-12-15. Target: CW32L010F8U6. **The first revision was written and shown on the actual device after debugger-assisted startup.** The user confirmed the orientation and the minute advance. See [first flash, diagnostics, and subsequent build record](C1-FIRST-FLASH.md). The sections below describe the first revision's design and the historical builds. The local output [ELF](../build/cw32/obj/c1-retained-rtc.elf) and [linker map](../build/cw32/obj/c1-retained-rtc.map) contain the waveform parameters for this particular device and remain on this machine. See [build, data verification, and image scope](C1-BUILD-2026-12-15.txt) for details.

## Evidence 1: Live sampling while the factory firmware was running

The [raw log](SWD-BOARD-2026-12-15.jsonl) records a single authorized access at 00:15:54–55 (UTC+09:00). It first verified the signature, capacity, and pin count, then read the system clock configuration and the peripherals whose clocks were enabled. Only the probe and the debug interface were configured; nothing was written to target peripherals, memory, or clocks. There was no reset, halt, protection removal, or re-read of the main Flash. The debug request was released and the session exited at the end. Electrical safety margins were not measured.

| Evidence | Conclusion that can be drawn |
| --- | --- |
| SYSCTRL CR0=0, CR1=0x151, CR2=0xC08 | HSI is the system source, HCLK and PCLK are undivided, LSE is enabled, and the SWD alternate-function retention is in place. The HSI frequency was not measured directly. |
| AHBEN=0x30, APBEN2=0x112, APBEN1=0 | The configuration clocks for both GPIO banks and the RTC are on; the SPI clock is off. The SPI registers were skipped as planned. |
| RTC CR0=0x8B, CR1=0, PSC=0x3FFF | Running, 24-hour, minute period, LSE, division 1×16384. 32.768 kHz is the nominal value derived from the 2 Hz tick. The calendar was not read and the error was not measured. |
| GPIOA AFRL=0x03300000, ANALOG=0x1FF | PA05 and PA06 have alternate-function fields of 3. The display pins are in analog mode, so this IDR reading cannot be used to judge BUSY. |
| GPIOB DIR=0xFF, PUR=0x8C, ANALOG=0x73, IDR=0x8C | PB02 and PB03 are both pull-up digital inputs and both sampled high. The active level when pressed and the key names still need key testing. |

Basis: the [Xinyuan user manual Rev 1.2](sources/2026-12-14/CW32L010_UserManual_CN_V1.2.pdf), pages 42, 65–73, 78–80, 124–129, 142, 149–154, 159, 453–459, and 558, plus the local Xinyuan standard library V1.1.0 headers.

## Evidence 2: The factory backup of this board

After comparing the two main Flash files, a local Arm GNU objdump was used to inspect Thumb peripheral initialization and the display call sites. The offsets below apply only to this particular pair of originals listed in the [backup index](../backup/README.md). Reference: the [UC8251d interface definitions](https://www.buydisplay.com/download/ic/UC8251.pdf#page=35) and [CDI polarity definitions](https://www.buydisplay.com/download/ic/UC8251.pdf#page=27). No waveforms or examples from other panel models were flashed into the clock.

| Original location | Board-level facts extracted |
| --- | --- |
| 0x3234, 0x32C2 | Panel configuration and resolution command 61, data 98 01 28, native 152×296. The full panel part number is still unknown. |
| 0x3050, 0x3070, 0x1C08, 0x1AEA | 5,624 bytes, 296 rows, 19 bytes per row, landscape column index equals 295 minus the native row index, most significant bit of each byte first |
| 0x3470, 0x354C, 0x4B1C, 0x3894, 0x38D0 | SPI host, one-way transmit, 8 bits, CPOL=0, CPHA=0, MSB first, PCLK/2, PA05 and PA06 on AF3. PA03 chip select, PA04 command low / data high |
| 0x3628, 0x3838, 0x3B7C | PA02 resets high-low-high; PA01 waits while read low, then leaves a gap when read high. The physical timing was not measured. |
| 0x2E14, 0x3318, 0x3574, 0x35D0, 0x35FC | Five waveform tables each for full refresh and partial refresh, corresponding to commands 20–24, 56 bytes per table. Parameters were read in order only from the checksum-matched original. |
| 0x33A0, 0x30E6, 0x2E20, 0x381A, 0x3800 | On this board, set a 90 window then send 91; 10 and 13 send the old and new images respectively, 12 refreshes, 92 after partial refresh, 02 powers down, 07 A5 deep sleep |

## Engineering implementation and trade-offs

- The [encoder](../firmware/c1_pixels.c) maps 400×200 to 296×152 on the principle that adjacent rectangles share a boundary. The logical horizontal coordinate maps to the reversed row, and the vertical coordinate maps to the native column. It uses an 8-row × 19-byte buffer. For the white background it selects CDI 0x97 from the factory's daytime branch; a black dot is 0. The factory's inverted-video behavior for other times of day is not introduced. The physical screen orientation, the white background, and the black/white mapping need photo verification.
- The [display driver](../firmware/c1_panel.c) uses a white old plane for the first refresh. After that it redraws from the last successful time and the new time, avoiding caching two frames. The minute window is native columns 24–63, rows 17–63, inclusive, 235 bytes per plane. After a refresh command it must observe BUSY going low and then high, and it commits only after the power-down and deep-sleep transfers complete. On failure it releases the chip select, disables SPI, and holds the panel reset line low; the debug program stops, and this cannot be used to infer that the analog supply is fully off.
- The [startup code](../firmware/c1_bringup.c) and [linker script](../firmware/c1_0266.ld) are for short debugging sessions only. Startup requires 4 MHz HSI, the factory RTC still running, LSE stable and configured as recorded on this machine. The reset scope is in table 4-1. A power loss clears the RTC state. When the configuration does not match, it stops and writes no invented time. The RTC only sets the necessary minute-interrupt enable and clears the already-handled periodic flag; it does not set the date. There is no cold-start time setting or physical key interaction yet.
- The debug build uses SysTick timing: 1 ms while active, with a 4 s idle count period. To avoid the debug-disconnect risk the manual warns about in §23.8, HCLK stays active and the processor keeps running while waiting for interrupts, so **it cannot be used for long-term battery operation or runtime assessment**. The display controller deep sleep and the MCU deep sleep are independent. Low-power wake-up will be wired up separately after the timing is verified. As development values, each BUSY wait is 10 s, the total display deadline is 35 s, and on an invalid RTC it re-reads after 500 ms.
- The debug symbol c1_diagnostic preserves the startup and fault location. 0 startup, 1 main clock mismatch, 2 factory RTC mismatch, 3 running, 4 time unreadable, 5 display fault, 6 unexpected interrupt, 7 initialization failure. 3 only means the program is running. The actual screen state must be checked separately via app.display.last_success and observation.

## Local verification and write boundaries

`python -B tools/build_arm.py` does not need the private backup by default and does not produce a startup image. `python -B tools/build_arm.py --bringup` additionally checks the two originals and produces the 560-byte waveform parameters, limited to the build directory, and the local debug ELF. Neither build connects to the chip. The vendor RTC source already has uint8_t range warnings, which are recorded separately from this project's checks.

`node tests/run.cjs --optimized --c1-pixels` performs 1,449 full-frame bit-by-bit comparisons and 1,152 partial-refresh assembly checks against the actual encoding functions. The reference is reverse sampling at the physical pixel centers of the original V10.1 logic output. Device responses were not simulated, and physical BUSY, screen ghosting, and power consumption were not tested.

The 8,076 load bytes of this ELF cover 0x0000–0x1F8B, touching 512-byte pages 0–15. The last 116 bytes of page 15 are not in the image, and the factory content there is not all FF. The last page is reserved at link time, and the ELF does not touch 0xFFF0–0xFFFF. **The linker layout must not constrain the downloader's erase scope.** The first on-device operation preserved the pages and verified the full image as planned. Restoring the factory program has not been rehearsed. The current `--bringup` build produces a separate c1-rtc-wait.elf, which has not been flashed. Any further erase and programming still requires separate explicit authorization.
