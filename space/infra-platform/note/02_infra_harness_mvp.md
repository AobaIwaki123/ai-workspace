# 02: 自宅インフラ統合とハーネスの MVP 検討

> 2026-11-23 時点の議論の記録。MUST と WANT はユーザーが提示した優先順位であり、アーキテクチャや製品選定は未確定。

## 背景と目的

Terraform、Ansible、Kubernetes の設定が別々のリポジトリに散在している。VM 作成からマシン設定、Kubernetes ノードの組み込みまでを扱える統一的な基盤を構想している。ただし、ファイル変更量が大きく、操作をどこから実行するかも課題。

手元の Mac に依存せず、別の PC からでも規定の認証情報を使って自宅クラスタを操作したい。実行環境はできる限りステートレスにしつつ、必要な認証情報と Terraform state は保持する。

## 優先順位と確認された現状

- **MUST**: 認証と状態を完全に保持すること。特に Terraform state と実リソースの対応、別環境からの利用、復旧を重視する。具体的な保証範囲と検証方法は今後決める。
- **WANT**: 管理の統合基盤。3 リポジトリを新しい infra リポジトリに統合したい。
- Ansible の利用は MUST ではない。ボイラープレートが大きく管理が面倒なので、より簡単な選択肢や CNCF の関連プロジェクトを検討したい。
- `terraform.vm` のホーム配下で、環境ごとに分かれた `terraform.tfstate` 22 件の存在を確認した。state の内容・対応・バックアップ・実際の backend は未確認。
- 指定された [k8s-cluster](https://github.com/AobaIwaki123/k8s-cluster)、[ansible](https://github.com/AobaIwaki123/ansible)、[Proxmox-Terraform](https://github.com/AobaIwaki123/Proxmox-Terraform) は、この Space の `repos/` に独立して取得済み。新しい infra リポジトリはまだ作成していない。

## リポジトリ統合と疎結合

リポジトリを一つにしても、Terraform、マシン設定、Kubernetes を密結合にはしたくない。各領域は単独でも利用できる責務を持ち、連携に必要な入力と出力を明示する案を議論した。

VM 作成の設定と Terraform state、OS の初期・継続設定、k0s と Argo CD の管理は性質が異なる。Terraform が内部で他ツールを直接呼び出す形や、リポジトリ統合と同時に全 state を一つにまとめる形は、現段階では前提にしない。既存の state 単位とリソース対応を維持しながら移行を検討する。

## ハーネスの意図

当初の「AI が Terraform、初期設定、Kubernetes の操作を順番に判断して実行する」という説明は、ユーザーの意図と異なっていた。

目指すのは、**AI の判断がなくても作業を実行できるハーネスとツールセット**を提供すること。AI はその利用者の一つであり、人間や別クライアントも同じツールを利用できる想定。単に AI に手順を覚えさせるのではなく、操作の入力、前提、実行条件、結果、失敗時の扱いをツール側で定義する。

個々の操作を独立して利用できるようにしつつ、VM 作成からノード参加までの複合操作を提供する案がある。再実行時の扱い、途中失敗からの再開、対象選択などは、推測に任せず契約やポリシーに定める。定義されていない選択が必要なら、必要な情報を返して停止する案もある。具体的なツールの粒度・契約は未確定。

## MVP の候補と未確定事項

- GCS backend、Object Versioning、Secret Manager、GCP 上の実行環境は候補であり、採用は未決定。Terraform の GCS backend は state locking をサポートする。
- 別のクリーンな環境から既存 state を参照して Terraform plan ができること、検証用 state で復旧を試せることを、MVP の受け入れ条件とする案がある。
- リモート backend に state の保存が失敗すると Terraform がローカルに書き出す場合があるため、使い捨て実行環境の失敗時保全も検討する。
- 現行リポジトリには VM の cloud-init、Ansible role、k0sctl と Argo CD がある。cloud-init は主に初期化向けで、既存 VM の継続設定まで置き換えられるとは限らない。各 role の実態と置換範囲は要調査。
- Cluster API には Proxmox provider があるが、管理クラスタの必要性、既存 k0s との互換性、疎結合や運用負担との関係は未評価。
- 実行環境の形、PC からの認証、自宅への接続経路、秘密情報の更新・復旧、新リポジトリの公開範囲や履歴の扱いは未決定。
- 既存 Argo CD の参照先変更は、稼働中の Application と prune の挙動を確認してから移行手順を設計する。

## 参考資料

- [Terraform GCS backend](https://developer.hashicorp.com/terraform/language/backend/gcs)
- [Terraform state storage and locking](https://developer.hashicorp.com/terraform/language/state/backends)
- [Cluster API provider list](https://cluster-api.sigs.k8s.io/reference/providers)
- [Google Cloud Secret Manager best practices](https://docs.cloud.google.com/secret-manager/docs/best-practices)
