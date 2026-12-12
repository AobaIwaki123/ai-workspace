# GCP 環境構築・作業ログ (Worklog)

本ドキュメントは、専用 GCP プロジェクトの作成および予算上限（$10 制限）・実行基盤セットアップの作業履歴を記録する。
※ 本リポジトリは公開設定のため、請求先アカウント ID、メールアドレス、プロジェクト番号、認証トークン等の機微情報はマスクして記載する。

---

## 2026-12-12: 専用 GCP プロジェクトの作成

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
  - `Firebase Payment` (`<BILLING_ACCOUNT_FIREBASE>`)
  - `請求先アカウント` (`<BILLING_ACCOUNT_1>`)
  - `請求先アカウント 2` (`<BILLING_ACCOUNT_2>`)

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
- 初期有効化サービス: `cloudapis.googleapis.com`
- 請求先アカウント紐づけ状態: **未リンク（保留）**

### 3. 保留事項（ユーザー確認待ち）

- 有効な請求先アカウントが 3 件存在するため、GCP クレジットが適用されている請求先アカウントをユーザーに確認してから以下を続けて実施する。
  1. `gcloud billing projects link aoba-personal-devin-202612 --billing-account=<SELECTED_BILLING_ACCOUNT>`
  2. 必要 API の有効化（`run.googleapis.com`, `aiplatform.googleapis.com`, `artifactregistry.googleapis.com`, `secretmanager.googleapis.com`, `iamcredentials.googleapis.com`, `billingbudgets.googleapis.com`）
  3. 予算上限の設定（Spend Cap Budgets: Vertex AI $8 / Cloud Run $2、全体 Budget Alert $10）
  4. Vertex AI クォータ上限の引き下げ確認
