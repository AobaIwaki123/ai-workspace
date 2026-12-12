# GCP 環境構築・作業ログ (Worklog)

本ドキュメントは、専用 GCP プロジェクトの作成および予算上限（$10 制限）・実行基盤セットアップの作業履歴を記録する。
※ 本リポジトリは公開設定のため、請求先アカウント ID、メールアドレス、プロジェクト番号、予算 ID、他プロジェクト名、認証トークン等の機微情報はマスクして記載する。

---

## 2026-12-12: 専用 GCP プロジェクトの作成・課金リンク・予算設定

### 1. 事前確認（認証アカウント・請求先アカウント・既存プロジェクト）

実行コマンド:

```bash
gcloud auth list
gcloud billing accounts list
gcloud projects list --limit=10
```

確認結果:
- アクティブアカウント: 認証済みアカウント（`<ACCOUNT_EMAIL>`）を確認。
- 有効な請求先アカウント（`OPEN: True`）が 3 件存在することを確認。

### 2. 専用 GCP プロジェクトの新規作成

既存プロジェクトと課金・Spend Cap の影響範囲を隔離するため、専用プロジェクトを作成した。

実行コマンド:

```bash
gcloud projects create aoba-personal-devin-202612 --name="Personal Devin Agent"
```

実行結果:
- ステータス: **成功（done）**
- プロジェクト ID: `aoba-personal-devin-202612`
- プロジェクト名: `Personal Devin Agent`

### 3. 請求先アカウントのリンク（クォータ上限対応を含む）

対象請求先アカウント（`<BILLING_ACCOUNT_ID>`、通貨: `JPY`）への初回リンク時に、1 請求先アカウントあたりのプロジェクト紐づけ数上限（5 件）による `QuotaFailure` が発生した。
ユーザー確認の上で、既存の未使用プロジェクト 1 件の請求紐づけを解除してから新規プロジェクトをリンクした。

実行コマンド:

```bash
gcloud billing projects unlink <UNUSED_PROJECT_ID>
gcloud billing projects link aoba-personal-devin-202612 --billing-account=<BILLING_ACCOUNT_ID>
```

実行結果:
- `aoba-personal-devin-202612`: `billingEnabled: true` を確認。
- 請求先アカウントの通貨コードが `JPY` であることを確認したため、月間 $10 制限は **1,500 JPY**（1 USD ≒ 150 JPY 換算）として設定する方針とした。

### 4. 必要最小限の API 有効化

実行コマンド:

```bash
gcloud services enable \
  run.googleapis.com \
  aiplatform.googleapis.com \
  artifactregistry.googleapis.com \
  secretmanager.googleapis.com \
  iamcredentials.googleapis.com \
  billingbudgets.googleapis.com \
  --project=aoba-personal-devin-202612
```

実行結果:
- 全 6 API の有効化が完了。

### 5. 月間予算アラート（1,500 JPY / クレジット控除前定価ベース）の作成

GCP クレジット消費分も含めて利用額を正確に検知するため、`--credit-types-treatment=exclude-all-credits` を指定してプロジェクト全体の月間予算アラートを作成した。

実行コマンド:

```bash
gcloud billing budgets create \
  --project=aoba-personal-devin-202612 \
  --billing-account=<BILLING_ACCOUNT_ID> \
  --display-name="personal-devin-monthly-1500jpy" \
  --budget-amount=1500JPY \
  --calendar-period=month \
  --credit-types-treatment=exclude-all-credits \
  --filter-projects=projects/<PROJECT_NUMBER> \
  --threshold-rule=percent=0.50 \
  --threshold-rule=percent=0.80 \
  --threshold-rule=percent=1.00
```

実行結果:
- 予算リソース `<BUDGET_ID>` の作成完了（月次 1,500 JPY、50% / 80% / 100% 通知）。

### 6. Spend Cap Budgets（自動一時停止）の REST API 経由設定（手動操作ゼロ）

`gcloud` CLI には専用フラグがないが、**Cloud Billing Budget REST API (`billingbudgets.googleapis.com/v1`)** の `spendCap` オブジェクト（`inputState: "CONFIGURED"`）を利用することで、Console での手動操作なしに Spend Cap を作成できた。

設定時の必須制約（実API検証で確認済み）:
- `budgetFilter.projects`: 単一プロジェクト（`projects/<PROJECT_NUMBER>`）
- `budgetFilter.services`: 単一サービス（Vertex AI: `services/C7E2-9256-1C43`、Cloud Run: `services/152E-C115-5142`）
- `budgetFilter.creditTypesTreatment`: `EXCLUDE_ALL_CREDITS`
- `budgetFilter.calendarPeriod`: `MONTH`
- `thresholdRules`: `0.5`, `0.8`, `1.0`（`CURRENT_SPEND`）の 3 件が必須
- `notificationsRule.enableProjectLevelRecipients`: `true` が必須（未指定だと HTTP 400 `Spend Caps must have project level notifications enabled` となる）

