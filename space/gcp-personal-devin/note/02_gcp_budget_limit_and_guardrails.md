# GCP における予算上限（Limit / Hard Cap）と多層防御の設計調査

## 1. 前提: なぜ「GCP の予算設定」だけでは危険なのか

GCP を初めて個人利用する際にもっとも陥りやすい落とし穴は、「**通常の Cloud Billing Budgets（予算とアラート）は通知を送るだけであり、リソースや課金を自動的に停止しない**」という仕様である。

また、Google Cloud には対象サービスの利用を自動で一時停止する「**Spend Cap Budgets（利用額上限）**」が提供されているものの、すべての GCP サービスが対象ではなく、さらに課金データの集計遅延（数分〜）によって設定額をわずかに超過する可能性がある。

したがって、自律型コーディングエージェントのように「バグや無限ループで短時間に大量のトークン・計算資源を消費しうるワークロード」を安全に動かすには、**単一の仕組みに頼らない 4 層の多層防御（Defense in Depth）**を組む必要がある。

---

## 2. 多層防御の全体像

```mermaid
flowchart TD
    L1["Layer 1: エージェント・LLM 層 (max_iterations / max_budget_per_task)"]
    L2["Layer 2: コンピュート実行層 (Cloud Run timeout / GCE maxRunDuration)"]
    L3["Layer 3: GCP API Quotas 層 (Vertex AI TPM・RPM / GCE vCPU 上限)"]
    L4["Layer 4: GCP 課金・予算層 (Spend Cap Budgets + Pub/Sub 自動停止)"]

    L1 --> L2
    L2 --> L3
    L3 --> L4
```

上流（Layer 1〜3）ほど**リアルタイム性が高く被害を小さく止められる**一方、下流（Layer 4）は**設定漏れや想定外の課金に対する最後の砦（サーキットブレーカー）**として機能する。

---

## 3. 各レイヤーの具体的な Limit 機構と注意点

### 3.1 Layer 4: GCP 課金・予算層（Spend Cap Budgets と Pub/Sub 自動停止）

#### A. Spend Cap Budgets（GCP ネイティブの利用額上限）

Google Cloud の Cloud Billing では、指定した月間予算の 100% に達した時点で対象サービスの利用を自動一時停止する「**Spend Cap Budgets**」が提供されている。

| 項目 | 仕様・制約 |
| :--- | :--- |
| **対象となる主な GCP サービス** | **Gemini API**、**Vertex AI** (Gemini Enterprise Agent Platform)、**Cloud Run**、**Cloud Run functions**（Firebase 系も一部対象） |
| **対象外の主なサービス** | **Compute Engine (GCE)**、GKE、Cloud SQL、Persistent Disk 等の常駐インフラ |
| **適用単位** | **単一プロジェクト × 単一サービス**ごと（複数プロジェクト横断やラベル単位は不可） |
| **集計期間** | **月次（毎月 1 日〜月末）固定**。日次やカスタム期間は不可 |
| **契約条件** | Google との直接契約アカウント（First-party）のみ対象。リセラー経由は対象外 |
| **超過時の挙動** | 新規リクエストがブロック（HTTP 5xx 等）され、手動解除するか翌月 1 日になるまで停止状態が継続 |
| **重要な注意点（遅延）** | 利用ログ集計のパイプライン遅延により**即座（ミリ秒単位）には止まらない**。実行中の処理やラグの間の利用分は請求されるため、心理的な許容上限より少し低め（例: 許容 $30 なら $20〜$25）に設定するのが推奨される |

**設計上の示唆**: コンピュートに **Cloud Run Jobs**、LLM に **Vertex AI / Gemini API** を選ぶと、主要 2 コンポーネントの両方を GCP ネイティブの Spend Cap Budgets の保護下に置ける点が大きなメリットになる。

#### B. Cloud Billing Budgets + Pub/Sub + Cloud Run functions による課金無効化（GCE 利用時やプロジェクト全体の最終防衛線）

GCE など Spend Cap Budgets の対象外サービスを使う場合や、プロジェクト全体の合算額で強制停止したい場合は、Google Cloud 公式がサンプルを提供している「**プログラムによる予算通知（Programmatic Notifications）**」を使う。

- **仕組み**: Budget アラート（例: 予算の 100% 超過）を Cloud Pub/Sub トピックへ送信し、それをトリガーに Cloud Run functions を起動して Cloud Billing API 経由で対象プロジェクトの請求アカウント紐付けを解除（Disable billing）、または特定 GCE VM を停止する。
- **注意点**:
  - 請求アカウントの紐付けを解除すると、そのプロジェクト内の**全リソースが停止・無効化**されるため、**必ず個人用エージェント専用の GCP プロジェクトを分離して作成すること**。
  - 課金イベントの配信には遅延があるため、短時間のスパイク（例: 10 分で $100 消費する暴走スクリプト）を完全に防ぐ用途には向かず、あくまで「消し忘れ・放置による月末の事故防止」として位置づける。

---

### 3.2 Layer 3: GCP API Quotas（リアルタイム流量制限）

課金集計の遅延を補う最も確実な GCP 標準機能が **IAM & Admin > Quotas** による上限引き下げである。

