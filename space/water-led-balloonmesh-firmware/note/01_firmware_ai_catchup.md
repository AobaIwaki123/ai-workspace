# BalloonMesh Firmware AI向けキャッチアップ資料

更新日: 2026-11-08  
対象リポジトリ: [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh)  
確認したHEAD: `593fc169f7d5d910a29721a4d2ef9bb1ff19f186`  
確認したコミット: `Document SvelteSharp git submodule setup`

## 0. この資料の使い方

明日のFirmware作業でAIが質問に答えるための一次整理です。回答では、必ず次の区分を明示します。

| 区分 | 意味 |
| --- | --- |
| 引継ぎ仕様 | 会話で合意した振る舞い。実装が違う場合は仕様を優先し、差分を指摘する |
| 現在の実装 | BalloonMeshのHEADに存在するコードの動き |
| 暫定値 | `docs/decisions.md`に置かれた、未確定事項への実装上の選択 |
| 未確認 | ビルド、実機、無線環境、電力、SDK制約など、ソースだけでは断定できないこと |

ソースコードに書かれている値を、すべて確定仕様とみなさない。特にCompany ID、Vendor Opcode、FTM timestamp、NEIGHBOR_REPORT形式、認証、ACK/再送は、現時点で暫定または未完了である。

直近の実機検証スコープは、外付けLEDなしのBluetooth Meshである。LED、GPS/FTM、サーバ連携は、Mesh Nodeの起動、外部ProvisionerによるProvisioning、Unicast/Group/Relayの確認後に進める。

## 1. 30秒で理解する全体像

```text
GPS基準局
  ├─ GNSSで座標・UTC時刻を取得
  ├─ Wi-Fi SoftAP + FTM Responder
  └─ ローカルUDPで座標・時刻を返す

バルーンESP32-C3
  ├─ Wi-Fi FTM Initiatorで基準局までの距離を測る
  ├─ 基準局から時刻・座標をローカルUDPで取得
  ├─ Bluetooth Mesh Nodeとして報告を送る
  ├─ MeshでLED命令を受信する
  └─ 40bit絶対tickでLED予約を実行する

Mesh Gateway ESP32-C3
  ├─ Bluetooth Mesh Node / Relay
  ├─ Mesh報告をJSONへ変換してサーバへ送る
  └─ サーバのJSON命令をMeshへ送る

サーバ
  ├─ FTM / 近隣報告を集約して測位
  ├─ LED命令を生成・配信
  └─ Web UI、REST、SignalR、Gateway WebSocket
```

BalloonMeshは、ESP32-C3 Firmwareだけでなく、Gateway、ASP.NET Coreサーバ、Web UI、PostgreSQLまで含むプロトタイプである。明日のFirmware作業では、まず`firmware/balloon`を中心に見て、必要に応じて`firmware/shared`、`anchor`、`gateway`へ広げる。

## 2. リポジトリの見取り図

| パス | 役割 | 最初に見るファイル |
| --- | --- | --- |
| `firmware/balloon` | バルーンESP32-C3 | `src/balloon_main.cpp`, `src/balloon_mesh.c`, `src/balloon_positioning.cpp` |
| `firmware/anchor` | GPS基準局 | `src/anchor_main.cpp` |
| `firmware/gateway` | Mesh Gateway | `src/gateway_main.cpp`, `src/gateway_mesh.c`, `src/gateway_ws.cpp` |
| `firmware/shared/balloon_core` | 機種非依存のLEDキュー、Protocol B、近隣探索、NMEA | `src/balloon_led_queue.c`, `src/balloon_protocol.c`, `src/balloon_neighbor.c` |
| `firmware/shared/balloon_common` | GPIO、Mesh、基準局、Protocol Aの共通設定 | `include/bm_config.h`, `include/bm_anchor_protocol.h` |
| `firmware/tests` | native Unityテスト | `test/test_core/test_main.c` |
| `server` | ASP.NET Core API、測位集約、LED配信、UI | `Program.cs`, `Services/` |
| `docs/decisions.md` | 未確定事項への暫定決定 | 全体 |

主な一次ソース:

