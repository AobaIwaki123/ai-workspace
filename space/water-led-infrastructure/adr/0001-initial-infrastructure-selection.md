# ADR 0001: 水上LEDシステムの提案資料を2案へ整理する

- Status: Proposed for review
- Date: 2026-11-07

## Context

約20台の水上LED機器を、会場のBluetooth SIG Meshとクラウド側の制御アプリから動かす。初期段階では1会場・1台のVenue Gatewayを想定し、実演中の操作、通信断時のローカル継続、障害原因の追跡を優先する。

候補には、自宅Kubernetes、EC2、ECS、Lambda、AWS IoT Core、RDB、DynamoDB KVSがある。比較を細かく分けすぎるとレビュー対象が散るため、最終提案は「自宅Kubernetes基盤」と「AWSクラウド完結」の2案にまとめる。

## Decision

2案に共通する前提と、案ごとの主なリソースは次のとおりとする。

| 領域 | 共通前提 / 自宅Kubernetes案 | AWSクラウド完結案 |
|---|---|---|
| 実行基盤 | Control ServerとDevice Channelを同じクラスタ上で運用 | ECS on Fargate。1 Service / 1 Taskから開始 |
| 公開入口 | 既存のIngress Controller。アプリ前段のNginxは別に置かない | Application Load Balancer。Nginxは必須にしない |
| 静的Web | Kubernetes上で配信するか、既存の静的配信を利用 | S3 + CloudFront + S3 Origin Access Control。APIはキャッシュしない |
| DNS | 既存のDNSサービスでサブドメインCNAMEを管理 | 既存のDNSサービスでCloudFrontまたはALBのサブドメインCNAMEを管理。Route 53は使わない |
| 会場通信 | ゲートウェイ発のTLS付きWebSocket | ゲートウェイ発のTLS付きWebSocket |
| 状態・履歴 | RDB。自宅配置ではバックアップ・障害復旧の負担を明記 | RDS for PostgreSQLを第一候補 |
| 管理者認証 | Discord OAuth2/OIDCまたは既存IdP | Discord OAuth2/OIDCまたはCognito経由を比較 |
| 観客認証 | イベント・会場に限定した短期ゲストセッション | イベント・会場に限定した短期ゲストセッション |
| 秘密情報 | Kubernetes SecretをGitへ平文保存しない | AWS Secrets Manager |
| 監視 | クラスタのログ・メトリクス基盤 | CloudWatch Logs / Metrics / Alarms |

Control Serverは、受付・認可・状態更新をRDBへ記録した後、Device Channelへ命令を渡す。Device Channelはゲートウェイとの接続を扱う。具体的なACK、再送、Bluetooth SIG Meshのモデルは実装前検証で決める。

## Authentication boundary

`OIDCプロバイダー`は論理上の役割名であり、Discordはその具体的な実装候補である。初期はControl ServerをDiscordのOIDC relying partyとし、認可コードフロー、state、issuer、nonce、署名、expiryを検証する。Discordのユーザー識別子をアプリケーション内のユーザーIDへ保存し、GuildやRoleをそのまま権限とみなさない。

Amazon Cognito User PoolをDiscordの前段へ置く案は、複数のIdP、Cognito管理のログイン画面、Passkey、メールOTP、組織向けSSOが必要になった場合に再評価する。観客のイベント操作は本人確認が不要な範囲に限り、短期ゲストセッションとレート制限で扱う。

## Rejected or deferred alternatives

- EC2、Lambda、IoT Core、DynamoDB KVSは比較検討したが、最終2案の構成図からは外す。必要性が生じた場合の再評価候補として残す。
- 共有管理者パスワードは、個人単位の監査・失効・権限変更が弱いため提案しない。

## Revisit triggers

次のいずれかが発生したら、2案の比較結果を更新し、Device ChannelのService分離、IoT Core、DynamoDB、Cognitoを再評価する。

- 複数会場または複数ゲートウェイを同時運用する
- 1 Taskでは処理能力または可用性が足りない
- ゲートウェイ証明書の発行・失効・遠隔更新を標準化する
- 複数の外部IdP、MFA、Passkey、組織向けSSOが必要になる
- 現在状態・一時セッション・命令重複排除の書き込み量がRDBの運用限界に近づく

## References

- [Amazon CloudFront pay-as-you-go pricing](https://aws.amazon.com/cloudfront/pricing/pay-as-you-go/)
- [Restrict access to an Amazon S3 origin with OAC](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html)
- [Discord OAuth2](https://docs.discord.com/developers/topics/oauth2)
- [Discord OpenID Connect discovery](https://discord.com/.well-known/openid-configuration)
- [Amazon Cognito user pools](https://docs.aws.amazon.com/cognito/latest/developerguide/cognito-user-pools.html)
