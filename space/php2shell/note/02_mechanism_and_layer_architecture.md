# PHP2Shell 発生機序とアーキテクチャレイヤー分析

公開日: 2026-10-24
対象: CVE-2026-109618, CVE-2026-109619

---

## 1. 本質的な原因はどのレイヤーにあるのか

「PHPというプログラミング言語」「C言語で書かれたランタイム（Zend Engine）」「プロセス実行モデル（SAPI / PHP-FPM）」「インフラ・OS」の4つの階層に分解すると、本脆弱性の本質が明確になります。

| レイヤー | 概要 | 本脆弱性における関与・判定 |
|---|---|---|
| **① 言語仕様層**<br>(PHP Scripting Language) | スクリプト構文、型、参照カウンタ、GC | **問題なし（無実）**<br>スクリプト開発者はポインタを直接操作できず、`memory_limit` による中断も言語仕様上正常な動作。 |
| **② ランタイム実装層**<br>(Zend Engine / C Core) | Zend MM（メモリマネージャ）、パーサー、C言語実装 | **根本原因（Primary Cause）**<br>C言語レベルで `setjmp`/`longjmp` による大域脱出（`zend_bailout()`）を用いており、リクエストパース途中の未初期化ポインタが中途半端に残存する不備があった。 |
| **③ SAPI / プロセスモデル層**<br>(PHP-FPM, mod_php) | Workerプロセスのプール管理、リクエスト多重化 | **悪用の増幅器（Amplifier）**<br>パフォーマンス向上のために同一Workerプロセスで複数リクエストを連続処理する設計のため、直前リクエストの破損メモリが次リクエストへ引き継がれた。 |
| **④ インフラ / OS層**<br>(Linux Kernel, cgroups) | メモリ管理、OOM Killer (`SIGKILL`) | **境界の相違**<br>OSの `OOMKilled` であればプロセスごと消滅するが、PHPの `memory_limit` は「プロセスを生かしたまま内部で中断するソフトリミット」だったため、破損プロセスが生き残ってしまった。 |

---

## 2. 発生機序のシーケンス（時系列フロー）

以下の図は、第1のリクエストで意図的にメモリ制限を突破させ、第2のリクエストで制御フローが奪われるまでの内部状態の遷移を表しています。

```mermaid
sequenceDiagram
    autonumber
    participant Attacker as "攻撃者 (HTTP Client)"
    participant FPM as "PHP-FPM Worker (単一プロセス)"
    participant Parser as "リクエストパーサー (multipart)"
    participant ZendMM as "Zend Memory Manager"

    Note over Attacker,FPM: 【フェーズ1: 意図的なメモリ枯渇と状態破壊 (CVE-2026-109618)】
    Attacker->>FPM: "リクエスト1 (巨大・複雑なマルチパートデータ)"
    FPM->>Parser: "ボディパース開始 (構造体をヒープに確保)"
    Parser->>ZendMM: "追加メモリの確保要求 (malloc)"
    ZendMM-->>Parser: "memory_limit 超過検知"
    ZendMM->>FPM: "zend_bailout() 実行 (longjmp で大域脱出)"
    Note over Parser,FPM: "※ 通常のクリーンアップがスキップされ、<br/>未初期化・破損したポインタがグローバルに残存 (CVE-2026-109619)"
    FPM-->>Attacker: "500 / Fatal Error (Workerは終了せず次のリクエスト待ちへ)"

    Note over Attacker,FPM: 【フェーズ2: 破損状態の再利用と制御フロー奪取】
    Attacker->>FPM: "リクエスト2 (通常のリクエスト)"
    FPM->>Parser: "新規リクエストの初期化処理"
    Note over FPM,Parser: "※ 直前のリクエストで解放されたはずの<br/>ダングリングポインタを有効と誤認して参照"
    Parser->>ZendMM: "不正な関数ポインタ呼び出し (Use-After-Free)"
    Note over ZendMM,FPM: "攻撃者の指定した制御フローへ分岐 (RCE成立)"
    FPM-->>Attacker: "任意コード実行結果の返却"
```

---

## 3. メモリライフサイクルの状態遷移図

リクエストのライフサイクルにおいて、どの時点で不整合が発生し、なぜWorkerプロセスが汚染されるのかのフローです。

```mermaid
flowchart TD
    Start["リクエスト開始 (RINIT)"] --> Parse["リクエスト解析 (multipart/form-data)"]
    Parse --> NormalAlloc["正常なヒープ割り当て"]
    NormalAlloc --> Exec["スクリプト実行"]
    Exec --> NormalClean["正常クリーンアップ (RSHUTDOWN)"]
    NormalClean --> WorkerIdle["Worker待機 (クリーンな状態)"]

    Parse -->|"メモリ消費"| OOMCheck{"memory_limit 超過?"}
    OOMCheck -->|"Yes"| Bailout["zend_bailout() 呼出 (longjmp)"]
    
    subgraph "脆弱性の核心領域"
        Bailout --> SkipClean["途中の関数戻り値・クリーンアップのバイパス"]
        SkipClean --> IncompleteState["未初期化ポインタが残存 (CVE-2026-109618)"]
        IncompleteState --> StaleGlobals["グローバル変数のクリア漏れ (CVE-2026-109619)"]
    end

    StaleGlobals --> UncleanShutdown["不完全な RSHUTDOWN"]
    UncleanShutdown --> CorruptedWorker["Worker待機 (汚染された状態)"]

    CorruptedWorker --> NextReq["次のリクエスト開始"]
    NextReq --> DanglingRef["解放済み/未初期化メモリの参照 (UAF)"]
    DanglingRef --> Hijack["制御フローの奪取 (RCE)"]
```

---

## 4. なぜCLIでは問題にならず、Web環境（PHP-FPM）で致命的になるのか

CLI環境（コマンドライン実行）と Web環境（PHP-FPM / mod_php）の比較です。

| 観点 | CLI実行 (`php script.php`) | Web実行 (`php-fpm` / `mod_php`) |
|---|---|---|
| **プロセスの生存期間** | 1回の実行ごとにプロセスが `exit()` して終了。 | 同一Workerが数百〜数万リクエストを繰り返し処理。 |
| **メモリ解放の保証者** | **Linux OS（カーネル）**<br>プロセス終了時に仮想アドレス空間全体が一括破棄される。 | **PHPランタイム内部（Zend MM）**<br>ランタイム自身が手作業でポインタを初期化し直す必要がある。 |
| **バグの影響** | メモリ解放漏れがあってもOS終了時に消滅するため無害。 | クリーンアップ漏れがそのまま次のリクエストの実行環境を破壊する。 |

---

## 5. まとめ

1. **言語の問題ではない**: PHPスクリプト言語の構文や型システム、開発者の書き方のミスではなく、処理系（C言語）の例外中断ロジックの不備。
2. **ランタイム（C言語）の設計限界**: `longjmp` という「関数の呼び出し階層を無視して一気にジャンプする古典的なC言語手法」が、現代の複雑なパーサーの状態管理と整合していなかった。
3. **プロセス再利用がトリガー**: 高速化のために「プロセスを殺さずに使い回す」というWebアーキテクチャの前提が、メモリ破壊を次リクエストへの攻撃経路へと繋げてしまった。
