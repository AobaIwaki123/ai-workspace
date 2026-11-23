# 水上LED演出システム BalloonMesh Firmware ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、水上LED演出システム BalloonMesh Firmware に関する目的、ロードマップ、議論の経緯、進捗を記録・管理します。

---

## 目的・ゴール

- BalloonMesh Firmwareを明日から読み進められる状態にする。
- ESP32-C3バルーン、GPS基準局、Mesh Gatewayの責務と起動経路を把握する。
- まずはLEDなしで、PlatformIO設定、Bluetooth Mesh Node、Provisioning、Vendor message経路を確認する。
- LEDピン、Protocol A/B、測位サイクル、LED予約キューはMesh検証後の範囲として整理する。
- 実装済み、暫定実装、未確認事項を分け、AIが質問へ根拠付きで回答できる状態にする。

## 2026-11-11時点の引き継ぎ状況

### 実機で確認できたこと

- 対象基板はSeeed Studio XIAO ESP32-C3。
- `firmware/balloon`はPlatformIOでビルド・書き込みできる。
- 初期のBLE Meshモデル初期化失敗と再起動ループの後、`mesh initialized`まで起動する状態を確認した。
- nRF Meshアプリから3台をProvisioningできた。再ProvisioningするとUnicast Addressは変わるため、USBシリアル番号やBLE UUIDとアドレスを固定対応させてはいけない。
- AppKey作成、Vendor ModelへのAppKey bind、Vendorメッセージ送信を試行した。少なくとも1回、ESP32側で`ledq: opcode=0xc402e5 result=0 queue=0`を確認した。
- ESP32側のProvisioning済みログとして、`provisioned with primary address 0x0008`、`mesh initialized (provisioned=1)`を確認した。
- Meshを使わない一時プロジェクトでGPIO/PWMを直接試験している。最新の書き込みはD0/D1/D2の3チャンネルRGBテストで、Active Highの各色フェーズをSerialログで確認した。
- LED制御の極性を反転したところ点灯し、今回のLED未点灯の直接原因を極性不一致と確認した。

### 解決済み

- LED未点灯は、固定Duty・静的GPIO・RGB試験の後に制御極性を反転することで解消した。GPIO端子の実電圧とLED回路の詳細な電流経路は未測定だが、今回の原因切り分けは完了した。

### 未解決のこと

- nRF MeshアプリでProxy接続やAppKey設定が`Request timed out`、`No GATT Proxy Node is connected...`になることがある。接続先ProxyとNetwork Keyの対応を整理する必要がある。
- 3台のMeshアドレス、USBシリアル番号、BLE UUID、基板上の物理位置の対応表がない。
- `pio_test`はPlatformIOのPlatformが未固定で、BalloonMesh本体と検証条件が揃っていない。
- Provisioning情報のNVS保存が有効なビルドか、再書き込み後に再Provisioningが必要になる条件を整理する必要がある。

詳細は次のノートに分割している。

- [03_practical_bringup_and_mesh_verification.md](note/03_practical_bringup_and_mesh_verification.md)
- [04_mesh_provisioning_and_vendor_message.md](note/04_mesh_provisioning_and_vendor_message.md)
- [05_xiao_led_hardware_and_pwm_validation.md](note/05_xiao_led_hardware_and_pwm_validation.md)
- [06_toolchain_and_pwm_api.md](note/06_toolchain_and_pwm_api.md)
- [07_open_issues_and_next_steps.md](note/07_open_issues_and_next_steps.md)
- [08_simple_led_test_handoff.md](note/08_simple_led_test_handoff.md)

最初のキャッチアップ資料は[01_firmware_ai_catchup.md](note/01_firmware_ai_catchup.md)です。
実機の初回書き込み前手順は[02_preflash_bringup_plan.md](note/02_preflash_bringup_plan.md)です。

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **Firmware構成の把握** | リポジトリ、3つのPlatformIOプロジェクト、共有コードを確認 | 完了 |
| **Step 2** | **実機ビルド・書き込み** | LEDなしで起動、Mesh Node構成、Provisioningを確認 | 起動・Provisioningまで確認 |
| **Step 3** | **Bluetooth Mesh検証** | Unicast、Group、Relay、Vendor messageを検証 | Vendor受信を部分確認。Group/Relay未確認 |
| **Step 4** | **LED・測位検証** | 外付けLED、FTM、近隣探索、Gateway転送を検証 | 極性反転でLED点灯を確認。測位未着手 |
| **Step 5** | **仕様差分の確定** | 暫定Opcode、FTM timestamp、認証、再送を判断 | 未着手 |

---

## 決定事項 (ADR一覧)

- Firmwareのキャッチアップ資料はこのWorkspaceの`note/`に置く。
- LEDピンは`firmware/shared/balloon_common/include/bm_config.h`のビルド時設定として扱う。現在のmainで確認した値はR/G/B = GPIO 2/3/4であり、既存の古いノートにあるGPIO 3/4/5とは差分がある。
- 旧資料では既定LEDピンをR/G/B = GPIO 3/4/5としていた。現在のmainの値と差分があるため、変更時は実機のGPIO競合とLED回路を確認する。
- Arduino-ESP32のプリビルドBluetooth Mesh Node構成は、実機Provisioningの最重要検証項目とする。
- 当面の実機スコープは、外付けLEDなしのBluetooth Mesh検証とする。
- BalloonMeshリポジトリにはProvisioner Firmwareがないため、外部Provisionerを別途用意する。

---

## 直近のネクストアクション

- [x] LED制御の極性を確認し、反転で点灯することを確認する
- [ ] GPIO2/3のHigh/Low電圧、LED電源、MOSFETゲートまたはLED端子の詳細測定は必要時の補足確認とする
- [ ] `pio_test`に`Serial.begin(115200)`とテストフェーズログを追加し、PlatformIO PlatformをBalloonMeshと同じ`espressif32@6.9.0`へ固定する
- [ ] USBシリアル番号、BLE UUID、Mesh Unicast Address、物理位置の対応表を1台ずつ作る
- [ ] Proxyを1台に固定し、同じNetwork Keyを認識している状態でAppKey設定を再確認する
- [ ] まず1台のUnicast宛てにVendor messageを送り、ESP32ログで受信・decode結果を確認する
- [ ] その後にGroup Subscription、複数台配信、Relayを段階的に確認する
- [ ] Provisioning/NVS保存の設定を確認し、再書き込み・再起動・再Provisioningの関係を記録する
- [ ] LED検証後に基準局、FTM、近隣探索、Gateway、サーバ連携へ進む
