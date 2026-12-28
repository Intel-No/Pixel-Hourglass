# Pixel Hourglass 交接（DSH）

**更新于 2026-12-27。** 等用户的新 CR2032 到货后继续。

## 当前状态

- 板上为**分钟版 268c2265**（每分钟局刷，第 10、9 页已烧录并全片校验 `49a055e9`）。
- **故障**：屏幕一刷新就 POR 复位，屏幕卡在旧帧（曾停在 14:55）。RTC 随之停。
- **已确认根因**：**旧电池扛不住墨水屏刷新时的电流尖峰**。换电池前无法稳定显示。
  - 证据：停刷验证版（`PH_NO_DISPLAY`，不驱动屏幕）连续 10 分钟以上**零复位**、RTC 正常走时；一刷新就复位，与全刷/局刷无关。
  - 排线重装无效；烧录期间 2.6 V 档低压检测 176 次全 0（烧录时屏幕未刷新）。
- 用户已下单新电池，**尚未到货**。

## 新电池到货后的步骤

1. 装新电池（先取旧电池）。
2. 写 RTC 到当前北京时间 + 开分钟中断 + 软复位一次，然后跨整分观察：
   `python -B -m tools.c1_battery_verify_1227`（一键：写 RTC + 复位 + 跨 3 个整分采样并汇总复位次数）。
   也可只用 `tools/c1_clock_resume_1227.py`（写 RTC + 复位）再跑 `build/observe_1415.py`。
3. 只读观察跨多个整分（如 `build/observe_1415.py`）：确认 elapsed 连续、无新 POR、RTC 走时、`last_success` 每分钟推进。
4. 若仍复位，再查屏幕 FPC 排线（主板端）和板载电容。

## 工具与开关

- `tools/c1_clock_resume_1227.py`：写 RTC + 一次软复位（放宽 idle，适配当前）。
- `tools/c1_minute_flash_1227.py`：24ec12e3 → 268c2265（页 10、9）。
- `tools/c1_nodisp_flash.py`：268c2265 → 停刷验证版（页 10、9）。
- `tools/c1_minute_restore_1227.py`：停刷版 → 268c2265。
- `PH_NO_DISPLAY`（`firmware/refresh.c`）+ `build_arm.py --bringup --minute --nodisp`。

## 边界

- 烧录、解锁、选项字节、保护配置每次单独授权，禁止自动重试。写 RTC/复位算改变设备状态，先确认。
- 只读诊断路径：`_Port` 仅配置 DP SELECT/CSW/TAR 并读 AP DRW。
- 完整证据见 [PROGRESS](PROGRESS.md) 顶部与 [DECISIONS](DECISIONS.md) D-054～D-058。