作成結果:
- `personal-devin-vertexai-cap-1200jpy`: **Vertex AI** 月間 **1,200 JPY** 上限（`spendCap.outputState: CONFIGURED`）
- `personal-devin-cloudrun-cap-300jpy`: **Cloud Run** 月間 **300 JPY** 上限（`spendCap.outputState: CONFIGURED`）

### 7. `AobaIwaki123/taite-board` 向け受け皿構築（Artifact Registry / 最小権限 SA / WIF）

対象リポジトリを `AobaIwaki123/taite-board`（Ribbon Clock）に確定し、GCP 側の受け皿リソースをすべて CLI で作成した。

1. **Artifact Registry リポジトリ（`asia-northeast1`）**
   - リポジトリ名: `agent-planner`（Docker 形式）
   - 自動クリーンアップポリシー: 最新 2 世代のみ保持（`keepCount: 2`、それ以外は自動削除）を設定し、無料枠 500MB 以内に収容。
2. **最小権限サービスアカウント（責務分離）**
   - `github-actions-trigger@aoba-personal-devin-202612.iam.gserviceaccount.com`: `roles/run.developer`（GitHub Actions から Cloud Run Jobs を起動する専用）
   - `planner-job-runner@aoba-personal-devin-202612.iam.gserviceaccount.com`: `roles/aiplatform.user` + `roles/secretmanager.secretAccessor`（Cloud Run Jobs 実行時の推論・シークレット参照専用）
3. **Workload Identity Federation (WIF)**
   - Pool: `github-actions-pool`（`global`）
   - OIDC Provider: `github-oidc-provider`（`https://token.actions.githubusercontent.com`）
   - 制限条件: `assertion.repository == 'AobaIwaki123/taite-board'` のみ許可
   - `github-actions-trigger` SA へ `roles/iam.workloadIdentityUser` を `AobaIwaki123/taite-board` の `principalSet` 限定でバインド完了。

### 8. プランナー最小実装のビルド・デプロイと E2E 初回検証 (`taite-board` Issue #279)

1. **最小実装の配置**:
   - `space/gcp-personal-devin/scripts/planner/` に `main.py`, `Dockerfile`, `requirements.txt`, `README.md`, `github-workflow-agent-plan.yml` を作成（外部依存は `google-genai` のみ、読み取り専用ツール 3 種 + 最大ターン数 15 + 1 タスク上限 $0.30 のガードレール付き）。
2. **コンテナビルド（Cloud Build）と Cloud Run Jobs デプロイ**:
   - `cloudbuild.googleapis.com` を有効化し、`gcloud builds submit` で `asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest` をビルド・Push（所要 1 分 7 秒）。
   - Cloud Run Job `taite-planner` をデプロイ（`1 vCPU`, `2 GiB`, `--task-timeout=15m`, `--max-retries=0`, SA: `planner-job-runner`）。
3. **E2E 検証で得られた実戦知見（2 点）**:
   - `gcloud` v549 で `gcloud run jobs execute --update-env-vars=...` を指定すると `Unknown name "priorityTier" at 'overrides'` で失敗するため、`gcloud run jobs update --update-env-vars=...` 後に `execute` する方式で回避。
   - Vertex AI 上の `gemini-2.5-flash` は 2026-10-20 にリタイア済みのため、`GCP_LOCATION=global` / `GEMINI_MODEL=gemini-3.5-flash` へ切り替えて正常動作を確認。
4. **初回 E2E 実行結果（`AobaIwaki123/taite-board#279`）**:
   - Execution ID: `taite-planner-2j72j`（所要 54 秒、ステータス: 成功）
   - 実績メトリクス: `gemini-3.5-flash` (`global`) / `15 / 15` ターン（`max_turns_reached` ガードレール作動）/ 入力 `286,177` トークン / 出力 `2,066` トークン
   - **概算実コスト**: **`$0.0910`（約 `13.65 JPY` / 1 タスク）** — 月間 1,500 JPY（≒ $10）上限で約 100 回以上実行可能なコスト感を確認。
   - テスト実行用に一時登録した Secret Manager シークレット（`github-token-temp`）は、実行完了後に Cloud Run Job から紐づけ解除し完全削除済み。

### 9. 統合コンテナ（1 イメージ × `MODE=plan/implement`）の構築と `taite-implementer` デプロイ

