# BalloonMesh実装確認とAPI公開入口の設計整理

更新日: 2026-11-08  
対象: `actbit/BalloonMesh` 実装リポジトリ、ECS + 自前Device Channel構成

## 1. 確認したもの

GitHubの実装リポジトリを確認した。

- リポジトリ: [actbit/BalloonMesh](https://github.com/actbit/BalloonMesh)
- 確認時点のHEAD: `593fc169f7d5d910a29721a4d2ef9bb1ff19f186`
- 確認時点のコミット: `Document SvelteSharp git submodule setup`
- 確認範囲: README、サーバ、Gatewayファームウェア、Mesh実装、共有プロトコル定義、テストプロジェクト、設計判断メモ

ローカル環境には `dotnet` コマンドがないため、`dotnet test` は実行できていない。以下はソースコードとドキュメントの静的確認結果であり、ビルド成功や実機動作を保証するものではない。

## 2. BalloonMeshの現在の実装像

現時点のサーバは、論理的にはControl ServerとDevice Channelを分けて考えているが、実装上はASP.NET Coreの一つのプロセスにまとまっている。

| 経路 | 現在の実装 |
| --- | --- |
| Web UI | ASP.NET Coreが`/`で配信 |
| Web画面からの監視 | SignalRの`/hubs/monitor` |
| Gateway常時接続 | WebSocketの`/ws/gateway` |
| API | `/api/...`のREST API |
| Gateway代替経路 | イベント送信`POST /api/gateway/{id}/events`、命令取得`GET /api/gateway/{id}/commands?waitMs=...` |
| 状態・接続管理 | 現在はサーバプロセス内メモリ中心 |
| 永続データ | PostgreSQLを利用する構成 |

したがって、AWS上の初期構成では「Control Server用コンテナ」と「Device Channel用コンテナ」を分けるより、まず一つのASP.NET Coreアプリケーションを一つのコンテナでECS Fargateへ載せる方が、現実の実装と一致する。物理分割は、接続数・デプロイ頻度・障害分離の要求が出てから行う。

## 3. 現在のAPI入口

### 3.1 GatewayからサーバへのWebSocket

Gatewayは`/ws/gateway`へ接続し、最初のテキストフレームで次のようなhelloを送る。

```json
{"type":"hello","gatewayId":"gateway-a","firmware":"..."}
```

その後、Meshで受信したデータをJSONで送る。現在の形は、Meshの送信元・宛先・Opcode・ペイロード・RSSI・TTLをサーバへ渡す透明転送である。

```json
{
  "type": "mesh",
  "src": 4097,
  "dst": 49152,
  "opcode": "...",
  "payload": "...",
  "rssi": -62,
  "ttl": 7
}
```

サーバからGatewayへは、同じくJSONで宛先、Opcode、16進ペイロード、TTLを渡す。

```json
{
  "type": "mesh",
  "dst": 4097,
  "opcode": "...",
  "payload": "...",
  "ttl": 7
}
```

この時点では、Gatewayのhelloで`gatewayId`を自己申告しているだけで、認証やGatewayごとのTLSクライアント証明書検証は実装されていない。また、Protocol CとしてのACKや受信確認も未実装である。

### 3.2 HTTPフォールバック

WebSocketに接続できない場合の補助経路として、次のHTTP APIが実装されている。

- `POST /api/gateway/{id}/events`: Gatewayからイベントを送信
- `GET /api/gateway/{id}/commands?waitMs=10000`: Gatewayが命令を取得

これは初期接続確認や一時的なフォールバックには使えるが、LED予約を確実に届けたことを意味するACKではない。サーバが「送信した」ことと、Gateway・Meshノードが「受信して処理した」ことは別に扱う必要がある。

## 4. 接続管理と、AWSに載せる際の注意

現在の`GatewayRegistry`はサーバ内のシングルトンであり、Gateway接続をプロセス内の辞書で管理している。各Gateway向けの送信キューは容量2048で、満杯時は古い項目を捨てる設定になっている。

このため、現状のままECS Serviceを複数タスクへ増やすと、次の問題が起こる。

1. GatewayがTask Aへ接続しているのに、命令がTask Bへ到着する。
2. TaskごとにGateway接続一覧が異なる。
3. プロセス再起動で接続状態と送信待ちキューが消える。
4. 2048件のキューがあふれたとき、古い命令が捨てられたことをアプリケーション上で確認できない。

したがって、初期実装は「1 ECS Service、1タスク以上、各タスクに1つのアプリコンテナ」とし、まずはALBのWebSocket維持と再接続を検証する。複数タスクにする前に、少なくとも次のいずれかを設計する。

- Gatewayを特定のTaskへ固定する仕組み
- Gateway接続情報を共有するDevice Channel層
- 命令を共有キューへ永続化し、接続中Taskが取り出す仕組み
- Gateway側の再接続時に未確認命令を再取得する仕組み

「各Gatewayへの同一命令の配信」と「到達確認」は別の責務であり、現在の実装は前者を優先したプロトタイプである。

## 5. AWSのAPI受け口の初期推奨

現時点の実装にはWebSocket、SignalR、RESTが同じASP.NET Coreプロセスに存在するため、初期のAWS入口は次の構成を推奨する。

```text
ブラウザ
  ├─ app.example.jp   -> CloudFront -> 非公開S3（静的Web）
  ├─ api.example.jp   -> ALB -> ASP.NET Core / Kestrel
  └─ monitor          -> ALB -> SignalR / WebSocket

Gateway
  └─ wss://channel.example.jp/ws/gateway
       -> ALB（HTTPS listener）
       -> ECS Fargate private subnet
       -> BalloonMesh.Server :5080

ECS
  └─ 初期は1サービス・1コンテナ。PostgreSQLはRDS。
```

### 5.1 Nginxは初期構成に入れない

AWS案では、NginxをECSタスク内の前段に置かず、ALBを公開入口にする。TLS終端、HTTPからHTTPSへのリダイレクト、ヘルスチェック、WebSocketのUpgradeはALBに任せ、Kestrelへ転送する。

ALBはWebSocketをネイティブに扱え、HTTPSリスナーでTLSを終端できる。WebSocket接続を使うため、ALBのアイドルタイムアウトとアプリケーション側のハートビートをセットで検証する。ALBのアイドルタイムアウトの初期値は60秒であるため、Gatewayが15〜30秒程度のpingまたはheartbeatを送る前提で、実測後に120〜300秒程度へ調整する。設定を伸ばすだけではなく、切断・再接続・復旧の挙動を確認する。

ただし、ALBを置くこと自体がAPIの認証・認可を完了させるわけではない。ALBは公開入口と転送の境界であり、APIの利用者権限、Gatewayの本人性、Mesh宛先の制限、命令の重複・再送はアプリケーション側でも検証する必要がある。

### 5.2 CloudFrontは静的Webだけ

CloudFrontは非公開S3の静的ファイル配信に使い、APIとGateway WebSocketはキャッシュさせない。APIとGatewayの接続先を分ける場合も、最初は同じALB、同じASP.NET Coreサービスへ向ければよい。

### 5.3 API Gatewayを初期入口にしない理由

API GatewayはHTTP APIやWebSocket APIとして利用できるが、現在の実装はサーバ側にGateway接続を保持する自前WebSocketサーバである。API Gateway WebSocketへ変更する場合は、ルート、接続管理、バックエンド呼び出し、再送・ACKの設計を作り直す必要がある。

そのため、初期は既存の`/ws/gateway`を変更せずALBへ載せ、API Gatewayは次の条件が出た場合に再評価する。

- WebSocket接続管理をAWSマネージドサービスへ移す
- 接続・ルーティング・認証をAPI Gatewayのルート設計へ寄せる
- Gateway数が増え、接続管理をアプリから切り離す
- Private integrationや別のイベント駆動構成へ移行する

## 6. 既存の仕様との対応

実装リポジトリには、これまで会話で確定した仕様のうち、次の部分がすでに反映されている。

- LED時刻を40bit little-endian tickで扱う
- LED予約キューの上限を512件とする
- 同一時刻のLED予約を上書きする
- RESETのcutoffを保持し、古い予約を拒否する
- 共通測位サイクルを180秒 + 0〜30秒のランダム時間とする
- FTM成功局数に応じてBLE近隣探索を条件付きで行う
- FTM報告をサーバで10秒後に初回計算し、30秒まで再計算する
- GatewayはMesh報告を集約せず、サーバへ透明転送する

一方、次の項目は設計判断メモに暫定値または未実装として残っている。

- Vendor Company ID、Opcodeの正式割当
- FTM_REPORTの4バイトtimestampの正式な単位・起点
- NEIGHBOR_REPORTの2件/パケット形式の正式確定
- LED_CANCELのtombstoneと再登録競合の扱い
- Gateway認証、TLS証明書検証、Meshのプロビジョニング・鍵配布
- Protocol CのACK、再送、命令到達確認

暫定実装の値を、会話で確定した振る舞いそのものと混同しない。特にCompany IDとして一時値が置かれている点、FTM timestampがLED tickの下位32bitとして扱われている点は、量産・相互接続前に再決定する。

## 7. セキュリティ上の判断

「ALBからコンテナ内のASP.NET Coreへ転送する」という配置自体に、直ちに採用できない問題はない。一方で、現行実装には認証・認可とTLS検証が未実装の部分があるため、セキュリティ条件を満たさないまま公開してはいけない。

必要な防御を、配置する場所ごとに分けて整理する。

| 対象 | 主なリスク | 初期に必要な対策 | 主な担当 |
| --- | --- | --- | --- |
| ALB | 不正なHTTP要求、過剰なリクエスト | HTTPS listener、WAF、レート制限、適切なサイズ・タイムアウト制限 | AWS構成 + アプリ |
| ECS Task | タスクへの直接到達 | private subnet、public IPなし、ALBのSecurity Groupからのみ受信 | AWS構成 |
| Gateway接続 | `gatewayId`のなりすまし、不正Gatewayの接続 | mTLSまたは短命トークン、helloの識別子と認証情報の結び付け | Gateway + サーバ |
| Gateway TLS | 中間者攻撃、偽サーバへの接続 | GatewayのCA検証を必須化し、`skip_cert_common_name_check`や`setInsecure()`の本番経路を廃止 | Gateway |
| API | 未認証のLED操作、権限越境 | 利用者認証、会場・グループ単位の認可、管理APIと観客APIの分離 | ASP.NET Core |
| Mesh命令 | 不正Opcode/DST、再送・リプレイ | Opcode/DSTの許可リスト、ペイロード検証、命令の重複排除・有効期限 | ASP.NET Core + Gateway |
| 秘密情報 | 秘密鍵・トークンの漏えい | Secrets Manager、タスクIAMロール、ログへの秘密情報非出力 | AWS構成 + アプリ |

GatewayをmTLSで認証する場合、ALBのmTLS verify modeでクライアント証明書を検証し、証明書の識別情報をアプリケーションのGateway登録情報と対応付ける構成が候補になる。mTLSを採用しない場合も、`gatewayId`だけを認証情報として扱わず、短命トークンまたは署名付き接続情報を別途必要とする。

現状のまま公開すると、少なくとも次を補う必要がある。

- Gateway helloの自己申告だけに依存しない認証
- Gatewayごとの資格情報、またはmTLSクライアント証明書
- TLS証明書を検証するファームウェア設定。現在はCA証明書がない場合に検証を無効化する経路がある
- Gateway IDの許可リストと、接続後に送信できるMesh宛先の制限
- REST APIの認証・認可・レート制限
- `gatewayId`、Mesh SRC/DST、Opcode、命令ID、接続ID、受信時刻を含む相関ログ
- WebSocket切断、再接続、送信キュー破棄、ACKタイムアウトのメトリクス
- 送信済み、Gateway受信済み、Mesh送信済み、ノード適用済みを区別する状態

AWSでは、ALBアクセスログやCloudWatchを利用できるが、WebSocketの接続中イベントを通常のHTTPリクエストログだけで追跡する設計にはしない。アプリケーション側で接続IDと状態遷移を記録する。

ALBとECS Taskの間をHTTPにする構成も可能だが、機密性を強く要求する場合はバックエンドもTLSで再暗号化する。少なくとも、ECS Taskをprivate subnetに置き、TaskのSecurity GroupがALBのSecurity Groupからの必要ポートだけを許可することを初期条件とする。AWS WAFはALBに関連付けられるため、公開APIにはAWS Managed Rulesとレート制限を適用する。ただし、WAFは利用者権限やLED命令の意味を検証しないため、アプリケーション認証の代替にはならない。

## 8. 実装前に確認する順番

1. ローカルまたは検証AWS環境で、ALB経由の`wss://.../ws/gateway`接続を確認する。
2. Gatewayの証明書検証を有効にし、証明書不正時に接続を拒否できることを確認する。
3. WebSocketのping、切断、再接続、アプリ再起動時の再接続を確認する。
4. 同じ命令を複数Gatewayへ送ったときの重複、到着順逆転、Mesh側の再送を記録する。
5. 1タスク構成で、Gateway接続中にデプロイ・タスク交換が発生した場合の命令欠落を確認する。
6. その後に、複数ECSタスク化に必要な接続・命令状態の共有方式を決める。
7. 最後に、認証、ACK、再送、命令の永続化を含むProtocol Cの正式スキーマを固定する。

## 9. 参照資料

- [BalloonMesh README](https://github.com/actbit/BalloonMesh/blob/main/README.md)
- [BalloonMesh decisions](https://github.com/actbit/BalloonMesh/blob/main/docs/decisions.md)
- [AWS Application Load Balancer listeners](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-listeners.html)
- [AWS Application Load Balancer attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html)
- [Amazon ECS service load balancing](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service-load-balancing.html)
- [Amazon API Gateway WebSocket API overview](https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-websocket-api-overview.html)
- [AWS WAF rate-based rule](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based.html)
- [Application Load Balancer mutual TLS](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/mutual-authentication.html)
- [Network security best practices for Amazon ECS](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/security-network.html)
- [AWS Well-Architected Security Pillar](https://docs.aws.amazon.com/wellarchitected/latest/security-pillar/)
