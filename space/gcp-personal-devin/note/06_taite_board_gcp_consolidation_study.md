# M2 検討レポート: `taite-board` インフラの GCP 集約とコスト試算

## 1. 結論サマリー

`space/taite-board/k8s/manifests/` を全棚卸しした結果、`taite-board` はすでにデータ正本（GCS）・認証（Identity Platform）・AI パーサー（Cloud Run）・Reconcile（Cloud Run Job）が GCP（`taite-board` プロジェクト）へ移行済みであり、**自宅 k8s に残っているワークロードはわずか 4 つ（永続ボリュームなし・極小リソース）**であることが確認できた。

これらを **Cloud Run（Service + Jobs）＋ Cloud Scheduler ＋ Cloud Run Domain Mapping** へ集約した場合：

- **追加月額コスト試算**: **月額 $0〜$2（約 0〜300 JPY）**（主要コンポーネントがほぼすべて GCP 無料枠内に収容可能）
- **運用エージェントとの相性**: `nginx.conf` がすでに `privacy_json` を標準出力へ出しているため、移行と同時に Cloud Logging へ自動集約される。`aoba-personal-devin-202612` の運用エージェント SA に `taite-board` プロジェクトの読み取り IAM ロールを付与するだけで、**長期鍵・VPN 越えゼロ**で全ログ・全データを監査可能になる。
- **副次的なセキュリティ向上**: 現在自宅 k8s に置いている GCS サービスアカウント JSON キー（`ribonclock-gcs`）を完全に廃止できる。

---

## 2. 現行ワークロードの棚卸しと GCP 移行先マッピング

### 2.1 すでに GCP (`taite-board` プロジェクト) にある資産

- GCS バケット: `gs://taite-board-data`（公開スケジュール正本）, `gs://taite-board-state`（ユーザー同期・ロール正本）
- Cloud Run Service: `taite-parser`（AI パーサー）
- Cloud Run Job: `taite-reconcile`（既存）
- Identity Platform（認証） / Artifact Registry（`asia-northeast1`、500 MB 無料枠内）

### 2.2 自宅 k8s に残っている 4 ワークロードの移行先

| 現行 k8s リソース | 役割・頻度・リソース | GCP 移行先（`taite-board` プロジェクト） | 月額コスト試算 |
| :--- | :--- | :--- | :--- |
| **`ribonclock` Rollout** (`web` + `monitor`) | Web Nginx (`:8080`) + Sync/Admin API (`:8083`)。各 10m〜100m CPU / 16〜64Mi RAM。永続 PVC なし | **Cloud Run Service**（マルチコンテナ・サイドカー構成、リクエスト課金、`min-instances=0`） | **$0〜$1**（無料枠: 18万 vCPU-秒 / 36万 GiB-秒 / 200万 req） |
| **`taite-reconcile` CronJob** | 毎日 04:00 JST（1 日 1 回）。10m〜200m CPU / 32〜128Mi RAM | 既存 **Cloud Run Job** (`taite-reconcile`) + **Cloud Scheduler** (1/3) | **$0**（無料枠内） |
| **`taite-ticketdive-sync` CronJob** | 12:10 / 22:10 JST（1 日 2 回）。`https://lumidive.aooba.net` 参照 | **Cloud Run Job** + **Cloud Scheduler** (2/3) | **$0**（無料枠内） |
| **`taite-timetree-sync` CronJob** | 12:00 / 22:00 JST（1 日 2 回） | **Cloud Run Job** + **Cloud Scheduler** (3/3) | **$0**（無料枠内） |
| **Ingress (5 ドメイン)** | `taite.iorin.net`, `ribonclock.iorin.net`, `rincent.iorin.net`, `dollykiss.iorin.net`, `level7.iorin.net` | **Cloud Run Domain Mapping**（`asia-northeast1` 対応）+ Cloudflare DNS | **$0**（Cloud Load Balancer $18/月 は使わない） |
| **k8s Secrets (4 件)** | `ribonclock-gcs` (廃止可), `ribonclock-auth`, `ribonclock-access-report`, `taite-github-issue-secret` | **Secret Manager**（3〜4 件のみ）＋ GCS は Cloud Run SA の **IAM 認証** へ置換 | **$0**（月 6 アクティブバージョンまで無料） |
| **ログ・メトリクス** | `stdout` (`privacy_json`) + Prometheus (`servicemonitor.yaml`) | **Cloud Logging** + **Cloud Monitoring** | **$0**（ログ 50 GiB/月 無料枠内） |

