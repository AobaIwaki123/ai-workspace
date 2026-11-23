# ESP32-C3実機への初回書き込み前手順

更新日: 2026-11-09  
対象: [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh) のFirmware実機確認

## 0. 先に結論

いきなり現在のBalloonMesh本体を実機へ書き込まず、次の順で進める。

1. 基板の型番とLED回路を確認する
2. PlatformIOで「ビルドだけ」を通す
3. USBポートとBOOT/RESET動作を確認する
4. LEDなしでBalloonMesh本体を書き込む
5. Bluetooth Meshの初期化・Provisioning・メッセージ経路を確認する
6. 最後に外付けLED、基準局、Gateway、サーバを段階的に接続する

当面のスコープは「外付けLEDなしでBluetooth Meshを検証すること」とする。LED出力、FTM、GPS、サーバ連携は、Mesh NodeとProvisioningが成立した後の段階へ延期する。

## 1. 最初に確定するハードウェア分岐

### 1.1 基板の型番

基板上の印字、購入ページ、写真から次を確認する。

- `ESP32-C3-DevKitM-1`か
- ESP32-C3 SuperMiniなどの互換基板か
- USBがUSB-Serial/JTAG直結か、USB-UARTブリッジか
- BOOTボタンとRESET/ENボタンがあるか
- 外部電源入力と5V/3.3V/GNDの位置

現在の`firmware/*/platformio.ini`は次を指定している。

```ini
platform = espressif32@6.9.0
framework = arduino
board = esp32-c3-devkitm-1
```

実物がこの基板でない場合、`board`設定をそのまま信じない。互換基板でもFlash容量、USB方式、ピン配置、ブート方法が異なることがある。

### 1.2 LEDは今回の検証対象から外す

このリポジトリのLED出力は、`BM_LED_R_GPIO`、`BM_LED_G_GPIO`、`BM_LED_B_GPIO`の3本をLEDC PWMで制御する外付けRGB LED向けである。既定値はGPIO 3/4/5。

一方、公式ESP32-C3-DevKitM-1の基板上RGB LEDはアドレサブルRGB LEDで、GPIO8駆動とされている。現在の`balloon_led_output.c`はWS2812等の1線式LEDプロトコルを実装していない。

今回は外付けLEDを接続しないため、LED方式の確定とLEDドライバの変更は後回しにする。現在の`balloon_main.cpp`は起動時にGPIO 3/4/5をLEDC出力として初期化するが、端子を未接続にしておけばMesh検証の妨げにはならない。

LEDを後で接続するときに、外付けRGB LEDの型、共通アノード/カソード、R/G/B配線、電流制限回路を確定する。

LEDが6W級の場合、ESP32-C3のGPIOから直接電力を供給しない。GPIOはPWM信号だけを出し、電源、電流制限、トランジスタ/MOSFET、GND共通化を確認する。

## 2. 書き込み前の作業環境確認

### 2.1 リポジトリを固定する

書き込み対象のソースとcommitを記録する。未コミットの変更がある状態で作業しない。

```bash
git rev-parse HEAD
git status --short
git submodule update --init --recursive
```

今回確認した実装のHEADは次である。

```text
593fc169f7d5d910a29721a4d2ef9bb1ff19f186
```

### 2.2 PlatformIOを確認する

```bash
pio --version
pio device list
```

この共有作業環境では、2026-11-09時点で`pio`コマンドが見つからなかった。実機を接続するPCでPlatformIO CLIまたはVS CodeのPlatformIO拡張を準備する。

### 2.3 まずビルドだけ行う

バルーンだけを対象にする。

```bash
cd firmware/balloon
pio run
```

この段階ではUSB接続も実機書き込みも不要。PlatformIOがEspressif32 6.9.0、Arduino framework、依存ライブラリを取得できることを確認する。

Gatewayや基準局も同じようにビルドする。

```bash
cd ../anchor
pio run

cd ../gateway
pio run
```

ビルドが通っても、Arduino-ESP32のプリビルドBluetooth Mesh Node構成が実機Provisioningまで動くことは保証されない。`CONFIG_BLE_MESH_NODE=1`の問題は、ビルド成功とは別に扱う。

## 3. 基板単体でのUSB確認

### 3.1 接続するもの

初回は次だけを接続する。

- ESP32-C3基板
- データ通信対応USBケーブル
- PC

外付けLED、GPS、外部6W電源、Mesh機器はまだ接続しない。配線ミスとFirmwareの問題を分離する。

### 3.2 ポートを確認する

macOSでは`/dev/cu.*`または`/dev/tty.*`として見える。PlatformIOでは次を使う。

```bash
pio device list
```

接続前後で増えたポートを記録する。自動検出に頼らず、書き込み対象を明示する。

### 3.3 Download mode

