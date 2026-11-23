# 03: 実機起動、書き込み、BLE Mesh立ち上げの検証結果

更新日: 2026-11-11  
対象: [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh) のESP32-C3 Firmware

## 1. 今回の検証目的

最初に確認したかったのは、LEDや測位ではなく、次の最小経路である。

1. PlatformIOでFirmwareをビルドできる
2. XIAO ESP32-C3へ書き込める
3. 書き込み後に再起動ループへ入らない
4. BLE Mesh Nodeが初期化される
5. 外部ProvisionerからProvisioningできる

LED、GPS、FTM、Gateway、サーバ連携は、Mesh Nodeの起動とProvisioningが確認できた後に切り分ける方針とした。

## 2. 最初に発生した再起動ループ

初期Firmwareでは、起動直後に次のログが繰り返された。

```text
E (536) BLE_MESH: No Health Test ID provided
E (536) BLE_MESH: Model init failed (err -22)
E (544) wifi:Error! Should enable WiFi modem sleep when both WiFi and Bluetooth are enabled!!!!!!
abort() was called at PC ...
Rebooting...
```

このログから直接確認できる事実は、BLE MeshのModel初期化エラーと、Wi-Fi/Bluetooth共存時の設定警告の後に`abort()`していることである。ログだけでは、複数の初期化エラーのどれが最終的なabort原因かまでは断定できない。

その後、起動経路を修正したFirmwareでは、少なくとも次の段階まで進むようになった。

```text
I (...) balloon: BalloonMesh balloon firmware 0.1.0
I (...) BLE_INIT: Bluetooth MAC: ...
I (...) balloon-mesh: provisioning enabled (err=0)
I (...) balloon-mesh: mesh initialized (provisioned=0)
I (...) balloon: positioning disabled (BLE Mesh bring-up mode)
```

したがって、BLE Mesh立ち上げ確認用ビルドでは、無限リセット状態からProvisioning待ちの状態へ移行できた。

## 3. ビルドと書き込み

BalloonMeshの環境では、次の構成を確認した。

```text
platform = espressif32@6.9.0
framework = arduino, espidf
board = esp32-c3-devkitm-1
framework-espidf = 4.4.7
```

代表的な書き込みコマンドは次のとおり。

```bash
cd /Users/aobaiwaki/BalloonMesh/.worktrees/feature/mesh-runtime-boot-fix/firmware/balloon
pio run -e balloon -t upload --upload-port /dev/cu.usbmodem3101
```

書き込みログでは、以下が確認できた。

- ESP32-C3 revision v0.4を認識
- Flash消去・書き込み後にHash検証成功
- `Hard resetting via RTS pin`
- `SUCCESS`

通常のSerial監視は、RTS/DTRによる意図しないリセットを避けるため、次の形を使った。

```bash
pio device monitor \
  --port /dev/cu.usbmodem3101 \
  --baud 115200 \
  --raw \
  --rts 0 \
  --dtr 0 \
  --no-reconnect
```

## 4. USBポートが消える、または`wait usb download`になる現象

XIAO ESP32-C3では、RESET、BOOT、USB CDC/JTAGの状態によって、macOS上の`/dev/cu.usbmodem*`が一時的に消えたり、別ポートとして再認識されたりする。

次のログはアプリケーションのクラッシュとは限らない。

```text
rst:0x15 (USB_UART_CHIP_RESET),boot:0x0 (USB_BOOT)
wait usb download
```

これはUSB Download Modeに入っている状態であり、アプリケーションが起動していない。書き込みが必要な場合は、BOOTを押し続けてRESET/ENを一度押し、BOOTを離してから書き込みを開始する手順を使う。自動リセットで書き込みできる場合は、ボタン操作を追加しない。

`pio device list`でUSBシリアル番号を確認し、同じ物理基板を再接続しているかを確認する。`/dev/cu.usbmodem101`、`1101`、`3101`はデバイスの接続位置や再列挙によって変わるため、ポート名だけを基板識別子にしない。

## 5. Provisioning済みログ

Provisioning完了後の基板では、次のようなログを確認した。

```text
W (...) BLE_MESH: bt_mesh_proxy_server_prov_disable, Already
I (...) balloon-mesh: provisioned with primary address 0x0008
I (...) balloon-mesh: mesh initialized (provisioned=1)
I (...) balloon: positioning disabled (BLE Mesh bring-up mode)
```

このログは、少なくともFirmware側がProvisioning済み状態を読み取り、Primary ElementのUnicast Addressを持って起動したことを示す。

一方、別の書き込みでは`provisioned=0`に戻った。Firmwareの書き込みだけでなく、NVS保存設定、フラッシュ消去、Partition Table、ビルド環境の違いがProvisioning情報の保持に影響するため、再書き込み後は毎回次を記録する。

- 旧Firmwareと新FirmwareのBuild ID
- NVSを消去したか
- `CONFIG_BLE_MESH_SETTINGS`等の設定
- 起動時の`provisioned`とPrimary Address
- nRF Mesh側のNodeを削除したか

## 6. 現時点の判定

| 項目 | 判定 | 根拠 |
| --- | --- | --- |
| PlatformIOビルド | 確認済み | Build成功 |
| USB書き込み | 確認済み | Hash検証と`SUCCESS` |
| 無限リセット回避 | 確認済み | `mesh initialized`まで進行 |
| 未Provisioned Node起動 | 確認済み | `provisioning enabled` |
| Provisioned Node起動 | 確認済み | `provisioned=1`, Primary Address表示 |
| Provisioning情報の永続化条件 | 未確定 | ビルド設定と再書き込み条件の整理が必要 |
| LED発光 | 未確認 | 別ノートで配線・方式を切り分け中 |

## 参考文献

- [actbit/BalloonMesh Firmware](https://github.com/actbit/BalloonMesh/tree/main/firmware)
- [Espressif ESP-BLE-MESH Programming Guide v4.4](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-guides/esp-ble-mesh/ble-mesh-index.html)
- [ESP-IDF v4.4 BLE Mesh configuration](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-reference/kconfig.html)
