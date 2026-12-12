# GCP 個人用 Devin 的コーディングエージェント基盤 ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、GCP リソースを使って個人用 Devin 的な自律コーディングエージェントを構築するにあたっての目的、調査結果の要約、確定した方針、ロードマップ、および作業進捗を管理します。

---

## 目的・背景

- GCP リソースを活用し、ざっくりしたフィードバック（FB）・要望からリポジトリ調査と実行計画の策定までを自律的に行う個人用コーディングエージェント基盤を構築したい。
- 初期段階では「**月いくらかかるのかの予算感覚がつかみにくい**」ため、**月間 $10 制限**の確実な利用上限（Limit / Hard Cap）を最優先で組み込む。

---

## 確定した要件と方針 (2026-12-12)

1. **月間予算上限**: **$10 / 月** で運用する。
2. **体験スコープ**: **GitHub Issue 駆動**（単一のタスクキュー）で、ざっくりした FB からコードベース調査・**実行計画の策定（Plan）**までを自動化する。将来 Discord 等から起動したくなった場合も、外部から GitHub Issue を起票するだけで連携できる構成とする。
3. **LLM 課金経路**: GCP クレジットを保有しているため、**GCP 内（Vertex AI / Gemini）で完結**させる。
4. **アーキテクチャ**: GitHub Actions + Workload Identity Federation (WIF) から **Cloud Run Jobs** を起動する、公開エンドポイント不要・待機コスト 0 円の最小構成とする。

---

## ドキュメント一覧

- [adr/0001-issue-driven-planner-architecture.md](./adr/0001-issue-driven-planner-architecture.md): Issue 駆動・月 $10 制限プランナー基盤のアーキテクチャ選定記録
- [note/01_architecture_and_cost_survey.md](./note/01_architecture_and_cost_survey.md): GCP 構成候補比較とコスト試算
- [note/02_gcp_budget_limit_and_guardrails.md](./note/02_gcp_budget_limit_and_guardrails.md): GCP における予算上限・4 層防御の設計調査
- [note/03_mvp_design_issue_planner.md](./note/03_mvp_design_issue_planner.md): GitHub Issue 駆動・実行計画策定エージェント MVP 設計書
- [note/04_gcp_setup_worklog.md](./note/04_gcp_setup_worklog.md): GCP 専用プロジェクト作成・セットアップ・E2E 実測作業ログ
- [note/05_milestones_and_checkpoints.md](./note/05_milestones_and_checkpoints.md): 理想状態に向けたマイルストーン・チェックポイントおよび観察期間（待ち時間）計画
- [note/06_taite_board_gcp_consolidation_study.md](./note/06_taite_board_gcp_consolidation_study.md): M2 検討レポート（`taite-board` 現行 k8s 棚卸し・GCP 移行先マッピング・月額コスト試算）

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **初期調査（構成・コスト・Limit）** | GCP リソース構成案、概算コスト、予算上限の仕組みを調査・文書化 | 完了 |
| **Step 2** | **要件確定・ADR・MVP 設計** | 月 $10 制限、Issue 駆動プランナー、GCP 完結構成を ADR と設計書に確定 | 完了 |
| **Step 3** | **専用 GCP プロジェクトと安全装置の構築** | 専用プロジェクト作成、請求リンク、1,500 JPY Spend Cap、Artifact Registry、SA、WIF 構築完了 | 完了 |
| **Step 4** | **最小プロトタイプ (PoC) の稼働と実測** | Cloud Run Jobs (`taite-planner`) をデプロイし、`taite-board#279` で E2E 動作と実コスト（約 13.65 JPY / 回）を実測完了 | 完了 |
| **Step 5** | **リリースまでの PoC（実装・検証・PR 自動作成）** | 1 イメージ × `MODE=plan/implement` 構成へ拡張し、`fetch_x_post` ツールで X 告知も自力取得。Issue #279 で実装 PR → リリースを検証 | 進行中 |
| **Step 6** | **運用監査エージェント（Ops Auditor）による自律改善ループ** | Cloud Scheduler（無料枠）から定期監査ジョブ（`MODE=audit`）を実行し、インフラ・通信ログ・データの異常を検知して改善 Issue を自動起票 → 自作 Devin へ連携 | 構想中 |

---

## 決定事項 (ADR一覧)

- [ADR 0001: GitHub Issue 駆動・月 $10 制限の個人用 Devin 的プランナー基盤](./adr/0001-issue-driven-planner-architecture.md)

---

## 直近のネクストアクション

- [x] 専用 GCP プロジェクト（`aoba-personal-devin-202612`）の作成
- [x] 請求先アカウントのリンク（通貨 `JPY` 確認）と必要 6 API の有効化
- [x] プロジェクト全体の月間予算アラート（1,500 JPY / クレジット適用前定価ベース / 50%・80%・100% 通知）の作成
- [x] Cloud Billing Budget REST API 経由で **Spend Cap Budgets（自動一時停止）** を設定完了（Vertex AI: 1,200 JPY / Cloud Run: 300 JPY）
- [x] `AobaIwaki123/taite-board` 向けに Artifact Registry（最新 2 世代保持）・最小権限 SA 2 本・WIF プール/プロバイダを構築完了
- [ ] プランナー最小実装（Python + Google Gen AI SDK）の作成・Cloud Run Jobs デプロイと `taite-board` 側ワークフロー連携
