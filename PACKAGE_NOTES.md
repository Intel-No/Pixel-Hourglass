# 本交接包说明

本包将原始 `Pixel-Hourglass-V10.1.zip` 工程起始文件与目前已收集的 DAPLink/时钟/测试夹资料合并。

请先阅读 `AGENTS.md`、`README.md`、`docs/requirements.md`、`docs/hardware.md` 和 `docs/PROGRESS.md`。

注意：这不是已经可以直接烧录的完整 MCU 固件工程。`firmware/core.c` 与 `core.h` 是应用层核心逻辑起始代码；实际 MCU 启动工程、芯片 SDK、GPIO、RTC、墨水屏驱动和低功耗驱动，必须等硬件型号及原厂资料确认后再实现。

硬件参考图片位于 `docs/references/`。
