# GCP リソースを用いた個人用 Devin 的基盤の構成比較とコスト感調査

## 1. 調査の目的

Google Cloud (GCP) リソースを用いて、個人用の自律型コーディングエージェント（Devin 的なワークフロー）を構築するにあたり、以下を整理する。

1. 個人用 Devin 的基盤に必要なコンポーネントの分解
2. GCP コンピュート選択肢（Cloud Run Jobs / GCE / Cloud Workstations）の比較
3. 個人利用ベースでの月額コスト感（コンピュート費用 vs LLM 推論費用）

---

## 2. 「個人用 Devin 的基盤」のコンポーネント分解

Devin に代表される自律型コーディングエージェントは、通常の Web アプリと異なり「**エージェントが任意のシェルコマンドを実行し、リポジトリを編集・テストできる隔離されたサンドボックス環境**」を必要とする。

| 層 | 役割 | 個人用での主な選択肢 |
| :--- | :--- | :--- |
| **トリガー / UI** | タスク指示の受付、進捗確認、承認 | GitHub Issue / PR コメント、Discord / Slack Bot、OpenHands Web UI |
| **オーケストレータ / エージェント本体** | 計画立案、ツール呼び出し、編集・テストのループ制御 | ヘッドレス CLI（Claude Code, Gemini CLI, Codex CLI 等）または OSS プラットフォーム（OpenHands, SWE-agent） |
| **実行サンドボックス** | コードのクローン、ビルド、テスト実行の隔離環境 | コンテナ（Cloud Run Jobs / Docker）、専用 VM（GCE Spot / 標準 VM） |
| **LLM 推論バックエンド** | コード読解・生成・デバッグ判断 | GCP Vertex AI（Gemini 系、Model Garden）、外部 API（Anthropic, OpenAI 等） |
| **シークレット / 状態保存** | GitHub Token、API キー、ログ保管 | Google Secret Manager、Cloud Storage (GCS) |

---

## 3. GCP コンピュート選択肢の比較

個人用で「予算感覚がつかめない状態から小さく始める」観点で、GCP の主要 3 構成を比較する。

| 比較項目 | パターン A: Cloud Run Jobs + ヘッドレス CLI | パターン B: GCE 単一 VM (オンデマンド起動) + OpenHands | パターン C: Cloud Workstations |
| :--- | :--- | :--- | :--- |
| **概要** | タスク単位でコンテナを起動し、CLI エージェントが修正・PR 作成して終了 | GCE VM 上で Docker Compose により OpenHands と子サンドボックスコンテナを稼働 | GCP マネージドなクラウド開発環境クラスタ上でエージェントを稼働 |
| **アイドル時コスト** | **0 円**（スケールトゥゼロ） | VM 停止時は**ディスク代のみ**（50GB SSD で月数ドル程度） | **高額**（クラスタ維持費 $0.20/時間 ≒ 月約 $146 が常時発生） |
| **Docker-in-Docker (DooD)** | 不可（単一コンテナ内で完結させる必要あり） | **可能**（`/var/run/docker.sock` 経由で OpenHands のサンドボックス起動に対応） | 可能 |
| **最大実行時間** | タスクあたり最大 168 時間（7 日間。初期設定は 10 分〜30 分等に制限推奨） | 標準 VM は無制限、`maxRunDuration` で自動停止設定可能（Spot VM は最大 24 時間） | 非アクティブ時の自動停止タイムアウト設定可能 |
| **GCP Spend Cap 対象** | **対象**（Cloud Run は Spend Cap Budgets の対象サービス） | **対象外**（GCE はアラート＋自動停止・クォータ・`maxRunDuration` で防衛） | **対象外** |
| **Devin 的な UI 体験** | 非同期バッチ型（GitHub PR やチャット通知中心） | フル機能 Web UI（ブラウザ上で進捗・シェル確認が可能） | IDE / Web ベース開発環境向き |
| **個人初期検証への適性** | **最有力**（コスト上限をかけやすく最小構成） | **有力**（OpenHands の UI 体験が欲しい場合。手動/自動停止運用が前提） | **非推奨**（個人検証には固定費が高すぎる） |

### 補足: Cloud Run Service で OpenHands をそのまま動かさない理由

OpenHands はタスクごとに独立した Docker コンテナ（Runtime サンドボックス）を動的に起動する設計（Docker-out-of-Docker）を基本としている。標準の Cloud Run コンテナ内ではネストされた Docker デーモンを動かす制約が大きいため、OpenHands をセルフホストする場合は **GCE 単一 VM + Docker Compose** が公式・コミュニティともに最も現実的な構成となる。逆に、単一コンテナ内で完結するヘッドレス CLI エージェント（リポジトリを clone し、言語ランタイムでテストを回して `gh pr create` する構成）であれば、**Cloud Run Jobs** と極めて相性が良い。

---

## 4. コスト感の試算（予算感覚の把握）

