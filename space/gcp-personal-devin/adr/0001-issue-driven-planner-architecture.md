# ADR 0001: GitHub Issue 駆動・月 $10 制限の個人用 Devin 的プランナー基盤

- **ステータス**: 承認済み（Accepted）
- **日付**: 2026-12-12

---

## 1. コンテキスト（背景と制約）

GCP リソースを用いて個人用の自律型コーディングエージェント（Devin 的ワークフロー）を構築するにあたり、以下の要件・制約が確定した。

1. **月間 $10 制限での運用**: 予算感覚をつかむ初期フェーズとして、月間 $10 の上限内で安全に運用したい。
2. **体験スコープ（プランニング重視）**: いきなりコード変更・PR 作成まで自動実行するのではなく、「**ざっくりしたフィードバック（FB）・要望から、コードベースを調査して実行計画を策定するまで**」を自動化したい。
3. **入口の選定**: GitHub Issue 駆動を主軸とする。将来 Discord 等から起動したくなった場合も、アプリ側から GitHub API で Issue を起票するだけで連携できるため、GitHub Issue を単一のタスクキューとする。
4. **LLM の課金経路**: GCP クレジットを保有しているため、LLM 推論も GCP 内（Vertex AI / Gemini API）で完結させる。

---

## 2. 決定事項 (Decision)

### 2.1 コンピュートおよびトリガー構成

- **入口（トリガー）**: **GitHub Issue + GitHub Actions**（ラベル付与 `agent:plan` または `/plan` コメントで起動）
- **認証**: **GCP Workload Identity Federation (WIF)** による OIDC キーレス認証（サービスアカウント JSON キーを発行しない）
- **実行環境**: **Cloud Run Jobs**（公開 HTTP エンドポイントを持たず、待機時コスト 0 円のスケールトゥゼロ構成）

### 2.2 LLM バックエンド

- **Vertex AI (Gemini)** を利用し、コンピュート（Cloud Run Jobs）と LLM の双方を **GCP ネイティブの Spend Cap Budgets 対象サービス**に統一する。
- コードベース探索・計画策定の主力にはコスト効率の高い Flash 系モデルを用い、必要時のみ上位モデルを選択する。

### 2.3 月間 $10 制限の多層防御設計

Spend Cap Budgets はクレジット適用前の定価ベース（`EXCLUDE_ALL_CREDITS`）で集計されるため、GCP クレジット利用中でも設定上限で自動一時停止が機能する。以下の配分で多層防御を敷く。

| 層 | 対象 | 設定値 |
| :--- | :--- | :--- |
| **課金層 (Spend Cap)** | Vertex AI / Gemini API | 月間 **$8**（集計ラグを考慮し必要に応じ $7 に調整） |
| **課金層 (Spend Cap)** | Cloud Run (Jobs) | 月間 **$2**（月次無料枠により実質 $0〜$1 未満見込み） |
| **課金層 (Alert)** | 専用プロジェクト全体 | 月間 **$10** アラート（50% / 80% / 100% 通知） |
| **クォータ層** | Vertex AI TPM / RPM | 対象リージョンの上限を最小限へ引き下げ |
| **コンピュート層** | Cloud Run Jobs | `--task-timeout=15m`、`--max-retries=0` |
| **エージェント層** | プランナー実行ループ | 読み取り専用ツール限定、最大ターン数 15、1 タスク上限 $0.30〜$0.50 |

### 2.4 専用 GCP プロジェクトの分離

既存プロジェクトへの影響（Spend Cap や予算超過時の自動停止等）を完全に遮断するため、専用の GCP プロジェクト `aoba-personal-devin-202612` を新規作成して隔離する。

---

## 3. 採用しなかった代替案と理由

- **GCE + OpenHands 構成**: Docker-out-of-Docker や Web UI は魅力的だが、GCE は Spend Cap Budgets の対象外であり、常時起動やディスク維持費のリスクがある。また MVP スコープ（計画策定のみ）に対して過剰構成となるため見送った。
- **Discord 常駐 Bot（Gateway / WebSocket）**: 常時起動インスタンスが必要になり待機コストが発生する。GitHub Issue を単一の入口にしておけば、将来 Discord から Issue 起票のみを繋ぐ形で疎結合に拡張できるため、MVP では対象外とした。
- **Cloud Run Service による Webhook 直接受信**: インターネット公開 URL と Webhook 署名検証の運用が必要になる。GitHub Actions + WIF から Cloud Run Jobs を直接起動する構成の方が攻撃面が小さく管理コストも低い。

---

## 4. 結果と今後の影響

- **メリット**: 待機コスト 0 円、公開エンドポイント 0、長期鍵 0 のセキュアかつ極小コスト構成で MVP を検証できる。
- **トレードオフ**: 対話的なリアルタイム Web UI は持たず、GitHub Issue コメントベースの非同期 UX となる。実装フェーズ（PR 自動作成）へ拡張する際は、承認ラベル（例: `agent:implement`）をトリガーにした別ジョブとして段階的に追加する。

---

## 5. 参考資料

- [Google Cloud - Workload Identity Federation with GitHub Actions](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [Google Cloud Run Jobs Overview](https://cloud.google.com/run/docs/create-jobs)
- [Google Cloud Billing - Budgets and Spend Caps](https://cloud.google.com/billing/docs/how-to/budgets)
