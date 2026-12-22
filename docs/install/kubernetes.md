# Run Logarys on Kubernetes

This example installs the **four application services** in a dedicated namespace. It assumes you already have persistent MongoDB and NATS with JetStream enabled. The manifest creates four single-replica Deployments and four ClusterIP Services. It uses port forwarding for the first verification, so you can test before opening any ingress routes.

!!! warning "Use an isolated test namespace"
    This example uses HTTP between services and a development session cookie for loopback testing. Restrict access to all four Services. Follow the [production settings](#prepare-for-production) before routing external traffic or using real data.

## Prerequisites

- Choose a Kubernetes context and check `kubectl config current-context`. Use a dedicated `logarys` namespace for this example. Skip the namespace creation command if it already exists.
- Provide private MongoDB and NATS endpoints reachable from that namespace. For the sample connection strings, the namespace must contain Services named `mongodb` and `nats`. Substitute your own connection strings and credentials.
- Prepare a registry that the cluster can pull from. Configure the cluster's image pull credentials if needed.
- Generate the [local credentials](docker-compose.md#2-generate-local-credentials) once in a private working directory. The manifest keeps administrator initialization disabled. Enable it once on a new database as shown below.

## Build the images

The [Compose example](docker-compose.md#which-versions-are-used) uses these same revisions. Replace the sample registry path with your own, authenticate to that registry, then build for your nodes' architecture. Retain the `REGISTRY` variable for the deployment step.

```bash
REGISTRY=registry.example.com/logarys
docker build -t "$REGISTRY/storage-manager:5d3e731" \
  'https://github.com/logarys/logarys-storage-manager.git#5d3e731e4a08c0d24ff2e259020d752bff7360ff'
docker push "$REGISTRY/storage-manager:5d3e731"
docker build -t "$REGISTRY/ingestor:f83c061" \
  'https://github.com/logarys/logarys-ingestor.git#f83c061cb4bc0bc41e7d35410fceb654e330ad75'
docker push "$REGISTRY/ingestor:f83c061"
docker build -t "$REGISTRY/console-manager:ea252a3" \
  'https://github.com/logarys/logarys-console-manager.git#ea252a326b12e1d4159f429ca2770bc5f06bae82'
docker push "$REGISTRY/console-manager:ea252a3"
docker build -t "$REGISTRY/ui:30afdc8" \
  'https://github.com/logarys/ui.git#30afdc889164029b216af8f043c46d3348c1ba0c'
docker push "$REGISTRY/ui:30afdc8"
```

## Configure credentials

Create the following Secrets through your normal secret manager. For a test namespace you can use the commands below with the generated `.env`. Save `MONGODB_URI` and `NATS_URL` in a private file named `data.env`. The sample values assume an isolated test network.

```dotenv
MONGODB_URI=mongodb://mongodb:27017
NATS_URL=nats://nats:4222
```

```bash
kubectl create namespace logarys
kubectl -n logarys create secret generic logarys-data --from-env-file=data.env
for entry in storage:API_TOKEN ingestor:INGESTOR_API_TOKEN console:JWT_SECRET; do
  key=${entry#*:}
  grep "^$key=" .env |
    kubectl -n logarys create secret generic "logarys-${entry%:*}" --from-env-file=/dev/stdin
done
grep -E '^ADMIN_(EMAIL|PASSWORD)=' .env |
  kubectl -n logarys create secret generic logarys-bootstrap --from-env-file=/dev/stdin
```

Ingestor and Console Manager read Storage Manager's `API_TOKEN` as `STORAGE_MANAGER_API_TOKEN`. Console Manager also needs the Ingestor token for an administrator to reload a pipeline. Keep the producer's `PIPELINE_TOKEN` on the client for the [first log](first-log.md).

## Deploy and check readiness

[Download the application manifest](applications.yaml){ .md-button .md-button--primary download="applications.yaml" }

The download command follows `main`. If testing a preview, copy `docs/install/applications.yaml` from the same documentation checkout and skip the first command.

```bash
curl -fsSLo applications.yaml https://raw.githubusercontent.com/logarys/doc/main/docs/install/applications.yaml
sed "s|registry.example.com/logarys|$REGISTRY|g" applications.yaml > logarys.yaml
kubectl -n logarys apply --dry-run=server -f logarys.yaml
kubectl -n logarys apply -f logarys.yaml
for app in storage-manager ingestor console-manager ui; do
  kubectl -n logarys rollout status deployment/"$app" --timeout=5m
done
kubectl -n logarys get pods,services
```

The application probes check [dependency readiness](../maintenance/best-practices.md#inspect-storage-manager). Verify the full data path below. The Ingestor uses the writable `/conf/pipelines.d` directory created in its image. Each pod refreshes its own cache from Storage Manager. Changes to local files disappear on pod replacement. To persist local defaults on a read-only root filesystem, supply a writable volume at `/conf` and initialize `pipelines.d` before startup.

## Bootstrap a new database

Skip this step if an administrator already exists. Temporarily attach the dedicated Secret to the single Console Manager replica, then enable initialization.

```bash
kubectl -n logarys set env deployment/console-manager --from=secret/logarys-bootstrap
kubectl -n logarys set env deployment/console-manager ADMIN_INIT_ENABLED=true
kubectl -n logarys rollout status deployment/console-manager --timeout=5m
```

## Verify the installation

Run each command in its own terminal on the browser host. Leave all three running during the test.

```bash
kubectl -n logarys port-forward service/ui 8080:4173
```

```bash
kubectl -n logarys port-forward service/console-manager 3002:3000
```

```bash
kubectl -n logarys port-forward service/ingestor 3000:3000
```

Open [the login page](http://127.0.0.1:8080/login), sign in with the generated account, change its password and [send your first log](first-log.md). If you enabled initialization, remove the bootstrap settings after verifying the new credentials. Reconnect any interrupted port forwards.

```bash
kubectl -n logarys set env deployment/console-manager ADMIN_INIT_ENABLED=false ADMIN_EMAIL- ADMIN_PASSWORD-
kubectl -n logarys rollout status deployment/console-manager --timeout=5m &&
  kubectl -n logarys delete secret logarys-bootstrap
```

## Prepare for production

Set `NODE_ENV=production` and `SESSION_COOKIE_SECURE=true` on Console Manager. Use one HTTPS site for the UI and API. For separate origins on the same site, replace the demo's `CONSOLE_UI_ORIGINS` with the exact HTTPS UI origin. See [TLS and service access](../maintenance/upgrade.md#secure-the-connections) for certificates, data service credentials and probes.

| Traffic | Routing |
|---|---|
| Web UI | Route the UI hostname to `ui:4173`. |
| Console API | Set `PUBLIC_CONSOLE_API_URL` on the UI to the browser-facing HTTPS origin, for example `https://api.example.com`. Route it to `console-manager:3000`. Keep `/auth/session`, `/auth/login`, `/auth/logout` and `/logs` intact. Forward cookies and `X-Logarys-UI`. If using a shared host with an `/api` prefix, strip the prefix before forwarding. |
| Producers | Route only `/ingest/` on the ingestion hostname to `ingestor:3000`. Preserve the source in the path and forward the pipeline's authentication header. Restrict management paths to trusted clients. |
| Internal services | Keep `storage-manager:3000`, MongoDB, NATS and monitoring endpoints private. Restrict traffic with network policies appropriate to your cluster. |

Use TLS and authenticated data services. Set resource requests, limits and disruption budgets according to measured traffic. Spread replicas across nodes, share the same JWT secret across Console Manager replicas and check [consumer lag and storage performance](../maintenance/best-practices.md) before scaling workers. Pin immutable image digests for a production rollout.
