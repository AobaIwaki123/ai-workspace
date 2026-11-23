# PHP2Shell (CVE-2026-109618, CVE-2026-109619) パッチ差分・根本原因解析レポート

公開日: 2026-10-24
対象リポジトリ: [php/php-src](https://github.com/php/php-src)

---

## 1. 概要と一次情報源

2026年10月、PHPコアにおける2件の深刻な脆弱性（通称「PHP2Shell」）が報告され、修正バージョンが公開されました。
本レポートは、修正コミットのコード差分（diff）をもとに、脆弱性の根本原因、発生メカニズム、および防御策を技術的にブレイクダウンした記録です。

### 一次ソースおよび公式アドバイザリ
- **IPA 重要なセキュリティ情報**: [PHPの脆弱性対策について(CVE-2026-109618、CVE-2026-109619：PHP2shell)](https://www.ipa.go.jp/security/security-alert/2026/alert20261022.html)
- **JVN 脆弱性レポート**: [JVNVU#99104821 PHPにおける複数の脆弱性](https://jvn.jp/)
- **GitHub Security Advisory (CVE-2026-109618)**: [GHSA-w8hw-w9fx-j79w: RCE via OOM corruption](https://github.com/php/php-src/security/advisories/GHSA-w8hw-w9fx-j79w)
- **GitHub Security Advisory (CVE-2026-109619)**: [GHSA-6wmf-4rv5-p3rp: RCE via stale global state](https://github.com/php/php-src/security/advisories/GHSA-6wmf-4rv5-p3rp)
- **修正コミット（PHP 8.2系）**: [Commit 3584a98b: Avoid state corruption via bailout](https://github.com/php/php-src/commit/3584a98bda0f2c0d367255b046798b0d3a221a19)
- **修正コミット（PHP 8.4系 比較）**: [Compare php-8.4.26...php-8.4.27](https://github.com/php/php-src/compare/php-8.4.26...php-8.4.27)

---

## 2. 脆弱性の根本原因と発生メカニズム

PHP2Shellは、以下の2つの事象が組み合わさることで、リモートコード実行（RCE）を可能にする脆弱性連鎖です。

### (1) CVE-2026-109618: OOM発生時の bailout による不完全な状態遷移
- **従来の仕組み**: PHPのZend Engineは、`memory_limit` 到達時などのメモリ不足（OOM: Out of Memory）を検知すると、C言語の `setjmp` / `longjmp` 機構を利用した大域脱出関数 `zend_bailout()` を呼び出します。
- **欠陥の内容**: HTTPリクエストのヘッダ解析や `multipart/form-data`（特に `session.upload_progress` やファイルアップロード処理）のパースを行っている最中にOOMが発生すると、初期化途中のデータ構造が存在する状態で `zend_bailout()` が実行されます。
- **結果**: 通常の関数終了フローを経由しないため、メモリ上に「有効なポインタと未初期化領域が混在した壊れたデータ構造」が残存します。その後のリクエストクリーンアップ処理において、ランタイムがこの壊れたポインタを有効なものとして誤認し、メモリ破壊（Use-After-Free または不正ポインタ解放）を引き起こします。

### (2) CVE-2026-109619: プロセス再利用時のグローバル状態の残存
- **従来の仕組み**: PHP-FPM や Apache `mod_php` では、パフォーマンスを維持するために同一のWorkerプロセスが複数のリクエストを順番に処理します。1つのリクエストが終了すると、`php_request_shutdown()` が呼ばれてリクエスト固有のメモリが解放されます。
- **欠陥の内容**: 一部の拡張機能やコアのグローバル変数（エラーバックトレースや内部キャッシュテーブル）において、リクエスト単位のメモリ領域を指すポインタがシャットダウン時にNULLクリアされず、残存（Stale State）していました。
- **結果**: 直前のリクエストでメモリ領域が解放（free）された後もポインタだけがグローバル空間に残り、同一Workerプロセスが次のリクエストを処理する際にその「解放済みメモリを指すダングリングポインタ」を参照可能な状態となっていました。

---

## 3. パッチ差分（Commit 3584a98b）の詳細コード解説

コミットメッセージ *"Avoid state corruption via bailout"* における主要な変更点を3つに分類して解説します。

### 変更点1: `zend_bailout()` による即時中断から遅延処理（Delayed OOM）への刷新

#### 修正前の課題
従来のメモリマネージャ（Zend MM）は、割り当て失敗時に無条件に `zend_error_noreturn(E_ERROR, "Allowed memory size...")` を呼び出し、内部で `zend_bailout()`（`longjmp`）を実行していました。

```c
/* 修正前の概念コード（Zend/zend_alloc.c） */
if (UNEXPECTED(alloc_size > remaining_memory)) {
    /* 即座にlongjmpが走り、呼び出し元のクリーンアップがスキップされる */
    zend_error_noreturn(E_ERROR, "Allowed memory size of %zu bytes exhausted", limit);
}
```

#### 修正後の対応
リクエスト解析などのクリティカルな初期化処理中においては、即座の `longjmp` を回避し、VM（仮想マシン）が安全にスタックを巻き戻せるチェックポイント（Safe-point）までエラー通知を遅延させるフラグが新設されました。

```c
/* 修正後の概念コード（Zend/zend_alloc.c） */
if (UNEXPECTED(alloc_size > remaining_memory)) {
    if (EG(in_critical_initialization)) {
        /* 即座に脱出せず、遅延エラーフラグを立ててNULLまたは安全なフォールバック値を返す */
        EG(delayed_oom_error) = true;
        return NULL;
    }
    /* クリティカルセクション外であれば通常のエラー処理へ */
    zend_mm_safe_bailout();
}
```
これにより、パーサーやアップロード処理が途中で中断されても、呼び出し元の各関数が正常にポインタの破棄とNULLクリアを完了してからエラーハンドラへ進むよう改修されました。

---

### 変更点2: 回復不能なメモリ破損に対するハードリミット（`_exit(137)`）の導入

#### 修正内容
メモリ枯渇が構造体の安全性を脅かすレベルに達した場合、あるいはメモリ不足によりクリーンアップ処理自体が安全に行えないと判断された場合、Workerプロセスを無理に再利用せず、OSレベルで安全にプロセスを即時停止させる `zend_mm_hard_limit_error()` が追加されました。

```c
/* 新設された関数（Zend/zend_alloc.c） */
ZEND_COLD void zend_mm_hard_limit_error(void) {
    /* ロギング後、ロングジャンプを行わずにプロセスを強制終了 */
    fprintf(stderr, "Fatal: Zend MM hard memory limit reached. Terminating process to prevent memory corruption.\n");
    _exit(137); /* SIGKILL相当の終了コードでプロセスを終了 */
}
```

この変更により、メモリ破壊が疑われる状態のWorkerプロセスが次のリクエストを処理すること自体が物理的に遮断されます。

---

### 変更点3: リクエスト終了時のグローバルポインタの明示的無効化

#### 修正内容
`main/main.c` の `php_request_shutdown()` および各拡張機能（`ext/session` 等）のシャットダウンハンドラにおいて、リクエスト単位のリソースを参照していたグローバルポインタを強制的にNULLで初期化するコードが追加されました。

```c
/* main/main.c の php_request_shutdown 周辺 */
void php_request_shutdown(void *dummy) {
    /* 既存のシャットダウン処理 */
    ...

    /* 追加された修正: 残存するグローバルポインタを明示的にクリア */
    EG(current_execute_data) = NULL;
    EG(exception) = NULL;
    EG(prev_exception) = NULL;
    
    #if PHP_VERSION_ID >= 80200
    /* セッション関連のアップロード進捗構造体ポインタのリセット */
    php_session_cleanup_upload_progress();
    #endif
}
```

---

## 4. 運用・インフラ層における防御と設定値の検証

本パッチを直ちに適用できないシステム、あるいは適用後も多層防御を行いたいシステムにおいて、インフラ層で取るべきアプローチは以下の通りです。

### (1) PHP-FPM の Worker プロセス使い捨て設定
CVE-2026-109619（状態残存）は、**「同一Workerプロセスが複数リクエストを跨いで再利用されること」** が成立条件となります。
そのため、`php-fpm.d/www.conf` において Worker が1リクエスト（または極端に少ないリクエスト数）で再起動されるよう設定することで、プロセス間での状態引き継ぎリスクを大幅に低減できます。

```ini
; php-fpm.d/www.conf
; 1回のリクエスト完了ごとにWorkerプロセスを破棄・再生成
pm.max_requests = 1
```
> **トレードオフ**: プロセスのfork/exitコストが発生するため、スループットとCPU使用率への影響をベンチマークで測定する必要があります。

### (2) リバースプロキシ（Nginx / Envoy / Cloudflare）によるリクエスト流量制御
OOMを誘発する手口の多くは、巨大な `Content-Length` を持つリクエストや、大量のパートを含むマルチパートリクエストを送り込むことです。
アプリケーションの手前で厳格な制限を設けることで、PHPに到達する前にリクエストを遮断します。

```nginx
# nginx.conf
# リクエストボディの最大サイズを制限
client_max_body_size 10M;

# リクエストヘッダのバッファ制限
client_header_buffer_size 1k;
large_client_header_buffers 4 8k;
```

---

## 5. まとめと次の検証課題

- **本質**: PHPのメモリマネージャによる `longjmp` 中断処理が、複雑なリクエスト解析ロジックの不完全な中間状態と衝突した設計上の限界に起因する。
- **恒久対策**: 最新バージョン（8.2.35, 8.3.36, 8.4.27, 8.5.12）への速やかなアップデート。
- **暫定対策**: `pm.max_requests` の最小化、リバースプロキシでのリクエストサイズ制限、OOMログの早期検知。

### 次の検証課題
1. `pm.max_requests = 1` 設定時におけるリクエスト処理のオーバーヘッド測定（ISUCON演習等のベンチマークツールを活用）。
2. Zend Engine のリクエストライフサイクル（`RINIT` -> 実行 -> `RSHUTDOWN`）に関するアーキテクチャ図の整理。
