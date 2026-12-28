语言：[中文](PACKAGE_NOTES.md) | **English** | [日本語](PACKAGE_NOTES.ja.md)

# About This Handoff Package

This package combines the starting files from the original `Pixel-Hourglass-V10.1.zip` project with the DAPLink/clock/test-clip materials collected so far.

Please read `AGENTS.md`, `README.md`, `docs/requirements.md`, `docs/hardware.md`, and `docs/PROGRESS.md` first.

Note: this is not a complete MCU firmware project that can be flashed directly. `firmware/core.c` and `core.h` are the starting code for the application-layer core logic. The actual MCU startup project, chip SDK, GPIO, RTC, e-paper driver, and low-power driver must be implemented after the hardware model and factory materials are confirmed.

Hardware reference images are in `docs/references/`.