自動で書き込みモードへ入らない場合は、一般に次の操作を行う。

1. BOOTを押し続ける
2. RESET/ENを一度押す
3. BOOTを離す
4. その直後に書き込みを開始する

ESP32-C3のUSB-Serial/JTAGでは、USBポートから書き込みできる基板がある。USB信号を別用途に使っている基板や互換基板では、手動Download modeが必要になることがある。

## 4. 初回書き込み

### 4.1 今回はLED単体テストを先送りする

今回はMesh検証が先なので、LED単体のHardware Smoke Testは後回しにする。LED端子が未接続なら、現在の本体Firmwareを書き込んで起動・Mesh初期化を確認できる。

次のログは、今回のMesh検証では必ずしも異常を意味しない。

- 基準局がないためAnchor接続に失敗する
- Wi-Fi FTMが完了しない
- 時刻未同期になる
- LED予約を受けても実際の発光がない

これらはMeshの初期化、Provisioning、Vendor Modelの受信・送信とは切り分けて記録する。

### 4.2 BalloonMesh本体を書き込む

```bash
cd firmware/balloon
pio run -t upload --upload-port <ポート>
pio device monitor --port <ポート> --baud 115200
```

PlatformIOは`pio run -t upload`で書き込み、`pio device monitor`でシリアルログを確認できる。書き込みポートとモニタポートは同じとは限らないので、`pio device list`の結果を使う。

初回起動で確認するログの観点:

- `BalloonMesh balloon firmware 0.1.0`
- NVS初期化が完了しているか
- LED出力初期化でリセットしていないか
- Mesh初期化が進んでいるか
- Provisioning済みか、Provisioning待ちか
- Positioning taskが開始しているか
- 30秒ごとの状態ログが出るか

基準局が未設置でも、起動とログ出力の確認はできる。FTM失敗やanchor接続失敗は、その時点では必ずしもFirmwareクラッシュを意味しない。

Gatewayを別のESP32-C3へ書き込む場合も、外付けLEDは不要である。

```bash
cd firmware/gateway
pio run
pio run -t upload --upload-port <Gatewayのポート>
pio device monitor --port <Gatewayのポート> --baud 115200
```

Gatewayはサーバへ接続できないと再接続を繰り返すが、それ自体はMesh検証時に想定されるログである。

## 5. Bluetooth Meshだけを検証する段階試験

### Stage 1: 起動だけ

- 基板単体で起動する
- Serial 115200でログが読める
- 連続リセットしない
- `mesh initialized`が出る
- `provisioned=0`または既存Provisioning状態が確認できる

### Stage 2: Provisioning

- BalloonとGatewayの両方をNodeとして起動する
- Provisioning用の外部ProvisionerからUUIDが見える
- 各Nodeへ別々のUnicast Addressが割り当てられる
- `ESP_BLE_MESH_NODE_PROV_COMPLETE_EVT`が発生する
- Provisioning完了後のGroup Address購読が成功する

注意: BalloonMeshリポジトリ内にはProvisioner Firmwareは存在しない。BalloonとGatewayはどちらもNodeであり、Provisioningを実行する外部Provisionerが別途必要である。外部スマートフォンアプリ、ESP-IDF Provisioner、または別の検証用Provisionerを用意する。

Provisioner側では、Nodeへのアドレス割り当てだけでなく、NetKey、AppKey、AppIdxの作成と、BalloonのControl Vendor ModelおよびGatewayのControl/Telemetry Vendor ModelへのAppKey bindが必要になる。一般的なスマートフォンProvisionerはProvisioningと標準設定まではできても、BalloonMeshのVendor Opcode送信までは対応しない可能性がある。

### Stage 3: 直接メッセージ

- GatewayとBalloonを同じMesh NetworkへProvisionする
- NetKey / AppKey / AppIdxが両Nodeで一致していることを確認する
- GatewayからBalloonのUnicast AddressへVendor messageを送る
- BalloonのMesh callbackが受信することをログで確認する
- LEDは未接続なので、受信結果とOpcode処理ログだけを見る

最初の下り試験は、LED_SET_NOWなど既存の8B Vendor payloadを使える。ただし発光確認は行わず、payload decodeと`bm_ledq`の結果、Mesh受信ログを確認する。現行リポジトリには単独のVendor message送信ツールがないため、現在のGatewayをサーバへ接続して下り命令を送るか、Provisioner/Client側に検証用Vendor message送信機能を追加する必要がある。

ここでArduino-ESP32のプリビルド`libbt.a`の制約に当たる可能性がある。Provisioningが成立しない場合、LEDコードやFTMコードを直す前に、SDK/ライブラリ構成を確認する。

### Stage 4: Group AddressとRelay

