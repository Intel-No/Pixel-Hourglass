# 技术资料索引与工程依据

2026-12-14。阶段二仅归档公开文档。其后另获项目内编译工具、标准库及 CMSIS 依赖下载授权，详见本文末。示例和资料中的操作不构成执行授权。

## 本地原件

[归档目录](sources/2026-12-14/) 包含 5 份 PDF 和 11 份资料页原始快照，网页按 .html.txt 保存供只读查阅。[校验清单](sources/2026-12-14/sources.tsv) 各列依次为文件名、字节数、SHA-256、请求网址、最终网址。哈希用于检查本地副本完整性，非厂商数字签名。页码指文档内印刷页。

| 原件 | SHA-256 |
| --- | --- |
| [时钟实物照片](references/IMG_5993.JPG) | `6d0e3801ef0dbcef5dccef3c8970a424fa01fefd3779dbb89b7952fa57368ad0` |
| [调试器实物照片](references/IMG_5994.JPG) | `9f0f5afb7ad57317b0cb6eeec7f407c853827c3f13b6f47666bca32f7968f36c` |

## 芯源 CW32L010

- [官方候选料号资料页](https://www.whxy.com/index.php/anquandigonghaoMCU/CW32L010F8U6.html?act=doc) · [数据手册 V1.3](https://www.whxy.com/uploads/files/20260416/CW32L010_DataSheet_CN_V1.3.pdf) · [本地 PDF](sources/2026-12-14/CW32L010_DataSheet_CN_V1.3.pdf)。第 7 页表 3-1 列型号、封装和容量。第 23–24 页表 5-2 至 5-4 对照 GPIO 和复用。第 30–31、44 页是电压、注入电流和 I/O 阈值依据。
- [用户手册 V1.2](https://www.whxy.com/uploads/files/20260626/CW32L010_UserManual_CN_V1.2.pdf) · [本地 PDF](sources/2026-12-14/CW32L010_UserManual_CN_V1.2.pdf)。第 27 页为地址表，第 103、108–109、112–117 页涵盖主 Flash、读保护及安全运行库。第 550、554、558–560 页用于区分 SWD、睡眠和芯片签名。对应[只读识别方案](../backup/README.md)。
- [官方标准外设库](https://www.whxy.com/gujianku.html) 列出 2026-11-19 的 CW32L010 V1.1.0，文件名 CW32L010_StandardPeripheralLib_V1.1.0.zip。仅核查目录。后续先审查启动文件、头文件、编译器适配、例程和授权条款。
- [开发工具目录](https://www.whxy.com/kaifagongjukyO.html) · [开发工具入门 V1.1](https://www.whxy.com/uploads/files/20231127/CW32_StartGuide_CN_V1.1.pdf) · [本地 PDF](sources/2026-12-14/CW32_StartGuide_CN_V1.1.pdf)。入门文档给出固件库内 IdeSupport/MDK 的 Pack 查找方式，示例为其他型号。官网列有 CW-Programmer 2.2.6 和 CW-DAPLINK 资料，未证明其适用于鹿小班调试器。
- 本次检索 [CMSIS-Pack 索引](https://www.keil.com/pack/index.pidx) 和 [Keil 索引](https://www.keil.com/pack/Keil.pidx) 未找到 CW32L010 字符串。不能排除随原厂库单独分发的 DFP。需核实包内实际 .pdsc、料号、存储器布局、调试序列和 Flash 算法。不可用 F030 或其他系列替代。

## 墨水屏 UC8251

[UltraChip UC8251 文档，BuyDisplay 托管](https://www.buydisplay.com/download/ic/UC8251.pdf) 的页眉为 UC8251d_A0.1。已检索正文的命令说明和电源时序部分，直接归档请求收到 HTTP 403，保留链接和笔记。未获得时钟厂商的面板规格或初始化表，不确认控制器后缀。[Orient Display 规格表](https://orientdisplay.com/our-products/e-paper/browse-by-table/) 有 2.66 英寸 152×296 黑白 UC8251d 样本，仅供比较，原网页归档也返回 403。

| 阶段 | 资料所述机制与后续验证 |
| --- | --- |
| 初始化 | 先取得面板料号和供电时序。按对应规范复位并等待控制器就绪，核对 PSR、扫描方向、黑白模式、分辨率、温度与波形来源。文档中 TRES 可覆盖 PSR 的分辨率，不能由控制器最大 SRAM 尺寸推算本屏 |
| 供电与写入 | 按匹配面板的顺序配置驱动电源、升压和波形，PON 为 0x04。黑白差分模式下 DTM1/DTM2（0x10/0x13）对应旧/新数据。其他模式语义不同。复位、掉电或上次刷新失败后不假定旧帧有效 |
| 刷新 | DRF 为 0x12。控制器参考资料的 BUSY_N 低有效，需验证 PCB 是否反相、有效沿及超时。确认本次刷新真正结束才提交 last_success |
| 局部更新 | PTIN 0x91、PTL 0x90、PTOUT 0x92。横向按字节组定义，需核对旋转、偏移、扫描范围、波形和旧帧。窗口写入与实际局刷质量要分别验证 |
| 低功耗 | 评估刷新完成后的 POF 0x02 和深睡 0x07。深睡退出涉及硬件复位，需验证电源消耗、RAM 保留及重建代价。不能假设每分钟深睡后仍可无条件局刷 |

这是命令语义摘要，不是可执行初始化表。未选取 VCOM、升压、LUT、时间常数或分辨率。保留 V10.1 和当前每五分钟全刷的初始策略。若局刷或续航不合适，先记录实测结果再请用户决定。

## 调试器和开发工具

- [随附 DAPLink PDF](dap_manual.pdf) 第 1–2 页与实物封装布局存在差异，见[硬件记录](hardware.md)。[芯路城资料汇总](https://www.xinlucity.com/?s=plugins/index/pluginsname/ask/pluginscontrol/index/pluginsaction/detail/id/101.html) 指向 [DAPLink 条目](https://www.xinlucity.com/?s=resourcedetail/index/id/60.html)，详情请求返回 HTTP 500。未查到可与实物同版对应的输出电流和 SWD 电平规格。
- [ST 低容量](https://www.st.com/resource/en/datasheet/stm32f103c6.pdf) 和 [中容量](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf) 数据手册用于辨认 STM32F103C 系列封装，不能证明本调试器 U1 料号、引脚方向或可对外供电的电流。
- Windows 独立识别已通过，详见[检测记录](DAPLINK-2026-12-14.md)。使用 [Get-PnpDevice](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdevice?view=windowsserver2025-ps) 和 [Get-PnpDeviceProperty](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdeviceproperty?view=windowsserver2025-ps)。[Arm 的 USB 接口文档](https://arm-software.github.io/CMSIS_5/5.7.0/DAP/html/group__DAP__ConfigUSB__gr.html) 和 [DAP_Info](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Info.html) 区分系统枚举和协议能力。
- 主机测试继续使用项目内 Zig。目标端编译首选 [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) 的 Windows arm-none-eabi 版本及 GDB，配套核实后的芯源启动文件、链接脚本和库。下载页归档时本机 TLS 证书验证失败，保留链接，未关闭证书检查。
- 命令行调试优先评估 [pyOCD 目标支持](https://pyocd.io/docs/target_support.html) 和 [会话选项](https://pyocd.io/docs/options.html)。通用 cortex_m 只适合评估基础调试和内存访问。默认 auto_unlock 为真、connect_mode 为 halt。目标接入前须禁用自动解锁、评估 attach、禁止未审查的包调试序列及项目配置脚本，核实版本和实际行为。单改一个选项不能保证无副作用。
- 备选 [OpenOCD 的 CMSIS-DAP 适配器](https://openocd.org/doc/html/Debug-Adapter-Configuration.html) 支持 HID 和 USB Bulk。未验证 CW32L010 目标脚本、芯片包或写入算法。只有官方支持文件适配时才评估 Keil MDK。暂不选定烧录工具。

## 2026-12-14 项目内工具链

本次获准仅在项目 build/cw32 内下载并解包。目录不纳入版本控制。未安装、改 PATH 或调用烧录算法。详见[交叉编译脚本](../tools/build_arm.py)和[实测输出](TESTS-2026-12-14.txt)。

- Arm [Windows arm-none-eabi 14.3.Rel1 ZIP](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip) 通过 Arm 官方跳转到 armkeil.blob.core.windows.net，断点分段下载后按顺序拼合为 arm-gnu-14.3.zip。291,670,457 字节，SHA-256 与[官网校验文件](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip.sha256asc)一致。校验值为 `836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8`。保留校验文件 arm.zip.sha256asc。提取到 gcc，逐文件比对 7,185 个文件，清理已核实与整包相同的临时分片。GCC 报告 14.3.1，目标 arm-none-eabi。未启动 GDB。
- 武汉芯源 [CW32L010 标准库 V1.1.0](https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip)，standard-lib.zip 共 2,880,320 字节，SHA-256 为 `6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13`。ZIP 1,817 项，校验 CRC 及 sdk 下解包文件内容。内含 IDEsupport/MDK/WHXY.CW32L010_DFP.1.0.3.pack。只读取包描述中的 CW32L010F8、IROM1/IRAM1 声明和默认算法引用，未安装或运行 Flash/FlashCW32L010.FLM。
- 芯源头文件引用 core_cm0plus.h，标准库和 DFP 缺少此依赖。另获授权，取自 Arm [CMSIS_5 5.9.0 的 Core/Include](https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include) 和[根目录许可证](https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt)，置于 cmsis-5.9.0。以下为本地 SHA-256。芯源与 CMSIS 记录用于复查，不表示已验证厂商数字签名。

| 文件 | SHA-256 |
| --- | --- |
| core_cm0plus.h | `a09fa9c6b8b21d1920bce15b98aa56182b027e9278cca0b154812bac2aea3cfa` |
| cmsis_version.h | `184c19fd3ee73632edf35a0b4d49cd48be75fbf49e6ccb19d9db05fa83bea4b3` |
| cmsis_compiler.h | `b51963d271c1571ca3463654c76aa7ea50c4eac5d0a2710df10414ac64d9e0f8` |
| cmsis_gcc.h | `43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617` |
| mpu_armv7.h | `29206b52ee02290ed6f5a5415ebd4187de802cf176d9b3cb844390d8e5571372` |
| LICENSE.txt | `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1` |

## 调试口限制依据

Arm [设置频率](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Clock.html)、[连接时配置引脚](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Connect.html)、[重试控制](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__TransferConfigure.html)、[换向配置](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWD__Configure.html)、[线序列](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Sequence.html)、[传输与 ACK](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Transfer.html)、[释放引脚](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Disconnect.html)。协议规定与具体调试器输出电气规格分开核对。

[劲量 CR2032 示例规格](https://energizer.com/wp-content/uploads/2024/09/cr2032.pdf)单列反向充电限制。用户电池的具体品牌和规格未核实，不套用该数值。
