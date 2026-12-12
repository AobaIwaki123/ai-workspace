# マイルストーン & コスト監視ゲート計画（改定版）

## 1. 基本方針と理想状態

- **マージ方針（シンプル優先・自己修復前提）**:
  - 個人開発でパス別の細かいマージ条件を管理するのは煩雑なため、**既存 CI が全 Green であれば原則 Auto Merge** とする。
  - 万が一本番に不具合が出ても、運用エージェントが検知して修正 PR 〜 Auto Merge で復旧させる「**自己修復ループ**」を前提に設計する。
- **順序の最適化（インフラ移行 PoC を運用エージェントより前倒し）**:
  - 自宅 k8s 前提で運用エージェントを実装してから後で GCP へ移行すると二重手間になる。
  - そのため、**先にインフラの GCP 集約 PoC とコスト検証を行い、予算内で解決可能なら早めに移行を済ませる**ことで、後続の運用エージェント開発を GCP IAM 完結の最短構成にする。
- **待ち時間（観察ゲート）の適用先**:
  - **実装エージェントの改善**: 期間待ちは設けない。実タスクを積み上げながら継続的に改善する。
  - **インフラ移行 & 運用エージェントの定期実行**: 月額コスト（無料枠超過・課金スパイク）を実測する必要があるため、ここには一定のコスト監視期間を設ける。

---

## 2. マイルストーン一覧

| マイルストーン | トラック | 目的・スコープ | コスト監視ゲート（待ち時間） | 通過条件（Exit Criteria） | 状況 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **M0: 安全装置 & 実装 PR PoC** | 基盤 | 専用プロジェクト、1,500 JPY Spend Cap、統合コンテナ（`plan/implement` + `fetch_x_post`）、`taite-board#280` 自動作成＆CI 全 Green | なし | `taite-board#280` マージ＆本番反映、`ai-workspace#59` マージ | **ほぼ完了** |
| **M1: 実装エージェント継続改善 & Auto Merge** | 並行 A（継続） | CI 全 Green での Auto Merge 導入、`bash -c` 修正（コンテナ内 `make verify` 通過）、実タスクを積み上げながらプロンプト・ターン数最適化 | **なし**（実開発を積み上げながら随時改善） | 複数タスクで安定して実装 PR 作成〜Auto Merge〜本番反映が回る状態 | 次着手 |
| **M2: インフラ GCP 集約 PoC & 早期移行** | 並行 B（前倒し） | 運用エージェント実装**前**に、`taite-board` 実行基盤（Web/API/クローラー/タスクキュー）の GCP 集約 PoC を実施し、コストが許容範囲なら早めに移行 | **PoC 環境で 1〜2 週間**の日次コスト監視（Cloud Billing） | 月額コスト試算が無料枠〜予算内であることを実測確認し、GCP 集約移行を完了 | 次着手 |
| **M3: 運用監査 & 自己修復エージェント (`MODE=audit`)** | 自律運用 | GCP 集約済みの Cloud Logging / GCS / Cloud Run を GCP IAM のみで定期監査。障害・データ異常検知 → 重複防止付き起票 → 実装エージェント修正 → Auto Merge | **稼働後 2〜4 週間**のコスト・誤検知監視 | 重複起票・暴走ゼロ / 定期実行込みで月 1,500 JPY 枠内に収束 / 自己修復ループの動作確認 | 構想中 |

---

## 3. 各マイルストーンのアクション項目

### M0: 安全装置 & 実装 PR PoC（現在地）
- [x] `aoba-personal-devin-202612` 作成・請求リンク・月 1,500 JPY Spend Cap 設定
- [x] 統合コンテナ（`MODE=plan/implement` + `fetch_x_post`）デプロイ
- [x] `taite-board#279` → PR #280 自動作成・CI 3 チェック全 Green（約 33 JPY / タスク）
- [ ] `taite-board#280` マージ＆本番リリース確認、`ai-workspace#59` マージ

### M1: 実装エージェント継続改善 & Auto Merge（待ち時間なし・随時開発）
- [ ] `run_command` の `bash -lc` を `bash -c` に修正し、コンテナ内で `make verify` を完走させる
- [ ] `taite-board` 側で CI 全 Green 時に Auto Merge が動く設定を導入（GitHub 標準の `Allow auto-merge` + `gh pr merge --auto --squash` または実装エージェントからの auto-merge 有効化）
- [ ] 実タスクを積み上げつつ、Cloud Logging の `{"event": "agent_run", ...}` を参照してプロンプト・ツールを随時改善

### M2: インフラ GCP 集約 PoC & 早期移行（前倒し・コスト監視ゲート 1〜2 週間）
- [ ] `taite-board` の現行自宅 k8s ワークロード（Web/Nginx、Sync API、クローラー CronJob、監視）を棚卸しし、GCP（Cloud Run + Cloud Scheduler + GCS + Cloud Logging）移行時の構成とコストを試算
- [ ] 最小 PoC を GCP 上に立てて **1〜2 週間**、Cloud Billing レポートで日次実コストと無料枠消費率を計測
- [ ] コスト観点がクリアできたら早めに本番インフラを GCP へ移行し、権限管理とログを GCP IAM + Cloud Logging に一本化（必要に応じて内部タスクキューの Firestore / Cloud Tasks 化も検討）

### M3: 運用監査 & 自己修復エージェント (`MODE=audit`)（コスト監視ゲート 2〜4 週間）
- [ ] GCP IAM 読み取りロールのみで Cloud Logging・GCS・Cloud Run の異常を定期監査する `MODE=audit` を統合コンテナへ追加
- [ ] ガードレール実装: 重複起票防止（Idempotency）＋ 1 回あたり最大起票数上限
- [ ] Cloud Scheduler（週 1 回 → 段階的に日 1 回）で稼働させ、**2〜4 週間**コストと誤検知率を監視しつつ自己修復ループを確立

---

## 4. コスト監視の確認先

- [Google Cloud Billing Reports](https://cloud.google.com/billing/docs/how-to/reports)
- [Google Cloud Run Pricing](https://cloud.google.com/run/pricing)
- [Google Cloud Scheduler Pricing](https://cloud.google.com/scheduler/pricing)
- [Google Cloud Firestore Pricing](https://cloud.google.com/firestore/pricing)
- [Google Cloud Tasks Pricing](https://cloud.google.com/tasks/pricing)
