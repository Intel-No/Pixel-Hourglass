言語：[中文](PACKAGE_NOTES.md) | [English](PACKAGE_NOTES.en.md) | **日本語**

# 本引継ぎパッケージの説明

本パッケージは、元の `Pixel-Hourglass-V10.1.zip` プロジェクトの開始ファイルと、これまでに収集した DAPLink／時計／テストクリップの資料をまとめたものである。

まず `AGENTS.md`、`README.md`、`docs/requirements.md`、`docs/hardware.md`、`docs/PROGRESS.md` を読むこと。

注意：これは直接書き込み可能な完全な MCU ファームウェアプロジェクトではない。`firmware/core.c` と `core.h` はアプリケーション層のコアロジックの開始コードである。実際の MCU 起動プロジェクト、チップ SDK、GPIO、RTC、電子ペーパードライバ、低消費電力ドライバは、ハードウェアの型番と出荷時資料の確認後に実装する必要がある。

ハードウェアの参照画像は `docs/references/` にある。
