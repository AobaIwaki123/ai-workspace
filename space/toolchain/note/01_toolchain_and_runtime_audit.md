# 01: 開発ツールチェーンおよび言語ランタイムの定期点検と更新記録

## 1. 実施の背景と目的

開発環境の安定稼働とセキュリティ担保のため、CLIパッケージマネージャ（mise, Homebrew, npm, Bun等）および主要なプログラミング言語ランタイム（Node.js, Go, Python, Ruby等）の更新状況・互換性・EOL状況を包括的に点検し、最新化を行った。

特に、以下の観点を重点的に確認した：
- mise 自体および mise 管理ツールの更新状況の整理
- システム全体のパッケージマネージャ（Homebrew, npm, mas, uv）における保留分（outdated）の抽出と解消
- 主要言語ランタイムの現行稼働バージョンおよび Python 3.10 公式EOLに伴う開発環境への影響評価

---

## 2. ツールチェーンおよびランタイムの点検・更新結果

### (1) パッケージマネージャ・CLIツールの更新結果

| 管理ツール | 点検前状態 | 処置・更新後状態 | 備考 |
|---|---|---|---|
| **mise** | `2026.10.18` (Homebrew) | 最新維持（処置不要） | 管理ツール（`pinact`, `shfmt`）もすべて最新であることを確認済み |
| **Homebrew** | 最新 | 最新維持（処置不要） | Formula / Cask ともに保留中の更新なし |
| **Bun** | `v1.3.9` | **`v1.4.4`** に更新完了 | `bun upgrade` により最新マイナーへ昇格 |
| **npm (グローバル)** | 複数保留あり | 主要パッケージを最新化完了 | 下記詳細表を参照 |
| **uv ツール** | `aider-chat` | 内部 pip を `26.2.2` に更新完了 | `uv tool upgrade --all` により整備 |
| **Mac App Store (mas)** | 3件保留あり | 保留中（任意更新） | LINE (`26.5.0`), Kindle (`7.69`), iMovie (`10.4.5`) |
| **macOS システム** | 最新 | 最新維持 | `softwareupdate -l` にて保留なし |

#### npm グローバルパッケージの詳細内訳
`npm update -g` の適用により、以下の通り最新化を実施した。

| パッケージ名 | 更新前 | 更新後 | 役割・用途 |
|---|---|---|---|
| `@google/gemini-cli` | `0.20.0` | **`0.65.0`** | Gemini CLI 公式ツール |
| `@socketsecurity/cli` | `1.1.91` | **`1.10.1`** | サプライチェーンセキュリティ検査 |
| `npm-check-updates` | `19.3.2` | **`23.1.1`** | package.json 依存更新チェック |
| `npm` | `11.20.0` | **`12.2.1`** | npm パッケージマネージャ本体 |
| `pnpm` | `11.0.8` | **`12.15.0`** | pnpm パッケージマネージャ本体 |
| `kcmd` | `0.1.0` | `0.1.0` (維持) | ローカルリポジトリ（`~/knowledge-catalog/toolbox/mdcode`）からの `npm link` シンボリックリンクのため意図的に維持 |

---

### (2) 各言語ランタイムの稼働状況

| 言語 | 稼働バージョン | 導入パス / 管理形態 | 状態評価 |
|---|---|---|---|
| **Node.js** | `v26.12.1` | `/opt/homebrew/bin/node` | 現行最新版であり問題なし |
| **Go** | `go1.27.3` | `/opt/homebrew/bin/go` | 現行最新版であり問題なし |
| **Bun** | `v1.4.4` | `~/.bun/bin/bun` | アップグレード完了、問題なし |
| **Ruby** | `ruby 4.0.9` | `/opt/homebrew/bin/ruby` | 最新版（Prismパーサ対応）であり問題なし |
| **Python** | `3.9.6`（既定PATH）<br>3.14.9 / 3.13.11 / 3.12.12 / 3.11.14 | `/usr/bin/python3`<br>Homebrew / Miniconda / uv | 開発プロジェクト側は uv により 3.11〜3.14 を分離利用しており問題なし |

---

## 3. Python 3.10 EOL（End of Life）に関する影響分析

2026年10月をもって、PEP 619 に定められた Python 3.10 の5年間サポート期間（バグ修正・セキュリティパッチ）が終了（EOL）を迎えた。本環境およびリポジトリへの影響を精査した。

### (1) ローカル環境の導入実態
- ローカル環境内を調査したところ、そもそも `python3.10` のバイナリはインストールされておらず、環境変数 PATH や uv の管理対象外（未ダウンロード）であった。
- 現在稼働している主要な Python ランタイムはすべてセキュリティサポート期間内のバージョン（3.14, 3.13, 3.12, 3.11）である。

### (2) 開発プロジェクト（pyproject.toml）の設定状況
本リポジトリ内の Python プロジェクト（`space/playground/pyproject.toml` 等）の設定を確認したところ、以下のようにすでに **Python 3.11 以上** を明示的に要求する宣言となっていた。

```toml
[project]
requires-python = ">=3.11"
```

したがって、Python 3.10 の EOL に伴うコードの非互換やセキュリティ上の直接的影響は生じておらず、現行の運用をそのまま継続して問題ない。

---

## 4. 今後の運用プロトコル

1. **mise 本体の管理方針**:
   - 現在は Homebrew 経由で運用中。mise 公式よりスタンドアロン版バイナリ（`mise.run`）の方が高速かつ軽量と案内されているため、将来的な移行（`mise self-update` 方式）を必要に応じて検討する。
2. **Python のグローバルデフォルト**:
   - システム標準の `/usr/bin/python3`（3.9.6）は macOS 内部用のため触らず、新規プロジェクト起票時は引き続き `uv`（または `mise`）を用いて Python 3.12 以上の個別仮想環境を構築する。

---

## 参考文献 (Authoritative References)

- [PEP 619 – Python 3.10 Release Schedule (Python.org)](https://peps.python.org/pep-0619/)
- [Status of Python Versions (Python Developer's Guide)](https://devguide.python.org/versions/)
- [mise-en-place Documentation (jdx)](https://mise.jdx.dev/)
- [Bun v1.4.4 Release Notes (Bun Blog)](https://bun.sh/blog/release-notes/bun-v1.4.4)
- [Node.js Previous Releases & LTS Schedule](https://nodejs.org/en/about/previous-releases)
