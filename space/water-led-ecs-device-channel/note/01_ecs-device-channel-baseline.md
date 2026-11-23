# 基準案: ECS + 自前Device Channel

> **一言でいうと**
>
> Webアプリと現地接続をコンテナとしてECSで運用し、Device Channelの設計と運用は自分たちで担う案です。親Workspaceの提案03をこのWorkspaceへ移し、ここで深掘りする基準案です。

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
    db[("RDB")]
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
  app -->|"read and write"| db
  app -->|"command"| channel
  channel <-->|"HTTPS, WebSocket, or MQTT"| gateway
  gateway -->|"Bluetooth SIG Mesh"| mesh
  mesh <-->|"wireless"| leds
```

## 2. この図の読み方

1. Web Clientはブラウザで動き、静的ファイルはCloudFront経由でS3から配信します。
2. API要求はApplication Load BalancerからECSのControl Server containerへ渡ります。
3. ECSがControl ServerとDevice Channelの実行環境です。図では同じECS Task内の別コンテナとして描いています。
4. データベースのパスワードや外部APIキーなどは、AWS Secrets ManagerからECS Taskへ渡します。
5. RDBはECS Taskの外に置きます。
6. ECSを複数Taskに増やす場合、接続状態をTaskのメモリだけに置けません。

この基準案ではNginxを必須にしません。必要になった場合は、ECS Task内の別コンテナまたは別のHTTP入口として追加します。Device Channelを別コンテナにするのは、責務と再起動単位を分けたい場合の配置例です。小規模な検証ではControl Serverと同じコンテナ内のプロセスや同じアプリケーションとして実装しても構いません。別コンテナにしたからといって、別ECS Serviceまで分ける必要はありません。

ここでのECSは、コンテナをサービスとして管理する選択です。ECSを選んだ後に、タスクをFargateで動かすか、EC2キャパシティで動かすかを別途決めます。

## 3. 自分たちが運用するもの

- Device Channelの認証・再接続・命令管理
- ECSタスク間の接続状態共有
- コンテナ、タスク、ログ、ヘルスチェック
- Web Clientのビルド、S3への配置、CloudFrontのキャッシュ更新
- ALB、TLS、API公開経路
- Secrets Managerの値、ECS Task Role、更新・ローテーション手順
- RDBとの接続管理
- ゲートウェイからのACKと状態報告

## 4. 向いている要求

- ECSを使ったWebアプリ運用に慣れている
- Control Serverと現地通信を同じ開発言語・コードベースで扱いたい
- 通信プロトコルを独自に設計したい
- 1会場から複数会場へ段階的に拡張したい

## 5. 弱くなる要求

- ゲートウェイ認証や証明書管理を自前で持ちたくない
- 常時接続の状態共有をアプリケーションで実装したくない
- 機器管理や遠隔保守を早い段階から標準化したい

## 6. 今回の論点

この案は、ECSがControl Serverの実行基盤であり、Device Channelの管理サービスではないことを理解するための基準案です。ECSを選んでも、IoT Core相当の機器管理機能が自動的に付くわけではありません。

この図では状態ストアをRDBとして描いています。同じECS + 自前Device Channelの構成で、現在状態・一時セッション・命令の重複排除をDynamoDBで扱う案は、親Workspaceの[提案07: ECS + 自前Device Channel + DynamoDB](../../water-led-infrastructure/note/proposals/07_ecs-device-channel-kvs.md)で比較します。

Secrets Managerは、DynamoDB KVSとは別の責務です。DynamoDBはアプリケーション状態の保存候補、Secrets ManagerはDBパスワードやAPIキーなどの秘密情報の保管場所です。Web Clientへ配るJavaScriptに秘密情報を含めないことも、この構成の前提です。

## 7. 参考資料

- [Amazon ECSとは](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/Welcome.html)
- [Amazon ECS Best Practices](https://docs.aws.amazon.com/AmazonECS/latest/bestpracticesguide/introduction.html)
- [Application Load Balancer](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/introduction.html)
- [CloudFrontによるセキュアな静的Webサイト](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/getting-started-secure-static-website-cloudformation-template.html)
- [AWS Secrets Manager](https://docs.aws.amazon.com/secretsmanager/latest/userguide/)
- [ECSでSecrets Managerの値をコンテナへ渡す](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html)
- [AWS Systems Manager Parameter Store](https://docs.aws.amazon.com/systems-manager/latest/userguide/systems-manager-parameter-store.html)
- [Amazon RDS for PostgreSQL](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_PostgreSQL.html)
