# 04: nRF MeshによるProvisioning、Key設定、Vendor message検証

更新日: 2026-11-11  
対象: XIAO ESP32-C3上のBalloonMesh BLE Mesh Node

## 1. 役割の整理

ESP32側はBLE MeshのNodeであり、Provisionerではない。nRF Meshアプリを動かすiPad側がProvisionerとして、次を担当する。

- Unprovisioned Deviceの発見
- Provisioning
- Network Keyの作成・配布
- Application Keyの作成・配布
- ModelへのAppKey bind
- Subscription / Publication設定
- GATT Proxy経由の設定・メッセージ送信

このため、ESP32を3台起動しただけでは、Meshメッセージを送れる状態にはならない。Provisioning後にAppKeyをVendor Modelへbindする必要がある。

## 2. Provisioningで確認したこと

nRF MeshアプリのProvision Device画面で、同じ`ESP-BLE-MESH`として複数台が発見された。OOB Typeは`None`であり、`No OOB`を選択してProvisioningした。

3台をProvisioningした後、アプリ上で次のようなアドレスを確認した。

```text
0x0003, 0x0004, 0x0005
```

その後、Nodeを削除・再Provisioningした際には、次のように別のアドレスになった。

```text
0x0009, 0x000A, 0x000B
```

ESP32のSerialログには`0x0008`が表示された一方、アプリ一覧に同じNodeが表示されない場面もあった。これは、再Provisioningやアプリ側のネットワークデータベースとの不一致がある状態で、アドレス値だけを比較している可能性がある。現時点ではESP32のアドレス計算不具合とは断定しない。

### 重要な運用ルール

Unicast Addressは、ProvisionerがNodeへ割り当てるネットワーク上のアドレスである。再Provisioning、Node削除、Database再構成によって変わる。次の情報を一台ずつ記録して対応表を作る。

| 識別情報 | 例 | 用途 |
| --- | --- | --- |
| USBシリアル番号 | `SER=...` | 書き込み対象の特定 |
| BLE UUID / MAC由来情報 | nRF Mesh表示 | Provisioning対象の特定 |
| Mesh Unicast Address | `0x0008`等 | メッセージ送信先 |
| 物理位置・ラベル | Node A等 | 実機との対応 |

USBポート名やMesh Addressの大小だけから、どの基板かを推測しない。

## 3. AppKeyとVendor Model bind

アプリ内では、次の構成を作った。

- Network Key: Primary Network Key
- Application Key: `BalloonAppKey`
- Vendor Company: Espressif Systems (Shanghai) Co., Ltd. / `0x02E5`
- Vendor Model ID: `0x0001`
- AppKey bind: `BalloonAppKey`をVendor Modelへbind

AppKeyはNetwork Keyと別の鍵であり、Vendor messageを暗号化・認可するために必要である。AppKeyを作成しただけでは、対象ModelがそのAppKeyを使えるとは限らない。各NodeのVendor Modelへbindし、必要ならPublication/Subscriptionも設定する。

## 4. Proxy関連エラーの意味

アプリでは次のエラーが発生した。

```text
Request timed out.
```

また、次の表示も確認した。

```text
No GATT Proxy Node is connected
or the connected Proxy does not know the Network Key used to secure this message.
```

これは、AppKeyの値が間違っていると即断するエラーではない。少なくとも次を確認する必要がある。

1. iPadがGATT Proxyへ接続しているか
2. 接続先Proxy Nodeが現在のMesh DatabaseのNetwork Keyを持っているか
3. nRF Meshアプリ上のNetwork Keyが、対象NodeへProvisioningしたものと同じか
4. Proxy Filterが送信先アドレスを許可しているか
5. 対象Nodeの電源・距離・Proxy Advertisementが安定しているか

「Bluetoothで見えている」ことと、「同じNetwork Keyを持つGATT ProxyとしてMeshメッセージを中継できる」ことは別である。

## 5. Vendor messageの送信

nRF MeshアプリでVendor Model画面を開くと、次の項目が表示された。

- Model ID `0x0001`
- Bind Application Key
- Set Publication
- Subscribe
- Opcode
- Parameters
- Acknowledged
- Send

送信試験では、Opcode入力を`04`、Parametersを次のようにした。

```text
0100000000191919
```

ESP32側では、少なくとも次のログを確認した。

```text
ledq: opcode=0xc402e5 result=0 queue=0
```

この結果から、Vendor messageがESP32側のLEDキュー処理まで到達した可能性が高い。ただし、`result=0`や`queue=0`だけでは、物理LEDが発光したことは証明できない。LEDが点灯しない問題は、受信経路と電気回路を分離して検証する。

最初の送信試験では、`All Nodes (0xFFFF)`よりも一台のUnicast Addressを宛先にする方がよい。宛先、Opcode、Parameters、ESP32ログの時刻を同時に記録する。

## 6. Group設定に関する判断

過去のレビューでは、Groupを複数作る必要がないのではないか、コード上のGroup数が3であることに意味があるのではないかという指摘があった。

現時点では、Group容量を根拠なく32などへ増やさない。最新mainでは、ブロードキャスト用途に共有Groupを使う実装方針が含まれているため、まず既存のGroup設計とSubscriptionを確認する。複数Groupが必要かどうかは、受信者の役割を分ける具体的な要件が出た時点で判断する。

## 7. 次回の再現手順

1. Mesh Databaseをバックアップする
2. 3台のUSBシリアル番号、UUID、Node Addressを表にする
3. Proxyを一台だけ選び、接続状態を確認する
4. 3台へ同じNetwork Keyを使ってProvisioningする
5. `BalloonAppKey`を各NodeのVendor Model `0x0001`へbindする
6. 一台のUnicast宛てにOpcode `04`を送る
7. そのNodeのSerialログでVendor受信を確認する
8. 受信確認後にGroup Subscriptionと複数台配信を試す

## 参考文献

- [Nordic Android-nRF-Mesh-Library](https://github.com/NordicSemiconductor/Android-nRF-Mesh-Library)
- [Espressif ESP-BLE-MESH Programming Guide v4.4](https://docs.espressif.com/projects/esp-idf/en/v4.4/esp32/api-guides/esp-ble-mesh/ble-mesh-index.html)
- [Bluetooth Mesh specifications](https://www.bluetooth.com/specifications/mesh-specifications/)
