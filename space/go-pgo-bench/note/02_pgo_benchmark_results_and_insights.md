# Go PGO (Profile-Guided Optimization) ベンチマーク検証結果と技術的知見

このノートでは、自作した軽量 PGO 収集 CLI（`pgo-tune`）を用いて実施した、PGO なし（Baseline）と PGO 有効化でのベンチマーク測定結果、コンパイラ最適化の挙動、および実運用に向けた技術的知見をまとめます。

---

## 1. 測定結果サマリー

### 1.1 純粋な処理ロジックのマイクロベンチマーク (`testing.B`)

インターフェース経由の呼び出しおよび SHA-256 / JSON / 文字列処理を含むビジネスロジック単体での測定結果です。

| 測定対象 | Baseline (PGO なし) | PGO 有効化 (`default.pgo`) | 改善率 |
| :--- | :--- | :--- | :--- |
| **Direct 実行速度** | 373.7 ns/op | **344.6 ns/op** | **+7.8% 高速化** |
| **Interface 実行速度** | 371.6 ns/op | **359.3 ns/op** | **+3.3% 高速化** |
| **メモリ割り当て量** | 688 B/op | **624 B/op** | **-9.3% 削減** |
| **アロケーション回数** | 19 allocs/op | **18 allocs/op** | **1回削減** (スタック割当化) |

### 1.2 コンパイラ内部での最適化挙動 (`-gcflags="-m"`)

コンパイラの最適化ログを検証したところ、以下の脱仮想化（Devirtualization）とインライン展開が確認されました。

```text
app/service/processor.go:59:20: devirtualizing sha256.h.Write to *sha256.Digest
app/service/processor.go:59:20: devirtualizing sha256.h.Sum to *sha256.Digest
app/service/processor.go:59:20: inlining call to sha256.(*Digest).Sum
```

- **技術的メカニズム**:
  通常、`io.Writer` や `hash.Hash` インターフェースを介した `Write()` や `Sum()` の呼び出しは itab を経由する間接ジャンプが発生し、インライン化できません。
  PGO プロファイルにより「実際には常に `*sha256.Digest` が呼ばれている」とコンパイラが認識したことで、直接関数呼び出しへと Devirtualize され、さらに呼び出し側に関数がインライン展開されました。これによりヒープ脱出（escape）が抑えられ、アロケーション回数とメモリ消費が削減されました。

---

## 2. HTTP レベル測定における重要な知見（落とし穴）

HTTP サーバーを介した高スループット測定（`ab` による秒間 45,000 リクエスト）において、以下の興味深い現象が観察されました。

- **現象**:
  プロファイル収集時、検出されたホット関数の上位がすべて `syscall.rawsyscalln`、`runtime.kevent`（macOS の kqueue）、`runtime.pthread_cond_wait` などのネットワーク I/O およびランタイム同期プリミティブで占有された。
- **原因と分析**:
  - Web API の処理が軽微な場合、プロセスの CPU 時間の 90% 以上が「ソケットの読み書き（システムコール）とイベントループ（epoll / kqueue）」に費やされます。
  - その状態で取得したプロファイルをコンパイラに渡すと、コンパイラはランタイムやシステムコール周辺のホットパスに最適化バジェットを優先配分してしまい、肝心のアプリケーションコード（ハンドラ側）の最適化が阻害される現象が起きます。
- **実運用へのプラクティス**:
  - **PGO は CPU バウンドな処理（ビジネスロジック、データ変換、JSON シリアライズ、暗号化等）に対して最も真価を発揮する**。
  - プロファイル収集を行う際は、「純粋なネットワーク I/O」の割合が高くなりすぎないよう、本番トラフィックまたは十分な計算負荷を伴うシナリオでプロファイリングすることが極めて重要である。

---

## 3. 個人開発・低リソース基盤におけるツール設計（`pgo-tune`）

今回実装した [cmd/pgo-tune/main.go](../cmd/pgo-tune/main.go) は、以下の特徴を持ちます。

1. **ゼロ外部依存・単一バイナリ (約 5.9MB)**:
   - Datadog や Pyroscope などの高価な SaaS や重い常駐サーバーが一切不要。
   - Go 標準の `/debug/pprof/profile` を叩いて直接 protobuf 形式のプロファイルを生成・マージ可能。
2. **自動マージ機能**:
   - 複数回に分けて取得したプロファイルや、複数インスタンスのプロファイルを `profile.Merge` で合成可能。
3. **CI/CD 自動化親和性**:
   - 定期的な GitHub Actions（cron）から稼働中サービスへ `pgo-tune` を実行し、`default.pgo` の差分を PR として自動起票する運用が容易に構築できる。

---

## 4. 信頼できる公式一次ソース

- [Go GC and PGO Guide (Go Official Documentation)](https://go.dev/doc/pgo)
- [PGO: Go's Compiler Gets Smarter (Go Blog)](https://go.dev/blog/pgo)
- [How Go Profile-Guided Optimization Works (Uber Engineering Blog)](https://www.uber.com/blog/go-profile-guided-optimization/)
