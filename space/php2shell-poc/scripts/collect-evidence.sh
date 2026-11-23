#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemonへ接続できません。" >&2
    exit 1
fi

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${ARTIFACT_DIR:-$ROOT_DIR/lab/artifacts/$STAMP}"
mkdir -p "$OUT_DIR"

docker compose ps > "$OUT_DIR/compose-ps.txt"
docker compose images > "$OUT_DIR/compose-images.txt"
docker compose logs --no-color > "$OUT_DIR/compose-logs.txt"

for service in vulnerable patched; do
    container_id="$(docker compose ps -q "$service")"
    docker compose exec -T "$service" php -v > "$OUT_DIR/$service-php-v.txt"
    docker compose exec -T "$service" php --ini > "$OUT_DIR/$service-php-ini.txt"
    docker compose exec -T "$service" php -l /var/www/html/index.php > "$OUT_DIR/$service-index-lint.txt"
    docker compose exec -T "$service" php -l /var/www/html/upload.php > "$OUT_DIR/$service-upload-lint.txt"
    docker inspect --format '{{json .HostConfig.CapDrop}} {{json .HostConfig.SecurityOpt}} {{json .Mounts}} {{json .NetworkSettings.Ports}}' "$container_id" \
        > "$OUT_DIR/$service-container-security.txt"
    docker compose exec -T "$service" php -r '
        $keys = [
            "PHP_VERSION",
            "PHP_SAPI",
            "session.upload_progress.enabled",
            "fatal_error_backtraces",
            "memory_limit",
        ];
        foreach ($keys as $key) {
            $value = defined($key) ? constant($key) : ini_get($key);
            echo $key, "=", var_export($value, true), PHP_EOL;
        }
    ' > "$OUT_DIR/$service-runtime.txt"
done

echo "証跡を保存しました: $OUT_DIR"
