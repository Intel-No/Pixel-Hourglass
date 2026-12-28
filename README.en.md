# Pixel Hourglass

Language: [中文](README.md) | **English** | [日本語](README.ja.md)

A "pixel hourglass" clock built with a **CW32L010F8U6** microcontroller and a 2.66-inch black-and-white e-paper display. The left side shows a pixel hourglass that changes with the hours; the right side shows Beijing time, the day of the week, the date, and the progress through the year.

![Example](Photos/示例效果.jpeg)

![Real hardware](Photos/实拍效果.jpeg)

> This is the version I am happy with after my own debugging. The images above show the final rendered result running on real hardware.

---

## Downloads

- [Pre-flashed firmware package](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-firmware-v1.0.0.zip): a firmware image that is already debugged. Download it and let your AI flash it following the instructions inside the package
- [Factory backup and restore package](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-factory-backup-v1.0.0.zip): a double-read backup of the factory main Flash, for restoring a board you have bricked
- All releases: [GitHub Release](https://github.com/Intel-No/Pixel-Hourglass/releases)

This page and the release page are available in three languages: [中文](README.md) | **English** | [日本語](README.ja.md)

---

## What it does

- 24-hour `HH:MM`, English weekday + `YY-MM-DD`, and day-of-year / days-in-year
- The pixel hourglass on the left has 24 square grains, one for each hour of the day. Every hour one grain drops from the top to the bottom; at midnight the display refreshes and all dropped grains return to the top
- **The screen updates every minute** (partial refresh), and **a full refresh runs every 2 minutes** to prevent the e-paper from ghosting or smearing
- Two physical buttons: `SET` (top) and `BACK` (bottom)
  - Normal view: **long-press SET** to edit the time; **long-press BACK** for a manual full refresh
  - While editing: long-press SET to move through year → month → day → hour → minute; short-press SET to increase and short-press BACK to decrease; long-press BACK to cancel; long-press SET again on "minute" to save

---

## Tools you need

| Tool | Description | Reference |
| --- | --- | --- |
| **DAPLink debug probe** | CMSIS-DAP over USB to your computer, SWD to the clock board | ![DAPLink](Photos/DAPLink.jpeg) |
| **3 jumper wires** | Female-to-female, between DAPLink and the clock board | — |
| **2.54 mm 5-pin spring probe clip** | Clips onto the 5 test points at the lower-right of the board, no soldering | ![Probe clip](Photos/免焊夹.jpeg) |
| **CR2032 battery** | Powers the board. **Must be fresh**: an old battery cannot handle the e-paper refresh current, so the clock stops or freezes | — |
| **Shop (Pinduoduo, mainland China)** | Shop "暖风家", product "思维重置 Clock/0 小钟墨水屏磁吸时钟桌面摆件 2.66 英寸无光墨水屏", plain white, paid ¥39.9 | ![Purchase](Photos/购买商家.jpeg) |

> This shop is in mainland China (platform: Pinduoduo). If you are overseas, use a buying agent or a local platform, or simply buy the same hardware and test it yourself.

**Wiring (three wires, no more)**:

```
DAPLink side    →  clock board 5P (left to right: GND GND CLK DIO 3V)
GND             →  the second GND
SCK             →  CLK
SWD             →  DIO
RST / 3V3 / 3V  →  all left unconnected (do not connect!)
```

> ⚠️ Do **not** connect 3V3, 3V, or RST. The CR2032 is not rechargeable; connecting 5V/3V3 is risky.

Clock board 5P location (lower-right, next to the battery holder):

![Clock board 5P](Photos/时钟板%205P%20位置参考.png)

---

## Environment

You need **Python 3.10+**, **Node.js 18+**, and **a Windows PC** (the read-only and flashing tools in this project use Windows HID).

The Arm GNU toolchain and the CW32 SDK live in `build/cw32/` (**this directory is not uploaded**; prepare it as described below).

### 1. Prepare the toolchain (once)

`build/cw32/` should contain:

- `gcc/bin/arm-none-eabi-*.exe` (Arm GNU 14.3.Rel1)
- `sdk/` (CW32L010 standard peripheral library V1.1.0)
- `cmsis-5.9.0/` (CMSIS headers)

If you do not have them, obtain the same versions yourself (see the notes in `docs/SOURCES.md`). **Do not change versions casually** — the memory layout hashes depend on the toolchain.

### 2. Check the script dependencies

```powershell
# The flashing/diagnostic tools use only the Python standard library; no pip install needed
python --version
node --version
```

---

## Building the firmware

> For detailed toolchain download, checksum verification, flashing, and AI-reproduction steps, see **[docs/BUILD.md](docs/BUILD.md)**.

From the project root:

```powershell
# Build (no device connection, no network)
python -B tools/build_arm.py --bringup --minute
```

Output: `build/cw32/obj-minute/c1-minute.elf`

Run the tests:

```powershell
node tests/run.cjs                 # 5-minute full-refresh policy tests
node tests/run.cjs --minute        # minute-version tests
python -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## Flashing (writing the firmware to the board)

> Flashing **changes the device state**. Every flash script in this project requires **one authorization per operation** and never retries automatically.

### Option A: use the flash scripts in the project (recommended if you have some experience)

1. Wire up the three wires (see above), plug in USB, install a fresh battery
2. Confirm the board model and capacity: `CW32L010F8U6`, 64 KiB Flash, 20 pins
3. Flash with the scripts under `tools/` (for example `c1_fivefull_flash_*.py`). The script will:
   - read the whole chip and verify the current firmware;
   - temporarily enable the Flash clock, write the changed pages, and re-lock each page;
   - read back and verify the whole chip;
   - calibrate the RTC and perform one soft reset
4. Once verified, the screen should show the real time and do a full refresh every 2 minutes

> The authorization dates and hashes in the scripts are **specific to the original machine**; adjust them the same way for a different machine or firmware. **Read `AGENTS.md` and `backup/README.md` first.**

### Option B: let an AI do it for you (recommended for beginners)

After cloning the repository, send this to an AI such as DeepSeek or Codex:

```
I cloned the Pixel-Hourglass repository to <your path>.
Please read AGENTS.md, docs/HANDOFF-DSH.md, docs/PROGRESS.md, docs/DECISIONS.md,
docs/hardware.md, docs/SOURCES.md and prototype/day-progress-v10.1.html,
then help me:
1. Check that the toolchain is complete (build/cw32).
2. Build with python -B tools/build_arm.py --bringup --minute.
3. Wire up the three wires (GND->GND, SCK->CLK, SWD->DIO, everything else unconnected) and install a fresh CR2032.
4. Following the authorization rules in AGENTS.md, first identify the chip read-only and double-read the factory Flash for backup.
5. After I authorize it separately, flash the minute version and calibrate the time.
Before each step, tell me what you are going to do, the risks, and what success looks like, and wait for my confirmation.
```

The AI will follow the project documents step by step, and **you only need to reply "authorize" at the key steps**.

---

## Shortest brief for an AI

If you just want an AI to understand the project:

1. Read **AGENTS.md** (development constraints) first
2. Then read **docs/HANDOFF-DSH.md** (handoff) and the top of **docs/PROGRESS.md** (current status)
3. Build command: `python -B tools/build_arm.py --bringup --minute`
4. Flash command: `python -B -m tools.c1_fivefull_flash_<date>` (adjust the authorization for the day)
5. Before flashing you **must**: identify read-only → double-read backup → separate authorization → flash → full-image verify → calibrate → reset
6. **Never** retry automatically, and **never** auto-unlock / mass-erase / write option bytes

---

## FAQ

- **Screen stuck on an old time / not updating**: most likely the **battery**. Use a fresh CR2032; do not use an old or rechargeable cell
- **Vertical lines or color cast after flashing**: partial-refresh ghosting. It clears at the next full refresh (every 2 minutes); you can also **long-press BACK** to refresh immediately
- **Chip not detected**: check that the three wires are correct, the clip is seated firmly, and RST/3V3/3V are left unconnected
- **Clock stops**: check whether the RTC is running; on a cold start the firmware shows a smiley and enters the time-setting screen (see the Easter egg below)

---

## Easter egg

On a cold start (RTC lost or stopped), the screen shows a **pixel smiley** and then enters the time-setting screen. It is a small detail in the design.

---

## Repository layout

| Path | Description |
| --- | --- |
| `firmware/` | Source (app, fonts, hourglass, e-paper driver, board entry) |
| `tools/` | Build, read-only identification, backup, flashing, and calibration scripts |
| `tests/` | Offline C/Python tests |
| `prototype/` | V10.1 HTML visual reference |
| `docs/` | Requirements, hardware evidence, progress, decisions, handoff |
| `Photos/` | Renders and real photos |
| `backup/` | Factory materials and backup notes (**note the privacy: screenshots with personal information are not uploaded**) |

---

## License

- **Original code in this repository**: [GPL-3.0](LICENSE)
- **Third-party components and factory firmware**: they keep their own licenses and are **not** covered by GPL-3.0. See [NOTICE.md](NOTICE.md)
- `build/cw32/` (Arm GNU, CW32 SDK, CMSIS) and `backup/` (factory backup) are **not distributed with the repository**; prepare them yourself as described in [docs/BUILD.md](docs/BUILD.md)
