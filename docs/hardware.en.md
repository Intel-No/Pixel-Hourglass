语言：[中文](hardware.md) | **English** | [日本語](hardware.ja.md)

# Clock/O: Physical Verification and Wiring Boundaries

2026-12-20 22:02:04 [Single refresh after ending debug communication](SWD-C1-45d4b676-watch-20261220-220152.jsonl) reported low voltage during the configuration phase, earlier than the 0x04 wait at 21:55. This cannot be used to determine whether the debug probe is supplying power or back-feeding, nor to locate the fault to the battery, battery holder, or display. The clock kept running. Debug communication has ended; the setup is still treated as physically energized.

2026-12-20 21:55:22 [Display request](SWD-C1-45d4b676-display-after-2138-once-20261220.jsonl) again showed the MCU nominal 2.6 V low-voltage range at 32 ms into display power-up, with no frame sent. The RTC and the host agreed to the second in Beijing time. Battery terminal voltage was not measured and the faulty part was not identified. Communication has ended; the physical wiring is still treated as energized.

2026-12-20 21:43:43 [Latest recheck](SWD-C1-45d4b676-watch-20261220-214331.jsonl). Same-version single-page erase/write and full-image read-back both succeeded. After reset, the power-up flag, clock stop, and display power-up timeout appeared again. After separately restoring the RTC, the clock crossed a minute on its own while the display stayed isolated. Display power-up voltage was not measured this time and the faulty part was not identified. Communication has been exited; treated as physically energized.

2026-12-20 21:31:28 [Single run with reduced MCU repeated scheduling](SWD-C1-45d4b676-light-frame-once-20261220.jsonl) still detected MCU low voltage at 32 ms into the display power-up wait, with no frame sent. The RTC and the host agreed to the second in Beijing time. Communication has been exited. The cause of the supply and load behavior is undetermined; still treated as energized.

2026-12-20 21:24:22 [Single display recovery](SWD-C1-45d4b676-single-frame-once-20261220.jsonl) again reported MCU low voltage at 32 ms into the power-up wait, and the on-board RTC still agreed with the host to the second in Beijing time. Idle display detection showed no low-voltage indication. This cannot determine the actual battery terminal voltage, contact condition, or whether the display is damaged. Communication has ended; still treated as energized.

2026-12-20 21:15:49 [Same-version rewrite and recheck](C1-SLEEP-2026-12-20.md). Page 1 flash and full-image verification succeeded. Low-voltage indications were zero both at idle and before/after erase-write, and display startup was not overwritten. After reset, the power-up flag, RTC stop, and display power-up timeout were found again. After a separate one-off time setting, short-term timekeeping was normal and the display stayed isolated. Communication has been exited; treated as physically wired and energized.

2026-12-20 21:00:08 [Latest run](C1-SLEEP-2026-12-20.md). The user confirmed the wiring was unchanged and the same CR2032 was still in use. The power-up reset flag, clock stop, and display startup timeout appeared again. The internal clock was restored separately, and the display stayed isolated. Voltage was not measured this time, so the cause of the clock stop cannot be asserted. Debug communication has ended; the physical wiring is still treated as energized.

2026-12-20 16:00:22 [Latest review](C1-SLEEP-2026-12-20.md). Switched back from the cold-start setup to the live view. Idle detection showed 0/32 low-voltage readings. At about 32 ms into the display power-up wait, a low-voltage indication appeared in the MCU VDD nominal 2.6 V range. No frame was sent, refresh was stopped, and the RTC kept running. The debug session has been exited and the physical wiring is still treated as energized. The user has no other battery or meter. The specific effects of the battery, battery holder, or display load were not determined.

2026-12-20 15:31:34 [Latest bench record](C1-SLEEP-2026-12-20.md). The normal-sleep minute version 45d4b676 was written to a single page and verified. After leaving flash mode, a power-up reset and clock stop appeared again. After starting only the RTC, the clock crossed a minute on its own and the time was accurate to the second of this sample. The display remained isolated and communication was exited. Idle detection cannot rule out low voltage during display power-up.

