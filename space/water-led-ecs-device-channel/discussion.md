# 水上LED演出システム ECS + 自前Device Channel 深掘り検討 ディスカッション & 進捗管理 (discussion.md)

このドキュメントは、親Workspaceで整理したECS + 自前Device Channel案の深掘り経緯を残すための記録です。共有用の最終レビュー資料は、親Workspaceから切り出した[water-led-infrastructure-proposal](../water-led-infrastructure-proposal/README.md)を参照してください。

親Workspaceは [水上LED演出システムのインフラ検討](../water-led-infrastructure/discussion.md) です。そこには、自宅Kubernetes、EC2、IoT Core、Lambda、KVSなどを含む比較資料を残しています。

---

## 目的・ゴール

- ECS + 自前Device Channelを、実装前に検討できる粒度まで具体化します。
- 静的Web配信、API入口、秘密情報、認証、状態ストア、ネットワーク、監視の配置を整理します。
- RDBを基準にしつつ、DynamoDB KVSを採用する条件と構成差分を確認します。
- メンバーへ提案する前に、各コンポーネントの責務と運用範囲を説明できる状態にします。

---

## 引き継いだ基準構成

- ECS Service / ECS Task
- Control Server container
- Device Channel container
- Application Load Balancer
- S3 + CloudFront
- AWS Secrets Manager
- RDB

基準案の初期図は [01_ecs-device-channel-baseline.md](note/01_ecs-device-channel-baseline.md) です。

現時点では、Control ServerとDevice Channelを同じECS Task内の別コンテナとして描いています。Nginx、Fargate/EC2キャパシティ、ECS Serviceの分割、コンテナ間通信の方式は未決定です。

実装リポジトリ[actbit/BalloonMesh](https://github.com/actbit/BalloonMesh)を確認した。現在の実装は、ASP.NET Coreの一つのプロセスにWeb UI、REST、SignalR、Gateway WebSocketが同居している。実装の現状とAWS API入口の整理は[02_balloonmesh_implementation_and_api_ingress_review.md](note/02_balloonmesh_implementation_and_api_ingress_review.md)に記録した。

Firmwareの構成、ビルド、GPIO、LEDキュー、Protocol A/B、実機チェックリストは、専用Workspaceの[BalloonMesh Firmware AI向けキャッチアップ資料](../water-led-balloonmesh-firmware/note/01_firmware_ai_catchup.md)に分離して記録する。

---

## 未決定事項

- ASP.NET Core / KestrelとNginxの配置
- Device Channelの通信方式、再接続、ACK、再送、タイムアウト
- ECS Taskを複数にした場合の接続状態と命令状態の共有
- RDBとDynamoDB KVSの使い分け
- Discord OAuth2/OIDC、Cognito、既存OIDCのどれを使うか
- 管理者と観客の認証、権限、セッション方式
- VPC、サブネット、Security Group、NAT Gateway、VPC Endpoint
- Fargate利用かECS on EC2か
- ECR、CI/CD、CloudWatch監視、バックアップ、障害時の復旧手順

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **基準構成の引き継ぎ** | ECS + 自前Device Channelの図と前提を移行 | 完了 |
| **Step 2** | **実行基盤・通信の深掘り** | ECS、ASP.NET Core、Device Channel、Nginxの配置を確認 | 完了 |
| **Step 3** | **周辺インフラの整理** | Network、IAM、Secrets、Auth、Observabilityを比較資料へ反映 | 完了 |
| **Step 4** | **データストア比較** | RDBとDynamoDB KVSの採用条件を確認 | 完了 |
| **Step 5** | **実装前検証** | ゲートウェイ通信、遅延、再接続、障害復旧を検証 | 次工程 |

---

## 決定事項

- 現時点の基準案はECS + 自前Device Channelとします。
- 基準案の深掘りは、このWorkspaceで行います。
- 親Workspaceの比較案は、選択肢と説明材料として残します。
- RDBを基準候補とし、DynamoDB KVSは採用条件を確認する比較対象とします。
- BalloonMeshの現行実装に合わせ、AWSの初期構成はALB + ECS Fargate + ASP.NET Core/Kestrelを基本とし、Nginxは置かない。
- 初期はControl ServerとDevice Channelを物理的に分離せず、一つのASP.NET Coreコンテナとして検証する。複数ECSタスク化は接続状態・命令状態の共有方式を決めてから行う。
- GatewayのWebSocket、RESTフォールバック、認証、ACK、再接続は、実装リポジトリの現状を基準に実機検証する。
- ALBは公開入口であって認証・認可の代替ではない。ECS Taskのprivate subnet、Security Group、WAF、Gateway個別認証、アプリケーション認可を組み合わせる。

---

## 深掘り完了時点の扱い

- [x] 基準図のC# / ASP.NET Core / Kestrel / Nginxの前提を確認する
- [x] Device Channelの接続方式候補を整理する
- [x] Secrets Manager、IAM、ECR、VPC、CloudWatchの配置を確認する
- [x] RDBとDynamoDB KVSの使い分けを確認する
- [x] Discord認証を管理者向けに使う場合の認証・権限フローを比較する
- [x] BalloonMesh実装リポジトリのAPI入口、Gateway接続管理、Mesh転送実装を確認する

このWorkspaceの細かな設計検討はここで止め、レビュー時は親Workspaceの2案資料へ戻す。実装前検証で新しい制約が出た場合だけ、該当する提案資料とこの記録を更新する。

## BalloonMesh確認後の次工程

- [ ] ALB経由の`wss://.../ws/gateway`接続、TLS、ping、切断、再接続を検証する
- [ ] Gatewayの認証方式と、ファームウェアのCA証明書検証を決める
- [ ] ALB mTLSまたは短命トークンのどちらでGatewayを認証するか決める
- [ ] ECS Taskをprivate subnetに置き、ALBからの必要ポートだけを許可する
- [ ] WAF Managed Rulesとレート制限、APIの利用者認証・認可を検証する
- [ ] Protocol CのACK・再送・命令到達状態を定義する
- [ ] 1タスク構成でのデプロイ時命令欠落を確認する
- [ ] 複数タスク化する場合のGateway接続状態・命令状態の共有方式を決める
