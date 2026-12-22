# Storage, retention and troubleshooting

An accepted ingest request confirms publication to JetStream. To check delivery, [send a known event](../install/first-log.md) and search for it in the console. If it is missing, check the queue, database and collection names in that order.

## Inspect Storage Manager

Use liveness to restart a stuck process and readiness to remove a replica from service during dependency failures. These probes are unauthenticated. Keep them internal.

| Service | Liveness | Readiness | Readiness requires |
|---|---|---|---|
| Ingestor | `/health/live` | `/health/ready` | JetStream and fresh pipeline configuration |
| Storage Manager | `/livez` | `/readyz` | MongoDB and, when ingestion is enabled, a readable JetStream consumer |
| Console Manager | `/health/live` | `/health/ready` | A successful MongoDB user collection read |

An unavailable dependency returns HTTP 503 on the affected readiness route. A ready service can still be behind on writes. Use the event check above to measure time from submission until search visibility.

Run these commands from the [Compose directory](../install/docker-compose.md). The helper uses Node inside Storage Manager, so the API stays private and the bearer token stays in the container.

```bash
storage_get() {
  docker compose exec -T storage-manager node --input-type=module -e '
    const response = await fetch("http://127.0.0.1:3000" + process.argv[1], {
      headers: { Authorization: "Bearer " + process.env.API_TOKEN }
    })
    if (!response.ok) throw new Error("HTTP " + response.status)
    console.log(await response.text())
  ' "$1"
}

storage_get /observability/summary | jq '{status, queue, mongodb, storage}'
storage_get /storage/config | jq
storage_get '/storage/collections?status=active' | jq '.[0:3]'
```

| GET endpoint | How to interpret it |
|---|---|
| `/observability/health` | Authenticated check with the same requirements as `/readyz`. |
| `/observability/summary` | Combines instance, queue, MongoDB, storage and maintenance data. A failed MongoDB check, unavailable enabled consumer or failed partition degrades status. |
| `/observability/jetstream` or `/storage/queue/pending` | `pending` counts messages awaiting delivery. `ackPending` counts delivered messages awaiting acknowledgement. `backlog` is their sum. |
| `/observability/mongodb` | Check connectivity and database statistics. |
| `/observability/storage` | Check the active rotation, retention, index configuration and collection counts. |
| `/observability/maintenance` | Inspect the latest retention run and locks. |

If a consumer lookup fails, `available` is false and `totalPending`, `totalAckPending` and `totalBacklog` are null. Treat missing data as unknown. Check the stream, durable consumer, broker permissions and connectivity.

### Prometheus

Set a separate random `METRICS_TOKEN` in Storage Manager. Send it as a bearer token when scraping `GET /metrics` on the internal port. This credential grants only metrics access. Keep `PUBLIC_METRICS` disabled and reserve the full `API_TOKEN` for administration. Storage Manager samples an enabled consumer every 15 seconds and collections every minute, independently of summary requests. The ingestion counters label the consumer name as `pipeline`. For a shared durable consumer, use the maximum observed backlog per stream and consumer across replicas to avoid double counting.

| Signal | Operational check |
|---|---|
| `logarys_jetstream_observation_success` and `logarys_jetstream_last_observation_timestamp_seconds` | Investigate a zero success value, missing series or stale sample before trusting counts. |
| `logarys_jetstream_backlog_messages` and `logarys_jetstream_ack_pending_messages` | A growing backlog with outstanding acknowledgements can indicate slow writes or redelivery. |
| `logarys_jetstream_oldest_pending_seconds` | Optional age estimate based on the stream sequence after the acknowledgement floor. Missing age with a backlog means unknown. |
| `logarys_storage_last_insert_timestamp_seconds` and `logarys_mongodb_inserted_documents_total` | Check whether new documents are being written while traffic arrives. Replays can drain the queue without a new insert. |
| `logarys_storage_replayed_total` and `logarys_storage_rejected_total` | Separate confirmed duplicates from permanent rejections. Investigate increased rejections by `reason`. |
| `logarys_ingestion_failed_messages_total` and `logarys_mongodb_write_latency_seconds` | Compare error rates and write latency with disk pressure, batch size and the active acknowledgement deadline. |
| `logarys_storage_collections_total` and `logarys_maintenance_retention_errors_total` | Check counts with `status="error"` or `status="expired"` against run history and free disk space. |

