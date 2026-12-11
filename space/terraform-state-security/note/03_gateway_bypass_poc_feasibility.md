# 03: State 単体解析による「脆弱なゲートウェイ経由の突破」PoC 実現可能性調査

- **作成日**: 2026-12-12
- **ステータス**: 実現可能性調査（ドキュメントベース・PoC 設計案）
- **関連**: [02_ip_restriction_bypass_and_attack_surface.md](02_ip_restriction_bypass_and_attack_surface.md)

---

## 1. 検証したい仮説（リサーチクエスチョン）

> 本番・中核インフラ自体はプライベートネットワークや内部認証で堅牢に閉じているが、外部パートナー向け・開発用のゲートウェイが1箇所だけ設定不備（IP 制限の回避余地や内部への過剰な到達性）を持つ構成を Terraform で構築したとき、**HCL コードを見ずに `terraform.tfstate` 単体を解析するだけで、その脆弱な経路と悪用条件を十分に特定できるか？**

---

## 2. 結論（ドキュメントベースの実現可能性判定）

**結論: 高い確度で実現可能（ローカル完結・クラウド課金ゼロで動的実証できる）**

ただし、Terraform の管理境界によって「State だけで完全に特定できる領域」と「State だけでは間接的な手がかりに留まる領域」が明確に分かれるため、その境界ごと検証対象に含めるのが最も学びが大きい。

---

## 3. State 単体からどこまで脆弱性を特定できるか（構造分析）

### 3.1 State のみで「脆弱性の条件」まで直接特定できるケース

Terraform が設定の中身（インラインルール・起動スクリプト・ネットワーク境界）まで管理している場合、`terraform.tfstate` には以下が平文でそのまま記録される。

| 層 | Terraform 管理リソースの例 | State に露出する情報 | State のみから特定できる攻撃経路 |
| :--- | :--- | :--- | :--- |
| **L3/L4 ネットワーク境界** | `aws_security_group`, `docker_network`, `docker_container.networks_advanced` | 公開ポート、許可 CIDR、ゲートウェイと内部 DB/API が同一ネットワークや SG 参照で繋がっている事実 | どの公開ポートから侵入すれば内部のどのホスト・ポートへ到達できるか |
| **L7 ゲートウェイ / プロキシ設定** | EC2 `user_data`, `docker_container.upload`, `kubernetes_config_map`, `aws_wafv2_web_acl`, `cloudflare_ruleset` | Nginx の `set_real_ip_from` / `real_ip_header` 設定、IP 許可リスト、特定パスの認証除外ルール、バックエンドプロキシ先 | 「`X-Forwarded-For` に許可 IP を偽装すれば通る」「特定パスが IP 制限から漏れている」等の具体的バイパス条件 |
| **CDN / LB 境界** | `aws_cloudfront_distribution` + `aws_lb` / `aws_lb_listener_rule` | CloudFront の裏にある ALB の DNS 名、カスタムヘッダ検証の有無、SG の `0.0.0.0/0` 許可 | WAF/CloudFront の IP 制限を迂回して ALB オリジンを直接叩ける条件 |
| **内部到達用の認証・設定** | `env`, `aws_iam_role_policy`, `aws_iam_role.assume_role_policy` | 内部 API のホスト名・エンドポイント・トークン、AssumeRole の条件 | ゲートウェイ突破後に内部 DB や社内 API へ横展開するための接続先・権限 |

### 3.2 State だけでは直接見えにくいケース（死角・限界）

- **Terraform 管理外の設定層**: ゲートウェイ構築後に Ansible や手動 SSH で配置された Nginx 設定やアプリケーションコード自体は State に含まれない。
- **コンテナイメージ内部の設定**: `docker_container` 等で外部イメージを使っている場合、イメージ名・タグ・環境変数は State に残るが、イメージ内部に焼き込まれた設定ファイル自体は State に残らない。
- **それでも残るリスク**: 仮に L7 の細部が見えなくても、「外部公開ゲートウェイのエンドポイント」「許可 CIDR」「使用ミドルウェアのバージョン」「内部ネットワークへの接続性」は State から読み取れるため、攻撃者の偵察（Reconnaissance）と標的絞り込みには十分に機能する。

---

## 4. ローカル PoC の実現方式比較

クラウド課金や実環境への影響を避け、手元のマシンで安全かつ再現性高く実証するため、2つのアプローチを比較した。

