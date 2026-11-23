# Go PGO (Profile-Guided Optimization) の先行調査と個人基盤向けベンチマーク計画

このノートでは、Go 1.21 以降で正式導入された Profile-Guided Optimization（PGO: プロファイル誘導最適化）について、既存エンタープライズツールの前提・課題を調査し、個人開発・低リソース基盤における軽量な自動化ツールの優位性とベンチマーク PoC 計画を整理します。

---

## 1. Go PGO の仕組みと最適化原理

Go のコンパイラは通常、静的なソースコード情報のみから抽象構文木（AST）を構築し、機械語を生成します。
これに対し、PGO は**本番環境で実際に稼働した CPU プロファイル（`default.pgo`）** をコンパイル時に入力として渡すことで、実行頻度の高いコードパス（ホットパス）を重点的に最適化します。

### 主なコンパイラ最適化
1. **ホット関数の積極的インライン化 (Aggressive Inlining)**:
   - 通常の Go コンパイラは関数のコード規模（インラインバジェット: 80 AST ノード）を超えるとインライン化を諦めます。
   - PGO が有効な場合、プロファイル上で高頻度に呼ばれる関数に対してはインラインバジェットが緩和され、関数呼び出しオーバーヘッドを削減します。
2. **間接呼び出しの直接呼び出し化 (Devirtualization)**:
   - Go の `interface` メソッド呼び出しは通常、実行時に itab（インターフェーステーブル）を経由する間接呼び出し（間接ジャンプ）となります。
   - プロファイルから「このインターフェースは実際には型 `*MyService` が 99% 呼ばれている」と判明した場合、コンパイラは直接呼び出し（direct call）に書き換え、さらにインライン化を可能にします。
3. **レジスタ割り当て・ブロック配置の最適化**:
   - ホットなループ内の分岐予測や命令キャッシュ（I-Cache）ヒット率が向上します。

---

## 2. 先行事例と既存エコシステムの課題

現在 GitHub 上に存在する主な PGO 自動化ツールと運用パターンは以下の通りです。

| ツール / 手法 | 前提となるインフラ | 個人開発・弱基盤での課題 |
| :--- | :--- | :--- |
| **`DataDog/datadog-pgo`** | Datadog Continuous Profiler (有料 SaaS) | 月額数万〜数十万円の課金が必要。個人開発では導入不可能。 |
| **Grafana Pyroscope (`profilecli`)** | Pyroscope サーバークラスタ (常駐) | Profiling 収集サーバー自体のメモリ・ストレージ消費が重く、2〜4GB のノードでは動かせない。 |
| **`pprof-operator` / `profefe`** | k8s 専任コントローラ + ストレージ | 個人クラスタには過剰な運用コスト。 |
| **手動 `curl` + `go build -pgo`** | 人手による運用 | 手間がかかり、プロファイルの鮮度維持やマージが属人化する。 |

### 本プロジェクトの差別化ポイント（勝ち筋）
- **常駐サーバー・有料 SaaS ゼロ**:
  Datadog も Pyroscope も不要。Go アプリが標準で持つ `/debug/pprof/profile` エンドポイントを直接叩くだけ。
- **軽量 CLI（`pgo-tune`）**:
  手元端末または GitHub Actions から 1 コマンド実行するだけで、稼働中アプリから CPU プロファイルを収集・正規化マージし、リポジトリに `default.pgo` をコミット／PR 作成する。
- **メモリ・ディスク消費ゼロ**:
  個人ノード上で追加のデーモンを常駐させる必要がなく、リソースが貧弱な環境でも 10%〜15% の無料の性能向上が得られる。

---

## 3. ベンチマーク PoC 計画

### 3.1 検証対象アプリケーションの選定
典型的な Go 製 Web API（JSON パース、インターフェース呼び出し、正規表現、文字列操作を含むホットパス）を実装します。

### 3.2 測定指標
1. **スループット (RPS)**: `hey` または Go ベンチマークによる秒間リクエスト数
2. **レイテンシ (Latency)**: p50 / p99 レイテンシ（ミリ秒）
3. **コンパイラ最適化の可視化**: `go build -gcflags="-m=2"` による Devirtualization / Inlining 適用件数のカウント
4. **バイナリサイズ**: PGO なし vs ありのバイナリ肥大化度合い

---

## 4. 信頼できる公式一次ソース

- [Profile-guided optimization (Go Official Documentation)](https://go.dev/doc/pgo) - PGO の公式仕様、default.pgo の配置規則
- [Go 1.21 Release Notes - Profile-guided optimization](https://go.dev/doc/go1.21#pgo) - PGO の正式版昇格アナウンス
- [PGO: Go's Compiler Gets Smarter (Go Blog)](https://go.dev/blog/pgo) - Google Go チームによる PGO 最適化原理の詳細解説
- [github.com/google/pprof/profile](https://pkg.go.dev/github.com/google/pprof/profile) - pprof プロファイルのパース・マージ公式パッケージ
