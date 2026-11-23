# 提案02: EC2 + 自前通信サービス

> **一言でいうと**
>
> AWSの仮想マシン上で、WebアプリとDevice Channelを常駐プロセスとして自分たちで運用する案です。ECSではなくEC2を選ぶ条件を理解するための対照案です。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client"]
    oidc["OIDCプロバイダー"]
  end

  subgraph aws["AWS"]
    db[("RDB")]
    subgraph ec2["EC2 Instance"]
      nginx["Nginx process"]
      app["Control Server process"]
      channel["Device Channel process"]
    end
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTTPS"| nginx
  web -->|"login"| oidc
  nginx -->|"HTTP"| app
  app -->|"read and write"| db
  app -->|"command"| channel
  channel <-->|"HTTPS, WebSocket, or MQTT"| gateway
  gateway -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. EC2がControl Serverの実行場所です。
2. Device Channelも自分たちのプロセスとしてEC2上で動かします。
3. 通信方式はHTTPS、WebSocket、MQTTなどから選びます。
4. RDBは別のマネージドサービスにして、EC2障害時もデータを残します。

## 3. 自分たちが運用するもの

- EC2のOS、パッチ、ディスク、プロセス
- Control ServerとDevice Channelの再起動
- TLS、認証、接続管理
- 命令の再送、重複排除、タイムアウト
- 監視、ログ、障害時の復旧手順

## 4. 向いている要求

- OSやプロセスを細かく制御したい
- 常駐接続や独自の通信サービスを自由に動かしたい
- ECSへ移行する前に単純な構成で仕組みを理解したい
- 低い抽象度でネットワークやプロセスを検証したい

## 5. 弱くなる要求

- OS運用を減らしたい
- 障害時の自動置換やスケールを標準化したい
- 単一EC2を本番の障害点にしたくない
- 通信サービスの認証・再接続を自前実装したくない

## 6. 今回の論点

EC2は自由度が高い反面、ECSやIoT Coreが担える運用上の責務を自分たちで持つ案です。小規模な検証では理解しやすい一方、本番の冗長化を考えると構成要素が増えます。

## 7. 参考資料

- [Amazon EC2 User Guide](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html)
- [Amazon RDS for PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html)
- [AWS Systems Manager](https://docs.aws.amazon.com/systems-manager/latest/userguide/what-is-systems-manager.html)
