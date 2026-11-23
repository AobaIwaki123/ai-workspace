# 01: Preview環境スライド構成の現在地

## 1. 背景

Preview環境の構築を題材にしたLTの構成を整理している。
メインストーリーは、Pull RequestごとのPreview環境を、個人開発の限られた計算資源の上で持続可能に運用すること。

対象ドキュメントは`/Users/aobaiwaki/k8s-cluster/docs/preview-environment.md`、スライドは`/Users/aobaiwaki/k8s-cluster/slides/preview-environment`。

## 2. 現在の構成方針

仮スライドは、完成原稿ではなく次の10枚の骨格として扱う。

1. Cover
2. Pull Requestだけでは動作確認できない／URLで確認したい
3. 個人開発の制約と、既存k0sクラスタの空きリソースを使う判断
4. Pull Request番号・URL・Namespace・コミットSHAによる環境のライフサイクル
5. Argo CD ApplicationSet / PR Generatorによる環境の生成・削除
6. Cloudflare TunnelからPreview Podまでのリクエスト経路
7. hostだけをPull Requestごとに変え、アプリケーションのpathは`/`に保つ設計
8. 環境を作れてもPodが常時起動し続けるリソース問題
9. `preview-operator`によるScale-to-Zero
10. Cleanupとまとめ

## 3. Argo CD・CRD・Operatorの扱い

Argo CDのApplicationSet / PR Generatorと、`preview-operator`は構成上の見せ場として特別扱いする。

ただし、Argo CDの機能や自作Operatorを過度に持ち上げない。
既存機能で解決できる環境生成はArgo CDに任せ、既存機能だけでは足りない個人クラスタ向けのScale-to-ZeroをOperatorとして自作した、という役割分担を示す。

## 4. AIの位置づけ

AIがすごい、ApplicationSetが画期的、という話にはしない。

元のCIによるマニフェスト生成・push方式でも動作することは認めたうえで、Kubernetes / Argo CDの巨大なエコシステムから、必要な機能を見つけ、自分の環境で動く形へ適合させる探索コストをAIが短縮した、というサブストーリーにする。

## 5. 現在の成果物

- `docs/preview-environment.md`: 構成・ApplicationSet・AIの探索コスト・Scale-to-Zeroの考え方を整理済み
- `slides/preview-environment/slide-outline.md`: スライドごとの役割だけを記した仮構成
- `slides/preview-environment/slides.md`: 仮のSlidev原稿。完成版ではなく、必要に応じて作り直す前提

スライドの図・配色・コード量・話すテンポは、骨格をもとに発表者が手で詰める。

## 6. 次の作業

`slide-outline.md`を参照し、既存のスライド環境で見た目と話す内容を作り込む。

起動コマンドは次のとおり。

```bash
cd /Users/aobaiwaki/k8s-cluster/slides/preview-environment
pnpm install  # 初回のみ
pnpm dev
```

ブラウザで`http://localhost:3030`を開く。