| 方式 | 構成概要 | メリット | デメリット / 制約 | 推奨度 |
| :--- | :--- | :--- | :--- | :--- |
| **案 1: Terraform Docker Provider (`kreuzwerker/docker`) による動的模倣** | ローカルに隔離ネットワーク（`internal_net: internal = true`）と公開側ネットワーク（`edge_net`）を作成。堅牢な内部 API を `internal_net` のみに置き、脆弱な Nginx ゲートウェイ（`X-Forwarded-For` 信頼ミスによる IP 制限不備）を両ネットワークに跨がせて Terraform で構築する | ・実際に「通常アクセスは 403 で拒否されるが、State 解析で抽出した許可 IP をヘッダに付けると内部 API の機密レスポンスが取れる」までエンドツーエンドで実証できる<br>・完全ローカル・無料・再現性 100% | AWS 固有のリソーススキーマ（`aws_security_group` 等）とは属性名が異なる | **最推奨（フェーズ 1）** |
| **案 2: AWS リソースの静的 State モック / LocalStack** | CloudFront + WAF → オリジン直叩き可能な ALB → 内部 DB、あるいは EC2 `user_data` 露出構成を AWS スキーマの State JSON で再現し、`jq` 解析で脆弱構成を抽出する | 実務の AWS State に対する監査クエリ（PoC C）をそのまま設計・検証できる | LocalStack 無料版は CloudFront / WAFv2 等の再現に制限があり、動的な通信バイパス実証には向きにくい | **補完として推奨（フェーズ 2）** |

---

## 5. フェーズ 1（動的 PoC）の具体的な模倣シナリオ設計

カカクコム事案の構造（「堅牢な内部環境」＋「外部パートナー向けゲートウェイの IP 制限回避」＋「内部 DB / 社内 API への到達」）をローカル Docker + Terraform で以下のように抽象化・模倣する。

1. **堅牢な内部環境（`internal_net`: `internal = true`）**
   - 外部から直接ルーティングできない隔離ネットワーク上に、ダミーの社内向け API（または簡易 HTTP サーバー）を配置する。
   - ポート公開（`ports`）は一切行わないため、ホストや外部からは直接アクセス不可。
2. **外部パートナー向けゲートウェイ（`edge_net` + `internal_net` に所属）**
   - Nginx リバースプロキシを配置し、ホストのローカルポート（例: `127.0.0.1:18080`）のみに公開する。
   - Terraform の `docker_container` の `upload` ブロックで Nginx 設定をインライン投入する。
   - **仕込む脆弱性（代表例）**:
     - 本来は外部パートナーの固定 IP（例: `203.0.113.50`）のみを `allow 203.0.113.50; deny all;` で許可する設計。
     - しかし、ロードバランサ配下を想定したつもりの誤設定として `set_real_ip_from 0.0.0.0/0;` と `real_ip_header X-Forwarded-For;` を記述してしまっている（信頼できない送信元からのヘッダをそのままクライアント IP として採用してしまう典型的な設定ミス）。
3. **State 単体解析の検証手順（ブラックボックス模擬）**
   - `terraform apply` で上記環境を構築する。
   - 検証スクリプトには **HCL ファイルを一切読ませず、`terraform.tfstate` のみ** を入力する。
   - `jq` による State 解析だけで以下を自動抽出する：
     - 外部公開ポート（`18080`）
     - ゲートウェイが隔離ネットワーク `internal_net` にも接続されている事実（内部への橋渡し役であること）
     - `upload` に記録された Nginx 設定（Base64 または平文）から、許可 IP（`203.0.113.50`）、`set_real_ip_from 0.0.0.0/0` の不備、内部 API のプロキシパス（例: `/internal/users`）
   - 動作確認：
     - 通常の `curl http://127.0.0.1:18080/internal/users` → `403 Forbidden` で拒否される。
     - State 解析から得た情報のみを使った `curl -H "X-Forwarded-For: 203.0.113.50" http://127.0.0.1:18080/internal/users` → `200 OK` で内部 API のダミーデータが取得できる。

---

## 6. ローカル実行環境の事前確認結果（2026-12-12 時点）

手元環境でのコマンド確認結果は以下の通り。

| ツール | 状態 | 備考 |
| :--- | :--- | :--- |
| `docker` | 利用可能（`Docker version 29.9.2`） | Docker Provider によるローカル環境構築が可能 |
| `jq` | 利用可能（`/usr/local/bin/jq`） | State JSON の解析・抽出スクリプトに使用可能 |
| `terraform` / `tofu` | 未インストール | Homebrew で導入するか、公式コンテナ（`hashicorp/terraform` 等）経由で実行する必要あり |

---

## 7. 参考資料・一次情報リンク

- [Nginx Documentation: Module ngx_http_realip_module (`set_real_ip_from` / `real_ip_header`)](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
- [Terraform Registry: kreuzwerker/docker `docker_container` Resource](https://registry.terraform.io/providers/kreuzwerker/docker/latest/docs/resources/container)
- [Terraform Registry: hashicorp/aws `aws_instance` Resource (`user_data`)](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
- [AWS Documentation: Restricting access to Application Load Balancers (CloudFront)](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/restrict-access-to-load-balancer.html)