- [BalloonMesh README](https://github.com/actbit/BalloonMesh/blob/main/README.md)
- [Firmware README](https://github.com/actbit/BalloonMesh/blob/main/firmware/README.md)
- [共通設定](https://github.com/actbit/BalloonMesh/blob/main/firmware/shared/balloon_common/include/bm_config.h)
- [バルーン起動](https://github.com/actbit/BalloonMesh/blob/main/firmware/balloon/src/balloon_main.cpp)
- [LED出力](https://github.com/actbit/BalloonMesh/blob/main/firmware/balloon/src/balloon_led_output.c)
- [LEDコントローラ](https://github.com/actbit/BalloonMesh/blob/main/firmware/balloon/src/balloon_led_controller.c)
- [LEDキュー](https://github.com/actbit/BalloonMesh/blob/main/firmware/shared/balloon_core/src/balloon_led_queue.c)
- [Protocol B](https://github.com/actbit/BalloonMesh/blob/main/firmware/shared/balloon_core/src/balloon_protocol.c)
- [未確定事項の暫定決定](https://github.com/actbit/BalloonMesh/blob/main/docs/decisions.md)

## 3. Firmwareのビルド構成

3つのPlatformIOプロジェクトは、いずれも次を使う。

- PlatformIO Espressif32 `6.9.0`
- Arduino framework
- Board `esp32-c3-devkitm-1`
- `huge_app.csv`
- Serial monitor `115200`
- 共通ライブラリ `firmware/shared`

### ビルドコマンド

```text
cd firmware/balloon
pio run
pio run -t upload

cd ../anchor
pio run
pio run -t upload

cd ../gateway
pio run
pio run -t upload
```

Firmwareだけを触る場合、サーバの.NETやPostgreSQLはビルドに不要。ただし、Gateway接続やLED命令のE2E確認ではサーバも必要になる。

### Roleごとのビルドフラグ

| プロジェクト | 主要フラグ |
| --- | --- |
| balloon | `CONFIG_BLE_MESH_NODE=1`, `BM_ROLE_BALLOON` |
| anchor | `BM_ROLE_ANCHOR`, `BM_ANCHOR_ID=1` |
| gateway | `CONFIG_BLE_MESH_NODE=1`, `BM_GATEWAY_USE_WEBSOCKET=1`, `BM_ROLE_GATEWAY` |

### 最重要のビルド注意

READMEでは、Arduino-ESP32のプリビルド`libbt.a`が`CONFIG_BLE_MESH_NODE`無効のsdkconfigでビルドされていると説明されている。現在の`-DCONFIG_BLE_MESH_NODE=1`はヘッダ側の構造体を見せるための設定であり、実機のProvisioningやNode動作が成立する保証ではない。実機確認で最初に詰まった場合は、アプリケーションコードだけでなく、Arduino/ESP-IDFのBluetooth Mesh Nodeビルド構成を疑う。

## 4. ハードウェア設定

共通設定は`firmware/shared/balloon_common/include/bm_config.h`にある。

| 機能 | 現在の値 | 変更箇所 |
| --- | --- | --- |
| LED R | GPIO 3 | `BM_LED_R_GPIO` |
| LED G | GPIO 4 | `BM_LED_G_GPIO` |
| LED B | GPIO 5 | `BM_LED_B_GPIO` |
| LED PWM | 5kHz / 8bit | `BM_LED_PWM_FREQ_HZ`, `BM_LED_PWM_RESOLUTION` |
| GPS UART | UART1 | `BM_GPS_UART_PORT` |
| GPS RX | GPIO 7 | `BM_GPS_RX_GPIO` |
| GPS TX | GPIO 6 | `BM_GPS_TX_GPIO` |
| Anchor UDP | port 3232 | `BM_ANCHOR_UDP_PORT` |
| Anchor AP | `BM-ANCHOR-<id>` / channel 6 | `BM_ANCHOR_SSID_PREFIX`, `BM_ANCHOR_WIFI_CHANNEL` |

### LEDピンの理解

`balloon_led_output.c`はLEDCのChannel 0/1/2をR/G/B GPIOへ割り当て、RGB値をそのままdutyへ変換する。したがって、現在のコードは「R/G/BそれぞれにPWM制御線を持つLED回路」を前提にしている。

- ピン変更は`bm_config.h`を編集してFirmwareを再ビルド・再書き込みする
- Mesh命令にピン番号は含めず、RGB値だけを送る
- 共通アノードLEDでは明るさの論理反転が必要になる可能性がある
- WS2812等の1線式アドレサブルLEDは、ピン変更だけでは対応できない
- GPIO 3/4/5を変更する場合、GPS、USB/JTAG、ブートストラップ、基板固有機能との競合を確認する
- GPIOは6WのLED電力を直接供給する端子ではない。実機回路では電流制限、トランジスタ/MOSFET、電源系を別途確認する

## 5. バルーンの起動順序

`firmware/balloon/src/balloon_main.cpp`の`setup()`は次の順で初期化する。

1. Serial 115200
2. NVS初期化。空きページやバージョン不一致時はNVSを消去して再初期化
3. `bm_clock_init()`
4. `bm_led_output_init()`
5. `bm_led_controller_init()`。キューをNVSから復元し、LEDタスクを作成
6. `bm_neighbor_link_init()`。近隣PROBE応答タスクを作成
7. `bm_balloon_mesh_init()`。Mesh Nodeを初期化、未ProvisionedならProvisioningを有効化
8. `bm_positioning_start()`。測位タスクを作成

`loop()`は1秒ごとに回り、30秒ごとにMeshアドレス、Provisioning状態、時刻同期状態、キュー件数、現在RGBをログに出す。

## 6. LED命令の処理経路

```text
Mesh Vendor message
  ↓ balloon_mesh.c の custom_model_cb
Opcodeとpayloadを取得
  ↓ balloon_led_controller_handle_opcode
payloadをdecode
  ↓ balloon_led_queue.c
時刻・cutoff・tombstone・容量を判定
  ↓
未来予約はキュー、即時命令はLED出力
  ↓ led_task
同期済みの現在tickに達した予約を取り出す
  ↓ balloon_led_output_set
LEDC PWMでR/G/Bを更新
```

### Protocol Bの暫定Opcode

Vendor Opcodeは3B、パラメータは最大8B。実装ではCompany ID `0x02E5`とOpcode `0x01`〜`0x0A`を使うが、正式割当ではない。

| Opcode | payload | 処理 |
| --- | ---: | --- |
| `LED_SET` | 8B | execute_tick 5B + RGB 3Bを予約 |
| `LED_CANCEL` | 5B | execute_tickを取消。tombstoneへ追加 |
| `LED_RESET_ALL` | 5B | cutoff以前を削除し、遅延到着も拒否 |
| `LED_SET_NOW` | 8B | issued_tickが新しい場合だけ即時変更 |
| `LED_RESET_AND_SET` | 8B | cutoff処理後、即時RGB変更 |
| `QUEUE_STATUS` | 3B | near full / recoveredと件数 |
| `FTM_REPORT` | 8B | anchor_id、距離、timestamp、batch_id |
| `NEIGHBOR_REQUEST` | 0B | 周辺ノードへPROBE要求。TTL 0 |
| `NEIGHBOR_PROBE` | 0B | RSSI測定用。TTL 0 |
| `NEIGHBOR_REPORT` | 8B | 2件/パケットの近隣報告。暫定値 |

LED payloadの5B tickは2025-01-01 UTC起点、10ms単位、little-endian。DSTが対象を決めるため、LED payloadにバルーンIDは含めない。

## 7. LEDキューの動作

共有実装は`balloon_led_queue.c`にある。

- 最大512件
- 1予約は5B tick + RGB 3B
- tick順に保持し、同じtickは後着RGBで更新
- 同期済みで過去の`LED_SET`を受信したら拒否
- 未同期中は予約を保持し、初回同期時に過去分を破棄
- 満杯時は最も遠い未来の予約を追い出せる場合だけ新規予約を採用
- `cutoff_tick`以下は削除し、以降の遅延到着も拒否
- cutoffは単調増加。等しい・古いRESETは無視
- `LED_CANCEL`は64件のtombstoneリングへ記録する暫定実装
- `LED_SET_NOW`は`issued_tick`の新旧だけを比較し、未来予約は消さない
- `LED_RESET_AND_SET`のcutoffと`LED_SET_NOW`のissued_tickは意味が違うため、共通の順序比較をしない
- NVSへキュー、cutoff、現在色、即時命令履歴などをスナップショット保存する

LEDタスクは約10ms周期で動き、同期済みの場合にdue予約を取り出す。保存はdirty状態になってから約2秒のdebounceを置く。

## 8. 時刻同期

`balloon_clock.c`は、単調時計と基準局から受けたUTC時刻の対応を次の2つで保持する。

- `base_utc_ms`
- `base_mono_us`

未同期時は`bm_clock_now_ms()`が0を返し、LED予約の実行は保留される。`bm_clock_apply_anchor_time()`で基準局時刻を受けると、時計を即時補正する。

- 初回同期: 現在より過去の予約を破棄し、未来だけ残す
- 再同期で時計が前へ大きく進む: 通過した予約を実行せず破棄
- 再同期で時計が後ろへ戻る場合: 実行済み予約を再実行しないための履歴を維持する

現在の大きな前方ジャンプ判定は`BM_LED_FORWARD_JUMP_THRESHOLD_TICKS = 100`、つまり1秒である。

## 9. Protocol Aと測位サイクル

### 基準局とのローカル通信

FTM測距とは別に、バルーンは基準局のSoftAPへ接続し、UDP 3232で座標・時刻を取得する。共有バイナリ形式は次のとおり。

| メッセージ | サイズ | 内容 |
| --- | ---: | --- |
| Request | 16B | magic、version、8B共有token |
| Response | 40B | magic、version、anchor_id、flags、UTC ms、緯度経度、高度、精度、token、CRC16 |

基準局はGNSSのNMEAを読み、SoftAPを起動してFTM Responderになる。バルーンは基準局ごとにWi-Fi接続、UDP取得、FTM Initiatorを順番に行う。

実装上、バルーン側のResponse parseはCRC、magic、versionを確認するが、レスポンス内の8B tokenを期待値と再照合するAPIにはなっていない。CRC16は改ざん検出用であって秘密認証ではないため、Protocol Aを本番の認証境界とみなさない。

### バルーン側の順序

1. 基準局情報を取得
2. 有効なGPS時刻なら内部時計を補正
3. FTMを開始し、成功判定と距離を得る
4. FTM成功局数を数える
5. 成功局数が3以上なら近隣探索を省略
6. 2以下ならREQUEST → PROBE収集20秒 → REPORT
7. batch_idを1増やす
8. 初回のみ5秒後、それ以降は180秒 + 0〜30秒後に次周期

現在のFTM実装は、FTM 16フレーム、距離0超〜200000cmを有効範囲とし、報告の`distance_cm`はuint16に収めるため65535cmで飽和する。timestampは同期済みならLED tick40の下位32bit、未同期なら`0xFFFFFFFF`である。これは仕様上の正式決定ではなく、リポジトリの暫定実装である。

## 10. 条件付き近隣探索

要求元は`NEIGHBOR_REQUEST`をTTL 0で送る。REQUESTを直接受信したノードは、20秒窓内でランダム間隔を取りながらPROBEを3回送る。

要求元はMesh受信コンテキストから、次を使う。

- PROBEのMesh送信元アドレス
- 直接受信RSSI
- TTL 0であること

同一アドレスについて最大8サンプルを保持し、中央値を採用する。結果はRSSIが強い順に最大10台、実装上は2件/8Bパケットで通常TTLのREPORTを送る。

重要: Relay経由のパケットのRSSIを、元のバルーンとの直接距離として使わない。`ttl != 0`のPROBEは収集対象にしない。

## 11. Mesh設定

バルーンとGatewayはESP-IDF Bluetooth Mesh APIを使う。

- Relay enabled
- Relay retransmit: `ESP_BLE_MESH_TRANSMIT(2, 20)`
- Network transmit: `ESP_BLE_MESH_TRANSMIT(2, 20)`
- Default TTL: 7
- GATT Proxy enabled
- Friend not supported
- Provisioning bearers: PB-ADV + PB-GATT

バルーンはLED全体Group、近隣PROBE/REPORT、各Zone Groupを購読する。GatewayはFTM_REPORT、NEIGHBOR_REPORT、QUEUE_STATUSのTelemetry Groupを購読する。

現在の`BM_NET_IDX=0`、`BM_APP_IDX=0`、Company ID、Model ID、Group Addressはプロトタイプ設定である。量産時のProvisioning・鍵配布・ノードごとのUUID・Relay/LPN設計は別途確定する。

## 12. Gateway Firmware

GatewayはMesh受信イベントを`bm_gateway_event_t`へ詰め、長さ32のFreeRTOS Queueへ置く。イベントには次が入る。

- `src`
- `dst`
- `opcode`
- payload最大8B
- RSSI
- TTL
- Gateway内の受信時刻

WebSocketモードでは、`BM_SERVER_URL`から`/ws/gateway`を組み立てる。

### 上り

```json
{"type":"hello","gatewayId":"gw-01","firmware":"0.1.0"}
```

```json
{"type":"mesh","src":4097,"dst":49152,"opcode":12582913,"payload":"...","rssi":-62,"ttl":7}
```

### 下り

```json
{"type":"mesh","dst":4097,"opcode":12582913,"payload":"...","ttl":7}
```

WebSocketは15秒ping、30秒pingpong timeout、自動再接続。HTTPモードでは、イベントを`POST /api/gateway/{id}/events`へ送り、`GET /api/gateway/{id}/commands?waitMs=10000`で命令を取得する。

### Gatewayで最初に確認する点

- `BM_GATEWAY_ID`は現在helloの自己申告であり、認証ではない
- `BM_SERVER_URL`が`https://`ならWSS、`http://`ならWSになる
- `BM_TLS_CA_CERT`がない場合、証明書ピン留めなしの警告経路になる
- `skip_cert_common_name_check = true`が現状設定されている
- 本番ではCA検証を必須化し、Gatewayの個別認証を追加する
- Mesh受信Queueは32件で、送信側WebSocket Queueとは別物である

## 13. 仕様と実装の差分

| 項目 | 引継ぎ仕様 | 現在の実装 | 扱い |
| --- | --- | --- | --- |
| Company ID / Opcode | 数値未確定 | `0x02E5` / `0x01`〜`0x0A` | 暫定 |
| FTM timestamp | 起点・単位未確定、欠時刻`0xFFFFFFFF` | LED tick40下位32bit | 暫定 |
| NEIGHBOR_REPORT | 1件/2件未確定 | 2件/パケット | 暫定 |
| LED_CANCEL tombstone | 保持方法未確定 | 64件リング | 暫定 |
| Gateway認証 | 必要性・方式未確定 | hello自己申告 | 未完了 |
| Gateway TLS | 本番検証が必要 | CAなしで検証なしの経路あり | 未完了 |
| ACK / 再送 | Protocol C詳細未確定 | Mesh/サーバ間で未実装 | 未完了 |
| Mesh Node build | 実機SDK検証が必要 | Arduino prebuiltの制約あり | 未確認 |
| LEDピン | ハードウェア依存 | GPIO 3/4/5 | 設定値 |

実装変更の前に、どの行が「仕様差分」なのか「単なる実装バグ」なのかを分ける。未確定事項を勝手に確定しない。

## 14. 明日の最初の実機チェックリスト

### ビルド前

- [ ] 対象基板がESP32-C3 DevKitM-1設定と一致しているか
- [ ] RGB LEDが3線PWM型か、WS2812型ではないか
- [ ] R/G/Bの実配線と`BM_LED_*_GPIO`が一致しているか
- [ ] 共通アノード/カソードと電流制限回路を確認
- [ ] GPS UART RX/TXが6/7設定と一致しているか
- [ ] Gateway/Anchor/Balloonで役割を間違えていないか

### ビルド・書き込み

- [ ] `cd firmware/balloon && pio run`
- [ ] `pio run -t upload`
- [ ] 115200でシリアルモニタを開く
- [ ] NVS初期化エラーがないか
- [ ] LED初期化で再起動していないか
- [ ] Mesh Node初期化・Provisioning状態を確認

### 機能確認

- [ ] `bm_led_output_set()`でRGB各色が正しい色に対応するか
- [ ] `LED_SET_NOW`で即時点灯するか
- [ ] 未同期中に`LED_SET`が保留されるか
- [ ] 時刻同期後に過去予約が破棄されるか
- [ ] 未来予約が指定tickに実行されるか
- [ ] RESETがcutoff以前の予約を削除するか
- [ ] 512件満杯時に遠い未来から追い出されるか
- [ ] FTM成功数3以上で近隣探索が省略されるか
- [ ] FTM成功数2以下でREQUEST/PROBE/REPORTが動くか
- [ ] GatewayのMeshイベントがサーバへ届くか

## 15. セキュリティ・実機での注意

- `BM_ANCHOR_WIFI_PASSWORD`、`BM_GATEWAY_WIFI_PASSWORD`、`BM_ANCHOR_TOKEN_BYTES`はソースのコンパイル時設定で、現状は全機器で共有され得る
- 基準局Responseのtoken再照合、nonce、暗号学的な認証は未実装
- `BM_PROV_UUID`は共通定義であり、量産時のノード識別としてそのまま使わない
- Gatewayのhelloの`gatewayId`は認証情報ではない
- GatewayのWSSはCA未設定時に証明書検証なしの経路があり、`skip_cert_common_name_check`も有効
- デバッグ用の既定SSID・パスワード・HTTP URLを本番へ持ち込まない
- MeshのNetwork Key、Application Key、Device Key、Provisioning手順は実機で確定する

## 16. AIへの質問対応テンプレート

質問に答えるときは、最初に結論、その後に根拠ファイル、最後に未確認点を示す。

### 「LEDのピン番号はどこか」

`firmware/shared/balloon_common/include/bm_config.h`の`BM_LED_R_GPIO`、`BM_LED_G_GPIO`、`BM_LED_B_GPIO`。現在は3/4/5。変更後はバルーンFirmwareを再ビルド・再書き込みする。Mesh payloadにピン番号は入らない。

### 「LED_SETはどこで実行されるか」

`balloon_mesh.c`のMesh callbackがpayloadを受け、`balloon_led_controller.c`がdecodeして`balloon_led_queue.c`へ渡す。未来ならキューに入り、`led_task`が現在tickと比較して`balloon_led_output_set()`を呼ぶ。

### 「時刻未同期ならどうなるか」

LED_SETは保持されるが実行されない。初回同期時に過去分を破棄し、未来分だけを残す。SET_NOWとRESET_AND_SETは時刻比較が可能な範囲で即時処理する。

### 「FTMとUDPは同じか」

別処理。FTMは距離測定、UDPは基準局のGNSS座標とUTC時刻の取得。バルーンは基準局へWi-Fi接続してUDPを行い、その後FTMを開始する。

### 「Gatewayは測位計算するか」

しない。GatewayはMeshのSRC/DST、Opcode、payload、RSSI、TTLをサーバへ透明転送する。FTMの10秒/30秒集約と位置計算はサーバ側。

### 「なぜGatewayを2台置くのか」

同じMesh鍵でも無線到達範囲が分断され得るため。各Gatewayが自分の到達島を担当し、サーバが報告を統合する。下り命令は全Gatewayへ複製する。

### 「なぜOpcodeやtimestampを変更してはいけないか」

現在の値は暫定だが、バルーン、Gateway、サーバのcodecが同じ値を参照している。変更する場合は共有codec、Meshモデル、サーバ、テストを同時に更新し、未確定事項として記録する。

## 17. 公式資料

- [Espressif ESP32-C3 FTM guide](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-guides/security-and-roaming.html)
- [Espressif LEDC peripheral API](https://docs.espressif.com/projects/esp-idf/en/stable/esp32c3/api-reference/peripherals/ledc.html)
- [PlatformIO Espressif32 platform](https://docs.platformio.org/en/latest/platforms/espressif32.html)
- [Bluetooth Mesh overview](https://www.bluetooth.com/learn-about-bluetooth/feature-enhancements/mesh/)
- [BalloonMesh source repository](https://github.com/actbit/BalloonMesh)
