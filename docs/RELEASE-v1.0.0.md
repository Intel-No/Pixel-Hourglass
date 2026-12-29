# Pixel Hourglass v1.0.0 发布说明

本发布页包含三种语言：**中文** | **English** | **日本語**，请按需阅读

---

Pixel Hourglass 第一个正式发布，包含两个下载包

## 预刷固件包
下载：[Pixel-Hourglass-firmware-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-firmware-v1.0.0.zip)

已经调试完成并实机运行的固件镜像，下载后让 AI 按包内说明烧录即可

- pixel-hourglass-fw.bin：64 KiB 主 Flash 镜像，SHA-256 1a622a5be6861989f23090c1d31499c07e81f907b1ef0661c7799561e1058d20
- 每分钟局刷更新，每 2 分钟全屏刷新
- 长按 SET 调时，长按 BACK 手动全刷或取消

## 原厂备份恢复包
下载：[Pixel-Hourglass-factory-backup-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-factory-backup-v1.0.0.zip)

2026-12-15 从 C1-0266 Rev A1.4 双读保存的原厂主 Flash 备份，板子刷坏时用它恢复

- 两份 64 KiB 原厂 Flash，逐字节一致
- SHA-256 0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71

## 使用前提
- 板子型号 C1-0266 Rev A1.4、芯片 CW32L010F8U6
- DAPLink、杜邦线、免焊夹、新 CR2032
- 详细步骤见仓库 README 和 docs/BUILD.md
- 刷机改变设备状态，先确认型号一致，任何擦写都要单独授权，不要自动重试

---

The first official release of Pixel Hourglass, with two downloadable packages

## Pre-flashed firmware package
Download: [Pixel-Hourglass-firmware-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-firmware-v1.0.0.zip)

A firmware image that is already debugged and running on real hardware. Download it and let your AI flash it following the instructions inside the package

- pixel-hourglass-fw.bin: 64 KiB main Flash image, SHA-256 1a622a5be6861989f23090c1d31499c07e81f907b1ef0661c7799561e1058d20
- Updates every minute (partial refresh) and does a full refresh every 2 minutes
- Long-press SET to set the time, long-press BACK for a manual full refresh or to cancel

## Factory backup and restore package
Download: [Pixel-Hourglass-factory-backup-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-factory-backup-v1.0.0.zip)

A double-read backup of the factory main Flash taken on 2026-12-15 from a C1-0266 Rev A1.4, for restoring a board you have bricked

- Two 64 KiB factory Flash dumps, byte-for-byte identical
- SHA-256 0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71

## Requirements
- Board model C1-0266 Rev A1.4, chip CW32L010F8U6
- DAPLink, jumper wires, solderless test clip, fresh CR2032
- See the repository README and docs/BUILD.md for detailed steps
- Flashing changes the device state: confirm the model first, authorize every write separately, never retry automatically

---

Pixel Hourglass 最初の公式リリース。2 つのダウンロードパッケージを収録

## 書き込み済みファームウェアパッケージ
ダウンロード：[Pixel-Hourglass-firmware-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-firmware-v1.0.0.zip)

調整済みで実機でも動作しているファームウェアイメージです。ダウンロード後、パッケージ内の説明に従って AI に書き込ませてください

- pixel-hourglass-fw.bin：64 KiB のメインフラッシュイメージ、SHA-256 1a622a5be6861989f23090c1d31499c07e81f907b1ef0661c7799561e1058d20
- 毎分更新（部分リフレッシュ）、2 分ごとに全体リフレッシュ
- SET 長押しで時刻設定、BACK 長押しで手動の全体リフレッシュ／キャンセル

## 出荷時バックアップ・復元パッケージ
ダウンロード：[Pixel-Hourglass-factory-backup-v1.0.0.zip](https://github.com/Intel-No/Pixel-Hourglass/releases/download/v1.0.0/Pixel-Hourglass-factory-backup-v1.0.0.zip)

2026-12-15 に C1-0266 Rev A1.4 から二度読みした出荷時メインフラッシュのバックアップです。基板を壊したときの復元に使います

- 2 つの 64 KiB 出荷時フラッシュ、バイト単位で一致
- SHA-256 0f92f36672594320223d3a23815bd04f864b1163875ef61d41a2460bd0c80c71

## 前提
- 基板型番 C1-0266 Rev A1.4、チップ CW32L010F8U6
- DAPLink、ジャンパー線、はんだ付けなしクリップ、新品 CR2032
- 詳細はリポジトリの README と docs/BUILD.md を参照
- 書き込みはデバイス状態を変更します。型番を確認し、書き込みごとに個別に承認し、自動再試行は行わないでください