- **Vertex AI の TPM / RPM 引き下げ**: 対象リージョンのモデルごとの Tokens Per Minute (TPM) や Requests Per Minute (RPM) のクォータ上限を意図的に低く設定しておく。暴走ループが起きても `429 Too Many Requests` で即座にスロットリングされ、短時間で高額課金になる事態を物理的に防げる。
- **Compute Engine の vCPU / インスタンス数上限**: 個人用プロジェクトであれば、利用リージョンの vCPU 上限を最小限（例: 4〜8 vCPU）に絞っておくことで、誤操作やスクリプトのバグによる大量 VM 起動を防げる。
- **Cloud Run の `max-instances` / 並列度制限**: サービスやジョブの最大同時実行数を `1`〜`2` に制限する。

---

### 3.3 Layer 2: コンピュート実行層のタイムアウト・自動停止

「VM を消し忘れた」「エージェントがハングして何時間も課金され続けた」を防ぐ設定。

- **Cloud Run Jobs の場合**:
  - `--task-timeout` を短め（例: `30m` や `60m`）に設定する。上限は 168 時間だが、個人用 Devin の 1 タスクで 1 時間以上ハングし続ける状態は異常とみなして強制終了させるのが安全。
  - `--max-retries=0` に設定し、失敗したタスクが自動で何度も再実行されて LLM コストを浪費するのを防ぐ。
- **Compute Engine (GCE) の場合**:
  - インスタンス作成時に **`maxRunDuration`（最大実行時間）** を設定し、例えば 2 時間後に自動停止（`STOP`）または自動削除（`DELETE`）させる。
  - 夜間・未利用時間帯の消し忘れ対策として **Instance Schedules**（毎日決まった時刻に自動停止）を併用する。

---

### 3.4 Layer 1: エージェント / LLM 層のハードリミット

コストの大部分を占める LLM 推論費を最も精密に制御できるのがこの層である。

| 制御対象 | 具体的な設定例 | 効果 |
| :--- | :--- | :--- |
| **OpenHands 本体** | `config.toml` の `max_budget_per_task = 2.00`（USD）、`max_iterations = 50` | 1 タスクの上限金額と最大ターン数を厳格に制限（デフォルトは `max_budget_per_task = 0.0` で無制限のため必須設定） |
| **ヘッドレス CLI エージェント** | 最大ターン数・最大コスト上限フラグ、タイムアウト付きラッパースクリプト | 無限エラー修正ループによるトークン浪費を即座に遮断 |
| **LLM プロバイダ側の上限（外部 API 併用時）** | Anthropic / OpenAI / OpenRouter 等の「月間 Spend Limit」または「プリペイドクレジット（オートリチャージ OFF）」 | クレジット残高が $0 になった瞬間に API が完全に止まるため、**予算感覚がわからない初期段階では最も心理的安全性が高い** |
| **LLM ゲートウェイ（必要時）** | LiteLLM Proxy の Virtual Key ごとの `max_budget` 設定 | 複数モデルを跨いでも統一的なドル上限でリアルタイム遮断が可能 |

---

## 4. 予算上限の推奨スターター設定案（例: 月間 $20 上限で始める場合）

初めて個人用 Devin 的基盤を GCP 上で試す場合の、現実的かつ安全な設定セットの例を示す。

1. **プロジェクト分離**: 既存の GCP プロジェクトとは別に、`personal-devin-sandbox` 等の専用プロジェクトを作成する。
2. **Spend Cap Budgets の設定**:
   - Cloud Run に対して月間 $5 の Spend Cap を設定
   - Vertex AI / Gemini API に対して月間 $15 の Spend Cap を設定（Vertex AI を使う場合）
3. **通常 Budget Alert の設定**:
   - プロジェクト全体に対して月間 $20 の予算を作成し、50% ($10)・80% ($16)・100% ($20) でメール通知（必要に応じ Pub/Sub 連携）。
4. **実行・エージェント上限の設定**:
   - Cloud Run Jobs の `--task-timeout=30m`、`--max-retries=0`
   - エージェント側の 1 タスク上限を `$1.00〜$2.00`、最大ターン数を `30〜50` に設定
5. **（GCE を使う場合のみ追加）**:
   - `maxRunDuration` を 2 時間に設定し、Instance Schedule で毎日深夜に自動停止をかける。

---

## 5. 参考資料（公式ドキュメント・一次情報）

- [Google Cloud Billing - Create, edit, or delete budgets and budget alerts](https://cloud.google.com/billing/docs/how-to/budgets)
- [Google Cloud Billing - Set up programmatic budget notifications (Pub/Sub)](https://cloud.google.com/billing/docs/how-to/budgets-programmatic-notifications)
- [Google Cloud Billing - Examples of automated cost control responses (Disable billing)](https://cloud.google.com/billing/docs/how-to/notify)
- [Google Compute Engine - Limit the runtime of a VM (maxRunDuration)](https://cloud.google.com/compute/docs/instances/limit-vm-runtime)
- [Google Cloud - View and manage quotas](https://cloud.google.com/docs/quotas/view-manage)
- [OpenHands Configuration Reference](https://docs.all-hands.dev/)
