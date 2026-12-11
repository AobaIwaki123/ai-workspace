# 01: HCP Terraform インシデント背景と Terraform State リスクのベースライン調査

- **作成日**: 2026-12-12
- **ステータス**: 初版（ドキュメントベースの事実整理・継続追跡中）

---

## 1. 背景: HCP Terraform セキュリティインシデント（HCSEC-2026-64）

2026年12月に発生した HashiCorp 関連のセキュリティインシデントにより、マネージド IaC 基盤上に保管される Terraform State の漏洩リスクが改めて顕在化した。

| 日付 | 事象 | 概要 |
| :--- | :--- | :--- |
| 2026-12-05 | CI/CD 基盤への不正アクセス検知 | HashiCorp の CI/CD・ビルド基盤において、侵害された GitHub bot アカウント経由でシークレット窃取ワークフローが複数リポジトリへ混入された事象が報告された。 |
| 2026-12-09 | HCP Terraform / HCP Waypoint 一時停止 | HCP Terraform 環境内での不正アクセスが検知され、封じ込め措置としてホスティングサービスが一時停止された。 |
| 2026-12-12 時点 | 調査・強化・段階的復旧準備中 | 一部顧客への影響が確認され個別通知が実施されている。一方、セルフホスト版製品および公式配布バイナリの改ざんは確認されていないと報告されている。 |

### なぜ State 漏洩が深刻な懸念となるのか

HCP Terraform の Workspace には、実行用のクラウド認証情報や VCS トークンだけでなく、**管理下インフラの全属性が記録された State ファイル（および履歴・Plan）** が保管されている。管理プラットフォーム側の境界が突破された場合、Backend 側の透過的暗号化だけでは復号済みデータへのアクセスを防ぎきれず、State 内の機密情報からクラウド環境やデータベースへ横展開されるリスクがある。

---

## 2. Terraform State の構造と主要リスク（公式仕様ベース）

Terraform の State ファイル（`terraform.tfstate`）は、HCL 構成と実世界のインフラリソースを対応付ける JSON ドキュメントである。公式ドキュメント上、セキュリティ観点で特に重要な仕様は以下の通り。

### 2.1 `sensitive = true` は State の保護ではない

変数（`variable`）、出力（`output`）、あるいは Provider スキーマ上で `sensitive` とマークされた値は、CLI 実行時の画面出力やログ上では伏せ字（`(sensitive value)`）としてマスクされる。しかし、State JSON 内では `sensitive_attributes` に属性パスが記録されるだけで、**値自体は平文（cleartext）のまま保存される**。

### 2.2 `data` ソースの取得結果も State にキャッシュされる

「コードにシークレットを直書きせず、Secrets Manager や Vault から `data` ブロックで取得している」という構成は広く採用されているが、Terraform は実行時の一貫性担保のため **`data` ソースの読み取り結果もすべて State ファイルに保存する**。結果として、シークレット管理基盤に隔離した機密値が State へ平文コピーされる構造になる。

### 2.3 Plan ファイル（`.tfplan`）と State 過去履歴の見落とし

- **Plan ファイル**: `terraform plan -out=tfplan` で出力される実行計画ファイルにも、State と同様に平文の機密値が含まれる。CI/CD のアーティファクトとして保存・受け渡しを行っている場合、State とは別の漏洩経路となる。
- **State 履歴・バックアップ**: S3 バージョニングや HCP Terraform の State Version 履歴、ローカルの `terraform.tfstate.backup` には過去の State が残る。設定を修正して最新の State から機密値を除去しても、過去バージョンの履歴に平文が残存し続ける。

### 2.4 State に混入しやすい代表的な機密データ

- データベース初期パスワード、管理用トークン（例: `aws_db_instance.password`）
- 生成系リソースの属性（例: `random_password.result`, `tls_private_key.private_key_pem`）
- シークレット管理サービスを参照する `data` ソースの戻り値
- アプリケーション設定として渡される環境変数や起動スクリプト（例: Lambda 環境変数、EC2 `user_data`、Kubernetes Secret マニフェスト）

---

## 3. 防御アプローチの整理と比較

State 漏洩リスクに対する防御は、大きく「State に書かない」「クライアント側で暗号化する」「保管先と権限を絞る」の3層に分類できる。

| アプローチ | 主な仕組み | 対象ツール / バージョン | 強み | 限界・注意点 |
| :--- | :--- | :--- | :--- | :--- |
| **State に書かない（非永続化）** | Ephemeral Values (`ephemeral`) + Write-Only Arguments (`_wo`, `_wo_version`) | HashiCorp Terraform v1.10+ (ephemeral), v1.11+ (write-only) | そもそも State・Plan に平文が残らない根本対策 | Provider / リソースごとの対応が必要。`_wo_version` を上げ忘れると更新が検知されない。既存 State 履歴の掃除は別途必要 |
| **クライアントサイド暗号化** | HCL `encryption {}` ブロック（AWS KMS / GCP KMS / Azure Key Vault / OpenBao / PBKDF2 等） | OpenTofu v1.7+ | Backend に送信する前に暗号化されるため、ストレージ侵害時も復号鍵がなければ読めない。Plan も暗号化可能 | HashiCorp Terraform にはネイティブ HCL 機能が存在しない |
| **Backend 側暗号化・鍵分離** | S3 SSE-KMS、GCS CMEK、HCP Terraform HYOK（Hold Your Own Key） | Terraform / HCP Terraform | 既存構成への導入が容易。保管時の暗号化（Encryption at Rest）を担保 | 実行基盤や Backend 権限自体が侵害された場合、鍵アクセス権も含めて突破されると平文を読まれる |

---

## 4. 今後の PoC 検証計画

ドキュメント上の仕様を前提としつつ、リスクが大きく実務で落とし穴になりやすい以下のテーマをローカル PoC で検証する。

1. **PoC A（平文混入の実証）**: `sensitive = true`、`data` ソース、`random_password`、および `terraform plan -out=tfplan` によって、実際に `terraform.tfstate` と `tfplan` のどのフィールドに平文が露出するかを確認する。
2. **PoC B（Ephemeral + Write-Only の検証）**: `ephemeral` リソースと `_wo` 引数の組み合わせで State / Plan から値が消えることを確認し、あわせて `_wo_version` の更新漏れ挙動や通常引数からの移行時の State 差分を検証する。
3. **PoC C（Blast Radius 監査）**: ダミーの `tfstate` から `sensitive_attributes` や機密性の高い属性を機械的に抽出し、漏洩時の影響範囲を可視化するチェック手法を検証する。
4. **PoC D（暗号化境界の比較）**: OpenTofu の `encryption {}` ブロックを用いて、クライアントサイド暗号化済み State / Plan の実体を確認し、Backend 側暗号化との違いを整理する。

---

## 5. 参考資料・一次情報リンク

- [HashiCorp Security Advisory HCSEC-2026-64 (HashiCorp Discuss)](https://discuss.hashicorp.com/t/hcsec-2026-64-security-update-regarding-hashicorp-ci-systems-updated-december-8-2026/78844)
- [HashiCorp Services Status Page](https://status.hashicorp.com/)
- [Terraform Documentation: Sensitive Data in State](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
- [Terraform Documentation: Ephemeral Values](https://developer.hashicorp.com/terraform/language/expressions/ephemeral)
- [Terraform Documentation: Write-Only Arguments](https://developer.hashicorp.com/terraform/language/resources/write-only-arguments)
- [OpenTofu Documentation: State and Plan Encryption](https://opentofu.org/docs/language/state/encryption/)
