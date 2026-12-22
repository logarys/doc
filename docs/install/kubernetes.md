# Run Logarys on Kubernetes

This example installs the **four application services** in a dedicated namespace. It assumes you already have persistent MongoDB and NATS with JetStream enabled. The manifest creates four single-replica Deployments and four ClusterIP Services. It uses port forwarding for the first verification, so you can test before opening any ingress routes.

## Prerequisites

- Choose a Kubernetes context and check `kubectl config current-context`. Use a dedicated `logarys` namespace for this example. Skip the namespace creation command if it already exists.
- Provide private MongoDB and NATS endpoints reachable from that namespace. For the sample connection strings, the namespace must contain Services named `mongodb` and `nats`. Substitute your own connection strings and credentials.
- Prepare a registry that the cluster can pull from. Configure the cluster's image pull credentials if needed.
- Generate the [local credentials](docker-compose.md#2-generate-local-credentials) once in a private working directory. The manifest enables administrator initialization for the first startup.

## Build the images

The [Compose example](docker-compose.md#which-versions-are-used) uses these same revisions. Replace the sample registry path with your own, authenticate to that registry, then build for your nodes' architecture. Retain the `REGISTRY` variable for the deployment step.

```bash
REGISTRY=registry.example.com/logarys
docker build -t "$REGISTRY/storage-manager:c45b99d" \
  'https://github.com/logarys/logarys-storage-manager.git#c45b99d78bbf5e68ae825d9a4fe9deac99cc121b'
docker push "$REGISTRY/storage-manager:c45b99d"
docker build -t "$REGISTRY/ingestor:bf5cb13" \
  'https://github.com/logarys/logarys-ingestor.git#bf5cb1354c968877dc68b06c41d7e60ae741e278'
docker push "$REGISTRY/ingestor:bf5cb13"
docker build -t "$REGISTRY/console-manager:5befdfe" \
  'https://github.com/logarys/logarys-console-manager.git#5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29'
docker push "$REGISTRY/console-manager:5befdfe"
docker build -t "$REGISTRY/ui:7f09ec2" \
  'https://github.com/logarys/ui.git#7f09ec2eb52f70edefac0ac5a8eac3394a32789c'
docker push "$REGISTRY/ui:7f09ec2"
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

Each service reads only the keys it uses. The Ingestor's `STORAGE_MANAGER_API_TOKEN` and Storage Manager's `API_TOKEN` refer to the same Secret key. Keep the producer's `PIPELINE_TOKEN` on the client for the [first log](first-log.md).

## Deploy and check readiness

[Download the application manifest](applications.yaml){ .md-button .md-button--primary download="applications.yaml" }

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

TCP readiness checks indicate that a port accepts connections. Verify the full data path below. The Ingestor uses the writable `/conf/pipelines.d` directory created in its image. Each pod refreshes its own cache from Storage Manager. Changes to local files disappear on pod replacement. To persist local defaults on a read-only root filesystem, supply a writable volume at `/conf` and initialize `pipelines.d` before startup.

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

Open [the login page](http://127.0.0.1:8080/login), sign in with the generated account, change its password and [send your first log](first-log.md). After you verify the new credentials, set `ADMIN_INIT_ENABLED` to `"false"` in `logarys.yaml`, remove the `ADMIN_EMAIL` and `ADMIN_PASSWORD` entries with their `valueFrom` blocks, then reapply the file. Wait for Console Manager to roll out before deleting the dedicated `logarys-bootstrap` Secret. Reconnect any interrupted port forwards.

## Prepare for production

| Traffic | Routing |
|---|---|
| Web UI | Route the UI hostname to `ui:4173`. |
| Console API | Set `PUBLIC_CONSOLE_API_URL` on the UI to the browser-facing HTTPS origin, for example `https://api.example.com`. Route it to `console-manager:3000`. Keep `/auth/login` and `/logs` intact. If using a shared host with an `/api` prefix, strip the prefix before forwarding. |
| Producers | Route only `/ingest/` on the ingestion hostname to `ingestor:3000`. Preserve the source in the path and forward the pipeline's authentication header. Restrict management paths to trusted clients. |
| Internal services | Keep `storage-manager:3000`, MongoDB, NATS and monitoring endpoints private. Restrict traffic with network policies appropriate to your cluster. |

Use TLS and authenticated data services. Set resource requests, limits and disruption budgets according to measured traffic. Spread replicas across nodes, share the same JWT secret across Console Manager replicas and check [consumer lag and storage performance](../maintenance/best-practices.md) before scaling workers. Pin immutable image digests for a production rollout.