*注: Cloud Scheduler は 1 請求先アカウントあたり月 3 ジョブまで無料。今回の 3 バッチでちょうど無料枠に収まる（将来 4 本目として `MODE=audit` を追加しても +$0.10/月 ≒ 15 円/月）。*

---

## 3. プロジェクト境界と権限設計（おすすめ）

既存の GCS バケットや Identity Platform を引っ越す手間を避けつつ、予算隔離と単一 IAM 管理を両立するため、以下の 2 プロジェクト構成を維持するのが最も合理的である。

| プロジェクト | 役割 | 予算・権限 |
| :--- | :--- | :--- |
| **`taite-board`**（既存） | 本番アプリ・公開データ・定期バッチ・本番ログ | アプリ用 Cloud Run / GCS / Secret Manager を集約。本番用 Spend Cap も設定可能 |
| **`aoba-personal-devin-202612`**（今回作成） | 自作 Devin（`plan` / `implement`）および将来の運用監査（`audit`） | 月 1,500 JPY Spend Cap で隔離。運用監査 SA に対して `taite-board` プロジェクトの `roles/logging.viewer` と `roles/storage.objectViewer` のみクロスプロジェクト付与 |

---

## 4. トレードオフと事前検証（PoC）で確認すべき点

1. **コールドスタート（`min-instances=0`）**:
   - アクセスが空いた後の初回アクセスに 1〜2 秒の起動遅延が入る。`taite-board` は Service Worker + `localStorage` のオフラインキャッシュがあるため実用影響は小さいが、PoC URL で体感を確認する。
2. **Nginx マルチコンテナのログ共有**:
   - `nginx.conf` が `/dev/stdout` に加えて `/var/log/ribonclock/access.log` へ書いている。Cloud Run の In-Memory Volume（`emptyDir` 相当）でサイドカー間の共有はそのまま維持可能。
3. **自宅 k8s からの切り離し順序（ゼロダウンタイム移行）**:
   - **Step 1 (PoC)**: まず `taite-board` プロジェクトに Cloud Run Service (`ribonclock-gcp-poc`) と 3 つの Cloud Run Jobs を並行作成し、`*.run.app` URL で動作と日次コストを **1〜2 週間** 観察。
   - **Step 2 (バッチ移行)**: コスト問題なしを確認後、Cloud Scheduler を有効化して自宅 k8s の CronJob 3 本を停止（`suspend: true`）。
   - **Step 3 (Web 切替)**: Cloud Run Domain Mapping で 5 ドメインを紐づけ、Cloudflare DNS の向き先を切り替えて完了。

---

## 5. 参考資料（公式ドキュメント）

- [Google Cloud Run Pricing](https://cloud.google.com/run/pricing)
- [Google Cloud Run - Deploying multi-container services (sidecars)](https://cloud.google.com/run/docs/deploying#sidecars)
- [Google Cloud Run - Mapping custom domains](https://cloud.google.com/run/docs/mapping-custom-domains)
- [Google Cloud Scheduler Pricing](https://cloud.google.com/scheduler/pricing)
- [Google Cloud Secret Manager Pricing](https://cloud.google.com/secret-manager/pricing)
- [Google Cloud Observability (Cloud Logging) Pricing](https://cloud.google.com/stackdriver/pricing)
