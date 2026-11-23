# 提案01: 自宅Kubernetes + クラウドDB

> **一言でいうと**
>
> アプリケーションの実行場所を自宅に置き、データベースだけをクラウドで管理する案です。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client"]
    oidc["OIDCプロバイダー"]
  end

  subgraph home["自宅 Kubernetes Cluster"]
    ingress["Nginx Ingress Controller"]
    app["Control Server Pod"]
  end

  subgraph cloud["クラウド"]
    db[("RDB")]
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTTPS"| ingress
  web -->|"login"| oidc
  ingress -->|"HTTP"| app
  app -->|"database connection"| db
  app <-->|"HTTPS or WebSocket"| gateway
  gateway -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. 利用者は自宅の公開入口へアクセスします。
2. Nginx Ingress ControllerとControl Server Podは、自宅Kubernetes Clusterで管理します。
3. 演出や機器状態はクラウドのRDBに保存します。
4. Control Serverが会場のBLE Routerへ指示を送ります。

この図の外側はKubernetes Clusterです。Nginx Ingress ControllerとControl Server Podが同じ物理ホストで動くことは、Kubernetesの配置によっては保証されません。ここでは、同じクラスタで運用する単位を示しています。

## 3. 自分たちが運用するもの

- 自宅Kubernetesのノード、ネットワーク、ストレージ
- 公開入口、証明書、外部公開経路
- Control Serverのデプロイと障害復旧
- 自宅とクラウドDB間の接続
- 会場ゲートウェイとの再接続、認証、命令管理

## 4. 向いている要求

- 既存のKubernetes運用知識を活かしたい
- 開発・実験環境を低コストで維持したい
- アプリケーションと周辺サービスを自由に組み合わせたい
- 本番時も自宅設備を運用できる担当者がいる

## 5. 弱くなる要求

- 実演中に自宅回線や電源へ依存したくない
- 復旧担当者が自宅にいない
- 本番の可用性をクラウド標準に寄せたい
- 自宅とクラウドの障害切り分けを減らしたい

## 6. 今回の論点

この案の本質は、DBをクラウドに置いてもControl Serverの可用性は自宅に依存することです。DBの安定性だけを高めても、アプリケーションの入口やDevice Channelが自宅で停止すれば、会場へ新しい指示を届けられません。

## 7. 参考資料

- [Kubernetes Documentation](https://kubernetes.io/docs/home/)
- [Amazon RDS for PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html)
- [How AWS IoT works](https://docs.aws.amazon.com/iot/latest/developerguide/aws-iot-how-it-works.html)
