# 提案07: ECS + 自前Device Channel + DynamoDB（KVS）

> **一言でいうと**
>
> 提案03のECS + 自前Device Channelを維持し、状態ストアだけをRDBではなくDynamoDBへ寄せる案です。KVSを採用した場合のデータの持ち方を確認するための比較案です。

## 1. 構成図

```mermaid
flowchart LR
  subgraph users["利用者"]
    web["Web Client (Browser)"]
    oidc["OIDCプロバイダー"]
  end

  subgraph aws["AWS"]
    subgraph hosting["静的Web配信"]
      cdn["CloudFront"]
      assets[("S3: Static Web Assets")]
    end
    alb["Application Load Balancer"]
    secret["AWS Secrets Manager"]
    kvs[("DynamoDB KVS")]
    subgraph service["ECS Service"]
      subgraph task["ECS Task"]
        app["Control Server container"]
        channel["Device Channel container"]
      end
    end
  end

  subgraph venue["会場"]
    gateway["BLE Router / Venue Gateway"]
    mesh["Bluetooth SIG Mesh"]
    leds["LED Nodes"]
  end

  web -->|"HTML / CSS / JavaScript"| cdn
  cdn -->|"static files"| assets
  web -->|"API HTTPS"| alb
  web -->|"login"| oidc
  alb -->|"HTTP"| app
  secret -.->|"secret injection / retrieval"| app
  secret -.->|"secret injection / retrieval"| channel
  app <-->|"current state / command status"| kvs
  app -->|"command"| channel
  channel <-->|"HTTPS, WebSocket, or MQTT"| gateway
  gateway -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. Web Clientはブラウザで動き、静的ファイルはCloudFront経由でS3から配信します。
2. API要求はApplication Load BalancerからECSのControl Server containerへ渡ります。
3. Control Serverは、会場の現在状態や命令状態をDynamoDBへ保存します。
4. データベースのパスワードや外部APIキーなどは、AWS Secrets ManagerからECS Taskへ渡します。
5. Control ServerはDevice Channel containerを経由してVenue Gatewayへ命令を送ります。
6. Venue GatewayがBluetooth SIG Mesh側のメッセージへ変換し、LED Nodesを制御します。

この案ではIoT Coreを使いません。ECSのDevice Channelが、ゲートウェイとの接続、認証、再接続、命令配送を担当します。

AWS Secrets Managerは、DynamoDB KVSとは別に必要になる可能性がある共通部品です。DynamoDBはアプリケーション状態、Secrets Managerは秘密情報を扱います。通常の設定値をまとめて管理する場合は、SSM Parameter Storeの利用も候補になります。

## 3. KVSに置くデータ

KVSでは、主に「キーが分かっている現在状態」を保存します。

- 会場ごとの現在の演出、世代番号、実行状態
- Venue Gatewayの接続状態、最終応答時刻
- `commandId`ごとの受付・配送・実行確認状態
- 観客操作の一時セッションや短時間ロック
- 小規模なタイムライン定義

例えば、次のようなキーを考えられます。

```text
PK = VENUE#venue-01,   SK = STATE
PK = VENUE#venue-01,   SK = GATEWAY#gateway-01
PK = COMMAND#cmd-123,  SK = STATUS
PK = SESSION#user-456, SK = CURRENT
```

DynamoDBはキー・バリュー型であり、属性を持つドキュメント型データも扱えます。パーティションキーとソートキーによって、アクセスパターンに合わせてアイテムをまとめます。[DynamoDBのデータモデリング](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-modeling.html)

## 4. KVSを入れる理由

この案でKVSを入れる理由は、LEDの台数を増やすことそのものではありません。次のような状態を頻繁に読み書きする場合に候補になります。

- 現在状態を画面へ返す
- 命令の重複を防ぐ
- 観客セッションを短時間だけ保持する
- 複数の操作が同じ会場状態を更新する際、世代番号で競合を判定する

条件付き書き込みを使えば、想定したバージョンのときだけ状態を更新できます。命令の再送時にも、`commandId`や世代番号を使って冪等性を設計できます。[DynamoDBの条件付き書き込み](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)

## 5. KVSに寄せすぎる場合の弱点

次のような要求が強くなると、RDBまたは別の検索・分析基盤を併用した方が扱いやすくなります。

- 管理画面から条件を変えて履歴を検索する
- 演出、会場、利用者、権限を結合して一覧する
- 実行履歴を後から集計する
- 大きなタイムラインを部分的に編集する

タイムライン本体や長期履歴をすべてDynamoDBへ保存する必要はありません。現在状態をDynamoDB、複雑な管理データをRDB、ファイルやアーカイブをS3に分ける構成も候補です。

## 6. TTLと命令状態

観客セッションや短時間ロックにはDynamoDB TTLを使えます。ただし、TTLは指定時刻に即時削除する機能ではないため、期限を過ぎたデータがしばらく残っても問題ない用途に限定します。[DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)

KVSに命令状態を保存しても、命令がLEDまで届いたことを自動的に保証するわけではありません。Device Channel側でACK、タイムアウト、再送、重複排除を設計します。

## 7. 提案03との違い

提案03との違いは、ECSやDevice Channelではなく、状態ストアです。

- 提案03: RDBを中心に、SQLで履歴や関係データを扱いやすくする
- 提案07: DynamoDBを中心に、キーによる現在状態・命令状態の取得を単純にする。Secret Storeはどちらの案でも別途利用する

約20台のLEDと1台のVenue Gatewayだけで始めるなら、KVSは必須とは限りません。観客操作やリアルタイム状態表示による更新頻度、履歴検索の要求を見て判断します。

## 8. 参考資料

- [Amazon ECSとは](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- [Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/introduction.html)
- [CloudFrontによるセキュアな静的Webサイト](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/getting-started-secure-static-website-cloudformation-template.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/)
- [ECSでSecrets Managerの値をコンテナへ渡す](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html)
- [AWS Systems Manager Parameter Store](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html)
- [Amazon DynamoDBのデータモデリング](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/data-modeling.html)
- [DynamoDBの条件付き書き込み](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/WorkingWithItems.html)
- [DynamoDB TTL](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/TTL.html)
