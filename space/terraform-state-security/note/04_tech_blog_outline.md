# 04: テックブログ記事構成案（Terraform State 単体解析と脆弱なゲートウェイ構成のリスク検証）

- **作成日**: 2026-12-12
- **ステータス**: 構成案（PoC 実行・記事完成は先行実施し、**外部公開は関連インシデント収束後・ほとぼりが冷めたタイミングで実施**）
- **関連**: [01_incident_and_state_risk_baseline.md](01_incident_and_state_risk_baseline.md), [02_ip_restriction_bypass_and_attack_surface.md](02_ip_restriction_bypass_and_attack_surface.md), [03_gateway_bypass_poc_feasibility.md](03_gateway_bypass_poc_feasibility.md)

---

## 公開方針・公開前チェックリスト

- **公開タイミング**: 検証と記事執筆自体は今完了させるが、HCP Terraform（HCSEC-2026-64）および IP 制限回避事案の対応が進行中である間は外部公開を保留し、状況が落ち着いたタイミングで公開する。
- **公開前レビュー観点**:
  - [ ] 特定企業の実名や個別事案と、ローカル模倣 PoC の手口（`X-Forwarded-For` 設定ミス等）が因果関係として誤認されない表現になっているか（必要に応じて実名を伏せて一般化する）
  - [ ] 攻撃手順の扇動ではなく、防御・監査・管理境界の理解を目的としたトーンになっているか
  - [ ] 検証結果に基づく「リスクの有無（あり／条件付きあり／なし）」がタイトルに明示されているか
  - [ ] PoC 実行ログや抜粋に実在の機密情報・環境情報が一切含まれていないか

---

## 記事の編集方針

1. **非扇情・事実ベース**: 特定組織の批判や過度な危機煽りを避け、公開されているインシデント事実と公式ドキュメント仕様を起点に、客観的な技術検証として記述する。
2. **リスクなしも含めて価値とする**: 検証の結果、特定条件下でのみリスクが成立する、あるいは State 単体では直接突破できないと判明した場合でも、その境界条件を明確にすること自体を記事の価値とする。
3. **タイトルにリスクの有無を明示する**: 読者が結論を誤認しないよう、PoC 完了後に確定した「リスクの有無（あり／条件付きあり／なし）」をタイトルに含める。
4. **再現性と透明性**: ローカル完結（Docker + Terraform）の構成と検証用 `jq` コマンドを公開し、読者が手元で同じ検証を再現できるようにする。

---

## タイトル案（検証結果に応じて確定）

| 検証結果のパターン | タイトル案 |
| :--- | :--- |
| **条件付きでリスクあり**（想定有力） | Terraform State 単体から脆弱なゲートウェイ構成は特定できるのか：ローカル検証で確認した条件付きリスクと境界条件 |
| **明確にリスクあり** | Terraform State 漏洩はシークレット以外もリスクになり得る：脆弱なゲートウェイ模倣環境での State 単体解析検証 |
| **リスクなし**（State 単体では直接突破不可） | Terraform State 単体で脆弱なゲートウェイの突破条件は特定できるのか：検証の結果「直接リスクなし」となった理由と例外 |

---

## 全体構成（5章立て）

### 第1章: 問い（なぜ今これを検証するのか）

- **背景の整理（テーブル）**: 2026年12月に相次いだ2つの公開事象を事実ベースで簡潔に並べる。

| 時期 | 公開事象 | 本記事の問いにつながる観点 |
| :--- | :--- | :--- |
| 2026年12月 | HCP Terraform 環境への不正アクセス検知・サービス一時停止（HCSEC-2026-64） | 管理基盤が侵害された場合の Terraform State 漏洩リスクが改めて現実的な論点となった |
| 2026年12月 | 外部パートナー向け開発環境ゲートウェイにおける IP 制限回避事案（カカクコム公式発表） | IP 制限単体での境界防御には限界があり、開発・検証環境のゲートウェイが内部到達の起点になり得る |

