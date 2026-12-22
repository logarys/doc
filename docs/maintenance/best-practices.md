# Storage, retention and troubleshooting

An accepted ingest request confirms publication to JetStream. To check delivery, [send a known event](../install/first-log.md) and search for it in the console. If it is missing, check the queue, database and collection names in that order.

## Inspect Storage Manager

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
| `/observability/health` | Confirms that the HTTP handler responds. It does not check the database or broker. |
| `/observability/summary` | Combines instance, queue, MongoDB, storage and maintenance data. The status reflects MongoDB connectivity. |
| `/observability/jetstream` or `/storage/queue/pending` | `pending` counts messages awaiting delivery. `ackPending` counts delivered messages awaiting acknowledgement. `backlog` is their sum. |
| `/observability/mongodb` | Check connectivity and database statistics. |
| `/observability/storage` | Check the active rotation, retention, index configuration and collection counts. |
| `/observability/maintenance` | Inspect the latest retention run and locks. |

If a consumer lookup fails, Storage Manager logs a warning and returns zero queue counts. Confirm the stream and consumer names before interpreting a zero backlog as success.

### Prometheus

Scrape `/metrics` on the internal Storage Manager port with a bearer token. `PUBLIC_METRICS=true` allows unauthenticated access to that path only. Track `logarys_ingestion_failed_messages_total` and `logarys_mongodb_write_latency_seconds` alongside disk use. The ingestion counters currently label the consumer name as `pipeline`.

A request to `/observability/summary` updates the JetStream and collection gauges on the instance serving the request. Scraping `/metrics` alone can leave these gauges stale. Poll the summary on each instance or read the queue endpoint directly.

## Rotation and retention

Storage Manager groups writes into UTC time periods. The defaults are `rotation.period=daily` and `rotation.dateField=receivedAt`. For events sent through Ingestor, `receivedAt` is the time Storage Manager processes the message. The event timestamp in `payload.normalizedLog.timestamp` can differ, especially after replay.

!!! warning "Preserve console search compatibility"
    The storage API also accepts `hourly`, `weekly`, `monthly`, a custom collection prefix and `createdAt` as the rotation field. [Console search](../query/console.md) currently reads `logs` and `logs_YYYY_MM_DD`. Keep daily rotation and the `logs` prefix if the console must find new events. Reports read only `logs`.

The default scheduler checks once a minute and runs at **02:00 Europe/Paris**. Both `maintenance.enabled` and `retention.enabled` default to `true`. Each run selects **whole active collections** whose `periodEnd` is strictly earlier than the run time minus `retention.retentionDays` (default 30 days). Individual event timestamps do not determine expiration.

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

The default `indexes.ensureMode` is `async`. Storage Manager ensures indexes after a write. `sync` waits for indexes before inserting and `disabled` skips automatic creation. Existing indexes remain in place. To index a nested field on subsequent writes, include its path in `indexes.payload`, for example `["normalizedLog.level"]`. This creates a compound index on `payload.normalizedLog.level` and descending `createdAt`.

| Storage Manager API | Purpose |
|---|---|
| `GET /storage/indexes/{collection}` | List the actual indexes on a collection. |
| `POST /storage/indexes/inspect` | Check a collection by index name or ordered fields. |
| `POST /storage/indexes/cardinality` | Estimate distinct values with `exact: false` and a positive `sampleSize`. The default exact count can be expensive. |
| `POST /storage/indexes`, `DELETE /storage/indexes` | Create or remove an index on a specific collection. Review write costs before changing production indexes. |

Console Manager's `POST /maintenance/reindex`, `/maintenance/rotate` and `/maintenance/reload-pipelines` publish commands to `logarys.maintenance.commands`. A returned command ID confirms submission only. Verify the resulting state in Storage Manager.

## Diagnose missing events

| Symptom | Next check |
|---|---|
| Ingestor returns 409 | Check the pipeline's `source`, enabled state and refresh interval. |
| Ingestor returns 403 | Check the pipeline token and its configured delivery mode. A management bearer token cannot replace `X-token`. |
| Backlog rises | Confirm `INGESTION_ENABLED`, worker startup, MongoDB write latency and free space. Look for redelivery after failed batches. |
| Queue drains but search is empty | Check the active collections, shared database name and date range. Remove level filters and search for a unique message across all pipelines. |
| Search succeeds but charts are empty | Check whether the events are in daily collections, which reports currently omit. |

```bash
docker compose ps
docker compose logs --tail=100 ingestor storage-manager console-manager
docker system df
```

Before upgrades, record the application revisions, back up MongoDB and any required JetStream replay data, and verify restoration in isolation. Protect pipeline definitions, local configuration and backups as credentials. Repeat the first-log test after the upgrade.
