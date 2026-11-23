# Go PGO Benchmark and Lightweight Auto-Tuning ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、Go PGO (Profile-Guided Optimization) の先行調査、個人開発向け軽量自動化 CLI（`pgo-tune`）の PoC 実装、およびベンチマーク測定の進捗を記録・管理します。

---

## 目的・ゴール

- 高価な SaaS（Datadog 等）や重い常駐サーバー（Pyroscope 等）を導入できない個人の低リソース基盤（自宅 k8s、格安 VPS）向けに、ゼロ依存で PGO（バイナリレベルで 10〜15% 性能向上）を自動運用するツールと手順を確立する。
- 実際にホットパスを持つサンプル Web API を構築し、「PGO なし」vs「PGO あり」でのスループット、レイテンシ、コンパイラ最適化挙動（Devirtualization、Inlining）を厳密にベンチマーク測定する。

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **先行調査・計画** | 既存 OSS 課題整理と個人基盤向け差別化方針の策定 | **完了** |
| **Step 2** | **ベンチ対象アプリ実装** | インターフェース呼び出し・JSON・ホットパスを持つ検証用 HTTP サービス | **完了** |
| **Step 3** | **PGO 収集・マージ CLI** | `/debug/pprof/profile` から `default.pgo` を自動生成する軽量ツールの実装 (`pgo-tune`) | **完了** |
| **Step 4** | **ベンチマーク測定・比較** | Baseline vs PGO での実行速度、メモリ割り当て量、コンパイラ最適化の可視化 | **完了** |
| **Step 5** | **考察・OSS 公開準備** | 個人開発向け GitHub Actions ワークフロー整備とリポジトリ公開 | **準備完了** |

---

## 関連ドキュメント

- [note/01_pgo_ecosystem_and_benchmark_plan.md](note/01_pgo_ecosystem_and_benchmark_plan.md) - Go PGO の先行調査と個人基盤向けベンチマーク計画