- **本記事で検証する問い**:
  - 従来の State 議論は「パスワードやトークンが平文で残る」点に集中していたが、近年は Ephemeral Values（Terraform v1.10+）や Write-Only Arguments（v1.11+）により、シークレット自体を State に書かない対策が進んでいる。
  - では、**シークレットを排除できたとしても、State に残る構成情報（ネットワーク境界、許可 IP、ゲートウェイ設定など）単体の解析から、堅牢な内部環境につながる脆弱なゲートウェイの穴を突くことはできるのか？**

---

### 第2章: ドキュメントベースの仮説（仕様上どこまで State に残るのか）

- **公式仕様に基づく露出境界の整理（テーブル）**:

| レイヤー | Terraform 管理リソースの例 | State JSON に残る情報 | State 単体での特定可能性（仮説） |
| :--- | :--- | :--- | :--- |
| **L3/L4 ネットワーク境界** | `aws_security_group`, `docker_network`, 公開ポート設定 | 許可 CIDR、公開ポート、ゲートウェイと内部ネットワークの接続関係 | **高い**（侵入の入口と内部到達先の地図が判明する） |
| **L7 インライン設定** | EC2 `user_data`, `docker_container.upload`, `aws_wafv2_web_acl`, `cloudflare_ruleset` | リバースプロキシ設定（`set_real_ip_from` / `real_ip_header` 等）、IP 許可リスト、プロキシ先パス | **高い**（設定不備によるバイパス条件まで直接読み取れる） |
| **Terraform 管理外の L7 設定** | 外部イメージ内蔵設定、構築後の Ansible / 手動設定 | イメージ名・タグ・環境変数のみ（設定ファイル本文は残らない） | **低い**（バイパス条件の直接特定は不可。ただし偵察情報としては機能） |

- **検証する2つの仮説**:
  - **仮説 1（Case 1: L7 設定も Terraform 管理）**: ゲートウェイの IP 制限設定を Terraform 経由で投入している場合、HCL を見ずに `terraform.tfstate` 単体からバイパス条件を特定し、内部 API へ到達できる。
  - **仮説 2（Case 2: L7 設定はイメージ内蔵・管理外）**: ゲートウェイ設定が Terraform 管理外にある場合、State 単体では直接のバイパス手順は特定できないが、公開ポート・内部ネットワークへの橋渡し構造・使用イメージは露出する。

---

### 第3章: 検証方法の整理（ローカル完結 PoC 設計）

- **検証の安全原則**: 実在サービスや本番環境へのテストは一切行わず、すべてローカルの隔離 Docker ネットワークとダミーデータで完結させる。
- **模倣アーキテクチャ図（Mermaid）**:

```mermaid
flowchart LR
    Client["検証クライアント (127.0.0.1)"] -->|"通常アクセス: 403 / 偽装ヘッダ: 検証対象"| EdgeNet["公開側ネットワーク (edge_net)"]
    subgraph EdgeZone["外部接続境界"]
        EdgeNet --> Gateway["脆弱なゲートウェイ (Nginx / 127.0.0.1:18080)"]
    end
    subgraph InternalZone["堅牢な内部環境 (external access 不可)"]
        InternalNet["隔離ネットワーク (internal_net: internal=true)"]
        InternalAPI["ダミー社内 API (公開ポートなし)"]
        InternalNet --> InternalAPI
    end
    Gateway -->|"内部への橋渡し接続"| InternalNet
```

- **ブラックボックス検証フロー（Mermaid）**:

```mermaid
sequenceDiagram
    participant TF as "Terraform (構築側)"
    participant State as "terraform.tfstate (単体)"
    participant Analyzer as "解析スクリプト (jq / HCL非参照)"
    participant GW as "脆弱なゲートウェイ"
    participant API as "隔離された社内API"

    TF->>GW: "Docker Provider で環境構築"
    TF->>State: "State JSON を出力"
    State->>Analyzer: "State ファイルのみを渡す"
    Analyzer->>Analyzer: "公開ポート・ネットワーク接続・設定不備を抽出"
    Analyzer->>GW: "通常リクエスト (ヘッダなし)"
    GW-->>Analyzer: "403 Forbidden (IP制限により拒否)"
    Analyzer->>GW: "Stateから抽出した許可IPを X-Forwarded-For に付与"
    GW->>API: "誤設定によりIP制限を通過し内部へ転送"
    API-->>Analyzer: "200 OK (内部ダミーデータ取得)"
```