- コンテナを 2 種類に分けず、**1 イメージ（`python:3.12-slim-bookworm` + `go 1.27.3` + `node 26` + `git` + `ripgrep` + `make`）** に統一し、環境変数 `MODE` で `plan`（読み取り専用）と `implement`（編集・`make verify` 実行・ブランチ Push・PR 自動作成）を切り替える構成へ拡張した。
- 振り返り用の構造化 JSON ログ（`{"event": "agent_run", ...}`）を終了時に標準出力（Cloud Logging）へ 1 行出力する仕組みを追加した。
- Cloud Build で統合イメージをビルド（所要 1 分 56 秒）し、以下 2 つの Cloud Run Jobs をデプロイ完了。
  - `taite-planner`: `MODE=plan`, `1 vCPU / 2 GiB`, `MAX_TURNS=15`, `MAX_BUDGET_USD=0.30`
  - `taite-implementer`: `MODE=implement`, `2 vCPU / 4 GiB`, `MAX_TURNS=20`, `MAX_BUDGET_USD=0.50`

### 10. `fetch_x_post` ツール追加と `taite-implementer` E2E 実装 PR 自動作成 (`taite-board#280`)

- X ポストの本文・展開済み URL・添付画像 URL を `api.fxtwitter.com` 経由で自動取得する `fetch_x_post` ツールを `main.py` へ追加し、コンテナ再ビルドおよび `taite-planner` / `taite-implementer` 更新を実施。
- 人間からの追加情報コピペなしで `taite-implementer` を `AobaIwaki123/taite-board#279` に対して実行し、以下を一気通貫で自動完了した。
  - Execution ID: `taite-implementer-rzz4x`（所要 `65.03s`、ステータス: 成功）
  - 自動取得・実装内容: 「月乃ねる 生誕祭クラウドファンディング」の本文・CAMPFIRE URL・画像 URL・締切日 (`2027-01-01`) を X から自力取得し、規約準拠（絵文字除去）で `schedule.json` 等を更新・同期
  - 自動作成 PR: `AobaIwaki123/taite-board#280`
  - 実績メトリクス: `gemini-3.5-flash` (`global`) / `20 / 20` ターン / 入力 `413,452` / 出力 `1,970` / **概算コスト `$0.1290`（約 `19.34 JPY`）**
  - 計画（約 13.65 JPY）＋実装（約 19.34 JPY）＝ **1 タスク合計約 33 JPY** で Issue から実装 PR 作成まで完結することを確認。
  - 一時シークレット（`github-token-temp`）は実行完了後に Cloud Run Job から紐づけ解除し完全削除済み。
- 次回改善用の実測知見（振り返りログ）:
  - `run_command` で `bash -lc` を使用したためログインシェル初期化時に `PATH` が上書きされ `/usr/local/go/bin` が見えず、エージェントがコンテナ内の `go` を見つけられなかった（次回 `bash -c` または `/etc/profile.d/go.sh` 配置で解決可能）。

### 11. `taite-board` 側の計画 Issue 起票・Auto Merge 設定・自動起動ワークフロー PR 作成

- ロードマップ計画 Issue 起票: `AobaIwaki123/taite-board#281`
- `AobaIwaki123/taite-board` のリポジトリ設定を CLI で完了:
  - `allow_auto_merge: true` 有効化
  - `main` ブランチ保護に必須チェック `Go Race Tests & Unified Verification` を設定
  - ラベル作成: `agent:plan`, `agent:implement`
  - リポジトリ変数登録: `GCP_WIF_PROVIDER`, `GCP_TRIGGER_SA`
- 自動起動＆Auto Merge 有効化ワークフロー（`.github/workflows/agent-dev.yml`）の PR 作成: `AobaIwaki123/taite-board#282`
  - `main.py` には Auto Merge 用の GraphQL コードを入れず、GitHub Actions 側で `gh pr merge --auto --squash --delete-branch` を 1 行実行する最小構成を採用。
  - Cloud Run Jobs の起動は `gcloud` CLI を使わず WIF アクセストークン＋Cloud Run Jobs v2 REST API（`overrides.containerOverrides[].env`）で実行。

---

## 残タスク（M0 / M1 完了に向けた最終確認）

- [ ] `AobaIwaki123/taite-board` に Fine-grained PAT（`Contents: Read & Write`, `Pull Requests: Read & Write`, `Issues: Read & Write`）を `AGENT_GITHUB_TOKEN` シークレットとして登録（CI・`deploy.yml` の自動連鎖に必要）
- [ ] `AobaIwaki123/taite-board#280`（生誕広告 PR）および `#282`（自動起動ワークフロー PR）のレビュー・マージ
- [ ] `AobaIwaki123/ai-workspace#59` のレビュー・マージ
