# Terraform State セキュリティ調査・PoC 規約 (AGENTS.md)

このワークスペースは、**Terraform State の仕様・漏洩リスク・防御策（Ephemeral / Write-Only / 暗号化 / Backend 設計）** に関する一次情報調査とローカル PoC 検証を推進するための協業領域です。

---

## ディレクトリ構成と役割

```text
space/terraform-state-security/
├── AGENTS.md             # 本規約ファイル（スコープ・検証・セキュリティルール）
├── discussion.md         # 調査観点・進捗管理・ロードマップ・PoC 計画
├── note/                 # 一次情報調査・検証結果ログ（01_xxx.md 形式）
├── adr/                  # 設計方針・推奨アーキテクチャの意思決定記録 (0001-xxx.md)
└── scripts/              # 再現可能な PoC コード・監査スクリプト
```

---

## 運用・セキュリティルール

1. **機密情報の混入禁止（ダミーデータ原則）**
   - 本ワークスペース内の PoC や検証ログには、本番環境・個人環境の認証情報、実在の API キー、実際の `terraform.tfstate` を一切含めないこと。
   - 検証はすべてローカル完結のダミー値（`local` / `random` / `tls` 等の Provider、または検証用サンドボックス）で再現する。
   - 生成された `*.tfstate`、`*.tfstate.backup`、`*.tfplan`、`.terraform/` は原則コミット対象外とし、検証結果の抜粋のみをマスキングまたはダミー化した上で `note/` に記録する。
2. **一次情報（公式ドキュメント・アドバイザリ）の明記**
   - 仕様・挙動・インシデント事実は推測で書かず、HashiCorp 公式ドキュメント、セキュリティアドバイザリ（HCSEC 等）、OpenTofu 公式ドキュメント等の一次情報リンクを必ず記載する。
3. **進捗・調査観点のリアルタイム同期**
   - 新たに判明したリスク観点や PoC 結果は `discussion.md` のチェックリストと `note/` に随時反映する。
4. **再現性の確保**
   - PoC は使用した Terraform / OpenTofu のバージョンと実行コマンドを明記し、第三者が手元で再検証できる形で `scripts/` 配下に残す。