- BalloonのGroup購読結果を確認する
- Group Address宛てのVendor messageを送る
- 3台目のNodeを加えるか、Node間を分離してRelayを確認する
- TTL 0、TTL 1、TTL 7の挙動を比較する
- Gateway側の受信`src`、`dst`、`opcode`、`rssi`、`ttl`を記録する

### Stage 5: LED・測位は後回し

- 外付けLEDを接続する
- LED PWMのR/G/B対応を確認する
- 基準局を接続する
- FTM、時刻同期、FTM_REPORTを確認する
- その後にLED_SET、SET_NOW、RESET、CANCELを発光込みで検証する

### Stage 6: Gateway・サーバ（必要になったら）

- GatewayがMesh Provisioning済み
- Gateway Wi-Fi接続
- `BM_SERVER_URL`のWS/WSSまたはHTTP設定
- Gateway hello
- Meshイベントの上り転送
- サーバからの下り命令
- Gateway経由のLED命令

## 6. Mesh検証時に確認するログ

| 確認対象 | Balloon | Gateway |
| --- | --- | --- |
| Bluetooth初期化 | `mesh initialized` | `gateway mesh initialized` |
| Provisioning | `provisioned with primary address` | `gateway mesh primary address` |
| 未Provisioned | `provisioned=0` | `provisioned=0`相当 |
| Mesh受信 | Vendor Opcode処理ログ | `custom_model_cb`でQueueへ投入 |
| Mesh送信 | `send opcode ...` | `mesh send ...` |
| Gateway上り | 対象外 | WebSocket/HTTPのmesh JSON |

今回の検証では、FTM失敗、Anchor接続失敗、時刻未同期、LED未点灯はMesh判定から分離する。

## 7. 書き込み前に変更してよい設定

最初に変更対象としてよいのは、実機に合わせるコンパイル時設定だけである。

| 設定 | ファイル | 例 |
| --- | --- | --- |
| LED R/G/B GPIO | `firmware/shared/balloon_common/include/bm_config.h` | `BM_LED_R_GPIO`等 |
| GPS RX/TX | 同上 | `BM_GPS_RX_GPIO`, `BM_GPS_TX_GPIO` |
| Anchor ID | `firmware/anchor/platformio.ini` | `-DBM_ANCHOR_ID=1` |
| Gateway ID | `bm_config.h`またはbuild flags | `BM_GATEWAY_ID` |
| Gateway URL | `bm_config.h`またはbuild flags | `BM_SERVER_URL` |
| Gateway CA | Gatewayのbuild flags | `BM_TLS_CA_CERT` |

最初の実機確認では、Company ID、Opcode、Group Address、tick形式、キュー処理を同時に変更しない。ハードウェアの確認とProtocol変更を混ぜると、原因を追えなくなる。

## 8. 消去・再書き込みの扱い

初回からFlash全消去を行わない。現在のFirmwareはNVSにLEDキュー、cutoff、現在色、Provisioning関連の状態を保存するため、全消去すると検証状態も失われる。

どうしても状態を捨てる場合は、次を記録してから行う。

- 何が壊れているように見えたか
- Serialログ
- 現在のFirmware commit
- Provisioning済みか
- NVS消去後に何を再Provisioningするか

消去は「書き込みに失敗したら毎回行う操作」ではない。

## 9. 初回作業でAIへ渡す情報

次の情報が揃うと、書き込み手順を実機に合わせて具体化できる。

1. 基板全体と表面印字の写真、または正確な型番
2. USBポートの種類と、PCで認識されたデバイス名
3. GPSや外部電源を接続済みか
4. `pio run`の出力、書き込みエラー、起動ログ
5. Provisioning用の外部Provisionerを用意できるか

写真やログがない段階で、基板型番やMeshのProvisioning方式を推測して書き込まない。

## 10. 参照資料

- [PlatformIO `pio run`](https://docs.platformio.org/en/stable/userguide/cmd_run.html)
- [PlatformIO `pio device monitor`](https://docs.platformio.org/en/latest/core/userguide/device/cmd_monitor.html)
- [PlatformIO ESP32-C3-DevKitM-1 board](https://docs.platformio.org/en/latest/boards/espressif32/esp32-c3-devkitm-1.html)
- [Espressif ESP32-C3-DevKitM-1 Arduino documentation](https://docs.espressif.com/projects/arduino-esp32/en/latest/boards/ESP32-C3-DevKitM-1.html)
- [Espressif ESP32-C3 serial connection](https://docs.espressif.com/projects/esp-idf/en/latest/esp32c3/get-started/establish-serial-connection.html)
- [Espressif USB-Serial-JTAG](https://docs.espressif.com/projects/esp-iot-solution/en/latest/usb/usb_overview/usb_serial_jtag.html)
- [BalloonMesh Firmware AI向けキャッチアップ資料](01_firmware_ai_catchup.md)
