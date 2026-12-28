语言：[中文](BUILD.md) | **English** | [日本語](BUILD.ja.md)

# Build and Environment Reproduction Guide

For readers who **already have a working foundation**: reproducible steps for setting up the environment, building, flashing, and testing.

> Flashing changes the state of the device. **Every step needs its own separate authorization, and no automatic retries.** Before you touch anything, read [AGENTS.md](../AGENTS.md) and the [backup rules](../backup/README.md).

---

## 1. What you need

| Item | Version | Notes |
| --- | --- | --- |
| Operating system | Windows 10/11 x64 | This project's read-only and flashing tools are based on Windows HID |
| Python | 3.10+ | Standard library only, no pip needed |
| Node.js | 18+ | Only runs the C host tests |
| Arm GNU toolchain | **14.3.Rel1** (arm-none-eabi) | The version affects the layout hash; do not swap it |
| WuHan Xinyuan CW32L010 standard library | **V1.1.0** | |
| CMSIS_5 | **5.9.0** (only `CMSIS/Core/Include`) | The Xinyuan headers depend on `core_cm0plus.h` |

**Do not** upload `build/cw32/` to GitHub (already excluded by `.gitignore`).

---

## 2. Downloading the toolchain

The links and checksums below come from this project's actual usage. See [SOURCES.md](SOURCES.md) for details.

### Arm GNU 14.3.Rel1 (Windows arm-none-eabi)

- Link: <https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip>
- Size: 291,670,457 bytes
- SHA-256: `836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8`
- After unpacking, put `bin/` in `build/cw32/gcc/bin/` (you should see `arm-none-eabi-gcc.exe`)

### Xinyuan CW32L010 Standard Library V1.1.0

- Link: <https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip>
- Size: 2,880,320 bytes
- SHA-256: `6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13`
- After unpacking, put the standard library in `build/cw32/sdk/`

### CMSIS_5 5.9.0 (Core/Include only)

- Repository: <https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include>
- License: <https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt>
- Files needed: `core_cm0plus.h`, `cmsis_version.h`, `cmsis_compiler.h`, `cmsis_gcc.h`, `mpu_armv7.h`
- Put them in `build/cw32/cmsis-5.9.0/`

### Expected directory layout

```
build/cw32/
├── gcc/bin/arm-none-eabi-*.exe
├── sdk/Libraries/...
└── cmsis-5.9.0/*.h
```

---

## 3. Building the firmware

From the project root:

```powershell
python -B tools/build_arm.py --bringup --minute
```

Output: `build/cw32/obj-minute/c1-minute.elf`

**Common variants**:

```powershell
python -B tools/build_arm.py                 # compile only the application library
python -B tools/build_arm.py --bringup      # link the full five-minute build (full refresh every 5 minutes)
python -B tools/build_arm.py --bringup --minute            # minute build (partial refresh each minute + full refresh every 2 minutes)
python -B tools/build_arm.py --bringup --minute --nodisp   # no-display verification build (RTC runs only, screen not driven)
```

---

## 4. Running the tests

```powershell
node tests/run.cjs                 # five-minute strategy
node tests/run.cjs --minute        # minute build strategy
node tests/run.cjs --optimized
python -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## 5. Flashing

### 5.1 Wiring

```
DAPLink side  →  Clock board 5P (left to right: GND GND CLK DIO 3V)
GND           →  second GND
SCK           →  CLK
SWD           →  DIO
RST / 3V3 / 3V →  left unconnected
```

Install a **new CR2032**. An old battery cannot handle the e-paper display refresh current.

### 5.2 Read-only identification and backup first

```powershell
python -B tools/dap_info_windows.py --info-only
```

Confirm the DAPLink is online and its VID/PID is `C251:F001`.

Before the first flash you **must** follow [backup/README.md](../backup/README.md) and do **read-only identification plus a double-read backup** (confirm the model `CW32L010F8U6`, 64 KiB, 20 pins, and the read-protection status). **A backup does not guarantee recoverability.**

### 5.3 Flashing

The flash scripts under `tools/` are **one-authorization-per-operation** scripts; the dates, hashes, and page plans inside them are **specific to this machine**. When you move to another machine or another firmware, apply the same approach with the values adjusted:

1. Read the whole chip, compare page by page against the target image, and determine the **changed pages**
2. Temporarily enable the Flash clock (`AHBEN`), write page by page with the in-RAM page writer, lock it back, and verify by reading each page back
3. Read the whole chip back and verify the SHA-256 and that areas outside the changed pages are unchanged
4. Restore the clock gating, calibrate the RTC, and issue one soft reset

**Authorization boundary**: every erase/write, reset, and retry requires **separate authorization**; automatic unlock, full-chip erase, and option-byte writes are forbidden.

---

## 6. Letting an AI reproduce it for you

After cloning the repository, send something like this to DeepSeek, Codex, or a similar tool:

```
I cloned Pixel-Hourglass to <path>. Please first read AGENTS.md, docs/HANDOFF-DSH.md,
docs/PROGRESS.md, docs/DECISIONS.md, docs/BUILD.md, docs/SOURCES.md, and
prototype/day-progress-v10.1.html

Then prepare the build/cw32 toolchain as described in docs/BUILD.md and build:
  python -B tools/build_arm.py --bringup --minute

Hardware: three DAPLink wires (GND→GND, SCK→CLK, SWD→DIO), everything else unconnected, install a new CR2032
Before each step, tell me the purpose, the operation, what success looks like, and what to do on failure, then wait for my confirmation;
erase/write, reset, and retry each need separate authorization, and automatic retries are forbidden
```

---

## 7. Acceptance

- The screen shows real Beijing time, **updated every minute**
- A **full refresh** happens **every 2 minutes** (clearing broken digit segments and ghosting)
- Long-press `SET` to enter time setting; long-press `BACK` to cancel or force a manual full refresh
- When the wires are disconnected it runs independently without resetting, and the RTC keeps time accurately

See the top of [PROGRESS.md](PROGRESS.md) for details.
