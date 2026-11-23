# 【Tech Blog 草案 4】Kubernetes でコンテナを再起動せずにメモリを拡張・縮小したら Go アプリはどうなる？cgroup v2 と GOMEMLIMIT のリアルタイム追従実験

- **ターゲットカンファレンス**: Go Conference / Cloud Native Days (登壇カテゴリ: Kubernetes・Linux カーネル・ランタイム)
- **発表時間目安**: 20〜30 分

---

## 1. はじめに（課題意識とフック）

従来の Kubernetes では、Pod のリソース上限（CPU / メモリ）を変更するには「Pod の再作成（再起動）」が不可欠でした。接続が切断され、コールドスタートが発生するため、本番環境で気軽にリソースを変更することは困難でした。

しかし、Kubernetes 1.27 で導入され、最近のバージョン（1.32+）で実用化が進んでいる **In-Place Pod Vertical Scaling (KEP-1287)** により、コンテナを殺すことなく稼働中のまま `limits.memory` を `256Mi` から `1Gi` へ、あるいは `1Gi` から `256Mi` へ動的変更できるようになりました。

> 「だが、そのコンテナの中で動いている Go アプリケーションは、本当に再起動なしで新しいメモリ上限に適応できているのだろうか？」

本記事では、Kubernetes クラスタ上で In-Place Resize を実際に発動させ、稼働中の Go アプリケーションの cgroups、`GOMEMLIMIT`、およびカーネル OOM Killer のリアルタイムな挙動を追跡します。

---

## 2. 実験で暴かれる残酷な現実：古いリミットによる即死 (OOMKilled)

### 実験シナリオ
1. **初期状態**: `limits.memory: 1Gi` で Go 製 Web API を起動。
2. **インプレース縮小**: Kubernetes API から Pod を再起動せずに `limits.memory: 256Mi` へ即時変更。
3. **負荷印加**: トラフィックを流して 300MB のヒープを確保させる。

### 何が起きるのか？
- **cgroup v2 のファイルシステム**:
  `/sys/fs/cgroup/memory.max` は即座に `268435456` (256MB) に書き換わる。
- **Go ランタイムの認識**:
  Go の起動時に設定された `GOMEMLIMIT`（または起動時のみ cgroup を読む `automemlimit`）は、**依然として 1GB を基準にした古い値（約 900MB）を保持したまま稼働し続ける**。
- **結末**:
  Go の GC は「まだ 900MB まで余裕がある」と判断して GC を走らせず、ヒープを 300MB まで拡大させます。しかし Linux カーネル側の上限は 256MB に縮小されているため、**カーネルの OOM Killer が発動し、`SIGKILL (Exit Code 137)` で即死** します。

「再起動なしでリソースを安全に縮小したはずが、Go ランタイムが追従できないせいで逆にサービス停止を引き起こす」という致命的なギャップです。

---

## 3. 解決策：cgroup v2 イベント駆動と Go プロポーザル #75164 の最前線

### なぜ Go 1.25 で CPU は解決し、メモリは解決していないのか？
- **CPU (GOMAXPROCS)**:
  Go 1.25 において、ランタイムが cgroup の CPU クォータを自動認識する機能（golang/go#73193）がマージされました。
- **メモリ (GOMEMLIMIT)**:
  メモリに関しては、「何％のヘッドルームを空けるべきか」「動的変更をどう検知するか」で合意が難航し、現在進行形で **[golang/go#75164](https://github.com/golang/go/issues/75164)** で議論が紛糾しています。

### リアルタイム追従の技術検証
ポーリング（定期チェック）に頼らず、Linux cgroup v2 の `cgroup.events` / `memory.events` ファイルに対する `epoll` / `inotify` 監視を Go コード内に組み込むことで、カーネル側での `memory.max` 変更を数十ミリ秒で検知し、`runtime/debug.SetMemoryLimit` を動的に追従させる PoC を検証します。

---

## 4. Go Conference トークとしての見どころ

- **インフラとアプリの境界の面白さ**:
  Kubernetes の最新機能（In-Place Resize）と Linux カーネル（cgroup v2）、そして Go ランタイムの GC 制御が交差する、極めて密度の高い技術トーク。
- **実機デモのインパクト**:
  `kubectl patch` で Pod のメモリ上限をライブで縮小させ、追従ウォッチャーがない Pod は OOM 死し、追従ウォッチャーがある Pod は瞬時に GC を走らせて生き残る様子をターミナルで対比実演。

---

## 5. 参考文献

- [KEP-1287: In-Place Update of Pod Resources (Kubernetes Enhancement Proposals)](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/1287-in-place-update-pod-resources)
- [proposal: runtime: cgroup memory limit aware GOMEMLIMIT default (golang/go#75164)](https://github.com/golang/go/issues/75164)
- [Control Group v2 (Linux Kernel Documentation)](https://docs.kernel.org/admin-guide/cgroup-v2.html)
