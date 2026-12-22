# Pipeline configuration parameters

Use a complete pipeline document for the Ingestor API or a local JSON file. The [UI editor](ui-access.md) takes only the runtime fields. For authenticated commands, see the [pipeline walkthrough](overview.md).

## Complete pipeline example

This pipeline parses `ERROR Checkout timeout` into an error level and a message. Replace the token before use. Logarys treats the token as a literal string.

```json
{
  "id": "orders",
  "source": "orders-api",
  "enabled": true,
  "parser": {
    "type": "regex",
    "pattern": "^(?<severity>[A-Z]+)\\s+(?<text>.+)$"
  },
  "mapping": { "level": "severity", "message": "text" },
  "defaults": { "host": "web-01", "service": "orders", "env": "test" },
  "publish": { "subject": "logs.orders-api.normalized" },
  "security": { "mode": "header", "token": "REPLACE_WITH_PRODUCER_TOKEN" }
}
```

## Top-level fields

| Field | Ingestor API | Purpose |
|---|---|---|
| `id` | Required string | Stable identifier for management and search. Avoid `config`, which is a reserved route. |
| `source` | Required string | Unique path segment in `POST /ingest/:source`. |
| `enabled` | Required boolean | `false` rejects new events. |
| `parser` | Required object | Selects the log parser with `type`. |
| `mapping` | Optional object | Maps normalized fields to regex group names. |
| `defaults` | Optional object | Supplies missing `source`, `host`, `service` and `env` strings. |
| `publish` | Required object | Sets `subject` to a concrete NATS subject covered by the stream. |
| `security` | Required object | Explicit producer authentication mode and token for protected sources. |

Use simple letters, digits, hyphens and underscores for IDs and sources. Storage Manager maintains separate unique indexes on `id` and `source`.

## Ingestion request body

Send `Content-Type: application/json` to `POST /ingest/:source`. For one event, include `raw` as a nonblank string. A caller can supply a stable `eventId` for retries. Optional envelope fields are `host`, `source`, `service`, `env` (strings) and `metadata` (an object).

```json
{
  "raw": "ERROR Checkout timeout",
  "host": "web-02",
  "metadata": { "requestId": "req-123" }
}
```

With the example above, the normalized event has host `web-02`, level `ERROR`, message `Checkout timeout` and `context.extra.requestId` equal to `req-123`. Values parsed from the log take precedence over envelope fields, followed by pipeline defaults. The pipeline's routing source supplies the final fallback for `source`.

### Event identity and retries

Choose a unique, opaque key **once per event or batch** and persist it with the original request until delivery is confirmed. Send `Idempotency-Key` as a header or `eventId` in the outer JSON envelope. Use 1–200 printable ASCII characters without spaces. If both are present they must match. Avoid personal data or secrets in keys.

