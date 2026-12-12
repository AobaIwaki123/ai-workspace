# マイルストーン & 観察ゲート（チェックポイント）計画

## 1. 理想状態 (North Star)

- 月間 **1,500 JPY（≒ $10）** の Spend Cap 安全枠の中で、ユーザー FB や定期運用監査を起点に「調査・計画 → 実装・検証 → PR 自動作成 →（人間レビュー＆マージ）→ 本番リリース」まで自律的に回る個人用 Devin 基盤。
- 運用エージェント（定期監査）およびインフラの GCP 集約については、**コスト膨張と過剰設計を防ぐため、各フェーズの間に定量的な通過条件（チェックポイント）と一定の観察期間（待ち時間 / Soak Period）を必ず設ける**。

---

## 2. マイルストーン一覧とチェックポイント

| マイルストーン | 目的・スコープ | 待ち時間（観察ゲート） | 次フェーズへ進む通過条件（Exit Criteria） | 状況 |
| :--- | :--- | :--- | :--- | :--- |
| **M0: 安全装置 & E2E PoC** | 専用 GCP プロジェクト、1,500 JPY Spend Cap、統合コンテナ（`MODE=plan/implement` + `fetch_x_post`）、初回実装 PR 自動作成 | なし（即時検証） | `taite-board#280` の CI 全 Green、レビュー＆マージによる本番リリース確認、コスト実測（約 33 JPY / 回） | **ほぼ完了**（PR マージ待ち） |
| **M1: 最小運用 & ログ蓄積** | `agent:plan` 等の最小トリガーで実タスクを 3〜5 件回し、Cloud Logging の構造化 JSON と実請求額を蓄積 | **1〜2 週間**（かつ最低 3〜5 タスク実運用） | 1 タスク平均コスト 50 JPY 以下 / 月間着地予測が 750 JPY（上限の 50%）以下 / 初期不具合（`bash -c` 等）の把握完了 | 未着手 |
| **M2: 第 1 次改善（品質・体験）** | M1 の実測ログをもとに、プロンプト・ツール（コンテナ内 `make verify` 通過）・Issue 構造化・通知導線を改善 | **1 週間**（改善後の 2〜3 タスク検証） | ターン数上限張り付き（`max_turns_reached`）の解消 / 人間による手戻り修正が許容範囲内 | 未着手 |
| **M3: 運用監査エージェント (`MODE=audit`) 導入** | GCP 内部で完結する対象（GCS データ・期限切れ広告・Cloud Logging）のみを Cloud Scheduler **週 1 回** で自動監査・Issue 起票 | **2〜4 週間**（2〜4 サイクル連続観察） | 重複起票・暴走ゼロ / 定期実行を含めた月額実コストが 1,500 JPY 枠内に余裕で収束 / 誤検知率が実用レベル | 未着手 |
| **M4: インフラ集約 & GCP 内部キュー化の判断** | M3 の実課題を踏まえ、`taite-board` 実行基盤の Cloud Run 集約や内部キュー（Firestore / Cloud Tasks）化の要否を判断し段階移行 | **各コンポーネント移行ごとに 2 週間**のコスト監視 | 移行後の月額試算が無料枠〜予算内 / 自宅 k8s 分断による運用課題が実際に解消されていること | 構想中 |

---

## 3. 各マイルストーンの詳細チェックリスト

### M0: 安全装置 & E2E PoC（現在地）
- [x] 専用プロジェクト `aoba-personal-devin-202612` 作成・請求リンク
- [x] Spend Cap Budgets 設定（Vertex AI 1,200 JPY / Cloud Run 300 JPY）＋ 全体アラート 1,500 JPY
- [x] 1 コンテナ × `MODE=plan/implement` + `fetch_x_post` ツール構築・デプロイ
- [x] `taite-board#279` → PR #280 自動作成・CI 3 チェック全 Green（約 33 JPY / タスク）
- [ ] `taite-board#280` のレビュー・マージ・本番リリース確認
- [ ] `ai-workspace#59` のマージ

### M1: 最小運用 & ログ蓄積（観察ゲート: 1〜2 週間）
- [ ] 実運用で 3〜5 件のタスクを投入し、`{"event": "agent_run", ...}` 構造化ログを Cloud Logging に蓄積
- [ ] （必要時）`taite-board` に `agent:plan` ラベル起動ワークフローを追加
- [ ] 1〜2 週間経過時点で Cloud Billing レポートを確認し、推論費・Artifact Registry・Cloud Run・Cloud Build の実請求額と無料枠消費率を棚卸し

### M2: 第 1 次改善（M1 ログに基づく改善）
- [ ] `run_command` の `bash -lc` を `bash -c` へ修正し、コンテナ内で `go` / `make verify` が通るように改善
- [ ] 蓄積した `tool_calls` ログから重複読み込みや無駄ターンを削減
- [ ] Issue の体裁（Raw Feedback + Structured Spec）と通知導線（GitHub 標準通知 / Discord `/github` Webhook / Argo CD Notifications）を実体験に基づき確定

### M3: 運用監査エージェント (`MODE=audit`) 導入（観察ゲート: 2〜4 週間）
- [ ] 統合イメージに `MODE=audit` を追加（まずは GCS スケジュール JSON・期限切れプロモーション・Cloud Logging のみ対象）
- [ ] 必須ガードレール実装: 重複起票防止（Open Issue 照合）＋ 1 実行あたり最大起票数 `1` 件
- [ ] Cloud Scheduler で **週 1 回** の低頻度実行を設定（月 3 ジョブ無料枠内）
- [ ] **2〜4 週間の待ち時間**を置き、月額コスト増分と起票品質を確認するまで頻度を上げない・次へ進まない

### M4: インフラ集約 & GCP 内部キュー化の段階移行（各移行ごとに 2 週間監視）
- [ ] M3 の観察結果から「自宅 k8s ログ分断」「GitHub Issue 経由の認証管理」が実ボトルネックか再評価
- [ ] 移行する場合も一括移行せず、1 コンポーネントずつ（例: タスクキューの Firestore/Cloud Tasks 化 → 配信/API の Cloud Run 化）移行し、都度 2 週間のコスト監視を挟む
- [ ] GitHub の責務は「コード正本と人間の最終 PR レビュー窓口」に最小化する

---

## 4. コスト監視の確認先（観察ゲートで毎回確認する公式ページ）

- [Google Cloud Billing Reports](https://cloud.google.com/billing/docs/how-to/reports)（日次・サービス別・SKU 別の実コストとクレジット消費推移）
- [Google Cloud Scheduler Pricing](https://cloud.google.com/scheduler/pricing)（月 3 ジョブ無料枠の確認）
- [Google Cloud Firestore Pricing](https://cloud.google.com/firestore/pricing)（M4 検討時の無料枠確認）
- [Google Cloud Tasks Pricing](https://cloud.google.com/tasks/pricing)（M4 検討時の無料枠確認）
