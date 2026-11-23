# 自宅インフラ統合基盤

## 目的

- Terraform、VM の初期構成、Kubernetes の管理を新しい infra リポジトリに整理する。
- 特定の PC に依存せず、認証情報と Terraform state を維持して自宅基盤を操作できるようにする。
- AI の判断に依存せずに作業できるハーネスとツールセットを提供し、AI からも利用できるようにする。

## 優先順位

- MUST: 認証情報と state を別の実行環境から安全に利用でき、復旧可能であること。特に既存 state とリソースの対応を維持する。
- WANT: 3 リポジトリの統合とハーネスによる一連の操作。Ansible の利用は必須ではない。

## ハーネスと疎結合の方針

- 単に AI が Terraform、初期設定、k0sctl を順に選んで実行するのではなく、各操作の入力、前提、実行、結果、失敗時の扱いをツール側で定義する。
- AI は利用可能なツールの呼び出し元の一つとし、同じ操作を人間や他の実行環境からも利用できるようにする。
- Terraform、マシン初期設定、Kubernetes はそれぞれ単独で利用できる責務を維持し、複合操作が必要な場合はハーネスが明示的な契約に沿って組み合わせる。
- 認証情報や Terraform state はハーネスの実行環境から分離し、既存リソースに対する一元的な state の対応と復旧可能性を維持する。
- ツールの具体的な操作単位、実行条件、失敗からの再開方式、変更操作の権限境界は今後の設計事項とする。

## 調査状況

- `repos/` に k8s-cluster、ansible、Proxmox-Terraform をそれぞれ独立した Git クローンとして取得した。クローンは親リポジトリの追跡対象外。
- terraform.vm のホーム配下には環境ごとに分かれた `terraform.tfstate` が 22 件あることを確認した。内容、バックアップ、実行中の backend 設定は未確認。
- Proxmox-Terraform は VM と LXC を扱い、VM は cloud-init を使っている。README は provider の認証情報をファイルに記載する現在の手順を示す。
- ansible は VM/LXC の共通初期化に apt、ユーザー設定、Docker、Tailscale 等の role を使っている。用途の全体と実際の適用先は要確認。
- k8s-cluster は k0sctl と Argo CD を中心に構成され、clusterctl と bootstrap 手順が既にある。GitOps の参照先変更には実クラスタと prune の確認が必要。

## 直近の検討項目

- [ ] state・設定・認証の所在、バックアップ、実際の backend とバージョンを秘密値を表示せず調査する。
- [ ] 別環境での Terraform plan と state 復旧を MVP の受け入れ条件として設計する。
- [ ] Ansible の各機能を継続利用、cloud-init、k0sctl 等に振り分け、移行費用と既存 VM への影響を比較する。
- [ ] Cluster API Proxmox provider の適合性、管理クラスタの依存と既存 k0s ノードの扱いを調査する。
- [ ] 新 infra リポジトリの公開範囲、履歴の扱い、GitOps 移行手順を決める。

## 参考資料

- [Terraform GCS backend](https://developer.hashicorp.com/terraform/language/backend/gcs)
- [Terraform state storage and locking](https://developer.hashicorp.com/terraform/language/state/backends)
- [Cluster API provider list](https://cluster-api.sigs.k8s.io/reference/providers)
- [Google Cloud Secret Manager best practices](https://docs.cloud.google.com/secret-manager/docs/best-practices)
