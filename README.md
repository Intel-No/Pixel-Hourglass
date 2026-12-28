# Pixel Hourglass

语言：**中文** | [English](README.en.md) | [日本語](README.ja.md)

用一块 **CW32L010F8U6** 单片机 + 2.66 寸黑白墨水屏，做一个「像素沙漏」时钟：左侧是随小时变化的像素沙漏，右侧显示北京时间、星期日期和年内进度

![示例效果](Photos/示例效果.jpeg)

![实拍效果](Photos/实拍效果.jpeg)

> 这一版是我本人调试之后比较满意的一版，上面的图片就是最终渲染并实机运行出来的效果

---

## 下载

- [预刷固件包](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-firmware-v1.0.0.zip)：已经调试好的固件镜像，下载后让 AI 按包内说明烧录即可
- [原厂备份恢复包](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-factory-backup-v1.0.0.zip)：原厂主 Flash 双读备份，板子刷坏时用它恢复
- 全部发布见 [GitHub Release](https://github.com/Intel-No/Pixel-Hourglass/releases)

本页与 Release 页面均提供三种语言：**中文** | [English](README.en.md) | [日本語](README.ja.md)

---

## 效果一览

- 24 小时制 `HH:MM`，英文星期 + `YY-MM-DD`，年内第几天 / 全年天数
- 左侧的像素沙漏一共 24 颗方形沙粒，对应一天的 24 个小时。每过一个小时，就有一颗沙粒从上面落到下面；到了每天凌晨 0 点统一刷新，所有落下的沙粒会重新回到上方
- **每分钟更新屏幕**（局部刷新），**每 2 分钟强制全屏刷新一次**，避免墨水屏久不刷新出现残影/散开
- 两个实体键：上键 `SET`、下键 `BACK`
  - 正常画面：**长按 SET** 进入调时；**长按 BACK** 手动全屏刷新
  - 调时中：长按 SET 依次切换 年→月→日→时→分；短按 SET 加一、短按 BACK 减一；长按 BACK 取消，切换到「分」后再长按 SET 保存

---

## 必备工具

| 工具 | 说明 | 参考 |
| --- | --- | --- |
| **DAPLink 下载/调试器** | CMSIS-DAP 协议，USB 接电脑，SWD 接时钟板 | ![DAPLink](Photos/DAPLink.jpeg) |
| **杜邦线 3 根** | 母对母，连 DAPLink 与时钟板 | — |
| **2.54mm 单排 5P 弹簧探针夹** | 夹在时钟板右下角 5 个测试点上，免焊接 | ![免焊夹](Photos/免焊夹.jpeg) |
| **CR2032 电池** | 时钟板独立供电。**必须是新电池**：旧电池扛不住墨水屏刷新电流，会出现停钟/卡死 | — |
| **购买店铺（拼多多）** | 店铺「暖风家」，商品「思维重置 Clock/0 小钟墨水屏磁吸时钟桌面摆件 2.66 英寸无光墨水屏」，素白色，实付 ¥39.9 | ![购买商家](Photos/购买商家.jpeg) |

**接线（三线，别接多）**：

```
DAPLink 侧    →    时钟板 5P（从左到右 GND GND CLK DIO 3V）
GND           →    第二个 GND
SCK           →    CLK
SWD           →    DIO
RST / 3V3 / 3V →   全部留空（不接！）
```

> ⚠️ 3V3、3V、RST **都不要接**。CR2032 不可充电，接 5V/3V3 有风险

时钟板 5P 位置参考（右下角，电池座旁）：

![时钟板 5P 位置参考](Photos/时钟板%205P%20位置参考.png)

---

## 环境准备

需要：**Python 3.10+**、**Node.js 18+**、**一台 Windows**（本项目的只读/刷机工具基于 Windows HID）

项目自带 Arm GNU 工具链和芯源 SDK，在 `build/cw32/`（**该目录不上传**，需按下面准备）

### 1. 准备工具链（一次性）

`build/cw32/` 里应有：

- `gcc/bin/arm-none-eabi-*.exe`（Arm GNU 14.3.Rel1）
- `sdk/`（芯源 CW32L010 标准库 V1.1.0）
- `cmsis-5.9.0/`（CMSIS 头文件）

如果你没有，需要自行获取同版本工具链与 SDK（见 `docs/SOURCES.md` 的记录）。**不要随便换版本**，布局哈希与工具链相关

### 2. 安装脚本依赖

```powershell
# 本项目刷机/诊断工具只用 Python 标准库，无需 pip 安装
python --version
node --version
```

---

## 构建固件

> 详细的工具链下载、校验、刷机与 AI 复刻步骤见 **[docs/BUILD.md](docs/BUILD.md)**

在项目根目录：

```powershell
# 编译（不连设备、不联网）
python -B tools/build_arm.py --bringup --minute
```

产物：`build/cw32/obj-minute/c1-minute.elf`

跑测试：

```powershell
node tests/run.cjs                 # 整五分策略测试
node tests/run.cjs --minute        # 分钟版测试
python -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## 刷机（把固件写进板子）

> 刷机属于**改变设备状态**的操作。本项目所有烧录脚本都要求**一次一授权**，不会自动重试

### 方式 A：用项目里的烧录脚本（推荐给有基础的人）

1. 接好三线（见上），插 USB，装新电池
2. 确认时钟板型号/容量：`CW32L010F8U6`、64 KiB Flash、20 脚
3. 用 `tools/` 下的烧录脚本写入（例如 `c1_fivefull_flash_*.py`）。脚本会：
   - 读整片校验当前固件；
   - 临时打开 Flash 时钟、写入差异页、逐页锁回；
   - 全片回读校验；
   - 校准 RTC 并软复位一次
4. 校验通过后，屏幕应显示真实时间并每 2 分钟全屏刷新

> 脚本里的授权日期/哈希是**本机专用**的，换机器/换固件要按同样思路改。**务必先读 `AGENTS.md` 和 `backup/README.md`**

### 方式 B：让 AI 帮你复现（推荐给新手）

克隆仓库后，把下面这段直接发给 DeepSeek / Codex 之类的 AI：

```
我克隆了 Pixel-Hourglass 仓库到 <你的路径>
请阅读 AGENTS.md、docs/HANDOFF-DSH.md、docs/PROGRESS.md、docs/DECISIONS.md、
docs/hardware.md、docs/SOURCES.md 和 prototype/day-progress-v10.1.html，
然后帮我：
1. 核对工具链是否齐全（build/cw32）
2. 用 python -B tools/build_arm.py --bringup --minute 构建
3. 接好三线（GND→GND、SCK→CLK、SWD→DIO，其余留空），装新 CR2032
4. 按 AGENTS.md 的授权边界，先只读识别芯片并双读备份原厂 Flash
5. 我单独授权后，再烧录分钟版并校准时间
每一步动手前先跟我说清楚要做什么、风险和成功现象，等我确认
```

AI 会按项目文档一步步来，**你只需要在关键步骤回复「授权」**

---

## 让 AI 自己复现的最短说明

如果你只想让 AI 看懂项目：

1. 先读 **AGENTS.md**（开发约束）
2. 再读 **docs/HANDOFF-DSH.md**（交接）和 **docs/PROGRESS.md** 顶部（当前状态）
3. 构建命令：`python -B tools/build_arm.py --bringup --minute`
4. 刷机命令：`python -B -m tools.c1_fivefull_flash_<日期>`（需按当天改授权）
5. 刷机前**必须**：只读识别 → 双读备份 → 单独授权 → 烧录 → 全片校验 → 校准 → 复位
6. **不要**自动重试，**不要**自动解锁/整片擦除/写选项字节

---

## 常见问题

- **屏幕卡在旧时间/不更新**：多半是**电池**。换新的 CR2032，别用旧电池或充电电池
- **刷机后屏幕有竖线/色差**：局刷残影，等下一次全屏刷新（每 2 分钟）会清掉；也可**长按 BACK** 立即全刷
- **芯片读不到**：检查三根线是否接对、夹子是否夹稳、RST/3V3/3V 是否留空
- **停钟**：检查 RTC 是否被启动；冷启动时固件会显示笑脸并进入校时（见下方彩蛋）

---

## 彩蛋

冷启动（RTC 丢失/停止）时，屏幕会显示一个**像素笑脸**，然后进入校时界面。这是设计里的小细节

---

## 目录结构

| 目录/文件 | 说明 |
| --- | --- |
| `firmware/` | 源码（应用、字库、沙漏、墨水屏驱动、板级入口） |
| `tools/` | 构建、只读识别、备份、烧录、校准脚本 |
| `tests/` | C/Python 离线测试 |
| `prototype/` | V10.1 HTML 视觉基准 |
| `docs/` | 需求、硬件证据、进度、决策、交接 |
| `Photos/` | 效果图与实拍 |
| `backup/` | 原厂资料与备份说明（**注意隐私，含个人信息的截图不上传**） |

---

## 许可证

- **本仓库原创代码**：[GPL-3.0](LICENSE)
- **第三方组件与原厂固件**：各自保留原许可，**不适用 GPL-3.0**。详见 [NOTICE.md](NOTICE.md)
- `build/cw32/`（Arm GNU、芯源 SDK、CMSIS）与 `backup/`（原厂备份）**不随仓库分发**，请按 [docs/BUILD.md](docs/BUILD.md) 自行准备