- **比較検証する2ケース（テーブル）**:

| ケース | ゲートウェイ設定の配置場所 | 検証の狙い |
| :--- | :--- | :--- |
| **Case 1** | Terraform の `docker_container.upload` で Nginx 設定をインライン投入 | L7 設定が State に残る構成で、State 単体からバイパス条件が完全に特定できるかを確認 |
| **Case 2** | 事前ビルドした Docker イメージ内に Nginx 設定を焼き込み、Terraform はコンテナ起動のみ担当 | L7 設定が State に残らない構成で、State 単体からどこまで見えてどこから見えないか（リスクの境界）を確認 |

---

### 第4章: 検証結果の公開（PoC 実行後に埋めるセクション）

- **実行環境バージョン表**（OS / Docker / Terraform / Provider / `jq`）
- **State 解析コマンドと実際の抽出結果**（`jq` コマンドと出力ログの抜粋）
- **Case 1 / Case 2 の検証結果比較表**:

| 確認項目 | Case 1 (L7 設定を Terraform 管理) | Case 2 (L7 設定をイメージ内蔵) |
| :--- | :--- | :--- |
| 公開ポート・エンドポイントの特定 | （検証結果を記載） | （検証結果を記載） |
| 内部ネットワークへの橋渡し構造の特定 | （検証結果を記載） | （検証結果を記載） |
| 許可 IP およびヘッダ信頼不備の特定 | （検証結果を記載） | （検証結果を記載） |
| 通常リクエストの結果 | （検証結果を記載） | （検証結果を記載） |
| State 解析情報のみでのバイパス可否 | （検証結果を記載） | （検証結果を記載） |

---

### 第5章: 結論（リスクの有無と実務での対策整理）

- **問いへの回答**: 検証結果に基づき、「State 単体解析によるリスクの有無」と「成立する条件・成立しない条件の境界」を明確に述べる。
- **実務での防御の2層構造（テーブル）**:

| 防御レイヤー | 代表的な仕組み | 守れる対象 | 守れない対象 |
| :--- | :--- | :--- | :--- |
| **第1層: State に書かない** | Terraform Ephemeral Values (v1.10+) / Write-Only Arguments (`_wo`, v1.11+) | パスワード、API トークン、一時認証情報などのシークレット値 | ネットワーク構成、許可 CIDR、ゲートウェイ構造などの非シークレット構成情報 |
| **第2層: State を読ませない** | Backend の厳格な RBAC・本番/開発のアカウント分離、OpenTofu クライアントサイド暗号化 (`encryption {}`) | シークレット・構成情報を含む State ファイル全体 | 実行基盤や復号鍵そのものが同時に侵害された場合 |

- **参考資料・一次情報リンク**:
  - [HashiCorp Security Advisory HCSEC-2026-64](https://discuss.hashicorp.com/t/hcsec-2026-64-security-update-regarding-hashicorp-ci-systems-updated-december-8-2026/78844)
  - [株式会社カカクコム 公式発表（2026年12月10日）](https://corporate.kakaku.com/news/20261210)
  - [Terraform Documentation: Sensitive Data in State](https://developer.hashicorp.com/terraform/language/state/sensitive-data)
  - [Terraform Documentation: Ephemeral Values](https://developer.hashicorp.com/terraform/language/expressions/ephemeral)
  - [Terraform Documentation: Write-Only Arguments](https://developer.hashicorp.com/terraform/language/resources/write-only-arguments)
  - [OpenTofu Documentation: State and Plan Encryption](https://opentofu.org/docs/language/state/encryption/)
  - [Nginx Documentation: ngx_http_realip_module](https://nginx.org/en/docs/http/ngx_http_realip_module.html)
