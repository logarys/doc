# Services and configuration

In the [Compose installation](../install/docker-compose.md), the browser contacts the UI and Console Manager directly. Log producers send events to the Ingestor. Storage Manager, NATS and MongoDB stay on the internal network.

| Service | Container port | Local client address |
|---|---|---|
| UI | 4173 | `http://127.0.0.1:8080` |
| Console Manager | 3000 | `http://127.0.0.1:3002` |
| Ingestor | 3000 | `http://127.0.0.1:3000` |
| Storage Manager | 3000 | Internal HTTP at `http://storage-manager:3000` |
| NATS JetStream | 4222 | Internal NATS at `nats://nats:4222` |
| MongoDB | 27017 | Internal MongoDB at `mongodb://mongodb:27017` |

## UI

`PUBLIC_CONSOLE_API_URL` is the base URL **as seen by the browser**. Check `/runtime-env.js` on the UI origin if requests go to the wrong host. The fallback is `http://localhost:3002`. For remote clients use an HTTPS address they can resolve. A proxy serving the API under `/api` must strip that prefix before forwarding to Console Manager, whose routes include `/auth/login` and `/logs`.

Keep credentials out of public runtime settings. The UI image listens on `HOST=0.0.0.0` and `PORT=4173` by default.

## Console Manager

The browser uses this API for [search and reports](../query/console.md), user accounts and pipeline administration. Console Manager reads and writes the `pipelines` collection directly. Storage Manager must use the same MongoDB database for the Ingestor to see those changes.

| Setting | Purpose |
|---|---|
| `MONGODB_URI`, `MONGODB_DATABASE` | Set both here and on Storage Manager. The database defaults to `logarys`. |
| `NATS_URL` | Connect at startup and publish maintenance commands. |
| `JWT_SECRET`, `JWT_EXPIRES_IN_SECONDS` | Set a strong signing secret shared by Console Manager replicas. The default lifetime is 43,200 seconds. |
| `ADMIN_INIT_ENABLED`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_NAME` | [Bootstrap the first administrator](../security/user-management.md). Disable initialization afterwards. |
| `QUERY_ADAPTERS_DIR` | Installation directory for external query adapters, default `/var/lib/logarys/query-adapters`. |
| `QUERY_ADAPTER_ALLOWED_GIT_PREFIXES` | Comma-separated source prefixes, default `https://github.com/logarys/`. Only allow trusted code. |

Console Manager and Ingestor use `APP_HOST` and `APP_PORT`. Storage Manager also accepts `APP_PORT`. The three APIs default to port 3000 inside their respective containers.

## Ingestor

`POST /ingest/{source}` selects an enabled pipeline by its `source`, validates its token, normalizes events and waits for JetStream to acknowledge publication. MongoDB storage runs asynchronously. Read the [pipeline reference](../pipelines/configuration.md) for accepted payloads and parser settings.

| Setting | Purpose |
|---|---|
| `STORAGE_MANAGER_URL` | Base URL for pipeline synchronization, e.g. `http://storage-manager:3000`. |
| `STORAGE_MANAGER_API_TOKEN` | Set to the value of Storage Manager's `API_TOKEN`. |
| `INGESTOR_API_TOKEN` | Separate bearer token for the Ingestor management API. |
| `CONF_FILE`, `CONF_PIPELINES_DIR` | Set these to `/conf/pipelines.json` and `/conf/pipelines.d` in the image. Both directories must exist and be writable. |
| `PIPELINE_CONFIG_REFRESH_MS` | Refresh interval in milliseconds, default `30000` and `5000` in the Compose example. A value of `0` stops periodic refresh. |
| `NATS_TIMEOUT_MS`, `JETSTREAM_PUBLISH_TIMEOUT_MS` | Connection and publish timeouts, each `5000` ms by default. |

At startup, a nonempty remote pipeline list replaces local definitions. When the remote list is empty, the Ingestor can import local files. Keep this directory private because synchronized definitions can contain tokens. A producer using `security.mode=header` sends the pipeline's own token in `X-token`. The `PIPELINE_TOKEN` variable in the examples supplies that value when creating and calling the pipeline.

## Storage Manager

Storage Manager exposes the internal pipeline, [storage and monitoring APIs](../maintenance/best-practices.md). Set `API_TOKEN` for bearer authentication. It consumes JetStream batches, writes to MongoDB, then acknowledges the messages. A failed write can cause redelivery.

| Setting | Default | Effect |
|---|---|---|
| `INGESTION_ENABLED` | `true` | Start consumption workers. |
| `NATS_CONSUMER` | `logarys-storage-manager` | Durable consumer name. Share it across workers processing the same stream. A new consumer starts with all retained messages. |
| `INGESTION_WORKERS` | `1` | Workers per instance. |
| `INGESTION_BATCH_SIZE` | `500` | Maximum messages per fetch. |
| `INGESTION_FLUSH_INTERVAL_MS` | `1000` | Fetch expiry, with a minimum of 1,000 ms. |
| `INGESTION_MAX_ACK_PENDING` | `5000` | Outstanding delivery limit when the consumer is created. |
| `INGESTION_ACK_WAIT_MS` | `30000` | Acknowledgement deadline when the consumer is created. |
| `INGESTION_MALFORMED_MESSAGE_STRATEGY` | `term` | Stop delivery (`term`), acknowledge (`ack`) or request redelivery (`nak`) after normalization fails. |
| `INSTANCE_ID` | Hostname plus random UUID | Maintenance lock owner. Use a unique value per instance if overriding it. |

Changing the acknowledgement settings leaves an existing durable consumer unchanged. Inspect the active JetStream configuration before tuning workers or deadlines.

## NATS JetStream and MongoDB

Set `NATS_URL` on all three APIs. Match `NATS_STREAM` (default `LOGS`) and `NATS_SUBJECTS` (comma-separated, default `logs.>`) on Ingestor and Storage Manager. Each pipeline's publish subject must match the stream. `NATS_CLIENT_NAME` identifies each service's broker connection.

If Storage Manager creates the stream, it uses file storage and a seven-day maximum age. If Ingestor creates it first, it specifies only the name and subjects. It can add subjects to an existing stream. For predictable replay and disk usage, provision the stream with explicit limits before starting either service.

MongoDB holds users, pipelines, stored logs, the collection registry and maintenance state. Keep MongoDB and JetStream on persistent volumes. Configure their retention separately.
