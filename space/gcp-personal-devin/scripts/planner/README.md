# Personal Devin Planner (Cloud Run Jobs + Vertex AI)

GitHub Issue に記載されたフィードバックや要望をもとに、対象リポジトリのコードベースを読み取り専用で調査し、実装前の実行計画を Issue コメントとして投稿する軽量エージェント。

## 構成

- `main.py`: GitHub API 連携、shallow clone、読み取り専用ツール（`list_files`, `search_text`, `read_file`）、Vertex AI（Google Gen AI SDK）推論ループ、トークン/コスト上限ガードレール
- `Dockerfile`: `python:3.12-slim` + `git` + `ripgrep`
- `requirements.txt`: `google-genai` のみ（外部依存極小化）
- `github-workflow-agent-plan.yml`: 対象リポジトリ側へ配置する GitHub Actions ワークフロー定義（WIF キーレス認証）

## ガードレール（$10 制限向け）

- `MAX_TURNS`（デフォルト `15`）: 最大推論ターン数
- `MAX_BUDGET_USD`（デフォルト `0.30`）: 1 タスクあたりの概算コスト上限（到達時に調査を打ち切って計画を出力）
- Cloud Run Jobs: `--task-timeout=15m` / `--max-retries=0`
- すべての実行コメント末尾にモデル名・ターン数・入力/出力トークン数・概算コスト（USD / JPY）・Execution ID を明示

## ビルド・デプロイコマンド

```bash
gcloud builds submit . \
  --project=aoba-personal-devin-202612 \
  --region=asia-northeast1 \
  --tag=asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest

gcloud run jobs deploy taite-planner \
  --project=aoba-personal-devin-202612 \
  --region=asia-northeast1 \
  --image=asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest \
  --service-account=planner-job-runner@aoba-personal-devin-202612.iam.gserviceaccount.com \
  --cpu=1 \
  --memory=2Gi \
  --task-timeout=15m \
  --max-retries=0 \
  --set-env-vars="GCP_PROJECT_ID=aoba-personal-devin-202612,GCP_LOCATION=us-central1,GEMINI_MODEL=gemini-2.5-flash,MAX_TURNS=15,MAX_BUDGET_USD=0.30"
```
