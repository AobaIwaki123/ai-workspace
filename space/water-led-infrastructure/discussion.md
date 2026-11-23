# 水上LED演出システムのインフラ検討 ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、水上LED演出システムのインフラ検討に関する目的、ロードマップ、議論の経緯、進捗を記録・管理します。

---

## 目的・ゴール

- 約20個の水上LED機器を、現地のBluetooth Meshとクラウド側の制御基盤で動的に制御するための全体像を整理します。
- メンバーへインフラ案を提示する前に、責務・境界・通信経路・初期採用案・実装前検証項目を共有できる状態にします。
- 全体像をまとめるトップレベルのノートは3枚に限定します。比較案は `note/proposals/` に置き、基準案の深掘りは専用Workspaceに分けます。

このWorkspaceでのインフラ壁打ちは、レビュー用の2案へ整理するところまで完了しました。ここでは採用案を一つに固定せず、自宅Kubernetes案とクラウド完結案を同じ前提で比較します。残す作業は、レビュー後の選定と、機器・SDK・遅延・通信断など資料だけでは確定できない実装前検証です。

共有用のレビュー資料は、独立repoの[water-led-infrastructure-proposal](../water-led-infrastructure-proposal/README.md)へ切り出しています。GitHubではIssueを入口にし、詳細はrepo内のMarkdownを参照する運用にします。

## 現時点の前提

- 管理画面と観客画面から、現地へ任意の指示を届けます。
- 現地には、クラウドとBluetooth Meshを橋渡しする `Venue Gateway` を置く前提です。
- ウェーブ演出の細かな実行は、インターネット経由の都度制御ではなく、現地側で実行する案を基本仮説とします。
- 提案資料は、自宅Kubernetes基盤に載せる案と、AWSで完結する案の2案に絞ります。ECS + 自前Device Channelはクラウド完結案の内部構成です。
- 静的ファイルは、クラウド完結案ではS3 + CloudFront、自宅Kubernetes案ではKubernetes上のWeb配信を基本とします。
- API入口は、自宅Kubernetes案では既存のIngress Controller、クラウド完結案ではApplication Load Balancerを候補とします。
- DBパスワードや外部APIキーなどの秘密情報は、クラウド完結案ではAWS Secrets Manager、自宅Kubernetes案ではKubernetes SecretをGitへ平文保存しない運用を候補とします。
- 状態ストアは両案ともRDBを第一候補とし、DynamoDB KVSは初期提案から外して将来の比較材料に残します。
- 利用者認証はOIDCに固定せず、Discord OAuth2/OIDCの直接利用、Amazon Cognito User Pool、既存OIDCプロバイダーを比較します。
- 管理者と観客で認証方式・セッション方式を分けられる前提で検討します。
- 認証は、管理者と観客を分けて比較します。初期提案は管理者をDiscord OAuth2/OIDC、観客をイベント単位のゲストセッションとし、Cognito・メールOTP・Passkeyは代替案として記載します。
- CloudFrontはクラウド完結案の静的Web配信だけに使い、API・命令配送をキャッシュしません。DNSは既存サービスでサブドメインを運用し、Route 53は使いません。
- EC2、Lambda、自宅Kubernetes、IoT Core、RDB、KVSなどは、要求が変わった場合に説明できるよう候補として残します。
- QRQueueは、Webアプリ、リアルタイム通信、DB、デプロイ運用を考える参考資料です。

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **全体像の固定** | スコープ、用語、論理アーキテクチャを3枚に整理 | 完了 |
| **Step 2** | **個別案の理解** | 実行基盤・通信・データストアの代表案を比較 | 完了 |
| **Step 3** | **メンバーレビュー資料** | 全体像、初期採用案、却下条件を確認できる状態にする | 完了 |
| **Step 4** | **実装前検証** | ゲートウェイ通信、遅延、再接続、Bluetooth Meshを検証 | 次工程 |

---

## 整理方針 (ADR一覧)

- 初期レビューまで、設計資料は3枚のノートに限定する。
- 論理設計ではAWS製品名を固定せず、役割名で表現する。
- クラウド制御層と現地ゲートウェイを分離して扱う。
- 提案資料のレビュー対象は、自宅Kubernetes案とクラウド完結案の2案とする。
- どちらの案でも、クラウドと会場の責務を分離し、Venue Gatewayが外向きにDevice Channelへ接続する構造を共通前提とする。
- `OIDCプロバイダー`は論理的な認証枠として扱い、Discordはその具体的な候補として比較する。
- Route 53は使わず、利用中のDNSサービスでCloudFront、ALB、IngressのサブドメインCNAMEを管理する。ルートドメインや高度なDNS機能が必要になった場合だけ再評価する。
- アプリケーション前段のNginxは必須にせず、自宅Kubernetesでは既存のIngress Controller、クラウド完結ではALBを優先する。
- RDBを第一候補とし、DynamoDB KVSは初期提案から外して将来の再評価条件だけを残す。
- [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh)の実装を確認した。現行サーバはASP.NET Coreの一つのプロセスにREST、SignalR、Gateway WebSocketを持つため、AWS初期入口はALB、Nginxなしを基本とする。
- BalloonMeshの実装確認とAPI入口の整理は、[ECS + 自前Device Channelの深掘りノート](../water-led-ecs-device-channel/note/02_balloonmesh_implementation_and_api_ingress_review.md)に記録する。
- Firmwareの詳細は、[BalloonMesh Firmware専用Workspace](../water-led-balloonmesh-firmware/discussion.md)で管理する。
- ALBは通信の公開入口であり、認証・認可を自動で完了させるものではない。Gateway個別認証、ECS Taskのprivate subnet、Security Group、WAF、アプリケーション認可を初期条件として扱う。

---

## 壁打ち完了時点の確認

- [x] `note/01_scope_and_assumptions.md` の前提・未決定事項をレビュー
- [x] `note/02_logical_architecture.md` の責務と通信経路をレビュー
- [x] `note/03_infrastructure_comparison.md` と個別提案を確認
- [x] [ECS + 自前Device Channel深掘りWorkspace](../water-led-ecs-device-channel/discussion.md)でクラウド案の論点を確認
- [x] 管理者・観客それぞれの認証方式を比較
- [x] CloudFrontの料金・キャッシュ・利用体験を確認
- [x] 自宅Kubernetes案とクラウド完結案へ整理する方針をADRへ記録
- [x] 実装リポジトリBalloonMeshのAPI、Gateway WebSocket、状態管理、AWS入口候補を確認

## 次工程へ残す実装前検証

- [ ] ゲートウェイのWebSocket、TLS、再接続、ハートビートを実機またはSDKで確認
- [ ] Bluetooth SIG Meshのモデル、ACK、再送、時刻同期、通信断時のローカル継続を確認
- [ ] 自宅Kubernetes案とクラウド完結案のどちらを採用するかレビューで決定
- [ ] RDSバックアップ・復元、秘密情報ローテーション、CloudWatchアラームを試験
- [ ] Discordの認可コードフロー、観客ゲストセッション、権限境界をE2Eで確認
- [ ] メンバーから要求・運用条件のレビューを受け、必要な差分だけ3枚のノートへ反映
- [ ] BalloonMeshをALB + ECS Fargateへ載せ、WebSocket・TLS・再接続・タスク交換を検証
- [ ] Gateway認証、CA検証、利用者APIの認証・認可、WAFレート制限を検証
