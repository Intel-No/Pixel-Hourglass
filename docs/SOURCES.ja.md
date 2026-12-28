言語：[中文](SOURCES.md) | [English](SOURCES.en.md) | **日本語**

# 技術資料索引と工程根拠

2026-12-14。フェーズ2では公開文書のみをアーカイブした。その後、プロジェクト内のビルドツール、標準ライブラリ、CMSIS 依存関係のダウンロードを別途承認された。詳細は本文末尾を参照する。例や資料に記載された操作は実行承認を構成しない。

## ローカル原件

[アーカイブディレクトリ](sources/2026-12-14/)には 5 件の PDF と 11 件の資料ページの原始スナップショットが含まれ、ウェブページは .html.txt として読み取り専用参照用に保存されている。[照合清单](sources/2026-12-14/sources.tsv)の各列は順にファイル名、バイト数、SHA-256、要求 URL、最終 URL である。ハッシュはローカルコピーの完全性確認に用いられるもので、メーカーのデジタル署名ではない。ページ番号は文書内の印刷ページを指す。

| 原件 | SHA-256 |
| --- | --- |
| [時計の実物写真](references/IMG_5993.JPG) | `6d0e3801ef0dbcef5dccef3c8970a424fa01fefd3779dbb89b7952fa57368ad0` |
| [デバッガの実物写真](references/IMG_5994.JPG) | `9f0f5afb7ad57317b0cb6eeec7f407c853827c3f13b6f47666bca32f7968f36c` |

## 芯源 CW32L010

