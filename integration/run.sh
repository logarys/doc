#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
export COMPOSE_PROJECT_NAME="logarys-integration-$(date +%s)-$$"
cleanup() {
  local code=$?
  if [ "$code" -ne 0 ]; then
    (cd "$work" && docker compose ps -a) || true
  fi
  (cd "$work" && docker compose down -v --remove-orphans) || true
  if [ -n "${LOGARYS_RESULTS_DIR:-}" ]; then
    mkdir -p "$LOGARYS_RESULTS_DIR"
    cp -a "$work/results/." "$LOGARYS_RESULTS_DIR/" || true
  fi
  rm -rf "$work"
}
trap cleanup EXIT
cp "$here"/{compose.yaml,integration.py,verify_users.py,verify_contracts.py,verify_audit.py,recovery.py,browser.cjs} "$work/"
cd "$work"
mkdir -p src results
# Match the documented build contexts. LOGARYS_REF can select a common branch for development.
declare -A revisions=(
  [logarys-console-manager]=ea252a326b12e1d4159f429ca2770bc5f06bae82
  [logarys-storage-manager]=6df1a7f2111afff0bf2720362d9ceedade7a4478
  [logarys-ingestor]=f83c061cb4bc0bc41e7d35410fceb654e330ad75
  [ui]=30afdc889164029b216af8f043c46d3348c1ba0c
)
# Docker preserves source modes. Non-root runtime users must be able to
# read copied files. Keep the work directory private and secrets at 0600.
(
  umask 022
  for repo in ui logarys-console-manager logarys-storage-manager logarys-ingestor; do
    git init --quiet "src/$repo"
    git -C "src/$repo" remote add origin "https://github.com/logarys/$repo.git"
    git -C "src/$repo" fetch --quiet --depth=1 --no-tags origin "${LOGARYS_REF:-${revisions[$repo]}}"
    git -C "src/$repo" checkout --quiet --detach FETCH_HEAD
    git -C "src/$repo" rev-parse HEAD
  done
  if [ -n "${LOGARYS_OVERRIDE_REPO:-}" ]; then
    case "$LOGARYS_OVERRIDE_REPO" in ui|logarys-console-manager|logarys-storage-manager|logarys-ingestor) ;; *) exit 2;; esac
    git -C "src/$LOGARYS_OVERRIDE_REPO" fetch --quiet --depth=1 --no-tags origin "$LOGARYS_OVERRIDE_SHA"
    git -C "src/$LOGARYS_OVERRIDE_REPO" checkout --quiet --detach FETCH_HEAD
  fi
)
for key in ADMIN_PASSWORD JWT_SECRET API_TOKEN INGESTOR_TOKEN PIPELINE_TOKEN MARKER_TOKEN METRICS_TOKEN; do
  printf '%s=%s\n' "$key" "$(openssl rand -hex 32)"
done > .env
docker compose up -d --build
for i in $(seq 1 60); do
  if curl -fsS http://127.0.0.1:18380/login >/dev/null && curl -fsS http://127.0.0.1:18322/healthz >/dev/null && [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18302/logs)" = 401 ] && [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18301/pipelines)" = 401 ] && [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18300/pipelines)" = 401 ]; then
    ready=1
    break
  fi
  sleep 2
done
test "${ready:-0}" = 1
python3 integration.py
python3 verify_users.py
python3 verify_contracts.py
python3 recovery.py
python3 verify_audit.py
npm install --no-audit --no-fund playwright@1.65.2
npx playwright install --with-deps --only-shell chromium
node browser.cjs
BROWSER_RSQL=1 node browser.cjs
