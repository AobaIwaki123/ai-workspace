# 03. インフラ提案の読み方

> 更新日: 2026-11-05

> **共有用の最終レビュー資料**
>
> 提案をレビューするときは、独立repoの[water-led-infrastructure-proposal](../../water-led-infrastructure-proposal/README.md)を入口にします。このノートと下記の個別提案は、比較検討の経緯・補足資料として残します。

> **このノートの結論**
>
> インフラ候補は、表だけで優劣を決めず、提案ごとの構成図を見て比較します。比較案は `note/proposals/` 配下に置き、基準案の深掘りは専用Workspaceへ分けています。

## 1. 共通する前提

どの提案でも、会場側にBluetooth SIG Meshとの橋渡し機器を置きます。図では、現在の `BLE Router` を論理的に `Venue Gateway` と表記する場合があります。

共通する経路は次です。

`Web Client → Control Server → Device Channel → Venue Gateway → Bluetooth SIG Mesh → LED Nodes`

提案図では、外側の枠を実行・運用単位、内側の箱をプロセスまたはコンテナとして描きます。たとえば、EC2の枠内に複数のプロセスを置き、ECSの枠内にECS Taskとコンテナを置きます。Nginxを別プロセス・別コンテナとして配置する案では、Control Serverとは別の箱にします。

ただし、外側の枠が常に「同じ物理ホスト」を意味するわけではありません。KubernetesのクラスタやECS Serviceは、複数のノード・タスクへ配置される可能性があります。図では、どの管理単位に属するかを優先して表します。

ECSでは、ServiceがTaskの数や維持を管理し、同じ配置単位で動くコンテナはTaskにまとめます。そのためECS案では、`ECS Service`の内側に`ECS Task`を置き、その中へControl ServerやDevice Channelなどのコンテナを描きます。Nginxを使う場合は、必要に応じて別コンテナとして追加します。EC2のように「同じインスタンス」を表したい場合は、`EC2 Instance`の枠内にプロセスを置きます。

現時点の作業上の基準案は、`ECS + 自前Device Channel`です。静的ファイルは`S3 + CloudFront`、API入口は`Application Load Balancer`、秘密情報は`AWS Secrets Manager`として図に明記します。状態ストアはRDBを基準にし、DynamoDB KVSを使う場合の差分を別提案で確認します。EC2、IoT Core、Lambdaは、要求が変わったときの比較材料として残します。

BalloonMesh実装確認後も、このAPI入口の方針は維持する。ただし、ALBは認証・認可の代替ではない。クラウド完結案では、ECS Taskをprivate subnetに置き、ALBのSecurity Groupから必要ポートだけを許可する。公開APIにはWAFとレート制限を適用し、利用者APIはASP.NET Core側で認証・認可する。Gatewayは`gatewayId`の自己申告だけに依存せず、mTLSまたは短命トークンを用いて個別認証する。現行ファームウェアのCA検証無効化経路は、本番投入前に廃止する。

提案ごとに変わるのは、主に次の部分です。

- Control Serverをどこで動かすか
- Device Channelを誰が提供・運用するか
- 演出や機器状態をどこへ保存するか
- 認証、監視、障害復旧を誰が担うか

## 2. 個別提案

### 01. 自宅Kubernetes + クラウドDB

自宅の既存KubernetesでControl Serverを動かし、DBだけクラウドに置く案です。既存知識と低コストを重視する場合の基準案です。

[提案01: 自宅Kubernetes + クラウドDB](proposals/01_home-kubernetes.md)

### 02. EC2 + 自前通信サービス

EC2上でWebアプリとDevice Channelを常駐させる案です。ECSではなくEC2を選ぶ条件を確認するための対照案です。

[提案02: EC2 + 自前通信サービス](proposals/02_ec2-self-managed.md)

### 03. ECS + 自前Device Channel（深掘りWorkspaceへ移動）

Control Serverと通信サービスをコンテナとしてECSで動かす案です。ECSの使いやすさを活かしつつ、通信層を自分たちで設計します。詳細検討は専用Workspaceへ移しました。

[基準案Workspace: ECS + 自前Device Channel](../../water-led-ecs-device-channel/discussion.md)

### 04. ECS + IoT Core

