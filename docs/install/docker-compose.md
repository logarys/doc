# Run Logarys with Docker Compose

This walkthrough starts six services on one machine and creates a local administrator. You need Docker Engine with BuildKit and the Compose v2 plugin, Git access to public GitHub repositories over HTTPS, Bash, curl, OpenSSL and jq. Run the commands in a new directory on the machine that runs your browser.

## 1. Download the stack

[Download compose.yaml](compose.yaml){ .md-button .md-button--primary download="compose.yaml" }

```bash
mkdir logarys-demo && cd logarys-demo
curl -fsSLo compose.yaml https://raw.githubusercontent.com/logarys/doc/main/docs/install/compose.yaml
```

If you are working from the [documentation repository](https://github.com/logarys/doc), copy `docs/install/compose.yaml` into the empty directory instead. The repository's root `docker-compose.yml` serves this documentation website.

### Which versions are used?

The file builds four application images from fixed Git commits and pulls `mongo:7` and `nats:2.11-alpine`. The first build needs internet access to GitHub, Docker Hub and the package registries.

| Component | Source used here | Compatibility with older builds |
|---|---|---|
| UI | [7f09ec2](https://github.com/logarys/ui/commit/7f09ec2eb52f70edefac0ac5a8eac3394a32789c) | UI `0.9.5` omits the pipeline name required by Console Manager `0.4.2`. |
| Console Manager | [5befdfe](https://github.com/logarys/logarys-console-manager/commit/5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29) | This revision accepts pipeline definitions without a display name and returns limited pipeline summaries to regular users. |
| Storage Manager | [c45b99d](https://github.com/logarys/logarys-storage-manager/commit/c45b99d78bbf5e68ae825d9a4fe9deac99cc121b) | Storage Manager `0.3.0` rejects the `loki` parser when writing pipelines through its API. |
| Ingestor | [bf5cb13](https://github.com/logarys/logarys-ingestor/commit/bf5cb1354c968877dc68b06c41d7e60ae741e278) | This revision preserves HTTP errors returned by Storage Manager on pipeline changes. |

The examples throughout this site target these revisions. The four `logarys/*:latest` tags on Docker Hub move independently. Verify all four components together before substituting published images.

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
| `JWT_SECRET` | Signing user sessions in Console Manager |
| `API_TOKEN` | Storage Manager API and the Ingestor's `STORAGE_MANAGER_API_TOKEN` |
| `INGESTOR_API_TOKEN` | Administration of pipelines through the Ingestor |
| `PIPELINE_TOKEN` | Client credential for the [first log](first-log.md). Creating the pipeline assigns this value. |

## 3. Start and check the services

```bash
docker compose config --quiet
docker compose up -d --build --wait
docker compose ps
curl -fsS http://127.0.0.1:8080/runtime-env.js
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

Sign in with `admin@example.com` and the generated `ADMIN_PASSWORD` from your private `.env`. Open **Profile**, change the password and verify you can sign in again. Follow the [account guide](../security/user-management.md) if an administrator already exists.

Set `ADMIN_INIT_ENABLED=false` in `.env` and remove the `ADMIN_PASSWORD` and `ADMIN_EMAIL` lines after saving the new credentials in a password manager. Apply the change without restarting the data services.

```bash
docker compose up -d --no-deps --force-recreate console-manager
```

[Send and find your first log](first-log.md){ .md-button .md-button--primary }

## Stop and restart

`docker compose down` preserves the named volumes. Use `docker compose up -d` to start again. Adding `-v` to `down` deletes the volumes, including your accounts, logs and pipeline configuration.

The Ingestor uses a writable volume initialized from the image's `/conf` directory. Mounting a read-only directory or an empty host folder over `/conf` can prevent startup. See [pipeline synchronization](../pipelines/configuration.md#configuration-loading-model) and [operating the stack](../maintenance/best-practices.md).

## Inspect the Compose file

??? example "Show the complete file"
    ```yaml
    --8<-- "docs/install/compose.yaml"
    ```
