# 02. 論理アーキテクチャ

> 更新日: 2026-11-05

> **このノートの結論**
>
> システムは、利用者層、クラウド制御層、会場エッジ層、水上デバイス層の4層に分けます。`Venue Gateway` は図中の `BLE Router` を論理的に表したものです。

## 1. 全体経路

```mermaid
flowchart LR
  subgraph users["利用者層"]
    admin["管理画面"]
    audience["観客画面"]
  end

  subgraph identity["認証層"]
    oidc["OIDCプロバイダー"]
  end

  subgraph cloud["クラウド制御層"]
    api["Control API"]
    coordinator["Command Coordinator"]
    channel["Device Channel"]
    store[("State Store")]
    monitor["Monitoring and Telemetry"]
  end

  subgraph venue["会場エッジ層"]
    gateway["Venue Gateway / BLE Router"]
    scheduler["Local Scheduler and Cache"]
    ble["Bluetooth SIG Mesh Stack and Firmware Interface"]
    gps["GPS Module optional"]
  end

  subgraph devices["水上デバイス層"]
    nodes["LED Nodes about 20"]
  end

  admin -->|"HTTPS"| api
  audience -->|"HTTPS"| api
  admin -->|"OIDC login"| oidc
  audience -->|"OIDC or guest session"| oidc
  api -->|"command request"| coordinator
  coordinator -->|"read and write"| store
  coordinator -->|"send instruction"| channel
  channel <-->|"site connection"| gateway
  gateway -->|"schedule and local execution"| scheduler
  scheduler -->|"device command"| ble
  ble <-->|"Bluetooth SIG Mesh"| nodes
  gps -->|"time or location data"| scheduler
  gateway -->|"status and telemetry"| channel
  channel -->|"event and health data"| monitor
  monitor -->|"current status"| store
```

### 図の読み方

- 太い主経路は、`Control API → Command Coordinator → Device Channel → Venue Gateway → Bluetooth SIG Mesh` です。
- 上り経路は、現地の状態を `Monitoring and Telemetry` 経由でクラウドへ返します。
- Web Clientは、必要な状態をControl APIから取得します。サーバーからの常時プッシュは中核要件にしません。
- `Local Scheduler and Cache`、`Bluetooth SIG Mesh Stack and Firmware Interface`、`GPS Module` は、同じ物理機器内の論理コンポーネントでも構いません。

## 2. 層ごとの責務

### 利用者層・認証層

- 管理画面は、演出登録、開始・停止、状態確認を行います。
- 観客画面は、許可された範囲の操作要求を送ります。
- OIDCは利用者の識別を担います。
- Web Clientは、LED機器の認証情報やBluetooth SIG Meshへ直接アクセスしません。

### クラウド制御層

- `Control API` は画面からの要求を受け付けます。
- `Command Coordinator` は、管理者・観客・自動演出の要求を整理します。
- `State Store` は、演出、操作履歴、現在状態を保存します。
- `Device Channel` は、現地への配送と現地からの報告を扱います。
- Venue Gatewayは、クラウド側payloadをSIG Mesh側へ渡します。モデルメッセージへの変換、独自バイト列の有無、変換場所は未定です。
- `Monitoring and Telemetry` は、接続状態や実行結果を収集します。

### 会場エッジ層

- `Venue Gateway / BLE Router` は、クラウドとBluetooth SIG Meshの橋渡しをします。
- `Local Scheduler and Cache` は、必要に応じて演出を現地で継続します。
- `Bluetooth SIG Mesh Stack and Firmware Interface` は、SIG MeshのProvisioning、モデル、鍵、メッセージとESP32側の境界です。具体的な実装責務は機器・SDK確認後に決めます。
- GPSは、時刻同期・位置・接近検知の用途が決まった場合に組み込みます。

### 水上デバイス層

- LED Nodeは発光し、必要に応じて実行結果や状態を報告します。
- クラウドAPIを直接公開する責務は持ちません。

## 3. 主要な処理

### 指示を届ける

1. Web ClientがControl APIへ要求を送ります。
2. Control Serverが利用者、会場、操作内容を検証します。
3. Command Coordinatorが要求を整理します。
4. Device ChannelがVenue Gatewayへ配送します。
5. Venue Gatewayが必要に応じてローカルスケジュールへ変換します。
6. Bluetooth SIG Mesh経由でLED Nodeが発光します。

### 状態を返す

「受付済み」「配送済み」「ゲートウェイ受信済み」「BLE送信済み」「LED実行済み」は、必要なら別の状態として扱います。

## 4. ここで固定しないこと

- Device Channelの実装方式
- SIG Meshで使う標準モデルまたはVendor Model、フィールド、バージョン、ACKの意味
- 通信断中の継続・停止ルール
- GPSの用途
- 管理者・観客・自動演出の競合ルール
- Web Clientへのサーバー起点のリアルタイム通知

## 5. 参考資料

- [AWS IoT Coreの通信プロトコル](https://docs.aws.amazon.com/iot/latest/developerguide/protocols.html)
- [AWS IoT Device Shadow](https://docs.aws.amazon.com/iot/latest/developerguide/iot-device-shadows.html)
- [QRQueue](https://github.com/kindai-micon/QRQueue)
