# 07: 未解決課題と次の検証順序

更新日: 2026-11-11

## 1. 優先度の高い課題

### P0: LED回路をMeshから切り離して確定する

LEDが点灯しないままMesh経路を調べ続けると、受信失敗、GPIO違い、極性違い、電源不足を同時に疑うことになる。次は次の順序で行う。

1. LEDの型番、回路方式、電源電圧、定格電流を記録する
2. LEDがRGB 3線制御か、単色2チャンネルか、WS2812等の1線式かを確定する
3. GPIO2/3/4をPWMなしで一本ずつ固定する
4. 共通アノード/カソード、MOSFETのActive Low/Highを反転して確認する
5. 必要ならテスターで電源、GND、GPIO電圧を測る
6. GPIO2がBoot Strappingに影響していないことを確認する

ここが確定するまで、Vendor messageの成功を発光で判定しない。

### P0: 検証用Platformを固定する

`pio_test`は`platform = espressif32`で未固定である。現在はPlatform 7.1.3、Arduinoコア実体2.0.17が解決されている。BalloonMesh本体はPlatform 6.9.0であるため、まず検証条件を揃える。

```ini
platform = espressif32@6.9.0
```

その後、`pio run`、書き込み、シリアルログを確認する。依存関係を変えた結果は、変更前後の`pio pkg list`で記録する。

### P1: 実機識別表を作る

3台を同時に扱う前に、一台ずつ次を記録する。

| 項目 | 記録内容 |
| --- | --- |
| 基板ラベル | 物理的なA/B/C |
| USBシリアル | `pio device list`のSER |
| BLE UUID/MAC表示 | nRF MeshのProvision画面 |
| Mesh Address | Provisioning完了後のUnicast Address |
| Firmware Build ID | 起動ログのApp version/ELF hash |
| 物理配置 | 実機の置き場所 |

Nodeを削除して再Provisioningしたら、アドレス表を作り直す。

### P1: Vendor messageを一台のUnicastで再現する

1. Proxyを一台だけ接続する
2. Proxyが現在のNetwork Keyを知っていることを確認する
3. 対象NodeのVendor ModelへAppKeyをbindする
4. `All Nodes`ではなく対象NodeのUnicastを指定する
5. Opcode、Parameters、送信時刻を記録する
6. ESP32のSerialログで受信、decode、queue結果を確認する

この順番で、送信経路、暗号鍵、アドレス、Vendor decode、LED回路を分離する。

## 2. 中優先度の課題

- Group Subscriptionの実アドレスと、コード上のGroup数の意味を確認する
- Groupを増やす前に、既存の共有Groupで3台へ配信できるか試す
- `CONFIG_BLE_MESH_SETTINGS`等の設定を確認し、NVSへProvisioning/configurationが保存されるか確認する
- 再起動、電源断、再書き込み、フラッシュ消去のそれぞれでProvisioning状態がどう変わるかを記録する
- `pio_test`にシリアルログを追加し、PWMフェーズ、ピン、Duty、極性を出力する
- LED単体試験が完了した後にBalloonMesh本体へ戻し、Vendor受信からLED出力までを一つのNodeで確認する

## 3. まだ検証していない範囲

- 4台構成での安定したProvisioning
- Group messageの複数台配信
- RelayのTTLと経路
- Gatewayを介したMesh上り・下り
- GPS/FTMによる測位
- 時刻同期後の予約LED実行
- LED_SET、LED_CANCEL、RESET、SET_NOWの実機発光
- 電源断後のLEDキューとMesh設定の永続化

## 4. 作業方針

- いったんPR作業は止め、fork元の最新mainを基準に実機検証を進める。
- Gateway対応など、依頼されていない機能を先に広げない。
- Group容量や設定値は、理由が分からないまま増やさない。
- 実装変更の前に、どの層で失敗しているかをログまたは単体試験で分ける。
- LEDの点灯結果だけでMesh送信成功を判定せず、ESP32ログを根拠にする。

## 参考文献

- [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh)
- [Nordic Android-nRF-Mesh-Library](https://github.com/NordicSemiconductor/Android-nRF-Mesh-Library)
- [Seeed Studio XIAO ESP32C3 Getting Started](https://wiki.seeedstudio.com/XIAO_ESP32C3_Getting_Started/)
- [Espressif ESP-BLE-MESH Programming Guide v4.4](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-guides/esp-ble-mesh/ble-mesh-index.html)