2026-12-20 14:57:29 Review. [Minute version 268c2265 and latest bench record](C1-MINUTE-2026-12-19.md). The user confirmed the original wiring, the RTC agreed with the host to the second in Beijing time, and the display had not recovered. After setting the time, the first frame failed after a 10-second wait on 0x04. A separate temporary low-voltage check was terminated because the check state did not match, before 0x04 was sent, so the display power-up voltage for this run was not measured. Automatic refresh is paused, the check is disabled, and the debug session has been exited. The temporary settings are lost on reset, and the wiring is still treated as energized.

2026-12-19 22:09 Updated 24ec12e3 to the minute version, changing only two pages; the main Flash full read-back matched. After exiting at 22:11 the clock stopped again. The earlier historical state is kept below.

2026-12-19 21:52:48 The user chose to pause automatic refresh and keep only internal Beijing time timekeeping. [Read-only verification](SWD-C1-24ec12e3-watch-20261219-215236.jsonl) crossed 21:50, the clock kept running, no new refresh was added, and the debug session was ended. This is a temporary interruption setting and is lost on restart.

21:41:12 (Beijing time) [Read-only result](SWD-C1-24ec12e3-watch-20261219-214100.jsonl) confirmed the RTC was running while the physical display still showed 21:23. After trying normal sleep and a transfer against the factory configuration, it still timed out during power-up. The session was ended with no Flash or wiring changes.