- A single event gets an ID derived from the pipeline ID and the key. Without a key, a JSON parser can use an embedded string `eventId`. Otherwise each attempt gets a new identity, even when the message text is identical.
- A keyed Loki batch uses the position of each row as part of its identity. Without a key, identity depends on sanitized row content and each matching row's occurrence in the batch. Supply a distinct batch key when repeated rows represent separate events.
- Retry with the same pipeline, key, payload and row order. A broker timeout may leave a row already published. A different payload under the same key can be accepted by the broker and later quarantined by Storage Manager. Check [replay and rejection counters](../maintenance/best-practices.md#prometheus).

### Protect sensitive fields

Remove secrets in producers before transmission. The Ingestor strips `context.raw`, drops recognized sensitive fields such as authorization headers, cookies, passwords, bodies and card numbers, and masks recognized credentials and email addresses in text. The response and JetStream message contain the sanitized log. Test representative input before onboarding a new source, especially free-form text.

Set `LOG_STRICT_SOURCES` to a comma-separated list such as `orders-api,checkout-api` to allow only selected metadata fields for those configured sources. Matching is case-insensitive and uses the pipeline's routing source. Set a separate random `LOG_EMAIL_HMAC_KEY` of at least 32 characters on all replicas only if you need stable email pseudonyms. Key changes affect correlation and retry fingerprints. These settings apply to new ingestion. Older data and archived messages require separate review.

## Parser

| `parser.type` | Expected input | Result |
|---|---|---|
| `raw` | A text line | Uses the line as the message and copies permitted metadata to `context.extra`. |
| `json` | A JSON object serialized into `raw` | Reads string fields such as `level` and `message`. Keeps permitted fields in `context.extra`. See the [JSON example](overview.md#enable-and-send-a-json-log). |
| `regex` | A line matching `parser.pattern` | Extracts fields from named capture groups. |
| `loki` | A key-value line or lines in a JSON `streams` array | Parses fields and retains additional labels and attributes. |

The normalizer uses UTC ISO timestamps and the current time when the timestamp is missing. Levels are case-insensitive. `warn` becomes `WARNING`, `err` becomes `ERROR` and `fatal` becomes `CRITICAL`. Unknown or absent levels become `INFO`.

For example, the same event can arrive in three single-line formats. In each case the outer request is JSON.

| Parser | Request body |
|---|---|
| `raw` | `{"raw":"Checkout timeout"}` |
| `json` | `{"raw":"{\"level\":\"ERROR\",\"message\":\"Checkout timeout\"}"}` |
| `regex` with the pattern above | `{"raw":"ERROR Checkout timeout"}` |

### Mapping

For `regex`, supply a JavaScript pattern without delimiters. The Ingestor compiles it with the Unicode flag. Escape backslashes in JSON, for example `\\s+` for whitespace.

By default, the parser looks for groups named `timestamp`, `level`, `message`, `source`, `host`, `service` and `env`. Each `mapping` entry sets the group name to read for that field. In the example, `mapping.level` points to `severity`. Unmapped groups join the request metadata in `context.extra`. Test with a real line because a syntactically valid expression can still fail to match.

### Loki batches

Set `parser.type` to `loki` and send the following JSON to the same `POST /ingest/:source` endpoint with the pipeline's credentials. Each value pairs a Unix timestamp in nanoseconds **as a string** with a log line. Replace the timestamps with current values when testing a recent time range.

```json
{
  "streams": [
    {
      "stream": { "host": "web-02", "service": "orders", "job": "worker" },
      "values": [
        ["1777689335000000000", "level=info msg=\"Job started\""],
        ["1777689336000000000", "level=error msg=\"Job failed\" orderId=42"]
      ]
    }
  ]
}
```

The Ingestor expands `streams` before parsing. It uses each stream's string labels for metadata and event defaults, including `env` or `environment`. For Loki parsing, a line's `timestamp`, `time` or `ts` overrides the tuple timestamp. The parser recognizes `level`, `severity` or `m_level` and `message`, `msg`, `m_msg` or `log`. Plain text falls back to the original message.

Send JSON. Supply either `raw` or `streams`. The Ingestor validates every row before publishing. Malformed input returns HTTP 400. Split requests larger than 1,000 rows or 1 MiB of expanded stream labels to avoid HTTP 413.

A successful batch returns `accepted`, `pipelineId`, `subject`, `count`, `eventIds` and `normalizedLogs`. Expect `count: 2` here. Each line is published separately. If a publication fails, HTTP 503 can include `confirmedCount`, `confirmedEventIds`, `unconfirmedEventId` and `remaining`. Retry the original batch unchanged with backoff. An unconfirmed event may already be in the stream.

## Publish

Each JetStream message carries `eventId`, `eventFingerprint`, `pipelineId`, the routing `source`, `receivedAt` and `normalizedLog`. The `Nats-Msg-Id` combines the ID and a fingerprint of sanitized content. A producer cannot choose a pipeline by setting a field inside the log. The Ingestor sets headers `x-pipeline-id`, `x-source` and `x-log-level`. Its default stream `LOGS` covers `logs.>`. Keep `publish.subject` within the configured stream and the Storage Manager consumer's filter.

## Security

| `security.mode` | What the producer sends |
|---|---|
| `header` | `x-token` header matching `security.token`. Prefer this mode over HTTPS. |
| `query` | `token` query parameter matching `security.token`. URLs can appear in access logs. |
| `none` | No token. Restrict this mode to isolated, trusted environments. |

For `header` and `query`, configure a nonblank `security.token`. Omitted or unknown modes cannot authorize an event. Missing or incorrect producer tokens yield HTTP 403. Treat pipeline documents, mirrors and administrative responses as sensitive.

## Pipeline configuration API

All Ingestor routes below require `Authorization: Bearer <INGESTOR_API_TOKEN>`. The service falls back to `API_TOKEN` if `INGESTOR_API_TOKEN` is unset. Keep these endpoints private.

| Method | Path | Effect |
|---|---|---|
| POST | `/pipelines/reload` | Refresh the selected replica. Check each replica independently. |
| GET | `/pipelines`, `/pipelines/:id` | Read the instance's active configuration cache, including disabled pipelines. |
| POST | `/pipelines` | Save a complete document. Reusing an ID can update an existing pipeline. |
| PUT | `/pipelines/:id` | Save a complete document. Include the same ID in the body. The URL ID takes precedence. |
| POST | `/pipelines/:id/enable`, `/pipelines/:id/disable` | Change the enabled flag. |
| DELETE | `/pipelines/:id` | Delete the pipeline configuration. Existing logs remain in storage. |
| GET, PUT | `/pipelines/config` | Read or replace this instance's local defaults document. |

When troubleshooting, distinguish HTTP 401 on these management routes from HTTP 403 on ingestion. A missing or disabled source returns HTTP 409 on ingestion. Check the URL source and refresh interval. A missing `raw` string without a `streams` array, or a batch with no usable values, returns HTTP 400.

## Validation rules

Use nonempty strings for `id`, `source` and `publish.subject`, a JSON boolean for `enabled`, and one of the four parser types above. A regex parser needs a valid `pattern`. Keep mapping and default values as strings. Validate a sample event after saving to check extraction, credentials and delivery.

## Configuration loading model

The Ingestor reads `CONF_FILE` (default `./conf/pipelines.json`) and `CONF_PIPELINES_DIR` (default `./conf/pipelines.d`). Create the global file's parent directory and the pipeline directory before startup. Both must be readable and writable, including when Storage Manager is configured.

The following global file starts local pipelines disabled unless they explicitly set `enabled`.

```json
{
  "defaults": {
    "enabled": false,
    "parser": { "type": "raw" },
    "defaults": { "env": "test" }
  }
}
```

The outer `defaults` applies to pipeline configuration. The inner `defaults` supplies event fields. Local pipeline values take precedence. The loader merges `parser`, `defaults` and `publish` by key. Each document must explicitly define `security`. It cannot inherit authentication from global defaults. A local `mapping` replaces the global mapping.

- **Local files only.** With no `STORAGE_MANAGER_URL` or fallback `PIPELINE_CONFIG_URL`, keep one document per `<id>.json`. Use the Ingestor API or restart after editing files. Direct edits do not automatically refresh the active cache.
- **Storage Manager configured.** The remote list is authoritative, including an empty result. Startup requires an authenticated, valid response. Polling defaults to `PIPELINE_CONFIG_REFRESH_MS=30000`. Set a positive interval below `PIPELINE_CONFIG_MAX_AGE_MS` (default `120000`). When configuration becomes stale, readiness and ingestion return HTTP 503. Check the Storage Manager URL, token, TLS trust and configuration before retrying.
- **Seed once.** Only set `PIPELINE_IMPORT_LOCAL_ON_EMPTY=true` for a reviewed, new installation. A successful empty remote response and a fresh local directory without `.remote-synced` are required. Disable the option after import. A synchronized mirror can contain revoked credentials and should never be used to seed a different database.

!!! warning "Use a dedicated directory for each replica"
    On changed snapshots, synchronization writes each file atomically and removes obsolete JSON files. Keep backups elsewhere. Local defaults do not override the active remote documents. To change a managed pipeline, edit it in the UI or use the API.
