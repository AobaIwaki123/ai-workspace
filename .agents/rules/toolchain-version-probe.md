# ツールチェーン・実環境バージョン動的同期規約 (Toolchain Version Probe Rule)

AIエージェントが過去の学習知識（内部知識ベース）に依存して古いバージョン（Go, Node, Python, Rust, Docker Base, Terraform, Actions等）を推測・固定値で出力することを防止し、常にユーザーのローカル実環境および最新の安定版と100%整合させるための言語非依存の厳格な規約です。

---

## 🚫 1. 初回作成フェーズ（Init Phase）：事前プローブの義務化

新規リポジトリの作成、または依存宣言ファイル（`go.mod`, `package.json`, `Cargo.toml`, `Dockerfile`, CI等）の**初回作成時**に適用されます。

### 絶対ルール
1. **言語・ツール非依存の推測完全禁止**:
   - 言語やフレームワークを問わず、AIの記憶に基づくバージョン番号の記述を固く禁ずる。
2. **ローカルコマンドによる事前動的取得**:
   - 設定ファイルを生成・記述する前に、必ず実環境のプローブコマンドを実行してアクティブバージョンを取得・反映する。

| 対象ツール / 言語 | プローブコマンド例 | 反映先 |
|---|---|---|
| **Go** | `go env GOVERSION` または `go version` | `go.mod`, `Dockerfile`, CI |
| **Node.js** | `node -v`, `pnpm -v` | `package.json`, CI |
| **Rust** | `rustc --version` | `Cargo.toml`, CI |
| **Python** | `python3 --version` | `pyproject.toml`, CI |
| **Docker Base** | `docker run --rm <image>:latest cat /etc/os-release` | `Dockerfile` |
| **Terraform / OpenTofu** | `terraform version` / `tofu version` | `versions.tf` |
| **GitHub Actions** | リポジトリの最新リリース確認 | `.github/workflows/*.yml` |

---

## 🔄 2. 開発進行中フェーズ（Development Phase）：定番OSSによる自動検知

手動チェックの漏れを防ぐため、**業界デファクトとして広く信頼されている実績あるOSS**を活用してリポジトリ配下のバージョンを継続的に最新化・検査します（※信頼性の低い個人開発ツールは排除）。

### 採用する定番OSS
1. **Renovate CLI (Mend / 旧WhiteSource)**:
   - 全言語（Go, Node, Dockerfile, Actions, Terraform）の依存・バージョンを横断検知する業界デファクト。
   - `npx renovate --dry-run=lookup` でリポジトリ内の古いバージョンや最新推奨版を一覧取得可能。
2. **Trivy (Aqua Security)**:
   - Dockerfileのベースイメージ（Alpine, Debian等）のEOL・古さ・脆弱性を単一バイナリで静的チェックする標準ツール。
3. **mise / asdf**:
   - リポジトリ直下の `.tool-versions` や `mise.toml` をツールチェーンのSingle Source of Truthとして統一管理。

### 運用ルール
- 依存定義のハッシュ（SHA-256）をキャッシュキーとし、変更時のみ再検証を実行。
- `./scripts/verify-all.sh` 内で必要に応じて `npx renovate --dry-run=lookup` や Trivy によるバージョン・ベースイメージ検証を回す。