2026-12-19 The user confirmed the original three wires, the clip, the CR2032, the power pins left empty, and the USB all unchanged. The board still had 24ec12e3. [This round's comparison](C1-CLOCK-2026-12-19.md) recorded a 2.6 V-range low-voltage indication during display power-up and a clock stop. The actual battery terminal voltage was not determined, and pin level margins were not verified. After the debug session was exited, the setup is still treated as energized.

2026-12-18 21:17 Upgraded to the [five-minute continuous recovery version 24ec12e3](C1-PERIODIC.md). Full read-back passed, Beijing time was corrected, and one soft reset was performed. The flash session was released at 21:17:46. The wiring was unchanged and is still treated as energized. Releasing the debug-domain request and unplugging the debug probe are two different conditions.

2026-12-18 20:54 On reconnect, the MCU counter had already reached 486324 ms. This run wrote the [five-minute version fa27056f](C1-FIVE.md) and the full read-back passed. Beijing time was calibrated at 20:56:07 and the 21:00 full refresh was confirmed on the physical display by the user. The debug session ended at 21:02:26, still treated as physically wired and energized.

The earlier same-day [pre-write check for the five-minute version](C1-FIVE.md) found the MCU counter was discontinuous and the RTC had stopped. The user confirmed a new CR2032 had been fitted: USB was disconnected and the battery removed first, then the clip was moved away. The new battery alone showed no refresh on startup, and the user reconnected the three wires and USB. The read-only early sample still started from power-up. In the 20:45:56 pre-flash check, the MCU again started running from power-up, and no further reset was seen while the old image was fully read. Voltage was not measured, so the reset cause cannot yet be determined.

2026-12-17. **SWD bench testing confirmed CW32L010F8U6, and the factory main Flash was read twice successfully.** 100 kHz was the requested value. After backup, the factory program was observed to skip seconds. The [first custom program was then written](C1-FIRST-FLASH.md), and the later [corrected version d327f95e](C1-DISPLAY-FIX.md) was locked back and verified. The user confirmed the minute position recovered. It was then the [clock-stop time-setting version f5a8c0e7](C1-RESUME.md), Beijing time was calibrated, RTC timekeeping was verified on the bench, a gray-background 20:43 appeared, and after reconnecting, automatic refresh was paused again at 21:29. See [clock, button, and display record](C1-RESUME.md). The SWD session has been exited. The device is still treated as energized, and wiring is not changed while powered. Communication voltage, supply margin, and back-feed current were not measured. Protocol success is not proof of electrical safety.

The connection history is in the [full log](SWD-2026-12-14.md). The user once connected a 3V wire without unplugging USB, then removed the 3V3 connector, reinstalled the CR2032, and reconnected USB. The latest confirmation keeps only three wires: GND→second GND, SCK→CLK, SWD→DIO; RST, 3V3, and target 3V are all disconnected.

## 1. Evidence and Direction

- [IMG_5993.JPG](references/IMG_5993.JPG) is the user's clock board. Take the upright text, the display flex cable on the left, the battery holder on the right, and the 5P at the lower right as the reference orientation. The phone portrait photo must be rotated 90° counterclockwise. The battery holder state in the photo cannot show whether a battery is installed now; the current state follows the latest user confirmation and the records above.
- [IMG_5994.JPG](references/IMG_5994.JPG) is the user's DAPLink, with the component side facing the observer, Type-C on the left, and the five pins on the right. The header has jumper wires, and the far ends are outside the frame. The black wire appears to be off the marked center of the five pins; continuity cannot be inferred from wire color, connector adjacency, or the photo. The user disconnected all of these connectors before the first USB insertion.
- Both original images were checked byte by byte and keep their EXIF, for local reference only. Hashes are in the [source index](SOURCES.md). The button functions in this file come from the factory manual as relayed by the user; the existing [PDF](dap_manual.pdf) in the project is the debug probe manual.

## 2. Clock PCB

| Item | Directly readable or user-verified | Still to be verified |
| --- | --- | --- |
| Board | MindReset, C1-0266, Rev A1.4, CR2032, positive terminal outward | Power path, actual MCU VDD under load |
| MCU | Board marking CW32L010. Bench signature CW32L010F8U6, 20 pins, matching the QFN20 in the ChipSource table 3-1 | Top markings unreadable. No electrical measurements made |
| Display | Marked UC8251 IC. Factory firmware sets 152×296, 19 bytes per row, landscape workspace 296×152. Waveform source in the [board-level record](C1-DISPLAY.md) | Panel part number, controller suffix, actual timing, long-term ghosting and refresh energy |
| 5P | Front side left to right: GND, GND, CLK, DIO, 3V. The vendor confirmed 2.54 mm and recommended SWD. The user confirmed a 2.54 mm single-row 5P I-header spring test clip fits mechanically | Whether the two GNDs are the same net, 3V direction, each probe-to-terminal mapping, adjacent shorts, and contact reliability |
| Other test points | PA00, NRST, PB06, PB05, PB04, plus VCC and GND | These points are not used in this phase. The relationship between VCC and 3V is unknown |
| Clock source | Bench RTC CR1=0, CR0=0x8B, PSC=0x3FFF, LSE, 24-hour format, minute event. After reset, IER=0x40 was also measured, date 2027-01-01, seconds incrementing, time not set | Crystal parameters, measured deviation, low-power current draw, and calibration values |

The CW32L010 series listed by ChipSource is Cortex-M0+, up to 48 MHz. The bench capacity signature is 65,536 bytes main Flash and 4,096 bytes SRAM. The core frequency was not measured. Block drawing is kept: if the panel is 296×152, one 1 bpp frame needs 5,624 bytes. [Sources and page numbers](SOURCES.md)

### 2.1 Silkscreen Cross-Check Against the ChipSource Pin Table

The table below lists MCU pin numbers by the QFN20 package of CW32L010F8U6 and must not be read as flex-cable pin order. The GPIO labels are photo evidence; electrical continuity and alternate-function registers were not tested.

| MCU | QFN20 pin | Board marking or use | Assessment |
| --- | ---: | --- | --- |
| PA01 | 3 | EPD_BUSY | The factory driver treats low as busy; awaiting physical display verification |
| PA02 | 7 | EPD_RESET | Display reset, distinct from MCU NRST |
| PA03 | 10 | EPD_CS | Chip select, evaluated as GPIO control |
| PA04 | 11 | EPD_DC | Data/command select |
| PA05 | 12 | EPD_SPI_CLK | SPI_SCK, bench AFRL is AF3 |
| PA06 | 13 | EPD_SPI_MOSI | SPI_MOSI, bench AFRL is AF3 |
| PA07 | 14 | SWDIO | ChipSource default debug function, expected to DIO |
| PA08 | 15 | SWCLK | ChipSource default debug function, expected to CLK |
| PB03 | 17 | Up key, right key in the original portrait photo | Up key measured as PB03, active low, SET |
| PB02 | 16 | Down key, left key in the original portrait photo | Down key measured as PB02, active low, BACK |

The factory firmware uses hardware SPI. The AF3 configuration of PA05/06 was checked, and the capture was taken with the clock disabled. PB03 and PB02 both measured as pulled-up digital inputs sampled high. Aligning with the original photo against the [case reference image](references/clock_rear_pcb_and_5pad_header.jpeg), the up key is SET and the down key is BACK, cross-checked against the [measured order](C1-DISPLAY-FIX.md); debounce timing is verified separately. See [sampling](SWD-BOARD-2026-12-15.jsonl) and the [display development record](C1-DISPLAY.md).

The factory manual as relayed by the user: SET long-press edits, short-press moves up; BACK long-press forces a refresh, short-press moves down. The user confirmed that during editing, long-pressing SET switches, saving happens after the minute, and long-pressing BACK cancels. The button version has read back PB02/03 pull-ups, digital input, and both-edge interrupt enable.

## 3. Standalone DAPLink

Lu Xiaoban / Lüshen black Type-C version. In the original photo orientation, down the right side **from top to bottom** is `3V3 / SWD / SCK / GND / RST`. With Type-C turned to the top, the five pins **from left to right** are `RST / GND / SCK / SWD / 3V3`. There are also four holes V/G/K/D, left empty in this phase and not used to connect the clock.

- The MCU shows a recognizable ST logo, STM32F, and 103C markings; the later markings are faint, roughly 12 pins per side. Studied as the STM32F103C series; the full part number and authenticity are unverified. X1 is marked 8.000 MHz, and there are 220 markings near U1 and R9/R11. Component markings cannot prove current capability, series paths, or level shifting.
- Page 2 of the probe manual's PCB diagram labels header 3V3 with the same on-board net name; the center pad in the diagram is labeled 37 GND, and the pin layout does not exactly match the physical board's extended pins. Given U1 and the power layout, 3V3 may connect directly to the local regulator and should be treated as a possibly energized output. No schematic for the same version, no reliable U1 part number, no rated output current, and no level-following specification were found. It must not be used as a VTref input or as a power source.
- Pages 1–2 state that LED1 is lit at power-up, LED2 blinks slowly once the computer recognizes the device, and Win10/11 usually needs no driver. The examples on pages 3–5 use Keil MDK, CMSIS-DAP, and SW, with text claiming up to 10 MHz. LED behavior is for reference only. The example firmware version, rate, and target identification code are not results from this machine.
- Page 4 checks "update target before debugging" and page 5's log contains a full-chip erase record. Do not copy the download examples. The driver installation flow for older systems on pages 2–3 does not apply to this machine. Do not update the probe firmware.

### 3.1 Phase 2 Bench Measurements and Recheck Scope

The [standalone check record](DAPLINK-2026-12-14.md) shows VID/PID C251:F001, CMSIS-DAP_LU, and a successful HID MI_02 information query. The protocol report is 1.0, capabilities 0x03, and the product firmware field is empty. CDC was COM6 this time and was not opened. The following is the recheck boundary.

First remove all external jumpers while USB is disconnected. **Schedule only one operation at a time and wait for the user's feedback.** Only after confirming the header is empty, separately schedule connecting to the computer with a USB data cable. The target, test clip, and all headers remain separated at all times. After the user confirms, first check the current Windows PnP device, the bus-reported name, parent/child interfaces, VID/PID, driver, and status, distinguishing HID from WinUSB. Lights, a serial port, or a disk alone are not enough to confirm CMSIS-DAP.

If further verification is needed, query DAP_Info only on the confirmed standalone probe, distinguishing the 0x04 protocol version, 0x09 product firmware version (may be empty), and the SWD bit at the top of the 0xF0 capability byte. Protocol queries must stay within the user-confirmed scope. Target connection, reset, download, update, and writing files to any virtual disk that appears are prohibited.

## 4. Target Board Power and Signal Assessment

Initially the user reported GND to the clock's second GND, SCK to CLK, SWD to DIO, with RST, 3V3, and 3V all disconnected. The later case with an added 3V wire is in the update at the top. The user re-checked and confirmed the wiring is correct. No photo of this wiring or meter continuity record was obtained. The user accepted the remaining risk of untested communication levels and confirmed there is no same-version adaptation or back-feed protection material. The table below is for later cross-checking and is not permission to power up.

**Battery-only power is a candidate; direct three-wire connection has not passed safety verification.** Even with 3V3 disconnected, injection or back-feeding through the signal pins is still possible. PA07/PA08 of the CW32L010 are TC type; ChipSource datasheet tables 7-1, 7-2, 7-4, and 7-23 give an input upper limit of VDD + 0.3 V and input thresholds. If VDD is 3.0 V, an assumed 3.3 V high level has no margin. If VDD is 2.8 V, the limit is only 3.1 V. These are worked examples, not a substitute for measurement. A wide chip supply range does not mean arbitrary signal voltages are acceptable. Lowering the SWD rate does not solve this.

| Probe signal | Candidate target end | Verification required |
| --- | --- | --- |
| GND | One confirmed GND | The two GNDs are untested; do not short them |
| SCK / SWCLK | CLK | Must verify probe output to target input |
| SWD / SWDIO | DIO | Bidirectional; must verify both drivers, level thresholds, pull-ups, and direction switching |
| RST | No corresponding 5P pin | Left empty; do not rewire to NRST |
| 3V3 | Not mapped | Target 3V and VCC are both left empty |

**Do not pass the two 5P headers straight through by position.** Only after the following verification is complete and separate user confirmation is obtained should repowering and active communication be considered:

1. Obtain circuit evidence for the actual version or reliable measurements confirming the probe 3V3 direction, SWD signal voltage, pull-up source, clock VDD range, bidirectional thresholds, power-off state, and back-feed risk. If the 3V3 rated current is unknown, do not use it as a power source. A multimeter can help check static voltage and power-off continuity but cannot by itself verify pulse peaks, timing, and transients.
2. In a fully power-off standalone check phase, confirm both GNDs, the terminal-to-probe mapping, orientation, misalignment, and adjacent-short risk. Moving the clip while powered or judging by wire color is prohibited. Continuity measurements may be scheduled item by item only after both sides are completely powered off and safely separated.
3. If a direct interface cannot be shown to have sufficient margin, prefer a probe that explicitly supports target voltage following, has a high-impedance reference input, and specifies power-off isolation, or a level-adapter solution dedicated to bidirectional SWDIO direction switching. Verify the reference voltage tap point first; connect no power pin without evidence.
4. CR2032 is not rechargeable. USB 5V and unverified dual supplies are prohibited. When no suitable instrument or reliable material is available, target connection is suspended. The initial plan was about 100 kHz in future, only for contact and signal stability; use a value the tool supports.

[Identification and backup plan](../backup/README.md) · [Technical sources, display, and toolchain](SOURCES.md)

## 5. Retained Older Material

[Vendor pinout image](references/daplink_pinout_reference.jpeg), [clock front](references/clock_front_reference.jpeg), [case rear](references/clock_rear_pcb_and_5pad_header.jpeg), plus the probe vendor reply and two purchase screenshots under local references. The vendor reply confirmed CMSIS-DAP/SWD but gave no electrical specifications. The purchase screenshots contain personal information; the originals are not distributed.
