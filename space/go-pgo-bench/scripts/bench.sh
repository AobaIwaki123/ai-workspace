#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
BIN_DIR="${ROOT_DIR}/bin"
APP_DIR="${ROOT_DIR}/app"
SAMPLE_JSON="${APP_DIR}/sample_request.json"

mkdir -p "${BIN_DIR}"
PORT=8089

cleanup() {
  if [ -n "${SERVER_PID:-}" ]; then
    kill "${SERVER_PID}" 2>/dev/null || true
  fi
}
trap cleanup EXIT

echo "=========================================================="
echo "  Go PGO (Profile-Guided Optimization) Benchmark Runner   "
echo "=========================================================="

# 1. Build Baseline (PGO なし)
echo "==> 1. PGO なし (Baseline) でサーバーをビルド中..."
cd "${ROOT_DIR}"
go build -ldflags="-s -w" -trimpath -o "${BIN_DIR}/server-baseline" ./app

# 2. Start Baseline server
echo "==> 2. Baseline サーバーを起動中 (ポート: ${PORT})..."
"${BIN_DIR}/server-baseline" -port="${PORT}" > /dev/null 2>&1 &
SERVER_PID=$!
sleep 1

# 3. Warmup & Collect PGO profile using pgo-tune
echo "==> 3. 負荷をかけながら pgo-tune で CPU プロファイルを収集中..."
# Run continuous background load until stopped
STOP_LOAD=0
(
  while [ "${STOP_LOAD}" -eq 0 ]; do
    /usr/sbin/ab -n 5000 -c 10 -p "${SAMPLE_JSON}" -T "application/json" "http://127.0.0.1:${PORT}/process" > /dev/null 2>&1 || true
  done
) &
LOAD_PID=$!

# Collect profile (5 seconds)
"${BIN_DIR}/pgo-tune" \
  -url "http://127.0.0.1:${PORT}/debug/pprof/profile?seconds=5" \
  -out "${APP_DIR}/default.pgo" \
  -top 5

# Stop load generator
kill "${LOAD_PID}" 2>/dev/null || true
wait "${LOAD_PID}" 2>/dev/null || true
kill "${SERVER_PID}" 2>/dev/null || true
sleep 1

# 4. Build with PGO
echo "==> 4. PGO 有効化でサーバーをビルド中 (default.pgo を適用)..."
cd "${ROOT_DIR}"
go build -pgo="${APP_DIR}/default.pgo" -ldflags="-s -w" -trimpath -o "${BIN_DIR}/server-pgo" ./app

# 5. Measure Baseline
echo "==> 5. Baseline (PGO なし) のベンチマーク測定中..."
"${BIN_DIR}/server-baseline" -port="${PORT}" > /dev/null 2>&1 &
SERVER_PID=$!
sleep 1

# Warmup
/usr/sbin/ab -n 1000 -c 10 -p "${SAMPLE_JSON}" -T "application/json" "http://127.0.0.1:${PORT}/process" > /dev/null 2>&1

# Official benchmark run
BASELINE_RES=$(/usr/sbin/ab -n 10000 -c 20 -p "${SAMPLE_JSON}" -T "application/json" "http://127.0.0.1:${PORT}/process")
kill "${SERVER_PID}" 2>/dev/null || true
sleep 1

# 6. Measure PGO
echo "==> 6. PGO 有効化版のベンチマーク測定中..."
"${BIN_DIR}/server-pgo" -port="${PORT}" > /dev/null 2>&1 &
SERVER_PID=$!
sleep 1

# Warmup
/usr/sbin/ab -n 1000 -c 10 -p "${SAMPLE_JSON}" -T "application/json" "http://127.0.0.1:${PORT}/process" > /dev/null 2>&1

# Official benchmark run
PGO_RES=$(/usr/sbin/ab -n 10000 -c 20 -p "${SAMPLE_JSON}" -T "application/json" "http://127.0.0.1:${PORT}/process")
kill "${SERVER_PID}" 2>/dev/null || true

# 7. Summary
echo ""
echo "=========================================================="
echo "                     測定結果の比較                       "
echo "=========================================================="

echo "--- [Baseline (PGO なし)] ---"
echo "${BASELINE_RES}" | grep -E "Requests per second|Time per request.*\(mean\)|Failed requests"

echo ""
echo "--- [PGO 有効化 (pgo-tune 適用)] ---"
echo "${PGO_RES}" | grep -E "Requests per second|Time per request.*\(mean\)|Failed requests"

BASELINE_SIZE=$(ls -lh "${BIN_DIR}/server-baseline" | awk '{print $5}')
PGO_SIZE=$(ls -lh "${BIN_DIR}/server-pgo" | awk '{print $5}')

echo ""
echo "バイナリサイズ比較:"
echo "  Baseline : ${BASELINE_SIZE}"
echo "  PGO      : ${PGO_SIZE}"
echo "=========================================================="
