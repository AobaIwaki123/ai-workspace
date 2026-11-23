# 提案04: ECS + IoT Core

> **一言でいうと**
>
> Control ServerはECS、機器接続とメッセージ仲介はIoT Coreに分担させる案です。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client"]
    oidc["OIDCプロバイダー"]
  end

  subgraph aws["AWS"]
    db[("RDB")]
    iot["AWS IoT Core"]
    subgraph service["ECS Service"]
      subgraph task["ECS Task"]
        nginx["Nginx container"]
        app["Control Server container"]
      end
    end
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    local["Local Scheduler"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTTPS"| nginx
  web -->|"login"| oidc
  nginx -->|"HTTP"| app
  app -->|"read and write"| db
  app <-->|"MQTT publish and subscribe"| iot
  iot <-->|"device connection"| gateway
  gateway -->|"execute locally"| local
  local -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. Web操作や演出制御はECSのControl Serverが担当します。
2. 図では、NginxとControl Serverを同じECS Task内の別コンテナとして描いています。ALBやAPI GatewayなどをHTTP入口に採用するなら、Nginxコンテナは置かない構成にもできます。
3. Control ServerはIoT Coreへメッセージを送ります。
4. Venue GatewayはIoT Coreに接続し、Bluetooth SIG Meshのモデルメッセージへ命令を変換します。
5. ウェーブや通信断時の継続は、Venue Gateway側で実行します。
6. IoT Coreを置いても、Bluetooth SIG Meshそのものは会場側の責務です。

## 3. 自分たちが運用するもの

- Control ServerのAPI、演出制御、利用者権限
- IoT CoreのThing、証明書、ポリシー、Topic設計
- Venue Gatewayの証明書保管、再接続、ローカル実行
- IoT CoreとRDBの状態の整合性
- 機器の状態報告と障害通知

## 4. 向いている要求

- ゲートウェイを管理対象の機器として扱いたい
- 複数会場・複数ゲートウェイへ展開したい
- 機器ごとの認証と権限を分けたい
- 将来、遠隔保守や機器更新を検討したい
- ECSのアプリ開発モデルを維持したい

## 5. 弱くなる要求

- 1台のゲートウェイだけで、仕組みを最小限にしたい
- AWS IoTの証明書・ポリシー・Topicを新たに学ぶ余裕がない
- 機器管理をアプリケーション内で十分に実装できる

## 6. 今回の論点

この案では、ECSとIoT Coreは競合しません。ECSはアプリケーション、IoT Coreは機器接続です。採用判断は、機器の台数よりも、複数会場・機器認証・遠隔保守をどこまで求めるかで変わります。

## 7. MQTTとBluetooth SIG Meshの関係

MQTTは、メッセージをTopic単位でPublish / Subscribeするための通信プロトコルです。メッセージ本文の形式はMQTTが決めるものではありません。XMLを使う必要もありません。

本文には、たとえば次の形式を選べます。

- JSON: 人間が読みやすく、IoT Coreのルールエンジンで扱いやすい
- CBOR: JSONに近い構造を保ちながら、サイズを小さくしやすい
- Protocol Buffersなどのバイナリ: スキーマとサイズを重視する
- XML: 必要なら使えるが、このシステムで必須ではない

今回の用途では、MQTTを「クラウドとゲートウェイの配送」、Bluetooth SIG Meshを「ゲートウェイとLED Nodeの通信」として分けて考えます。MQTTのpayloadをSIG Meshのモデルメッセージへゲートウェイで変換する設計も、payloadを透過的に扱う設計も比較対象です。[MQTT message payload](https://docs.aws.amazon.com/iot/latest/developerguide/topicdata.html) [Working with binary payloads](https://docs.aws.amazon.com/iot/latest/developerguide/binary-payloads.html)

たとえば概念上は、次のようになります。

```text
Topic: site/{siteId}/gateway/{gatewayId}/command

Payload: ゲートウェイ向けのpayload。SIG Meshのモデルメッセージや独自バイト列への変換方式は未定
```

AWS IoT CoreのQoS 1は少なくとも一度届ける方式なので、独自バイナリ側またはTopic以外のメタデータで、重複排除用のIDやバージョンを扱えるようにします。MQTTで届いたことと、Bluetooth Mesh経由でLEDが実際に発光したことも別の状態として扱います。[MQTT](https://docs.aws.amazon.com/iot/latest/developerguide/mqtt.html)

また、ESP32側の暗号化がBLE Mesh区間やデバイス内の鍵保護を担っていても、クラウドからゲートウェイまでのTLSやゲートウェイ認証を自動的に代替するわけではありません。暗号化の適用区間は別々に確認します。

Bluetooth SIG Meshでは、Network Key、Application Key、Device Keyを使う標準のセキュリティモデルがあります。標準モデルで足りない機能を実装する場合はVendor Modelが候補になります。ただし、現時点では標準モデル、Vendor Model、独自バイト列のどこを使うかは未確認です。LEDの命令と状態がSIG Meshの既存モデルで表現できるかを確認してから決めます。[Bluetooth Mesh Networking FAQs](https://www.bluetooth.com/learn-about-bluetooth/feature-enhancements/mesh/mesh-faq/) [Defining Bluetooth Mesh Networking models](https://www.bluetooth.com/blog/defining-bluetooth-mesh-models/)

## 8. 参考資料

- [Amazon ECSとは](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- [How AWS IoT works](https://docs.aws.amazon.com/iot/latest/developerguide/aws-iot-how-it-works.html)
- [AWS IoT Coreの通信プロトコル](https://docs.aws.amazon.com/iot/latest/developerguide/protocols.html)
- [AWS IoT Device Shadow](https://docs.aws.amazon.com/iot/latest/developerguide/iot-device-shadows.html)
