#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! command -v curl >/dev/null 2>&1; then
    echo "curlが必要です。" >&2
    exit 1
fi

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemonへ接続できません。" >&2
    exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${ARTIFACT_DIR:-$ROOT_DIR/lab/artifacts/$STAMP-worker-reuse}"
mkdir -p "$OUT_DIR"

for target in vulnerable patched; do
    case "$target" in
        vulnerable) port=18082 ;;
        patched) port=18083 ;;
        *) echo "unknown target: $target" >&2; exit 1 ;;
    esac

    for request_no in 1 2 3 4 5; do
        curl --fail --silent --show-error "http://127.0.0.1:$port/" \
            > "$OUT_DIR/$target-request-$request_no.json"
    done
done

echo "ワーカー再利用観測結果を保存しました: $OUT_DIR"
