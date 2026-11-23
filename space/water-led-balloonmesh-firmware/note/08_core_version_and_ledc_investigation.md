# 08: Arduino core 2.x、LEDC API、書き込み元差分の暫定切り分け

更新日: 2026-11-11  
状態: 暫定整理。後続のシンプルLEDテストで極性反転による点灯を確認済み。シンプルな検証コードを使っている背景は、作成時点では未反映だった。

## 1. このノートの位置づけ

実機の焼き込み・消去・リセットを行うセッションとは分離し、このノートでは既存の設定、ソース、ログから原因候補を整理する。

この時点では、実機で現在実行している「シンプルなコード」の目的と前提が十分に共有されていない。そのため、以下は確定結論ではなく、追加情報を受け取る前の暫定レポートとして扱う。

## 2. 確認できている環境差分

### BalloonMeshの書き込み記録に対応するworktree

- PlatformIO Espressif32: `6.9.0`
- Framework: `arduino, espidf`
- Arduino core: `2.0.17`
- ESP-IDF: `4.4.7`
- Board: `esp32-c3-devkitm-1`
- LED GPIO: R/G/B = `2/3/4`
- ESP-IDFのLEDC APIを`bm_led_output.c`から直接利用

### pio_test

- PlatformIO Espressif32: 未固定。記録上は`7.1.3`
- Arduino core: `2.0.17`
- Framework: `arduino`
- Board: `seeed_xiao_esp32c3`
- `ledcSetup`、`ledcAttachPin`、`ledcWrite(channel, duty)`を利用

### 既存mainとの差分

`/Users/aobaiwaki/BalloonMesh/firmware`のmain側は、確認した時点で次の差分を持っていた。

- Frameworkが`arduino`
- `BM_LED_R_GPIO/G/B`が`3/4/5`
- `huge_app.csv`を使用

一方、書き込み記録に登場するworktreeは`arduino, espidf`、GPIO `2/3/4`、`partitions.csv`である。したがって、実機へ書き込まれたソース、branch、PlatformIO環境を先に同定しないと、GPIOやAPIの議論を同じFirmwareの話として扱えない。

## 3. Arduino core 2.xに関する暫定評価

Arduino core `2.0.17`は、`pio_test`が使う旧LEDC APIの世代である。`pio_test`がこのAPIでビルド・書き込みできていること自体は、API世代の不整合を示さない。

BalloonMesh本体のLED実装はArduinoのLEDC wrapperではなく、ESP-IDFの次のAPIを使っている。

- `ledc_timer_config`
- `ledc_channel_config`
- `ledc_set_duty`
- `ledc_update_duty`

このため、「Arduino core 2.xだからArduino core 3.x向けLEDC APIと合わない」という説明は、BalloonMesh本体の`bm_led_output.c`には直接適用できない。core 2.xは確認対象ではあるが、現状の第一原因と断定する根拠はない。

なお、PlatformIOのPlatform番号が`6.9.0`と`7.1.3`で異なるため、実際のpackage、toolchain、board variantまで比較しなければ完全な同一条件とは言えない。

## 4. Vendor messageログから言えること

Protocol定義では、Opcode `0x04`は`LED_SET_NOW`である。8バイトpayloadの例:

```text
0100000000191919
```

は、5バイトのissued tick `1`とRGB `25,25,25`として解釈される。

`balloon_led_queue.h`では、`BM_LEDQ_APPLIED`の値が`0`である。`LED_SET_NOW`は予約キューに入れず現在色を更新するため、次のログはコード上は成功かつ自然な状態である。

```text
ledq: opcode=0xc402e5 result=0 queue=0
```

同じsource/buildの実行ログであるなら、少なくとも次を示す可能性が高い。

1. Vendor opcodeがLED controllerまで届いた
2. payload decodeが成功した
3. `LED_SET_NOW`が適用された
4. `bm_led_output_set(25,25,25)`の呼び出しへ進んだ

ただし、このログだけではGPIO端子に電圧が出たこと、MOSFETが動作したこと、LEDが発光したことまでは証明しない。

## 5. 原因候補の優先順位

### P0: 書き込み対象のsource/build同定

mainとworktreeでGPIO、framework、partitionが異なるため、最優先で確認する。書き込み元の絶対パス、commit、branch、PlatformIO環境名、実行コマンドが必要になる。

### P0: MCU GPIOから回路までの実測

直接GPIO/PWM試験でも点灯しないという記録が正しければ、MeshやLEDキューだけでは説明しにくい。GPIO、MOSFETゲート、LED電源、LED両端、GNDを順に測定し、Firmware出力と回路動作を分離する。

### P1: Board定義と実配線の対応

`pio_test`はXIAO用board定義、BalloonMeshはDevKitM-1用board定義である。数値GPIO `2/3/4`とXIAOのD0/D1/D2の対応、実際の配線先を写真または表で固定する。

### P1: Platform/packageの実体比較

表示されるcore versionだけでなく、`framework-arduinoespressif32`、`framework-espidf`、toolchain、board variant、build flagsを比較する。特にArduino core 2.0.17とESP-IDF 4.4.7の組み合わせが、書き込み対象と検証コードで本当に一致しているかを確認する。

### P1: Mesh commandの意味確認

`result=0 queue=0`を失敗と扱わない。Opcode、payload長、RGB値、送信先、ESP32ログを同じ時刻で対応付ける。`LED_SET_NOW`ではqueueが0のままでも正常である。

## 6. 別セッションへの実機調査依頼

次の情報を、可能なら現行状態を変更せずに取得する。書き込みが必要な試験は、別の焼き込みセッションで実施し、source/buildを記録する。

1. 書き込み元の絶対パス、git commit、branch、PlatformIO環境名、実行コマンド
2. `pio pkg list`等で確認した実際のArduino core、ESP-IDF、toolchain、board
3. 起動ログのFirmware version、provisioned状態、Mesh address
4. GPIO `2/3/4`の出力時電圧とアイドル時電圧
5. MOSFETゲート電圧、LED側電源、LED両端電圧、共通GND
6. LED型番、RGB/単色/アドレサブル方式、極性、抵抗、MOSFET型番、実配線
7. `pio_test`で使ったD0/D1/D2と、実際のGPIO配線の対応
8. Opcode、payload、送信時刻、ESP32側`ledq`ログの対応表

Provisioning情報を失わせるFlash消去やNVS消去は、原因切り分けに必要な理由と記録がない限り行わない。

## 参考文献

- [Arduino-ESP32 2.xから3.0への移行ガイド](https://docs.espressif.com/projects/arduino-esp32/en/latest/migration_guides/2.x_to_3.0.html)
- [Arduino-ESP32 LEDC API](https://docs.espressif.com/projects/arduino-esp32/en/latest/api/ledc.html)
- [ESP-IDF v4.4 LEDC API](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/ledc.html)
- [PlatformIO Espressif32 platform](https://docs.platformio.org/en/latest/platforms/espressif32.html)
