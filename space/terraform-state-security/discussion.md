# Terraform State セキュリティ調査・PoC ディスカッション & 進捗管理 (discussion.md)

このドキュメントでは、HCP Terraform インシデント（HCSEC-2026-64）を契機とした Terraform State の構造理解・リスク評価・PoC 検証の進捗をリアルタイムで管理します。

---

## 目的・ゴール

- Terraform State（および Plan ファイル・履歴）に何がどのように記録されるのかを、公式ドキュメントと実機検証の両面から正確に把握する。
- State が漏洩した場合の現実的なリスク（平文シークレット、認証情報、構成情報からの横展開など）を構造的に整理する。
- リスクが大きい箇所についてローカル PoC を実施し、防御策（Ephemeral Values / Write-Only Arguments / クライアントサイド暗号化 / Backend 権限分離）の効果と限界を見極める。

---

## 調査観点トラッカー

| ID | 領域 | 調査・検証観点 | ステータス | 関連ノート / PoC |
| :--- | :--- | :--- | :--- | :--- |
| **Q1** | インシデント背景 | HCSEC-2026-64（HCP Terraform 侵害・サービス停止）の事実関係と State 漏洩懸念の整理 | 初版完了（継続追跡） | [01_incident_and_state_risk_baseline.md](note/01_incident_and_state_risk_baseline.md) |
| **Q2** | State 構造 | `terraform.tfstate` JSON スキーマ（`resources`, `data`, `outputs`, `sensitive_attributes`, `serial`, `lineage`）の仕様確認 | 初版完了 | [01_incident_and_state_risk_baseline.md](note/01_incident_and_state_risk_baseline.md) |
| **Q3** | 平文混入リスク | `sensitive = true` / `data` ソース / `random_password` / `tfplan` ファイルにおける平文露出の実証 | 未着手（PoC A） | 予定 |
| **Q4** | 履歴・ライフサイクル | S3 バージョニング・State 履歴・`tfstate.backup` に過去シークレットが残留するリスクと削除手順 | 未着手 | 予定 |
| **Q5** | Terraform 対策 | Ephemeral Values (v1.10+) と Write-Only Arguments (`_wo`, v1.11+) の挙動・移行時の注意点・Provider 対応ギャップ | 未着手（PoC B） | 予定 |
| **Q6** | 暗号化境界 | Backend 側暗号化（S3 SSE-KMS / HCP HYOK）とクライアントサイド暗号化（OpenTofu `encryption {}`）の脅威モデル比較 | 未着手（PoC D） | 予定 |
| **Q7** | 影響範囲の監査 | 既存 `tfstate` から機密属性・漏洩時 Blast Radius を機械的に棚卸しする手法 | 未着手（PoC C） | 予定 |
| **Q8** | 攻撃面・境界突破 | IP 制限回避事案（カカクコム 2026-12-10 公表）を踏まえた「IP 制限付きトークン漏洩」および「非シークレット構成情報（CIDR・ゲートウェイ・開発環境境界等）の露出による攻撃面拡大」リスク | 初版完了（PoC C に反映予定） | [02_ip_restriction_bypass_and_attack_surface.md](note/02_ip_restriction_bypass_and_attack_surface.md) |
| **Q9** | ゲートウェイ突破 PoC | 堅牢な内部環境に接続する脆弱なゲートウェイをローカル模倣し、`terraform.tfstate` 単体解析だけで脆弱性特定・バイパス条件抽出が可能かを検証 | 実現可能性調査完了（PoC E） | [03_gateway_bypass_poc_feasibility.md](note/03_gateway_bypass_poc_feasibility.md) |
| **Q10** | テックブログ構成 | 非扇情・検証ベースの5章構成（問い・仮説・検証方法・結果・結論）と Mermaid / Table 整理（執筆は先行完了し、公開はインシデント収束後） | 構成案・公開方針確定 | [04_tech_blog_outline.md](note/04_tech_blog_outline.md) |

---

## ロードマップ / タスク

| Step | 項目 | 内容 | 状況 |
| :--- | :--- | :--- | :--- |
| **Step 1** | **ベースライン調査（ドキュメント）** | インシデント事実・公式仕様・リスク観点の棚卸しとベースラインノート作成 | 進行中 |
| **Step 2** | **リスク実証 PoC（平文混入）** | `sensitive` / `data` ソース / `.tfplan` での平文露出をローカル再現（PoC A） | 未着手 |
| **Step 3** | **防御策 PoC（Ephemeral / `_wo`）** | Terraform 1.11+ の `ephemeral` + `_wo` による非保存化と移行・ローテーション時の落とし穴を検証（PoC B） | 未着手 |
| **Step 4** | **監査・暗号化境界の検証** | State 監査スクリプト（PoC C）および OpenTofu クライアントサイド暗号化との比較検証（PoC D） | 未着手 |
| **Step 5** | **運用方針の言語化（ADR）** | 実務で採用すべき State 保護・Backend 設計・シークレット運用ガイドラインの確定 | 未着手 |

---

## 決定事項 (ADR一覧)

- なし（PoC 完了後に策定予定）

---

## 直近のネクストアクション

- [x] ローカル環境の `terraform` / `tofu` / `docker` / `jq` の有無を確認する（`docker` 29.9.2 / `jq` あり、`terraform` / `tofu` 未導入）
- [ ] PoC E（脆弱なゲートウェイ模倣＋State 単体解析によるバイパス実証）の実行環境（`terraform` 導入またはコンテナ実行）を決めて着手する
- [ ] PoC A（`sensitive` / `data` ソース / `tfplan` の平文混入実証）の検証スコープと構成を確定して実行する
- [ ] HCSEC-2026-64 の続報（復旧状況・最終報告）があれば `note/01` に追記する
