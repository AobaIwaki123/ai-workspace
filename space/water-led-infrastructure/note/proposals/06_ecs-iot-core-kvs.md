# 提案06: ECS + IoT Core + DynamoDB（KVS中心）

> **一言でいうと**
>
> ECSで制御APIを動かし、IoT Coreで会場へ命令を届け、現在状態や一時データをDynamoDBに保存する案です。RDBを使わず、キーで取得するデータを中心に設計します。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client"]
    oidc["OIDCプロバイダー"]
  end

  subgraph aws["AWS"]
    alb["Application Load Balancer"]
    subgraph service["ECS Service"]
      subgraph task["ECS Task"]
        app["Control Server container"]
      end
    end
    kvs[("DynamoDB KVS")]
    iot["AWS IoT Core"]
    s3[("S3: large timeline / archive (optional)")]
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    local["Local Scheduler"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTTPS"| alb
  web -->|"login"| oidc
  alb -->|"HTTP"| app
  app <-->|"read / update current state"| kvs
  app -->|"publish command"| iot
  app -.->|"large timeline / archive"| s3
  iot <-->|"MQTT"| gateway
  gateway -->|"execute locally"| local
  local -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. Web Clientからの要求は、Application Load Balancerを経由してECSのControl Serverへ届きます。Nginxは必須にせず、必要な場合だけECS Task内の別コンテナとして追加します。
2. Control ServerはDynamoDBを、会場の現在状態や命令状態を保存するKVSとして使います。
3. Control ServerはAWS IoT Coreへ命令を発行し、Venue GatewayがMQTTで受信します。
4. Venue Gatewayは受け取った命令をBluetooth SIG Mesh側のメッセージへ変換し、必要な演出を現地で実行します。
5. タイムラインが大きい場合や履歴をファイルとして保存したい場合は、DynamoDBにすべて詰め込まず、S3などを併用します。

## 3. KVSに保存するデータの例

DynamoDBでは、あらかじめすべてのテーブルを正規化するよりも、「どのキーで何を取得するか」を先に決めます。今回なら、次のようなデータが候補です。

- 会場の現在状態: `venueId`をキーに、現在の演出、世代番号、実行状態を保存する
- ゲートウェイ状態: `gatewayId`をキーに、最終接続時刻、最後に受け付けた命令、状態報告を保存する
- 命令の重複排除: `commandId`をキーに、受付済み・配送済み・実行確認済みなどの状態を保存する
- 観客の一時セッション: セッションIDをキーに、操作権限や有効期限を保存する
- 小さなタイムライン定義: `showId`をキーに、短いタイムラインを1つのドキュメントとして保存する

例えば、会場の現在状態と命令状態を次のようなキーで表せます。実際のキー設計は、会場数、同時操作数、取得パターンを確認してから決めます。

```text
PK = VENUE#venue-01,   SK = STATE
PK = VENUE#venue-01,   SK = GATEWAY#gateway-01
PK = COMMAND#cmd-123,  SK = STATUS
PK = SESSION#user-456, SK = CURRENT
```

DynamoDBはキー・バリュー型であり、属性を持つドキュメント型データも扱えます。パーティションキーとソートキーを使うと、会場ごとの状態や命令一覧を同じアイテム集合として設計できます。[DynamoDBのデータモデリング](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-modeling.html) [アイテムと属性](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)

## 4. KVSを使う意味

### 現在状態の取得を単純にする

「会場01の現在の演出は何か」「ゲートウェイ01は最後にいつ応答したか」のように、キーが分かっているデータはKVSと相性がよいです。画面の表示や制御APIが、複雑な結合なしに現在状態を取得できます。

### 命令の重複排除に使う

同じ`commandId`を受け付けたかを保存し、すでに処理済みなら再実行しない設計にできます。複数の操作や再送が競合する場合は、バージョン番号や条件付き書き込みを使って、想定した状態のときだけ更新する方法があります。[DynamoDBの条件付き書き込み](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html#WorkingWithItems.ConditionalUpdate)

### 一時データを自動的に期限切れにする

観客セッション、短時間のロック、ゲートウェイの一時状態などにはTTLを設定できます。ただし、TTLは指定時刻に即時削除する機能ではないため、期限切れ後に残っていても問題ないデータに限定します。[DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)

## 5. KVSだけでは任せにくいもの

KVSを採用しても、次の機能が自動的に解決されるわけではありません。

- MQTTによる会場への配送、再接続、QoS
- Bluetooth SIG Meshのメッセージ変換と発光制御
- 命令の実行確認、タイムアウト、再送、順序制御
- 複数の観客操作が競合したときの優先順位
- 長期履歴の集計や、条件を変えた検索

つまり、DynamoDBは「現在状態や命令状態を保存する場所」であり、Device Channelの代わりではありません。IoT CoreのMQTT QoS 1を使う場合も、少なくとも一度届く可能性を前提に、`commandId`や世代番号による冪等性をアプリケーション側で設計します。[AWS IoT CoreのMQTT](https://docs.aws.amazon.com/iot/latest/developerguide/mqtt.html)

## 6. タイムラインとの関係

タイムラインをKVSに保存する方法はあります。例えば、1つの`showId`に対して、短いタイムラインをJSON相当のドキュメントとして保存します。

一方で、次の要求が強くなるとKVS単独では扱いにくくなります。

- 複数の条件でタイムラインを検索したい
- 演出、会場、利用者、権限などを結合して一覧したい
- 実行履歴を集計・分析したい
- 大きなタイムラインを部分更新したい

その場合は、現在状態をDynamoDB、タイムライン本体やアーカイブをS3、検索・集計が必要な管理データをRDBなどに分ける構成が候補になります。KVSを使うことは、すべてのデータをKVSだけに入れることとは限りません。

## 7. IoT Device Shadowとの境界

AWS IoT Device Shadowにも、デバイスのdesired stateとreported stateを保存する仕組みがあります。この案でDynamoDBに保存するのは、会場全体の演出、命令の受付状態、観客セッションなど、アプリケーション側の状態です。

個別ゲートウェイの「こうなってほしい状態」と「実際に報告された状態」をDevice Shadowに寄せ、会場全体の演出や命令履歴をDynamoDBに置く分担も考えられます。ただし、Device Shadowを使ってもBluetooth SIG Meshの個別発光同期が自動的に実現するわけではありません。[AWS IoT Device Shadow](https://docs.aws.amazon.com/iot/latest/developerguide/iot-device-shadows.html)

## 8. 向いている要求

- 現在状態や一時状態をキーで取得・更新したい
- 命令の受付状態や重複排除情報を高速に扱いたい
- 観客セッションや短時間ロックに期限を付けたい
- 会場・ゲートウェイ数が増えても、アクセスパターンを固定できる
- RDBの結合やスキーマ変更より、アクセスパターン中心で設計したい

## 9. 弱くなる要求

- 管理画面で自由な検索や集計をしたい
- タイムラインを複数テーブルの関係として柔軟に編集したい
- 実行履歴を後から多角的に分析したい
- まずSQLで試行錯誤しながらデータモデルを決めたい

## 10. 今回のシステムでの位置づけ

約20台のLEDと1台のVenue Gatewayだけで始めるなら、KVSは必須ではありません。RDBでも十分に実装できる可能性があります。

それでもKVS案を検討する価値があるのは、観客操作やリアルタイム状態表示によって「現在状態」「一時セッション」「命令の重複排除」を頻繁に読み書きする設計が将来出てくるためです。KVSを採用するかは、機器台数だけではなく、状態の取得パターンと履歴・検索の要求で判断します。

## 11. 参考資料

- [Amazon DynamoDBのデータモデリング](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-modeling.html)
- [DynamoDBの条件付き書き込み](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)
- [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)
- [AWS IoT Coreの通信プロトコル](https://docs.aws.amazon.com/iot/latest/developerguide/protocols.html)
- [AWS IoT Core MQTT](https://docs.aws.amazon.com/iot/latest/developerguide/mqtt.html)
- [AWS IoT Device Shadow](https://docs.aws.amazon.com/iot/latest/developerguide/iot-device-shadows.html)
