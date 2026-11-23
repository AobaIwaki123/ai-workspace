# 08: シンプルLEDテストの引き継ぎ記録

更新日: 2026-11-11
目的: 別セッションで、Meshや仕様推測を混ぜずにLED未点灯の原因を事実ベースで切り分ける

## 1. このノートの使い方

別セッションでは、まずこのノートの「確認済み」「未確認」「仮説」を分けて読む。未確認の項目を原因として扱わず、次の試験では一度に一つの変数だけを変更する。

今回の試験は、BalloonMesh本体、Bluetooth Mesh、Provisioning、Vendor message、LEDキューを使わない。目的は、XIAO ESP32-C3のGPIO2/D0とGPIO3/D1から、実際にLED回路へ出力が届くかを確認することである。

## 2. 現在の対象基板

| 項目 | 確認値 |
| --- | --- |
| 基板 | Seeed Studio XIAO ESP32-C3 |
| チップ | ESP32-C3 revision v0.4 |
| 使用USBポート | `/dev/cu.usbmodem3101` |
| 書き込み時に表示されたMAC | `44:B1:76:5F:32:14` |
| XIAO D0 | GPIO2 |
| XIAO D1 | GPIO3 |
| XIAO D2 | GPIO4 |

MACやUSBポートは識別用の観測値であり、Mesh Unicast Addressとは別の情報である。

## 3. 現在書き込まれているコード

一時プロジェクトの場所は次のとおり。

```text
/private/tmp/xiao-led-brute
```

このプロジェクトの`platformio.ini`は、BalloonMeshと検証条件を揃えるため次を使っている。

```ini
[env:seeed_xiao_esp32c3]
platform = espressif32@6.9.0
board = seeed_xiao_esp32c3
framework = arduino
monitor_speed = 115200
build_flags =
    -D ARDUINO_USB_CDC_ON_BOOT=1
    -D ARDUINO_USB_MODE=1
```

直近の`src/main.cpp`は、以前動作したコードと同じD0/D1/D2、5kHz、8bit、LEDCチャンネル構成を使い、Active HighとActive Lowの両方でRGB各色を5秒ずつ出すテストである。

```cpp
#include <Arduino.h>

const int RED_PIN = D0;
const int GREEN_PIN = D1;
const int BLUE_PIN = D2;
const int PWM_FREQ = 5000;
const int PWM_RES = 8;
const int RED_CHANNEL = 0;
const int GREEN_CHANNEL = 1;
const int BLUE_CHANNEL = 2;

void write_channel(int channel, int value, bool active_low) {
  ledcWrite(channel, active_low ? 255 - value : value);
}

void set_rgb(int red, int green, int blue, bool active_low) {
  write_channel(RED_CHANNEL, red, active_low);
  write_channel(GREEN_CHANNEL, green, active_low);
  write_channel(BLUE_CHANNEL, blue, active_low);
}

void setup() {
  Serial.begin(115200);
  ledcSetup(RED_CHANNEL, PWM_FREQ, PWM_RES);
  ledcAttachPin(RED_PIN, RED_CHANNEL);
  ledcSetup(GREEN_CHANNEL, PWM_FREQ, PWM_RES);
  ledcAttachPin(GREEN_PIN, GREEN_CHANNEL);
  ledcSetup(BLUE_CHANNEL, PWM_FREQ, PWM_RES);
  ledcAttachPin(BLUE_PIN, BLUE_CHANNEL);
  Serial.println("XIAO ESP32-C3 minimal RGB LED test");
}

void loop() {
  set_rgb(255, 255, 255, false); delay(5000);
  set_rgb(255, 0, 0, false); delay(5000);
  set_rgb(0, 255, 0, false); delay(5000);
  set_rgb(0, 0, 255, false); delay(5000);
  set_rgb(255, 255, 255, true); delay(5000);
  set_rgb(255, 0, 0, true); delay(5000);
  set_rgb(0, 255, 0, true); delay(5000);
  set_rgb(0, 0, 255, true); delay(5000);
}
```

