# 构建与环境复刻指南

面向**已有一定基础**的读者：给出环境准备、构建、刷机、测试的可复现步骤。

> 刷机属于改变设备状态的操作，**每一步都要单独授权、不要自动重试**。动手前读 [AGENTS.md](../AGENTS.md) 和 [备份规则](../backup/README.md)。

---

## 1. 需要准备什么

| 项目 | 版本 | 说明 |
| --- | --- | --- |
| 操作系统 | Windows 10/11 x64 | 本项目的只读/刷机工具基于 Windows HID |
| Python | 3.10+ | 只用标准库，无需 pip |
| Node.js | 18+ | 只跑 C 主机测试 |
| Arm GNU 工具链 | **14.3.Rel1**（arm-none-eabi） | 版本会影响布局哈希，别换 |
| 芯源 CW32L010 标准库 | **V1.1.0** | |
| CMSIS_5 | **5.9.0**（只用 `CMSIS/Core/Include`） | 芯源头文件依赖 `core_cm0plus.h` |

**不要**把 `build/cw32/` 上传 GitHub（`.gitignore` 已排除）。

---

## 2. 下载工具链

以下链接和校验值来自项目实际使用记录，详见 [SOURCES.md](SOURCES.md)。

### Arm GNU 14.3.Rel1（Windows arm-none-eabi）

- 链接：<https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip>
- 大小：291,670,457 字节
- SHA-256：`836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8`
- 解包后把 `bin/` 放到 `build/cw32/gcc/bin/`（应能看到 `arm-none-eabi-gcc.exe`）。

### 芯源 CW32L010 标准库 V1.1.0

- 链接：<https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip>
- 大小：2,880,320 字节
- SHA-256：`6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13`
- 解包后把标准库放到 `build/cw32/sdk/`。

### CMSIS_5 5.9.0（仅 Core/Include）

- 仓库：<https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include>
- 许可证：<https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt>
- 需要文件：`core_cm0plus.h`、`cmsis_version.h`、`cmsis_compiler.h`、`cmsis_gcc.h`、`mpu_armv7.h`
- 放到 `build/cw32/cmsis-5.9.0/`。

### 目录结构（期望）

```
build/cw32/
├── gcc/bin/arm-none-eabi-*.exe
├── sdk/Libraries/...
└── cmsis-5.9.0/*.h
```

---

## 3. 构建固件

在项目根目录：

```powershell
python -B tools/build_arm.py --bringup --minute
```

产物：`build/cw32/obj-minute/c1-minute.elf`。

**常用变体**：

```powershell
python -B tools/build_arm.py                 # 只编译应用库
python -B tools/build_arm.py --bringup      # 链接整五分版（每 5 分钟全刷）
python -B tools/build_arm.py --bringup --minute            # 分钟版（每分钟局刷 + 每 2 分钟全刷）
python -B tools/build_arm.py --bringup --minute --nodisp   # 停刷验证版（RTC 只走，不驱动屏幕）
```

---

## 4. 跑测试

```powershell
node tests/run.cjs                 # 整五分策略
node tests/run.cjs --minute        # 分钟版策略
node tests/run.cjs --optimized
python -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## 5. 刷机

### 5.1 接线

```
DAPLink 侧   →   时钟板 5P（从左到右 GND GND CLK DIO 3V）
GND          →   第二个 GND
SCK          →   CLK
SWD          →   DIO
RST / 3V3 / 3V →  留空
```

装**新 CR2032**。旧电池扛不住墨水屏刷新电流。

### 5.2 先只读识别、备份

```powershell
python -B tools/dap_info_windows.py --info-only
```

确认 DAPLink 在线、VID/PID 为 `C251:F001`。

首次刷机前**必须**按 [backup/README.md](../backup/README.md) 做**只读识别 + 双读备份**（确认型号 `CW32L010F8U6`、64 KiB、20 脚、读保护状态）。**备份不保证可恢复**。

### 5.3 烧录

`tools/` 下的烧录脚本是**一次性授权**脚本，里面的日期、哈希、页计划都是**本机专用**。换机器/换固件时，按同样思路改：

1. 读整片，和目标镜像逐页比较，确定**差异页**。
2. 临时打开 Flash 时钟（`AHBEN`），用 RAM 里的页写入器逐页写入、锁回、单页回读校验。
3. 全片回读，校验 SHA-256 与页外区域未变。
4. 恢复时钟门控，校准 RTC，软复位一次。

**授权边界**：每一次擦写、复位、重试都要**单独授权**；禁止自动解锁、整片擦除、写选项字节。

---

## 6. 让 AI 帮你复刻

克隆仓库后，把下面这段发给 DeepSeek / Codex 之类：

```
我克隆了 Pixel-Hourglass 到 <路径>。请先读 AGENTS.md、docs/HANDOFF-DSH.md、
docs/PROGRESS.md、docs/DECISIONS.md、docs/BUILD.md、docs/SOURCES.md 和
prototype/day-progress-v10.1.html。

请按 docs/BUILD.md 准备 build/cw32 工具链并构建：
  python -B tools/build_arm.py --bringup --minute

硬件：DAPLink 三线（GND→GND、SCK→CLK、SWD→DIO），其余留空，装新 CR2032。
动手前每一步先告诉我目的、操作、成功现象、失败处理，等我确认；
擦写、复位、重试都要单独授权，禁止自动重试。
```

---

## 7. 验收

- 屏幕显示真实北京时间，**每分钟更新**。
- **每 2 分钟**有一次全屏刷新（数字断续/残影被清掉）。
- 长按 `SET` 进调时，长按 `BACK` 取消或手动全刷。
- 断线独立运行不复位、RTC 走时准确。

详见 [PROGRESS.md](PROGRESS.md) 顶部。
