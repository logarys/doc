# Run Logarys with Docker Compose

This walkthrough starts six services on one machine and creates a local administrator. You need Docker Engine with BuildKit and the Compose v2 plugin, Git access to public GitHub repositories over HTTPS, Bash, curl, OpenSSL and jq. Run the commands in a new directory on the machine that runs your browser.

!!! warning "Use an isolated demo host"
    This example uses plain HTTP, a development cookie and unauthenticated internal data services. Keep the published ports on loopback. Before using existing data or allowing remote access, review the [upgrade and TLS instructions](../maintenance/upgrade.md).

## 1. Download the stack

[Download compose.yaml](compose.yaml){ .md-button .md-button--primary download="compose.yaml" }

```bash
mkdir logarys-demo && cd logarys-demo
curl -fsSLo compose.yaml https://raw.githubusercontent.com/logarys/doc/main/docs/install/compose.yaml
```

For a preview branch, copy `docs/install/compose.yaml` from the same [documentation checkout](https://github.com/logarys/doc) into the empty directory. The download command follows `main`. The repository's root `docker-compose.yml` serves this documentation website.

### Which versions are used?

The file builds four application images from fixed Git commits and pulls `mongo:7` and `nats:2.11-alpine`. The first build needs internet access to GitHub, Docker Hub and the package registries.

| Component | Release and image digest | Source used here | Required behavior |
|---|---|---|---|
| UI | [0.9.6](https://github.com/logarys/ui/releases/tag/0.9.6) | [30afdc8](https://github.com/logarys/ui/commit/30afdc889164029b216af8f043c46d3348c1ba0c) | Cookie sessions, pipeline assignments and paged search. |
| Console Manager | [0.5.1](https://github.com/logarys/logarys-console-manager/releases/tag/0.5.1) | [ea252a3](https://github.com/logarys/logarys-console-manager/commit/ea252a326b12e1d4159f429ca2770bc5f06bae82) | Revocable sessions and pipeline-scoped searches and reports. |
| Storage Manager | [0.3.2](https://github.com/logarys/logarys-storage-manager/releases/tag/0.3.2) | [5d3e731](https://github.com/logarys/logarys-storage-manager/commit/5d3e731e4a08c0d24ff2e259020d752bff7360ff) | Replay checks, readiness probes and updates that preserve Console pipeline metadata. |
| Ingestor | [0.4.1](https://github.com/logarys/logarys-ingestor/releases/tag/0.4.1) | [f83c061](https://github.com/logarys/logarys-ingestor/commit/f83c061cb4bc0bc41e7d35410fceb654e330ad75) | Event identity, redaction and bounded configuration age. |

The installation examples and integration tests use these commits. To use published images, copy the full `logarys/<service>:<version>@sha256:…` reference from each linked release and verify all four components together. The four `latest` tags on Docker Hub move independently.

The default stack uses published versions. For the new result columns and Analytics, finish steps 2–4 first, then [try the console preview](#try-the-console-preview).

## 2. Generate local credentials

Run this block once. It refuses to overwrite an existing `.env`. Keep the file private and out of version control.

```bash
(
  set -eu
  umask 077
  set -C
  {
    echo 'ADMIN_INIT_ENABLED=true'
    echo 'ADMIN_EMAIL=admin@example.com'
    for key in ADMIN_PASSWORD JWT_SECRET API_TOKEN INGESTOR_API_TOKEN PIPELINE_TOKEN; do
      printf '%s=' "$key"
      openssl rand -hex 32
    done
  } > .env
)
```

| Variable | Where it is used |
|---|---|
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Initial console sign-in |
| `JWT_SECRET` | Shared Console Manager session signing key, at least 32 bytes |
| `API_TOKEN` | Storage Manager API and `STORAGE_MANAGER_API_TOKEN` in Ingestor and Console Manager |
| `INGESTOR_API_TOKEN` | Private Ingestor administration and reload requests from Console Manager |
| `PIPELINE_TOKEN` | Client credential for the [first log](first-log.md). Creating the pipeline assigns this value. |

## 3. Start and check the services

```bash
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8080/runtime-env.js
curl -fsS http://127.0.0.1:3000/health/ready
curl -fsS http://127.0.0.1:3002/health/ready
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3002/logs
```

The UI runtime configuration should contain `http://127.0.0.1:3002`. An anonymous request to `/logs` should return `401`. If a service is still starting, retry the checks and review `docker compose logs --tail=80` locally. Treat logs as sensitive.

| Access from this machine | Purpose |
|---|---|
| [http://127.0.0.1:8080/login](http://127.0.0.1:8080/login) | Web console |
| `http://127.0.0.1:3002` | Console Manager API used by the browser |
| `http://127.0.0.1:3000/ingest/{source}` | Log input |

MongoDB, NATS, its monitoring endpoint and Storage Manager stay on the Compose network. Only loopback ports are published. `PUBLIC_CONSOLE_API_URL` must be reachable **from the browser**. For a remote deployment use HTTPS, private service networking and an authenticated edge. Expose only the required ingestion paths.

## 4. Finish account setup

Use `127.0.0.1` throughout the demo. Using `localhost` changes the browser origin. Sign in with `admin@example.com` and the generated `ADMIN_PASSWORD` from your private `.env`. Open **Profile**, change the password and verify you can sign in again. Follow the [account guide](../security/user-management.md) if an administrator already exists.

Bootstrap runs only once per database. Set `ADMIN_INIT_ENABLED=false` in `.env` and remove the `ADMIN_PASSWORD` and `ADMIN_EMAIL` lines after saving the new credentials in a password manager. Apply the change without restarting the data services.

```bash
docker compose up -d --no-deps --force-recreate console-manager
```

[Send and find your first log](first-log.md){ .md-button .md-button--primary }

## Try the console preview

The default Compose and Kubernetes examples use UI 0.9.6 and Console Manager 0.5.1. The [column menus](../query/console.md#filter-columns-on-the-current-page) and [Analytics](../query/analytics.md) arrived later. This optional override builds [UI `ccd9542`](https://github.com/logarys/ui/commit/ccd954221e61dd2b029368b9796bd63e5759c56e) and [Console Manager `81ffe01`](https://github.com/logarys/logarys-console-manager/commit/81ffe01ee9e718b0b6cdc940d03ab6549ffafbc7) together. It leaves the other four services unchanged.

From the running local demo directory, save [compose.analytics.yaml](compose.analytics.yaml){ download="compose.analytics.yaml" } next to `compose.yaml`. Use the same `.env` with bootstrap disabled.

```bash
docker compose -f compose.yaml -f compose.analytics.yaml config --quiet
docker compose -f compose.yaml -f compose.analytics.yaml up -d --build --wait --no-deps console-manager ui
```

Reload the web console and open **Analytics**. If the screen opens but the API returns 404, check the Console Manager revision and your proxy routes. Keep both `-f` options when restarting the preview.

To return to the stable demo, rebuild the pair from the base file. This keeps the existing data volumes.

```bash
docker compose -f compose.yaml up -d --build --wait --no-deps console-manager ui
```

## Stop and restart

`docker compose down` preserves the named volumes. Use `docker compose up -d` to start again. Adding `-v` to `down` deletes the volumes, including your accounts, logs and pipeline configuration.

The Ingestor uses a writable volume initialized from the image's `/conf` directory. Mounting a read-only directory or an empty host folder over `/conf` can prevent startup. See [pipeline synchronization](../pipelines/configuration.md#configuration-loading-model) and [operating the stack](../maintenance/best-practices.md).

## Inspect the Compose file

??? example "Show the complete file"
    ```yaml
    --8<-- "docs/install/compose.yaml"
    ```