Enable `OBSERVE_OLDEST_PENDING=true` only on Storage Manager with permission to read individual messages (`$JS.API.STREAM.MSG.GET.LOGS` for stream `LOGS`). A missing or deleted message can prevent an age estimate even while consumer counts remain valid.

### Measure end-to-end delay

Use a dedicated authenticated test pipeline. Set `LOGARYS_MARKER_PIPELINE` in Console Manager to its technical ID and `LOGARYS_MARKER_TOKEN` to a separate random secret of at least 32 characters. Keep this optional endpoint internal.

1. Generate a fresh ID with `openssl rand -hex 16`. Have the producer send `logarys-probe-<id>` as the message with the same ID as its idempotency key and the pipeline's usual credential.
2. Poll `GET /health/marker/<id>` with the marker bearer token and a short timeout. Console Manager checks this pipeline over the last five minutes and returns only `count`, capped at two.
3. Record time from publication to the first match. Expect one result. A count of two indicates duplicate matches. Alert on persistent zeroes or elapsed time above your delivery target. Check the probe's clock, credentials and parser before diagnosing a queue issue.

### Replays and rejected records

MongoDB stores a first-write partition for each `eventId` in `logarys_storage_event_routes`. A duplicate-key error counts as a replay only when a majority read confirms both event identity and fingerprint. An uncertain write is retried. A conflicting identity, another unique-index collision or an expired destination can instead produce a rejection in `logarys_storage_rejections`. Protect these records as logs. They may include the rejected document. Terminal malformed messages retain only diagnostic metadata.

With retention enabled, a route's expiry is based on the later of first routing and partition end, plus the configured retention days and one extra day. Routes created with retention disabled have no expiry. Rejections use the configured retention days from rejection. Changing the policy does not recompute existing expiry dates. Budget disk space for both collections and limit producer retries and broker replay to the period covered by retained logs and routes. Back up these collections with the logs.

## Rotation and retention

Storage Manager groups writes into UTC time periods. The defaults are `rotation.period=daily` and `rotation.dateField=receivedAt`. For new Ingestor events, `receivedAt` is the ingestion time, while `createdAt` follows the event time in `payload.normalizedLog.timestamp`. A retry across midnight keeps its original destination while the event route exists.

[Search and reports](../query/console.md) use event time and the collection registry to include delayed records. Keep registry data when restoring custom prefixes and hourly, weekly or monthly partitions. Older partitions without trustworthy event-time bounds may require more work to search.

The default scheduler checks once a minute and runs at **02:00 Europe/Paris**. Both `maintenance.enabled` and `retention.enabled` default to `true`. Each run considers **whole collections** in the `active`, `closed` or `error` state whose `periodEnd` is strictly earlier than the run time minus `retention.retentionDays` (default 30 days). Individual event timestamps do not determine expiration.

A renewable lock prevents simultaneous runs of the same operation. Failed deletions keep an error record. Scheduled retry delays start at one minute, double on each failure and stop growing at 60 minutes. A preview includes eligible failures even during the retry delay. Verify permissions, storage availability and run history before intervening.

### Preview the next purge

The following request takes a maintenance lock and records the run. With `dryRun: true`, `droppedCollections` lists candidates and the data stays intact.

```bash
docker compose exec -T storage-manager node --input-type=module <<'JS'
const url = "http://127.0.0.1:3000/storage/maintenance/retention/run"
const response = await fetch(url, {
  method: "POST",
  headers: {
    Authorization: "Bearer " + process.env.API_TOKEN,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ dryRun: true })
})
if (!response.ok) throw new Error("HTTP " + response.status)
console.log(await response.json())
JS
```

