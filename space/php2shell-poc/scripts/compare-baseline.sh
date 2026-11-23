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
OUT_DIR="${ARTIFACT_DIR:-$ROOT_DIR/lab/artifacts/$STAMP-baseline}"
mkdir -p "$OUT_DIR"

for target in vulnerable patched; do
    case "$target" in
        vulnerable) port=18082 ;;
        patched) port=18083 ;;
        *) echo "unknown target: $target" >&2; exit 1 ;;
    esac

    curl --fail --silent --show-error "http://127.0.0.1:$port/" \
        > "$OUT_DIR/$target-index.json"
    curl --fail --silent --show-error \
        --form 'upload=@/dev/null;filename=baseline.txt;type=text/plain' \
        "http://127.0.0.1:$port/upload.php" \
        > "$OUT_DIR/$target-upload.json"
done

echo "基準リクエストの結果を保存しました: $OUT_DIR"