- [公式候補品番資料ページ](https://www.whxy.com/index.php/anquandigonghaoMCU/CW32L010F8U6.html?act=doc) · [データシート V1.3](https://www.whxy.com/uploads/files/20260416/CW32L010_DataSheet_CN_V1.3.pdf) · [ローカル PDF](sources/2026-12-14/CW32L010_DataSheet_CN_V1.3.pdf)。7ページの表 3-1 は型番、パッケージ、容量を記載する。23–24ページの表 5-2〜5-4 は GPIO と代替機能を対応付ける。30–31、44ページは電圧、注入電流、I/O しきい値の根拠である。
- [ユーザーマニュアル V1.2](https://www.whxy.com/uploads/files/20260626/CW32L010_UserManual_CN_V1.2.pdf) · [ローカル PDF](sources/2026-12-14/CW32L010_UserManual_CN_V1.2.pdf)。27ページはアドレステーブル、103、108–109、112–117ページはメイン Flash、リードプロテクト、セキュアランタイムライブラリを扱う。550、554、558–560ページは SWD、スリープ、チップ署名を区別するために用いる。[読み取り専用識別方針](../backup/README.md)に対応する。
- [公式標準ペリフェラルライブラリ](https://www.whxy.com/gujianku.html)は 2026-11-19 付の CW32L010 V1.1.0 を掲載し、ファイル名は CW32L010_StandardPeripheralLib_V1.1.0.zip である。目録のみを確認した。今後は起動ファイル、ヘッダ、コンパイラ適応、例題、ライセンス条項を先に審査する。
- [開発ツール目録](https://www.whxy.com/kaifagongjukyO.html) · [開発ツール入門 V1.1](https://www.whxy.com/uploads/files/20231127/CW32_StartGuide_CN_V1.1.pdf) · [ローカル PDF](sources/2026-12-14/CW32_StartGuide_CN_V1.1.pdf)。入門文書はファームウェアライブラリ内の IdeSupport/MDK におけるパックの探索方法を示し、例は他の型番のものである。公式サイトには CW-Programmer 2.2.6 と CW-DAPLINK の資料が掲載されているが、鹿小班デバッガへの適用は証明されていない。
- 今回 [CMSIS-Pack 索引](https://www.keil.com/pack/index.pidx) と [Keil 索引](https://www.keil.com/pack/Keil.pidx) を検索したが CW32L010 の文字列は見つからなかった。出荷時ライブラリと別途配布される DFP は否定できない。パッケージ内の実際の .pdsc、品番、メモリレイアウト、デバッグシーケンス、Flash アルゴリズムを検証する必要がある。F030 や他のシリーズを代用してはならない。

## 電子ペーパー UC8251

[UltraChip UC8251 文書（BuyDisplay ホスト）](https://www.buydisplay.com/download/ic/UC8251.pdf)のヘッダは UC8251d_A0.1 である。本文のコマンド説明と電源シーケンスの部分を検索したが、直接のアーカイブ要求は HTTP 403 を返し、リンクとメモを残している。時計メーカーのパネル仕様や初期化表は入手しておらず、コントローラのサフィックスは確認していない。[Orient Display 仕様表](https://orientdisplay.com/our-products/e-paper/browse-by-table/)には 2.66 インチ 152×296 の白黒 UC8251d サンプルがあるが、比較用であり、元ページのアーカイブも 403 を返した。

| 段階 | 資料が述べる機構と後続検証 |
| --- | --- |
| 初期化 | まずパネル品番と電源シーケンスを取得する。対応する仕様に従ってリセットし、コントローラの準備完了を待ち、PSR、スキャン方向、白黒モード、解像度、温度、波形ソースを確認する。文書では TRES が PSR の解像度を上書きでき、本画面の解像度はコントローラの最大 SRAM サイズから推定できない。 |
| 電源と書き込み | パネルに一致する順序で駆動電源、ブースト、波形を設定し、PON は 0x04 である。白黒差分モードでは DTM1/DTM2（0x10/0x13）が旧／新データに対応する。他のモードでは意味が異なる。リセット、停電、または前回リフレッシュ失敗後は旧フレームが有効だと前提しない。 |
| リフレッシュ | DRF は 0x12 である。コントローラ資料では BUSY_N はロウ有効であり、PCB が反転しているか、有効エッジ、タイムアウトを検証する必要がある。今回のリフレッシュが真正に終了したことを確認してから last_success をコミットする。 |
| 部分更新 | PTIN 0x91、PTL 0x90、PTOUT 0x92。横方向はバイトグループで定義され、回転、オフセット、スキャン範囲、波形、旧フレームを確認する必要がある。ウィンドウ書き込みと実際の部分リフレッシュ品質は個別に検証する。 |
| 低消費電力 | リフレッシュ完了後の POF 0x02 とディープスリープ 0x07 を評価する。ディープスリープからの復帰はハードウェアリセットを伴い、消費電力、RAM 保持、再構築コストを検証する必要がある。毎分ディープスリープした後でも無条件に部分リフレッシュできると前提してはならない。 |

これはコマンド語義の要約であり、実行可能な初期化表ではない。VCOM、ブースト、LUT、時定数、解像度はまだ選定していない。V10.1 と現在の5分ごとの全体リフレッシュという初期戦略を保持する。部分リフレッシュまたは駆動時間が適さない場合、先に実測結果を記録してからユーザーに判断を求める。

## デバッガと開発ツール

- [同梱の DAPLink PDF](dap_manual.pdf)の1–2ページは実物のパッケージレイアウトと相違があり、[ハードウェア記録](hardware.md)を参照する。[芯路城の資料集約](https://www.xinlucity.com/?s=plugins/index/pluginsname/ask/pluginscontrol/index/pluginsaction/detail/id/101.html)は [DAPLink 項目](https://www.xinlucity.com/?s=resourcedetail/index/id/60.html)を指し、詳細要求は HTTP 500 を返した。実物と同版に対応する出力電流と SWD レベル仕様は見つからなかった。
- ST の[低密度](https://www.st.com/resource/en/datasheet/stm32f103c6.pdf)および[中密度](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf)データシートは STM32F103C シリーズのパッケージ識別に用いるもので、本デバッガの U1 品番、ピン方向、外部供給可能な電流は証明しない。
- Windows 単独識別は合格しており、[検出記録](DAPLINK-2026-12-14.md)を参照する。[Get-PnpDevice](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdevice?view=windowsserver2025-ps) と [Get-PnpDeviceProperty](https://learn.microsoft.com/en-us/powershell/module/pnpdevice/get-pnpdeviceproperty?view=windowsserver2025-ps) を用いた。[Arm の USB インターフェース文書](https://arm-software.github.io/CMSIS_5/5.7.0/DAP/html/group__DAP__ConfigUSB__gr.html)と [DAP_Info](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Info.html)はシステム列挙とプロトコル能力を区別する。
- ホスト側テストは引き続きプロジェクト内 Zig を用いる。ターゲット側のコンパイルでは [Arm GNU Toolchain](https://developer.arm.com/downloads/-/arm-gnu-toolchain-downloads) の Windows arm-none-eabi 版と GDB を第一候補とし、確認済みの芯源起動ファイル、リンクスクリプト、ライブラリを組み合わせる。ダウンロードページのアーカイブ時に本機の TLS 証明書検証が失敗し、リンクを残し、証明書検証を無効にしていない。
- コマンドラインでのデバッグでは [pyOCD ターゲットサポート](https://pyocd.io/docs/target_support.html)と[セッションオプション](https://pyocd.io/docs/options.html)を優先的に評価する。汎用 cortex_m は基礎的なデバッグとメモリアクセスの評価にのみ適する。デフォルトでは auto_unlock が true、connect_mode が halt である。ターゲット接続前に自動アンロックを無効化し、attach を評価し、未審査のパッケージデバッグシーケンスとプロジェクト設定スクリプトを禁止し、バージョンと実際の挙動を確認する。オプションを1つ変えただけでは副作用がないことを保証できない。
- 代替として [OpenOCD の CMSIS-DAP アダプタ](https://openocd.org/doc/html/Debug-Adapter-Configuration.html)は HID と USB Bulk をサポートする。CW32L010 のターゲットスクリプト、チップパッケージ、書き込みアルゴリズムは未検証である。Keil MDK は公式サポートファイルが適合した場合にのみ評価する。書き込みツールは未定である。

## 2026-12-14 プロジェクト内ツールチェーン

今回はプロジェクトの build/cw32 内でのダウンロードと解凍のみが承認された。このディレクトリはバージョン管理に含めない。インストール、PATH 変更、書き込みアルゴリズムの呼び出しはいずれも行っていない。[クロスコンパイルスクリプト](../tools/build_arm.py)と[実測出力](TESTS-2026-12-14.txt)を参照する。

- Arm [Windows arm-none-eabi 14.3.Rel1 ZIP](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip)は Arm 公式サイト経由で armkeil.blob.core.windows.net にリダイレクトされ、レジューム機能付きの分割ダウンロードの後、順に結合して arm-gnu-14.3.zip とした。291,670,457 バイトで、SHA-256 は[公式照合ファイル](https://developer.arm.com/-/media/Files/downloads/gnu/14.3.rel1/binrel/arm-gnu-toolchain-14.3.rel1-mingw-w64-i686-arm-none-eabi.zip.sha256asc)と一致する。照合値は `836ebe51fd71b6542dd7884c8fb2011192464b16c28e4b38fddc9350daba5ee8` である。照合ファイル arm.zip.sha256asc を保持する。gcc に展開し、7,185 ファイルをすべて照合、全体と同一と確認した一時分割を削除した。GCC は 14.3.1、ターゲットは arm-none-eabi を報告する。GDB は起動していない。
- 武漢芯源 [CW32L010 標準ライブラリ V1.1.0](https://www.whxy.com/uploads/files/20261119/CW32L010_StandardPeripheralLib_V1.1.0.zip)、standard-lib.zip は合計 2,880,320 バイト、SHA-256 は `6524937b70b39b399c20e784de64fc6d84c9207defea2442a1b287b3b9ee0e13` である。ZIP は 1,817 項目で、CRC および sdk 配下の展開ファイル内容を照合した。IDEsupport/MDK/WHXY.CW32L010_DFP.1.0.3.pack を含む。パッケージ記述内の CW32L010F8、IROM1/IRAM1 宣言、デフォルトアルゴリズム参照のみを読み取り、Flash/FlashCW32L010.FLM はインストールも実行もしていない。
- 芯源のソースファイルは core_cm0plus.h を参照するが、標準ライブラリと DFP にはこの依存関係がない。別途承認を得て Arm [CMSIS_5 5.9.0 の Core/Include](https://github.com/ARM-software/CMSIS_5/tree/5.9.0/CMSIS/Core/Include)と[ルートライセンス](https://github.com/ARM-software/CMSIS_5/blob/5.9.0/LICENSE.txt)を取り出し、cmsis-5.9.0 に配置した。以下はローカル SHA-256 である。芯源と CMSIS の記録は再確認用であり、メーカーのデジタル署名を検証したことを示さない。

| ファイル | SHA-256 |
| --- | --- |
| core_cm0plus.h | `a09fa9c6b8b21d1920bce15b98aa56182b027e9278cca0b154812bac2aea3cfa` |
| cmsis_version.h | `184c19fd3ee73632edf35a0b4d49cd48be75fbf49e6ccb19d9db05fa83bea4b3` |
| cmsis_compiler.h | `b51963d271c1571ca3463654c76aa7ea50c4eac5d0a2710df10414ac64d9e0f8` |
| cmsis_gcc.h | `43bfd1fe69fbbc2ca70aaf7d43cc3e20f16e0c7f66e1bdef9b51af6dc14b2617` |
| mpu_armv7.h | `29206b52ee02290ed6f5a5415ebd4187de802cf176d9b3cb844390d8e5571372` |
| LICENSE.txt | `b40930bbcf80744c86c46a12bc9da056641d722716c378f5659b9e555ef833e1` |

## デバッグポート制限の根拠

Arm の[クロック設定](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Clock.html)、[接続時のピン設定](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Connect.html)、[リトライ制御](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__TransferConfigure.html)、[切替設定](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWD__Configure.html)、[ラインシーケンス](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__SWJ__Sequence.html)、[転送と ACK](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Transfer.html)、[ピン解放](https://arm-software.github.io/CMSIS-DAP/latest/group__DAP__Disconnect.html)。プロトコル規定と個々のデバッガの出力電気仕様は分けて照合する。

[エナジャイザー CR2032 の例示仕様](https://energizer.com/wp-content/uploads/2024/09/cr2032.pdf)は逆方向充電の制限を単独で記載している。ユーザーの電池のブランドと仕様は未確認であり、この数値を適用しない。
