# 06: PlatformIO、ESP-IDF、Arduino-ESP32、LEDC APIのバージョン整理

更新日: 2026-11-11

## 1. 結論

「IDFのバージョンが3系になり、PWM APIが変わった」という懸念は、論点としては妥当だが、現在のログとパッケージ実体には誤解が混ざっている。

今回の環境で実際に動いているESP-IDFは3.xではなく4.4.7である。`3.40407.240606`や`3.20017.241212`はPlatformIOのパッケージ番号であり、その数字の先頭だけをESP-IDFやArduinoコアのメジャーバージョンとして読んではいけない。

## 2. 今回確認したバージョン

| 対象 | 表示 | 実体・意味 |
| --- | --- | --- |
| BalloonMesh Platform | `espressif32@6.9.0` | BalloonMeshが固定しているPlatformIO Platform |
| BalloonMesh ESP-IDF | `framework-espidf @ 3.40407.240606 (4.4.7)` | 実際のESP-IDFは4.4.7 |
| BalloonMesh runtime | `ESP-IDF: 4.4.7` | 実機ログで確認済み |
| BalloonMesh Arduino package | `framework-arduinoespressif32 @ 3.20017...` | パッケージ番号。ローカル`core_version.h`ではArduino-ESP32 2.0.17 |
| `pio_test` Platform | `espressif32 @ 7.1.3` | `platform = espressif32`が未固定なため解決された現行値 |
| `pio_test` Arduino package | `framework-arduinoespressif32 @ 4.20017...` | パッケージ番号。ローカル`core_version.h`ではArduino-ESP32 2.0.17 |

つまり、今回の`pio_test`が古いLEDC APIでビルドできたのは、実際にArduino-ESP32 2.0.17系のヘッダと実装が使われていたためである。ビルド・書き込み成功は確認済みである。

## 3. `pio_test`で使っているAPI

現在の`/Users/aobaiwaki/pio_test/src/main.cpp`は、Arduino-ESP32 2.x系の形式を使っている。

```cpp
ledcSetup(channel, frequency, resolution);
ledcAttachPin(pin, channel);
ledcWrite(channel, duty);
```

Arduino-ESP32 3.xではLEDC APIが変更され、`ledcSetup`と`ledcAttachPin`を統合した`ledcAttach(pin, frequency, resolution)`を使い、Duty更新はピンを引数にする形式へ変わった。

```cpp
ledcAttach(pin, frequency, resolution);
ledcWrite(pin, duty);
```

したがって、将来PlatformIOの依存関係がArduino-ESP32 3.xへ更新されると、現在の`pio_test`はコンパイルエラーになる可能性がある。今回の現在環境では問題が起きていないが、依存関係を固定していない点は再現性上の課題である。

## 4. BalloonMesh本体との違い

BalloonMeshの`firmware/shared/balloon_common/src/bm_led_output.c`は、Arduinoの`ledcSetup`等ではなく、ESP-IDFのLEDC C APIを直接利用する。

そのため、今回のArduino-ESP32 LEDC wrapper API変更は、`pio_test`には直接影響するが、BalloonMesh本体には同じ形では影響しない。ただし、ESP-IDF 4.xから5.xへ移行する場合は、LEDCドライバAPI、BLE Mesh、Wi-Fi/Bluetooth共存設定を別途まとめて監査する必要がある。

## 5. 推奨する扱い

### 今日のLED切り分け

今すぐ新APIへ移行しなくてもよい。現在の`pio_test`は現環境でビルド・書き込みできているため、LED配線の切り分けを先に進められる。

### 再現性の確保

`pio_test/platformio.ini`のPlatformをBalloonMeshと合わせる。

```ini
platform = espressif32@6.9.0
```

これにより、`pio_test`だけが別のPlatformで解決される状態を避けられる。まだこの変更は適用していない。

### 将来のAPI移行

検証コードを長期利用する場合は、Arduinoコアのバージョンマクロで旧APIと新APIを分けるか、Arduino-ESP32 3.xへ依存関係を固定して新APIへ移行する。移行後はビルドだけでなく、GPIOへの出力、Duty、極性を実機で再確認する。

## 参考文献

- [Arduino-ESP32 2.xから3.0への移行ガイド](https://docs.espressif.com/projects/arduino-esp32/en/latest/migration_guides/2.x_to_3.0.html)
- [Arduino-ESP32 LEDC API](https://github.com/espressif/arduino-esp32/blob/master/docs/en/api/ledc.rst)
- [ESP-IDF v4.4 LEDC API](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/ledc.html)