現在の基板は、再起動または別Firmwareの書き込みまで、このRGBテストを繰り返す。

## 4. 実行済み試験と事実

### 4.1 以前の`pio_test`

`/Users/aobaiwaki/pio_test/src/main.cpp`では、D0/D1を5kHz・8bit PWMで使い、Duty上限25、`sin()`による変化を行っていた。ビルド・書き込みは成功したが、`Serial.begin()`がなく、独自の実行ログは出なかった。

### 4.2 固定Duty 100

一時プロジェクトでGPIO2/3へ固定Duty 100を設定した。

- ビルド成功
- 書き込み成功
- Serialログで`fixed duty 100`を確認
- ユーザー観測ではLEDは点灯しなかった

### 4.3 固定Duty 255

明るさ不足を切り分けるため、Dutyを255へ変更した。

```bash
cd /private/tmp/xiao-led-brute
pio run -t upload --upload-port /dev/cu.usbmodem3101
```

書き込みは成功し、シリアル監視で次を確認した。

```text
ESP-ROM:esp32c3-api1-20210207
rst:0x15 (USB_UART_CHIP_RESET),boot:0x8 (SPI_FAST_FLASH_BOOT)
fixed duty 255
```

ユーザー観測では、LED交換後も点灯しなかった。

### 4.4 静的GPIOの総当たり試験

LEDCとPWMを避けるため、次のGPIOを1本ずつHigh/Lowへ設定し、各状態を2秒保持した。

```text
GPIO2, GPIO3, GPIO4, GPIO5, GPIO6, GPIO7, GPIO10, GPIO20, GPIO21
```

GPIO8/9はブート用Strappingに関係するため、この試験では対象外にした。

シリアルログ上では、全候補を一巡して`LED probe cycle complete; repeating`まで進むことを確認した。物理的に点灯したピンは確認できていない。

### 4.5 変更していないもの

今回の固定PWMテストのために変更・書き込みしていないもの:

- `/Users/aobaiwaki/pio_test/src/main.cpp`
- BalloonMeshのリポジトリ内ソース
- BalloonMeshのMesh設定

現在の基板は一時プロジェクトのFirmwareで動作している。

### 4.6 D0/D1/D2 RGB構成の比較試験

以前に別のLEDで動作したコードを参考に、D0/D1/D2の3チャンネルを使う最小RGBテストへ切り替えた。BLE、GATT、Mesh、LEDキューは含めていない。

書き込みは成功し、シリアルログで次を確認した。

```text
XIAO ESP32-C3 minimal RGB LED test
RGB test: white R=255 G=255 B=255 active_high for 5s
RGB test: red R=255 G=0 B=0 active_high for 5s
RGB test: green R=0 G=255 B=0 active_high for 5s
RGB test: blue R=0 G=0 B=255 active_high for 5s
```

その後、Active Low側の白・赤・緑・青も実行する。現時点では、これらの色を物理的に目視できたかは未確認である。

### 4.7 極性反転による解決

LED制御の極性を反転したところ、LEDの点灯を確認した。

この結果から、今回の未点灯の直接原因は、LED回路が要求する制御極性とFirmware側の出力論理が一致していなかったことと判断する。PWM周波数、Duty値、Arduino core 2.xのLEDC APIを主因とする根拠はない。

## 5. 事実と仮説の分離

### 確認済みの事実

- PlatformIOは`seeed_xiao_esp32c3`向けにビルドできる。
- `ledcSetup`、`ledcAttachPin`、`ledcWrite`を含むコードは現在の環境でコンパイルできる。
- ESP32-C3へ書き込みでき、Hash検証も成功している。
- 起動後に`fixed duty 100`および`fixed duty 255`をSerialへ出力している。
- 静的High/Low試験のプログラムも起動し、全候補GPIOを試験した。
- D0/D1/D2の3チャンネルRGBテストもコンパイル・書き込み・起動でき、Active Highの色フェーズをSerialで確認した。
- 極性反転前はユーザー観測で点灯していなかったが、極性反転後にLED点灯を確認した。

