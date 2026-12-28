言語：[中文](BUILD.md) | [English](BUILD.en.md) | **日本語**

# ビルドと環境再現ガイド

**ある程度の基礎がある**読者向けに、環境準備・ビルド・書き込み・テストの再現手順を示す。

> 書き込みはデバイスの状態を変更する操作であり、**各ステップで個別に承認を取り、自動再試行は行わない**。着手前に [AGENTS.md](../AGENTS.md) と[バックアップ規則](../backup/README.md)を読むこと。

---

## 1. 必要なもの

| 項目 | バージョン | 備考 |
| --- | --- | --- |
| オペレーティングシステム | Windows 10/11 x64 | 本プロジェクトの読み取り専用・書き込みツールは Windows HID ベース |
| Python | 3.10+ | 標準ライブラリのみ、pip 不要 |
| Node.js | 18+ | C のホストテスト用 |
| Arm GNU ツールチェーン | **14.3.Rel1**（arm-none-eabi） | バージョンはレイアウトハッシュに影響するため、差し替えない |
| 芯源 CW32L010 標準ライブラリ | **V1.1.0** | |
| CMSIS_5 | **5.9.0**（`CMSIS/Core/Include` のみ使用） | 芯源のヘッダは `core_cm0plus.h` に依存 |

`build/cw32/` を GitHub にアップロード**しない**（`.gitignore` で除外済み）。

---

## 2. ツールチェーンのダウンロード

以下のリンクと検証値は本プロジェクトの実際の使用記録に基づく。詳細は [SOURCES.md](SOURCES.md) を参照。

### Arm GNU 14.3.Rel1（Windows arm-none-eabi）

- リンク：<https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip>
- サイズ：291,670,457 バイト
- SHA-256：`836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8`
- 展開後、`bin/` を `build/cw32/gcc/bin/` に配置する（`arm-none-eabi-gcc.exe` が見えるはず）

### 芯源 CW32L010 標準ライブラリ V1.1.0

- リンク：<https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip>
- サイズ：2,880,320 バイト
- SHA-256：`6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13`
- 展開後、標準ライブラリを `build/cw32/sdk/` に配置する

### CMSIS_5 5.9.0（Core/Include のみ）

- リポジトリ：<https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include>
- ライセンス：<https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt>
- 必要なファイル：`core_cm0plus.h`、`cmsis_version.h`、`cmsis_compiler.h`、`cmsis_gcc.h`、`mpu_armv7.h`
- `build/cw32/cmsis-5.9.0/` に配置する

### ディレクトリ構成（期待値）

```
build/cw32/
├── gcc/bin/arm-none-eabi-*.exe
├── sdk/Libraries/...
└── cmsis-5.9.0/*.h
```

---

## 3. ファームウェアのビルド

プロジェクトのルートディレクトリで実行する：

```powershell
python -B tools/build_arm.py --bringup --minute
```

成果物：`build/cw32/obj-minute/c1-minute.elf`

**よく使うバリアント**：

```powershell
python -B tools/build_arm.py                 # アプリケーションライブラリのみコンパイル
python -B tools/build_arm.py --bringup      # 5 分版全体をリンク（5 分ごとに全体リフレッシュ）
python -B tools/build_arm.py --bringup --minute            # 分版（毎分部分リフレッシュ + 2 分ごとに全体リフレッシュ）
python -B tools/build_arm.py --bringup --minute --nodisp   # 表示停止検証版（RTC のみ動作、画面は駆動しない）
```

---

## 4. テストの実行

```powershell
node tests/run.cjs                 # 5 分戦略
node tests/run.cjs --minute        # 分版戦略
node tests/run.cjs --optimized
python -B -m unittest discover -s tests -p "test_*.py" -v
```

---

## 5. 書き込み

### 5.1 配線

```
DAPLink 側   →   時計基板 5P（左から GND GND CLK DIO 3V）
GND          →   二番目の GND
SCK          →   CLK
SWD          →   DIO
RST / 3V3 / 3V →   未接続
```

**新品の CR2032** を装着する。古い電池は電子ペーパーのリフレッシュ電流に耐えられない。

### 5.2 まず読み取り専用で識別とバックアップ

```powershell
python -B tools/dap_info_windows.py --info-only
```

DAPLink がオンラインで、VID/PID が `C251:F001` であることを確認する。

初回の書き込み前には、**[バックアップ规则](../backup/README.md)** に従って**読み取り専用による識別と二重読み取りバックアップ**を**必ず**実施する（型番 `CW32L010F8U6`、64 KiB、20 ピン、リードプロテクト状態を確認）。**バックアップは復元を保証するものではない。**

### 5.3 書き込み

`tools/` 以下の書き込みスクリプトは**操作ごとの都度承認**スクリプトであり、内部の日付・ハッシュ・ページ計画はいずれも**このマシン専用**である。別のマシンや別のファームウェアでは、同じ考え方に従って値を書き換える：

1. チップ全体を読み取り、対象イメージとページごとに比較して**差分ページ**を特定する
2. 一時的に Flash クロック（`AHBEN`）を有効化し、RAM 内のページライタでページごとに書き込み、ロックを戻し、各ページを読み戻して検証する
3. チップ全体を読み戻し、SHA-256 と、変更ページ以外の領域が不変であることを検証する
4. クロックゲーティングを復元し、RTC を校正し、ソフトリセットを 1 回行う

**承認の範囲**：消去・書き込み、リセット、再試行のたびに**個別の承認**が必要である。自動アンロック、チップ全体の消去、オプションバイトの書き込みは禁止する。

---

## 6. AI に再現を依頼する

リポジトリをクローンした後、以下のような文を DeepSeek や Codex などに送る：

```
Pixel-Hourglass を <パス> にクローンしました。まず AGENTS.md、docs/HANDOFF-DSH.md、
docs/PROGRESS.md、docs/DECISIONS.md、docs/BUILD.md、docs/SOURCES.md、
prototype/day-progress-v10.1.html を読んでください

docs/BUILD.md に従って build/cw32 ツールチェーンを準備し、ビルドしてください：
  python -B tools/build_arm.py --bringup --minute

ハードウェア：DAPLink 3 線（GND→GND、SCK→CLK、SWD→DIO）、それ以外は未接続、新品の CR2032 を装着
各ステップの前に、目的・操作・成功時の現象・失敗時の対処を伝え、私の確認を待ってください。
消去・書き込み、リセット、再試行は個別に承認が必要で、自動再試行は禁止します
```

---

## 7. 受け入れ基準

- 画面に実際の北京時間が表示され、**毎分更新**される
- **2 分ごと**に全体リフレッシュが行われる（数字の欠けや残像が除去される）
- `SET` を長押しして時刻設定に入り、`BACK` を長押ししてキャンセルまたは手動全体リフレッシュ
- 配線を外してもリセットされずに単独動作し、RTC が正確に進む

詳細は [PROGRESS.md](PROGRESS.md) の先頭を参照。
