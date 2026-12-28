语言：[中文](SOURCES.md) | **English** | [日本語](SOURCES.ja.md)

# Technical Source Index and Engineering Basis

2026-12-14. Phase two archived only public documents. Later, separate authorization was obtained to download the in-project build tools, standard library, and CMSIS dependencies; see the end of this document. Operations shown in examples and materials do not constitute execution authorization.

## Local Originals

The [archive directory](sources/2026-12-14/) contains 5 PDFs and 11 raw snapshots of material pages; the web pages are saved as .html.txt for read-only reference. In the [verification manifest](sources/2026-12-14/sources.tsv), the columns are, in order, file name, byte count, SHA-256, request URL, and final URL. The hashes are used to check the integrity of local copies, not as manufacturer digital signatures. Page numbers refer to the printed pages within the document.

| Original | SHA-256 |
| --- | --- |
| [Photo of the actual clock](references/IMG_5993.JPG) | `6d0e3801ef0dbcef5dccef3c8970a424fa01fefd3779dbb89b7952fa57368ad0` |
| [Photo of the actual debug probe](references/IMG_5994.JPG) | `9f0f5afb7ad57317b0cb6eeec7f407c853827c3f13b6f47666bca32f7968f36c` |

## Xinyuan CW32L010

- [Official candidate-part information page](https://www.whxy.com/index.php/anquandigonghaoMCU/CW32L010F8U6.html?act=doc) · [Datasheet V1.3](https://www.whxy.com/uploads/files/20260416/CW32L010_DataSheet_CN_V1.3.pdf) · [local PDF](sources/2026-12-14/CW32L010_DataSheet_CN_V1.3.pdf). Page 7, Table 3-1 lists the model, package, and capacity. Pages 23–24, Tables 5-2 through 5-4, map GPIO and alternate functions. Pages 30–31 and 44 are the basis for voltage, injection current, and I/O thresholds.
- [User manual V1.2](https://www.whxy.com/uploads/files/20260626/CW32L010_UserManual_CN_V1.2.pdf) · [local PDF](sources/2026-12-14/CW32L010_UserManual_CN_V1.2.pdf). Page 27 is the address table; pages 103, 108–109, and 112–117 cover main Flash, read protection, and the secure runtime library. Pages 550, 554, and 558–560 distinguish SWD, sleep, and the chip signature. Corresponds to the [read-only identification plan](../backup/README.md).
- The [official standard peripheral library](https://www.whxy.com/gujianku.html) lists CW32L010 V1.1.0 dated 2026-11-19, file name CW32L010_StandardPeripheralLib_V1.1.0.zip. Only the directory listing was checked. The startup files, headers, compiler adaptation, examples, and license terms will be reviewed first.
- [Development tools catalog](https://www.whxy.com/kaifagongjukyO.html) · [Development Tools Getting Started V1.1](https://www.whxy.com/uploads/files/20231127/CW32_StartGuide_CN_V1.1.pdf) · [local PDF](sources/2026-12-14/CW32_StartGuide_CN_V1.1.pdf). The getting-started document shows how to find the Pack under IdeSupport/MDK in the firmware library; the examples are for other models. The official site lists CW-Programmer 2.2.6 and CW-DAPLINK materials, but their applicability to the Luxiaoban debug probe has not been established.
- This search of the [CMSIS-Pack index](https://www.keil.com/pack/index.pidx) and [Keil index](https://www.keil.com/pack/Keil.pidx) found no CW32L010 string. A DFP distributed separately with the factory library cannot be ruled out. The actual .pdsc, part numbers, memory layout, debug sequences, and Flash algorithm in the package must be verified. F030 or other series must not be substituted.

## UC8251 E-Paper Display

The header of the [UltraChip UC8251 document, hosted by BuyDisplay](https://www.buydisplay.com/download/ic/UC8251.pdf) reads UC8251d_A0.1. The command descriptions and power timing sections of the body were searched; a direct archiving request returned HTTP 403, so the link and notes are retained. No panel specification or initialization table from the clock manufacturer was obtained, and the controller suffix is not confirmed. The [Orient Display spec table](https://orientdisplay.com/our-products/e-paper/browse-by-table/) has a 2.66-inch 152×296 black-and-white UC8251d sample for comparison only; archiving the original page also returned 403.

| Stage | Mechanism described and follow-up verification |
| --- | --- |
| Initialization | First obtain the panel part number and power timing. Reset and wait for the controller to be ready according to the corresponding specification; verify PSR, scan direction, black/white mode, resolution, temperature, and waveform source. In the document, TRES can override the PSR resolution; this display's resolution cannot be inferred from the controller's maximum SRAM size. |
| Power and writing | Configure the driver supply, boost, and waveform in the order matching the panel; PON is 0x04. In black/white differential mode, DTM1/DTM2 (0x10/0x13) correspond to old/new data. Other modes have different semantics. After reset, power loss, or a failed refresh, do not assume the old frame is valid. |
| Refresh | DRF is 0x12. The controller reference says BUSY_N is active low; verify whether the PCB inverts it, the active edge, and the timeout. Commit last_success only after confirming this refresh truly ended. |
| Partial update | PTIN 0x91, PTL 0x90, PTOUT 0x92. The horizontal direction is defined in byte groups; verify rotation, offset, scan range, waveform, and the old frame. Window writes and the actual partial-refresh quality must be verified separately. |
| Low power | Evaluate POF 0x02 and deep sleep 0x07 after refresh completes. Exiting deep sleep involves a hardware reset; verify power consumption, RAM retention, and the cost of rebuilding. Do not assume unconditional partial refresh remains possible after every minute of deep sleep. |

This is a summary of command semantics, not an executable initialization table. No VCOM, boost, LUT, time constant, or resolution has been selected. The V10.1 and current five-minute full-refresh initial strategy is retained. If partial refresh or battery life is unsuitable, record the measured results first and then ask the user to decide.

## Debug Probe and Development Tools

- The [included DAPLink PDF](dap_manual.pdf) pages 1–2 differ from the physical package layout; see the [hardware record](hardware.md). The [Xinlucity resource summary](https://www.xinlucity.com/?s=plugins/index/pluginsname/ask/pluginscontrol/index/pluginsaction/detail/id/101.html) points to the [DAPLink entry](https://www.xinlucity.com/?s=resourcedetail/index/id/60.html), and the detail request returned HTTP 500. No output current and SWD level specification matching the physical unit was found.
- The ST [low-density](https://www.st.com/resource/en/datasheet/stm32f103c6.pdf) and [medium-density](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf) datasheets are used to identify the STM32F103C series package and cannot prove this probe's U1 part number, pin orientation, or the current it can supply externally.
- Windows standalone identification passed; see the [detection record](DAPLINK-2026-12-14.md). [Get-PnpDevice](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdevice?view=windowsserver2025-ps) and [Get-PnpDeviceProperty](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdeviceproperty?view=windowsserver2025-ps) were used. The [Arm USB interface documentation](https://arm-software.github.io/CMSIS_5/5.7.0/DAP/html/group__DAP__ConfigUSB__gr.html) and [DAP_Info](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Info.html) distinguish system enumeration from protocol capability.
- Host-side tests continue to use the in-project Zig. For target-side compilation, the preferred choice is the Windows arm-none-eabi version of the [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) plus GDB, paired with verified Xinyuan startup files, linker scripts, and libraries. When the download page was archived, local TLS certificate verification failed; the link is retained and certificate checking was not disabled.
- For command-line debugging, evaluate [pyOCD target support](https://pyocd.io/docs/target_support.html) and [session options](https://pyocd.io/docs/options.html) first. The generic cortex_m target is suitable only for evaluating basic debugging and memory access. By default auto_unlock is true and connect_mode is halt. Before connecting to the target, disable auto-unlock, evaluate attach, prohibit unreviewed package debug sequences and project configuration scripts, and verify the version and actual behavior. Changing a single option does not guarantee the absence of side effects.
- As an alternative, the [OpenOCD CMSIS-DAP adapter](https://openocd.org/doc/html/Debug-Adapter-Configuration.html) supports HID and USB Bulk. The CW32L010 target script, chip package, and write algorithm were not verified. Keil MDK will be evaluated only when official support files are adapted. No flashing tool has been selected yet.

## 2026-12-14 In-Project Toolchain

This time, authorization was given only to download and unpack inside the project's build/cw32. The directory is not under version control. Nothing was installed, PATH was not changed, and no flashing algorithm was invoked. See the [cross-compilation script](../tools/build_arm.py) and [measured output](TESTS-2026-12-14.txt).

- The Arm [Windows arm-none-eabi 14.3.Rel1 ZIP](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip) redirected through Arm's official site to armkeil.blob.core.windows.net; it was downloaded in resumable segments and reassembled in order into arm-gnu-14.3.zip. 291,670,457 bytes, with a SHA-256 matching the [official verification file](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip.sha256asc). The checksum is `836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8`. The checksum file arm.zip.sha256asc is retained. It was extracted to gcc, all 7,185 files were compared, and the temporary segments verified identical to the whole archive were cleaned up. GCC reports 14.3.1, target arm-none-eabi. GDB was not started.
- Wuhan Xinyuan [CW32L010 standard library V1.1.0](https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip), standard-lib.zip, 2,880,320 bytes total, SHA-256 `6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13`. The ZIP has 1,817 entries; the CRC and the unpacked file contents under sdk were verified. It contains IDEsupport/MDK/WHXY.CW32L010_DFP.1.0.3.pack. Only the CW32L010F8, IROM1/IRAM1 declarations and default algorithm references in the package description were read; Flash/FlashCW32L010.FLM was not installed or run.
- The Xinyuan source files reference core_cm0plus.h, which the standard library and DFP lack. Separate authorization was obtained to take the Arm [CMSIS_5 5.9.0 Core/Include](https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include) and [root license](https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt) and place them under cmsis-5.9.0. The local SHA-256 values are below. The Xinyuan and CMSIS records are for re-checking and do not indicate that a manufacturer digital signature has been verified.

| File | SHA-256 |
| --- | --- |
| core_cm0plus.h | `a09fa9c6b8b21d1920bce15b98aa56182b027e9278cca0b154812bac2aea3cfa` |
| cmsis_version.h | `184c19fd3ee73632edf35a0b4d49cd48be75fbf49e6ccb19d9db05fa83bea4b3` |
| cmsis_compiler.h | `b51963d271c1571ca3463654c76aa7ea50c4eac5d0a2710df10414ac64d9e0f8` |
| cmsis_gcc.h | `43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617` |
| mpu_armv7.h | `29206b52ee02290ed6f5a5415ebd4187de802cf176d9b3cb844390d8e5571372` |
| LICENSE.txt | `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1` |

## Debug Port Limitation Basis

Arm [setting the clock](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Clock.html), [configuring pins on connect](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Connect.html), [retry control](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__TransferConfigure.html), [SWD configure](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWD__Configure.html), [SWJ sequence](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Sequence.html), [transfer and ACK](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Transfer.html), [releasing pins](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Disconnect.html). The protocol provisions and the specific debug probe's output electrical specifications are checked separately.

The [Energizer CR2032 example specification](https://energizer.com/wp-content/uploads/2024/09/cr2032.pdf) lists reverse-charging limits separately. The user's battery brand and specification were not verified, and these values must not be applied.
