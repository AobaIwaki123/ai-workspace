#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemonへ接続できません。Docker DesktopまたはDocker daemonを起動してください。" >&2
    exit 1
fi

docker compose config --quiet
docker compose up -d --force-recreate
docker compose ps
