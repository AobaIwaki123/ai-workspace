# GCP 個人用 Devin 的コーディングエージェント基盤 ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、GCP リソースを使って個人用 Devin 的な自律コーディングエージェントを構築するにあたっての目的、調査結果の要約、ロードマップ、および次に決めるべき事項を管理します。

---

## 目的・背景

- GCP リソースを活用し、Issue やチャット（Slack / Discord 等）または Web UI からタスクを投げて自律的にコード修正・テスト・PR 作成まで行える個人用コーディングエージェント基盤を構築したい。
- 初期段階では「**月いくらかかるのかの予算感覚がつかみにくい**」ため、安心して試行錯誤できるように **確実な利用上限 (Limit / Hard Cap)** を最優先で組み込みたい。

---

## 初期調査の要点サマリー

詳細な調査内容は `note/` 配下に整理しています。

- [note/01_architecture_and_cost_survey.md](./note/01_architecture_and_cost_survey.md): アーキテクチャ候補（Cloud Run Jobs / GCE オンデマンド / Cloud Workstations）、エージェント本体候補（ヘッドレス CLI 系 vs OpenHands）、および月額コスト感覚の試算。
- [note/02_gcp_budget_limit_and_guardrails.md](./note/02_gcp_budget_limit_and_guardrails.md): GCP における予算上限の仕組み（Spend Cap Budgets、Pub/Sub + Cloud Run functions による課金停止、API Quotas、リソース側タイムアウト、LLM/エージェント層のコスト制限）による多層防御設計。

### 調査から得られた3つの重要結論

1. **コストの支配項はインフラではなく「LLM トークン課金」になりやすい**
   - 個人利用でオンデマンド起動（Cloud Run Jobs または必要な時だけ起動する GCE）を徹底すれば、コンピュート費用は月数ドル〜十数ドル程度に抑えられます。
   - 一方で、自律エージェントがエラー修正ループに入ると 1 タスクで数ドル単位のトークンを消費するため、**コンピュート側だけでなく LLM / エージェント層にも上限を設けること**が不可欠です。
2. **GCP の標準予算アラートだけでは自動停止されないため、多層防御が必要**
   - GCP には対象サービス（Cloud Run、Cloud Run functions、Gemini API、Vertex AI 等）の利用を自動一時停止する「**Spend Cap Budgets**」が提供されていますが、Compute Engine (GCE) は対象外であり、また課金集計ラグ（数分〜）による微小な超過リスクがあります。
   - そのため、「Spend Cap Budgets + API Quotas の引き下げ + GCE `maxRunDuration` / Cloud Run timeout + エージェント側の `max_budget_per_task` / `max_iterations` +（必要に応じ）Pub/Sub 連携でのプロジェクト課金停止」を組み合わせるのが最も安全です。
3. **最初の一歩は「Cloud Run Jobs + ヘッドレス CLI」または「停止前提の GCE Spot VM + OpenHands」が現実的**
   - Cloud Workstations はクラスタのコントロールプレーン維持費（$0.20/時間 ≒ 月約 $146）が発生するため、個人用スモールスタートには向きません。

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **初期調査（構成・コスト・Limit）** | GCP リソース構成案、概算コスト、予算上限の仕組みを調査・文書化 | 完了 |
| **Step 2** | **要件と初期構成の決定 (ADR)** | 月間上限予算、実行方式（Cloud Run Jobs か GCE か）、トリガー UI、LLM 接続先を決定 | 未着手 |
| **Step 3** | **専用 GCP プロジェクトと安全装置の先行構築** | 専用プロジェクト作成、Spend Cap Budgets、Quotas、Budget Alert/自動停止の設定 | 未着手 |
| **Step 4** | **最小プロトタイプ (PoC) の稼働と実測** | テスト用リポジトリで 1〜3 タスク実行し、1 タスクあたりの実コストを計測 | 未着手 |

---

## 決定事項 (ADR一覧)

- なし（Step 2 で起票予定）

---

## 直近のネクストアクション（ユーザー確認・意思決定項目）

- [ ] **月間予算の目安とハードリミット額を決める**（例: まずは月 $10〜$30 程度で検証開始するか）
- [ ] **求める「Devin 的体験」のスコープを決める**
  - パターン A: GitHub Issue / Discord から起動し、PR を作って終了する非同期バッチ型（Cloud Run Jobs 向き・最も安価）
  - パターン B: ブラウザ上の Web UI でターミナルやブラウザ操作を見ながら対話する常駐/オンデマンド型（GCE + OpenHands 向き）
- [ ] **利用する LLM の課金経路を決める**
  - GCP 内の Vertex AI (Gemini / Model Garden) に統一するか、既存の外部 API（Anthropic / OpenAI 等、プリペイド上限がかけやすい）を併用するか
- [ ] **既存 GCP プロジェクトとは分離した専用プロジェクトを作成するか決定する**（課金無効化や Spend Cap の影響範囲を隔離するため、専用プロジェクト推奨）
