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
cp "$here"/{compose.yaml,integration.py,verify_users.py,verify_contracts.py,recovery.py,browser.cjs} "$work/"
cd "$work"
mkdir -p src conf/pipelines.d results
for repo in ui logarys-console-manager logarys-storage-manager logarys-ingestor; do
  git clone --quiet --single-branch --branch "${LOGARYS_REF:-main}" "https://github.com/logarys/$repo.git" "src/$repo"
  git -C "src/$repo" rev-parse HEAD
done
if [ -n "${LOGARYS_OVERRIDE_REPO:-}" ]; then
  case "$LOGARYS_OVERRIDE_REPO" in ui|logarys-console-manager|logarys-storage-manager|logarys-ingestor) ;; *) exit 2;; esac
  git -C "src/$LOGARYS_OVERRIDE_REPO" fetch --quiet origin "$LOGARYS_OVERRIDE_SHA"
  git -C "src/$LOGARYS_OVERRIDE_REPO" checkout --quiet --detach FETCH_HEAD
fi
printf '{"defaults":{"enabled":true,"parser":{"type":"raw"},"publish":{"subject":"logs.normalized"},"security":{"mode":"none"}}}\n' > conf/pipelines.json
for key in ADMIN_PASSWORD JWT_SECRET API_TOKEN INGESTOR_TOKEN PIPELINE_TOKEN; do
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
npm install --no-audit --no-fund playwright@1.65.2
npx playwright install --with-deps --only-shell chromium
node browser.cjs
BROWSER_RSQL=1 node browser.cjs
