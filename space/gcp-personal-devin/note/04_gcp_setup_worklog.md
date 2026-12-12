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

---

## 残タスク（コンソール UI での Spend Cap 有効化と基盤構築）

- [ ] **Google Cloud Console での Spend Cap Budgets（自動一時停止）有効化**
  - 現在の `gcloud` CLI (v549) では Spend Cap 強制停止フラグが未提供のため、Cloud Console の「お支払い > 予算とアラート」から以下の 2 本の Spend Cap を追加する（設定自体は無料）。
    1. プロジェクト `aoba-personal-devin-202612` × **Vertex AI**（月間 **1,200 JPY** 上限で自動一時停止）
    2. プロジェクト `aoba-personal-devin-202612` × **Cloud Run**（月間 **300 JPY** 上限で自動一時停止）
- [ ] Workload Identity Federation (WIF) プール・プロバイダの作成（対象 GitHub リポジトリ連携）
- [ ] Artifact Registry リポジトリ・Secret Manager シークレットの作成
- [ ] プランナーエージェント最小実装のコンテナ化と Cloud Run Jobs デプロイ
