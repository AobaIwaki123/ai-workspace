# 05: XIAO ESP32-C3のLED配線とPWM切り分け

更新日: 2026-11-11
対象: Seeed Studio XIAO ESP32-C3、BalloonMesh LED出力、`pio_test`

## 1. 基板とGPIO

使用基板はSeeed Studio XIAO ESP32-C3である。公式ピンマップでは次の対応になる。

| XIAO端子 | ESP32-C3 GPIO |
| --- | ---: |
| D0 | GPIO2 |
| D1 | GPIO3 |
| D2 | GPIO4 |
| D3 | GPIO5 |

BalloonMeshの現在のmainで確認した`bm_config.h`の値は次のとおり。

```c
#define BM_LED_R_GPIO 2
#define BM_LED_G_GPIO 3
#define BM_LED_B_GPIO 4
#define BM_LED_PWM_FREQ_HZ 5000
#define BM_LED_PWM_RESOLUTION 8
```

既存の古いキャッチアップ資料にはGPIO 3/4/5と記載されているため、現在のソース値との混同に注意する。今回の実機はXIAOであり、D0/D1/D2をGPIO2/3/4として扱う。

なお、XIAO公式資料ではGPIO2、GPIO8、GPIO9がStrapping Pinと説明されている。GPIO2に接続した外部回路が起動時のレベルを強く引っ張ると、書き込みモードや起動に影響する可能性がある。GPIO2をLED信号に使う場合は、起動直後の回路状態も確認する。

## 2. BalloonMesh本体で試したこと

Meshやキュー処理を切り分けるため、BalloonMeshの起動処理へ一時的に次のような直接出力を入れて書き込んだ。

- 起動時にRGB `255,255,255`を設定
- その後、RGB `0,0,0`を設定
- ログでテストフェーズを確認

どちらの試験でも、実機上のLEDは目視で点灯しなかった。その後、一時プロジェクトでMeshを使わず、GPIO2/3/4を直接Digital出力する試験も行った。

```text
active_high: 消灯 → R → G → B → 全点灯
active_low : 消灯 → R → G → B → 全点灯
```

この試験でも点灯を確認できなかった。したがって、現時点では「Vendor messageが届かないこと」だけをLED未点灯の原因とは考えない。

## 3. `pio_test`で試したコード

`/Users/aobaiwaki/pio_test/src/main.cpp`は、次の設計である。

- `D0`と`D1`の2チャンネルだけを使う
- PWM周波数5kHz
- PWM解像度8bit
- 最大Duty `25`、約1/10の明るさ
- `sin()`で2チャンネルを交互に変化させる
- RGBのD2は使わない
- `Serial.begin()`がないため、シリアルモニタには独自ログを出さない

このプロジェクトはBalloonMeshのMesh経路を使わず、LED/MOSFETの回路だけを確認するためのものとして扱う。今回このコードのビルド・書き込みは成功した。

## 4. PWM周波数について

5kHzは、通常のLEDを人間の目で見るためのPWM周波数として高すぎる値ではない。今回の「点灯しない」現象を、まず周波数5kHzだけで説明する根拠はない。

優先して切り分けるべき点は次である。

1. 実際のLEDがRGB LEDか、2個の単色LEDか、アドレサブルLEDか
2. 共通アノードか共通カソードか
3. MOSFETがActive HighかActive Lowか
4. GPIO、GND、電源の接続先が正しいか
5. LEDに電流制限抵抗があるか
6. 6W級LEDの電力をGPIOから直接流していないか
7. `pio_test`のD0/D1と実際の配線が一致しているか
8. GPIO2のStrapping条件を外部回路が壊していないか

ESP32-C3のGPIOはLEDの電力供給端子ではない。高出力LEDを使う場合は、別電源、電流制限、トランジスタまたはMOSFET、共通GNDを用意し、GPIOは制御信号だけにする。

## 5. 補足的に未確定なこと

- LEDの型番と内部回路
- LEDが基板上LEDか外付けLEDか
- LEDの極性とMOSFETの論理の詳細（極性反転での点灯は確認済み）
- 実際に光らせたい線がD0/D1/D2のどれか
- LED電源の電圧・電流
- `pio_test`のPWM出力がオシロスコープまたはロジックアナライザで確認できるか

PWMを止め、GPIO2、3、4、5、6、7、10、20、21を1本ずつHigh/Lowへ固定する一時テストも実施した。各状態を2秒保持し、シリアルログ上では全候補の試験サイクル完了を確認したが、ユーザーから点灯報告はなかった。

その後、LEDCの影響を切り分けるため、Meshを使わない固定PWMテストへ戻した。GPIO2/D0とGPIO3/D1に5kHz・8bit・Duty 100を出力しても点灯せず、Duty 255へ上げても点灯しなかった。現在の詳細な試験記録は[08_simple_led_test_handoff.md](08_simple_led_test_handoff.md)にまとめる。

## 6. 最終結果

LED制御の極性を反転したところ、LEDの点灯を確認した。

今回の未点灯の直接原因は、LED回路の要求する極性とFirmware側の出力論理の不一致だった。5kHzのPWM周波数、Duty値、Arduino core 2.xのLEDC APIを主因とする根拠はなく、LED単体の原因切り分けは完了とする。

GPIO電圧、LED電流、MOSFETの詳細な電気特性は未測定だが、今回の解決には影響しない補足情報として扱う。

## 参考文献

- [Seeed Studio XIAO ESP32C3 Pin Map](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
- [Seeed Studio XIAO ESP32C3 IO allocation](https://wiki.seeedstudio.com/exp32c3_d9_d6_d8/)
- [Espressif ESP32-C3 LEDC peripheral documentation](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/peripherals/ledc.html)