Control ServerはECS、ゲートウェイとの機器通信はIoT Coreに分担させる案です。クラウド制御と機器管理を分離します。

[提案04: ECS + IoT Core](proposals/04_ecs-iot-core.md)

### 05. Lambda + API Gateway + IoT Core

Web APIをLambda、機器通信をIoT Core、状態保存をDynamoDBなどに分ける案です。常駐サーバーを減らし、マネージドサービスを中心にします。

[提案05: Lambda + API Gateway + IoT Core](proposals/05_lambda-api-iot.md)

### 06. ECS + IoT Core + DynamoDB（KVS中心）

ECSとIoT Coreを使いながら、現在状態・一時データ・命令の重複排除をDynamoDBで扱う案です。KVSを採用するとどのようなデータ設計になるかを確認するための提案です。

[提案06: ECS + IoT Core + DynamoDB（KVS中心）](proposals/06_ecs-iot-core-kvs.md)

### 07. ECS + 自前Device Channel + DynamoDB（KVS）

提案03の実行基盤と通信方式を維持し、状態ストアだけをDynamoDBへ置き換える案です。KVSを採用する場合の現在状態・命令状態・一時セッションの扱いを確認します。

[提案07: ECS + 自前Device Channel + DynamoDB（KVS）](proposals/07_ecs-device-channel-kvs.md)

## 3. 提案を読むときの順番

各提案は、同じ順番で読めるようにしています。

1. Mermaidで、何がどこにあるかを見る
2. 各コンポーネントの役割を確認する
3. 自分たちが運用する範囲を確認する
4. 向いている要求と、弱くなる要求を確認する
5. 今回の水上LEDシステムに当てはめた場合の論点を見る

## 4. 比較の視点

サービスの知名度や料金だけでなく、次の観点で比較します。

- 会場からクラウドへ接続できるか
- 通信断時に何が継続できるか
- どこまで自分たちで運用するか
- 機器ごとの認証をどう管理するか
- 命令の再送、重複、順序を誰が扱うか
- 状態と履歴をどう保存するか
- 1会場から複数会場へ拡張できるか
- 障害時に原因を追跡できるか

### 認証方式は別の比較軸として扱う

提案03の図にある`OIDCプロバイダー`は、認証方式を固定するための名称ではなく、利用者認証を外部へ委譲する論理的な枠です。実際の候補は、次のように分けて検討します。

- DiscordをControl Serverが直接扱う案: Discord OAuth2の認可コードを受け取り、サーバー側でDiscordユーザーを確認してアプリケーションのセッションを発行する。既存のDiscord利用者を管理者として登録しやすい一方、コールバック、ユーザー対応表、権限付与を自分たちで持つ
- Amazon Cognito User Poolを使う案: Cognitoをアプリケーション側の認証基盤とし、外部OIDCプロバイダーをCognitoの前段へ接続する。アプリケーションが受け取るトークン形式をそろえやすい一方、Cognito固有の設定が増える
- 既存のOIDCプロバイダーを使う案: 組織やサービスで既に使っているIdPがある場合に、Cognitoまたはアプリケーションから接続する

DiscordはOAuth2の認可コードフローを提供し、現在はOpenID ConnectのDiscovery文書も公開しています。ただし、CognitoなどのOIDC連携先が要求するクライアント認証方式、Scope、UserInfoの扱いは接続前に検証します。[Discord OAuth2](https://docs.discord.com/developers/topics/oauth2) [Discord OpenID Connect Discovery](https://discord.com/.well-known/openid-configuration) [CognitoでOIDC IdPを利用する](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools-oidc-idp.html)

管理者画面と観客画面は、同じ認証方式にする必要はありません。管理者はDiscordやOIDCで本人を識別し、観客はイベント単位のセッションや匿名操作を使う方が体験に合う可能性があります。Discordログインを採用しても、DiscordのGuildやRoleをそのままアプリケーションの権限とみなさず、アプリケーション側で管理者・演出担当・観客の権限を決めます。

## 5. 現時点の扱い

現時点では、専用Workspaceへ移した提案03を基準案、提案07をKVS比較案として読みます。静的Web配信は両案ともS3 + CloudFrontで共通化します。提案01、02、04、05、06は学習・比較対象として残し、要求が変わった場合に採用理由を説明できる状態を目指します。