### 補足的に未測定・未確定な事実

- GPIO2/3端子の実電圧
- GPIO2/3からLEDまたはMOSFETゲートまでの導通
- LED側の電源電圧と電流
- LEDの型番・内部回路・共通アノード/カソードの詳細
- MOSFETやトランジスタの有無とActive High/Low
- 実際の配線がD0/D1へ接続されているか
- LEDが外付けLEDか、基板上の別LEDか
- 接続先がPWMではなくWS2812等の1線式LEDではないか
- ユーザーは現時点でテスターを持っていない

### 解決前の仮説

以下は候補であって、原因確定ではない。

1. 実配線がGPIO2/3ではない
2. LED回路の電源・GND・電流経路が成立していない
3. LEDまたはドライバの極性・論理が想定と違う
4. LEDの制御方式が単純なGPIO/PWMではない
5. GPIO端子への出力は出ているが、LEDまで届いていない

「Arduino coreのLEDC APIが原因」という仮説は、コンパイルと起動ログの時点では未確定だったが、極性反転で点灯したため今回の主因ではないと判断した。

### 最終判定

極性反転によって点灯したため、今回のLED未点灯の原因切り分けは完了した。GPIO電圧やLED電流の測定は未実施だが、今回の原因確定には不要だった。

## 6. 再発時の検証順序

### Step 1: 既知の小型LEDで経路を作る

テスターがない場合は、まず高出力LEDや不明なLED回路を外し、動作確認済みの小型LEDと抵抗で最小回路を作る。電源を切った状態で、次のように接続する。

```text
D0/GPIO2 ─ 抵抗(例: 220Ω〜1kΩ) ─ LEDアノード
GND      ─────────────────────── LEDカソード
```

現在のRGBテストではActive Highの白フェーズがあるため、この接続ならそのフェーズで点灯するはずである。抵抗なしでLEDをGPIOへ接続しない。6W級LEDやMOSFET回路をこの最小試験へ直接流用しない。

### Step 2: GPIO出力を測る

LEDを外した状態または安全な状態で、GPIO2、GPIO3とGNDの間をテスターで測る。

- `digitalWrite(HIGH)`で約3.3Vになるか
- `digitalWrite(LOW)`で約0Vになるか

PWMの平均電圧ではなく、まず静的GPIOで測る。

### Step 3: LED電源を測る

LEDの電源端子、GND、抵抗後、MOSFETのゲート/ドレインまたはLED端子を回路図に沿って測る。GPIOの電圧が正常でもLED側の電源がなければ点灯しない。

### Step 4: 極性を一つずつ確認する

LED回路が共通アノードなら制御線をLowにしたときに点灯する場合がある。共通カソードならHigh側が点灯条件になる場合がある。MOSFETを使う場合は、ゲート入力とLED電流の向きを別々に確認する。

### Step 5: 配線と制御方式を確定する

LEDの型番または写真、配線図、抵抗値、電源電圧を記録する。WS2812等の1線式LEDなら、LEDCでGPIOをHigh/Lowにしても正しいデータ列にならない。

### Step 6: 物理LEDが確認できてからBalloonMeshへ戻す

単純GPIO/PWMで発光を確認した後、BalloonMeshの`bm_led_output.c`へ戻る。Vendor messageやMesh Queueは、その後に発光経路と結び付ける。

## 7. 完了時点の引き継ぎ

シンプルな固定PWM、静的GPIO、D0/D1/D2のRGB試験は起動・完走し、最終的に制御極性を反転することでLED点灯を確認した。今回のLED未点灯問題は解決済みである。

再発時は、MeshやArduino coreの推測から始めず、現在のLED回路の極性とFirmware側の出力論理を比較する。

## 参考文献

- [Seeed Studio XIAO ESP32C3 Pin Map](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
- [Espressif ESP32-C3 LEDC peripheral documentation](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/ledc.html)
- [Arduino-ESP32 2.xから3.0への移行ガイド](https://docs.espressif.com/projects/arduino-esp32/en/latest/migration_guides/2.x_to_3.0.html)