以下は `us-central1` 等のベースラインリージョンにおける公開定価をもとにした概算である（リージョンや最新の料金改定により変動するため、構築時は公式料金ページを確認すること）。

### 4.1 コンピュート費用の目安

| リソース | 単価目安（us-central1 基準） | 個人利用シナリオの月額目安 |
| :--- | :--- | :--- |
| **Cloud Run Jobs** (2 vCPU / 4 GiB) | CPU 約 $0.000018〜$0.000024 / vCPU-秒、メモリ 約 $0.000002〜$0.0000025 / GiB-秒（月次無料枠あり: 18万 vCPU-秒、36万 GiB-秒） | 1 タスク 15 分 × 月 30 回（計 7.5 時間）なら**無料枠内〜$1 未満** |
| **GCE `e2-standard-2`** (2 vCPU / 8 GiB) オンデマンド | 約 $0.067 / 時間（常時稼働で約 $49 / 月） | 1 日 2 時間 × 30 日（月 60 時間）起動なら**約 $4 / 月** + ディスク代 |
| **GCE `e2-standard-2` Spot VM** | 約 $0.038〜$0.040 / 時間（常時稼働で約 $28 / 月） | 月 60 時間起動なら**約 $2.4 / 月** + ディスク代（ただし途中中断あり） |
| **GCE 永続ディスク (pd-balanced 50 GB)** | 約 $0.10 / GB-月 | **約 $5 / 月**（VM 停止中も発生） |
| **Cloud Workstations** | クラスタ制御プレーン $0.20 / 時間 + 稼働時管理費 $0.05 / vCPU-時間 + GCE/Disk | クラスタ維持だけで**約 $146 / 月〜** |

### 4.2 LLM 推論コストの目安（最大の変動要因）

自律コーディングエージェントは、ファイル読み込み・コマンド出力・エラー再試行を何ターンも繰り返すため、通常のチャットよりも入力トークン数が急増しやすい。

- **Vertex AI Gemini 2.5 Pro の目安**: 入力 $1.25 / 1M トークン、出力 $10.00 / 1M トークン（Context Caching 利用時はキャッシュ読み込みが大幅に割引）
- **Vertex AI Gemini 2.5 Flash の目安**: 入力 $0.30 / 1M トークン、出力 $2.50 / 1M トークン

*注: モデル世代は随時アップデート・移行（Gemini 2.5 系から新世代モデルへの移行等）が行われるため、実運用時は最新のモデル料金表を確認すること。*

#### 1 タスクあたりのトークン消費イメージ（自律エージェント）

| タスク規模 | 想定ターン数 | 概算トークン消費（累計入力 / 出力） | Flash 相当の目安 | Pro 相当の目安 |
| :--- | :--- | :--- | :--- | :--- |
| **軽微な修正**（ドキュメント・小規模バグ） | 5〜15 ターン | 入力 100K〜300K / 出力 5K〜15K | $0.05〜$0.15 | $0.20〜$0.55 |
| **中規模実装**（機能追加・テスト修正） | 20〜50 ターン | 入力 500K〜1.5M / 出力 20K〜50K | $0.20〜$0.60 | $0.80〜$2.40 |
| **暴走 / 無限ループ時**（上限なし） | 100 ターン超 | 数 M〜数十 M トークン | 数ドル〜 | **数十ドル以上（危険）** |

### 4.3 トータル月額予算の感覚（個人利用・月 20〜30 タスク想定）

| 構成パターン | インフラ費（月） | LLM 推論費（月） | 合計目安（月） |
| :--- | :--- | :--- | :--- |
| **最小構成**: Cloud Run Jobs + Flash/軽量モデル中心 | $0〜$2 | $3〜$15 | **$5〜$20** |
| **標準構成**: Cloud Run Jobs または停止運用 GCE + Pro/上位モデル併用 | $5〜$12 | $15〜$40 | **$20〜$50** |
| **要注意構成**: GCE 24 時間起動しっぱなし + 上限なしループ | $55〜$150+ | $50〜$200+ | **$100〜$350+（要対策）** |

結論として、個人利用で予算をコントロールする鍵は「**インフラの常時起動を避けること**」と「**LLM ループに必ず回数・金額の上限をかけること**」の 2 点に集約される。

---

## 5. 参考資料（公式ドキュメント・一次情報）

- [Google Cloud Run Pricing](https://cloud.google.com/run/pricing)
- [Google Cloud Run Jobs - Configure task timeout](https://cloud.google.com/run/docs/configuring/task-timeout)
- [Google Compute Engine Pricing](https://cloud.google.com/compute/all-pricing)
- [Google Cloud Workstations Pricing](https://cloud.google.com/workstations/pricing)
- [Vertex AI Generative AI Pricing](https://cloud.google.com/vertex-ai/generative-ai/pricing)
- [OpenHands Official Documentation](https://docs.all-hands.dev/)
