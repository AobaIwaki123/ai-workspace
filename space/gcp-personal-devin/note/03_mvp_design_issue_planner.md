# MVP 設計書: GitHub Issue 駆動・実行計画策定エージェント

## 1. スコープ

本 MVP では、以下のワークフローを GCP（Cloud Run Jobs + Vertex AI）上で月間 $10 制限のもとに稼働させる。

- **入力**: GitHub Issue に書かれた「ざっくりしたフィードバック（FB）・要望・課題」
- **処理**: 対象リポジトリのコードベースを読み取り専用で調査し、実行計画を構造化して生成
- **出力**: 該当 GitHub Issue への実行計画コメント投稿 + ステータスラベル更新

※ コードの直接編集や PR 自動作成（実装フェーズ）は Phase 2 以降とし、まずは「計画の精度」と「1 タスクあたりの実トークンコスト」を安全に計測する。

---

## 2. システム構成とデータフロー

```mermaid
flowchart LR
    U["User / External App (Discord等からもIssue起票可)"] -->|"Issue作成 + agent:plan ラベル"| GH["GitHub Issue"]
    GH -->|"issues: labeled"| GHA["GitHub Actions"]
    GHA -->|"OIDC (WIF キーレス認証)"| IAM["GCP Workload Identity Pool"]
    GHA -->|"gcloud run jobs execute"| CRJ["Cloud Run Job (Planner)"]
    CRJ -->|"git clone --depth 1 / Issue取得"| GH
    CRJ -->|"推論 (Spend Cap $8/月)"| VAI["Vertex AI (Gemini)"]
    CRJ -->|"Secret取得 (GitHub Token)"| SM["Secret Manager"]
    CRJ -->|"実行計画コメント投稿"| GH
```

---

## 3. コンポーネント設計

### 3.1 トリガー層（GitHub Actions）

- **トリガー条件**:
  - `issues` イベントの `labeled`（ラベル名が `agent:plan` のとき）
  - 誤発火・外部からの不正起動を防ぐため、トリガー実行者（`github.actor`）をリポジトリオーナー本人に限定する。
- **Cloud Run Jobs への引き渡しパラメータ（`--update-env-vars` / `--args`）**:
  - `TARGET_REPO`（例: `owner/repo`）
  - `ISSUE_NUMBER`（対象 Issue 番号）
  - `MAX_TURNS`（デフォルト: `15`）
  - `MAX_BUDGET_USD`（デフォルト: `0.30`）

### 3.2 実行層（Cloud Run Jobs）

- **リソース設定**: `1 vCPU` / `2 GiB Memory`（コード読解と grep が中心のため軽量で十分）
- **タイムアウト・リトライ**:
  - `--task-timeout=15m`
  - `--max-retries=0`（失敗時の自動リトライによるトークン浪費を防止）
- **実行コンテナの責務**:
  1. Secret Manager（または実行時マウント）から GitHub Fine-grained PAT（対象リポジトリの `Contents: Read`, `Issues: Read & Write` のみ）を読み込む。
  2. GitHub API で Issue のタイトル・本文・既存コメントを取得する。
  3. 対象リポジトリのデフォルトブランチを `/tmp/repo` に `git clone --depth 1` する。
  4. Vertex AI（Google Gen AI SDK）に対し、読み取り専用ツール群（`list_files`, `search_text`, `read_file`）を提供して調査ループを実行する。
  5. ループ終了後、以下のテンプレート形式で実行計画（Markdown）を整形し、Issue にコメント投稿する。
  6. ラベル `agent:plan` を外し、`agent:planned` を付与して終了する。

### 3.3 出力フォーマット（実行計画コメント）

エージェントが Issue に投稿するコメントの標準構成を固定し、レビューと次フェーズ（実装）への引き継ぎを容易にする。

1. **背景・要望の整理**: ざっくりした FB を技術的な要件として言語化
2. **調査結果と影響範囲**: 関連ファイルパス・既存構造の要約
3. **実行計画（ステップ一覧）**: 具体的な変更手順と検証方法
4. **前提・曖昧な点（要確認事項）**: 実装に進む前に人間が判断すべき選択肢
5. **実行メタデータ（コスト可視化）**: 使用モデル、ターン数、入力/出力トークン数、概算コスト（USD）

---

## 4. セキュリティとコスト安全チェックリスト

- [ ] **実行者制限**: GitHub Actions で `if: github.actor == github.repository_owner` を必須化する（Public リポジトリでの第三者によるトリガー悪用を防止）。
- [ ] **最小権限トークン**: GitHub Token は対象リポジトリ限定かつ `Issues: Read & Write`、`Contents: Read` のみ付与する（`Contents: Write` は Phase 1 では付与しない）。
- [ ] **キーレス認証**: GitHub Actions から GCP への認証は WIF のみとし、SA JSON キーは発行しない。
- [ ] **Spend Cap の先行設定**: Cloud Run Jobs をデプロイする前に、専用プロジェクトに Spend Cap Budgets（Vertex AI $8 / Cloud Run $2）と全体 Budget Alert ($10) を設定完了させる。
- [ ] **実コストの毎時可視化**: Issue コメント末尾にトークン消費量と概算コストを必ず出力し、運用しながら予算感覚を定量的に把握する。

---

## 5. 参考資料

- [Google Cloud - Authenticate from GitHub Actions using Workload Identity Federation](https://cloud.google.com/iam/docs/workload-identity-federation-with-deployment-pipelines)
- [Google Cloud Run Jobs - Execute jobs with overrides](https://cloud.google.com/run/docs/execute/jobs)
- [Google Gen AI SDK Documentation](https://cloud.google.com/vertex-ai/generative-ai/docs/sdks/overview)
