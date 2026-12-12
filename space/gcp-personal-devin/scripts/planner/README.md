# Personal Devin Agent (Cloud Run Jobs + Vertex AI)

1 つのコンテナイメージで `MODE=plan`（計画策定・読み取り専用）と `MODE=implement`（コード編集・検証・PR 自動作成）を切り替えて実行する軽量エージェント。

## 構成

- `main.py`: GitHub API 連携、shallow clone、ツール実行ループ、トークン/コスト上限ガードレール、振り返り用構造化 JSON ログ出力（`{"event": "agent_run", ...}`）
- `Dockerfile`: `python:3.12-slim-bookworm` + `go 1.27.3` + `node 26` + `git` + `ripgrep` + `make`
- `requirements.txt`: `google-genai` のみ

## モード別の挙動

| モード | 有効ツール | 主な処理 | デフォルト上限 |
| :--- | :--- | :--- | :--- |
| `MODE=plan` | `list_files`, `search_text`, `read_file` | コードベース調査・実行計画を Issue コメント投稿 | 15 ターン / $0.30 |
| `MODE=implement` | 上記 + `write_file`, `edit_file`, `run_command` | 計画に基づく編集・`make verify` 実行・ブランチ Push・PR 自動作成 | 20 ターン / $0.50 |

## ビルド・デプロイコマンド

```bash
gcloud builds submit . \
  --project=aoba-personal-devin-202612 \
  --region=asia-northeast1 \
  --tag=asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest

# Plan Job
gcloud run jobs deploy taite-planner \
  --project=aoba-personal-devin-202612 \
  --region=asia-northeast1 \
  --image=asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest \
  --service-account=planner-job-runner@aoba-personal-devin-202612.iam.gserviceaccount.com \
  --cpu=1 --memory=2Gi --task-timeout=15m --max-retries=0 \
  --set-env-vars="MODE=plan,GCP_PROJECT_ID=aoba-personal-devin-202612,GCP_LOCATION=global,GEMINI_MODEL=gemini-3.5-flash,MAX_TURNS=15,MAX_BUDGET_USD=0.30"

# Implement Job
gcloud run jobs deploy taite-implementer \
  --project=aoba-personal-devin-202612 \
  --region=asia-northeast1 \
  --image=asia-northeast1-docker.pkg.dev/aoba-personal-devin-202612/agent-planner/planner:latest \
  --service-account=planner-job-runner@aoba-personal-devin-202612.iam.gserviceaccount.com \
  --cpu=2 --memory=4Gi --task-timeout=15m --max-retries=0 \
  --set-env-vars="MODE=implement,GCP_PROJECT_ID=aoba-personal-devin-202612,GCP_LOCATION=global,GEMINI_MODEL=gemini-3.5-flash,MAX_TURNS=20,MAX_BUDGET_USD=0.50"
```