!!! danger "Omitting dryRun authorizes deletion"
    A manual run defaults to deleting eligible collections, even when scheduled maintenance or retention is disabled. Confirm the threshold, candidate list and backup before any purge.

Use `GET /storage/maintenance/runs` for history, `GET /storage/maintenance/retention/last-run` for the latest run and `GET /storage/maintenance/locks` to inspect lock ownership. Check `result.dryRun` when reviewing history.

### Adjust the policy

`PUT /storage/config` merges supplied fields into the saved settings. For example, the following JSON requests 60 days and a daily run at 03:15 Paris time. Review the current policy first. Shortening retention makes more collections eligible at the next run.

```json
{
  "retention": {
    "retentionDays": 60,
    "runAt": ["03:15"],
    "timezone": "Europe/Paris"
  }
}
```

Use positive whole days and 24-hour `HH:mm` times. The schedule uses the configured timezone. Rotation boundaries remain in UTC. The [JetStream replay window](../architecture/containers.md#nats-jetstream-and-mongodb) is independent.

## Inspect indexes

Every destination requires a sparse, unique `uniq_eventId` index before its first write. This protection also applies when `indexes.ensureMode=disabled`. Review existing duplicate IDs before upgrading. Resolve any conflicts before reindexing.

For other indexes the default `indexes.ensureMode` is `async`. Storage Manager ensures indexes after a write. `sync` waits for indexes before inserting and `disabled` skips automatic creation of optional indexes. With `indexes.common=true` the index `idx_normalized_time_received_id` sorts by descending `payload.normalizedLog.timestamp`, `receivedAt` and `_id`. Existing indexes remain in place. To index a nested field on subsequent writes, include its path in `indexes.payload`, for example `["normalizedLog.level"]`. This creates a compound index on `payload.normalizedLog.level` and descending `createdAt`.

| Storage Manager API | Purpose |
|---|---|
| `GET /storage/indexes/{collection}` | List the actual indexes on a collection. |
| `POST /storage/indexes/inspect` | Check a collection by index name or ordered fields. |
| `POST /storage/indexes/cardinality` | Estimate distinct values with `exact: false` and a positive `sampleSize`. The default exact count can be expensive. |
| `POST /storage/indexes`, `DELETE /storage/indexes` | Create or remove an index on a specific collection. Review write costs before changing production indexes. |

### Administrative commands

[Sign in as an administrator](../security/user-management.md#sign-in-from-a-shell). Console Manager calls the configured internal services with their own bearer tokens. HTTP 503 means the service is unconfigured or the result was unconfirmed. Verify state before retrying.

| Console Manager action | Result |
|---|---|
| `POST /maintenance/reindex` | Calls Storage Manager `POST /storage/maintenance/reindex`. Check `result.indexed` for the active registered collections processed. Allow for index build load. |
| `POST /maintenance/reload-pipelines` | Calls Ingestor `POST /pipelines/reload` on one replica. Other replicas poll independently. |
| `POST /maintenance/rotate` | HTTP 501. Rotation follows the configured calendar boundaries. |

## Diagnose missing events

| Symptom | Next check |
|---|---|
| Ingestor returns 409 | Check the pipeline's `source`, enabled state and refresh interval. |
| Ingestor returns 403 | Check the pipeline token and its configured delivery mode. A management bearer token cannot replace `X-token`. |
| Ingestor returns 503 | Check cache age and JetStream. Retry an unconfirmed publish with the [original key](../pipelines/configuration.md#event-identity-and-retries). |
| Backlog rises | Confirm `INGESTION_ENABLED`, worker startup, MongoDB write latency and free space. Look for redelivery after failed batches. |
| Queue drains but search is empty | Check the active collections, shared database name and date range. Remove level filters and search for a unique message across all pipelines. |
| Search succeeds but charts are empty | Match pipeline, dates, error level, user scope and query limits in the report. |

```bash
docker compose ps
docker compose logs --tail=100 ingestor storage-manager console-manager
docker system df
```

Before upgrades, follow the [migration checklist](upgrade.md). Protect pipeline definitions, local configuration and backups as credentials. Repeat the first-log test after the upgrade.
