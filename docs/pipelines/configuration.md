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
| `security` | Optional object | Sets producer authentication. The fallback mode is `none`. |

Use simple letters, digits, hyphens and underscores for IDs and sources. Storage Manager maintains separate unique indexes on `id` and `source`.

## Ingestion request body

Send `Content-Type: application/json` to `POST /ingest/:source`. For one event, include `raw` as a string. Optional envelope fields are `host`, `source`, `service`, `env` (strings) and `metadata` (an object).

```json
{
  "raw": "ERROR Checkout timeout",
  "host": "web-02",
  "metadata": { "requestId": "req-123" }
}
```

With the example above, the normalized event has host `web-02`, level `ERROR`, message `Checkout timeout` and `context.extra.requestId` equal to `req-123`. Values parsed from the log take precedence over envelope fields, followed by pipeline defaults. The pipeline's routing source supplies the final fallback for `source`.

## Parser

| `parser.type` | Expected input | Result |
|---|---|---|
| `raw` | A text line | Uses the line as the message and copies metadata to `context.extra`. |
| `json` | A JSON object serialized into `raw` | Reads string fields such as `level` and `message`. Keeps the parsed object in `context.extra`. See the [JSON example](overview.md#enable-and-send-a-json-log). |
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

!!! note "Version compatibility"
    Ingestor `0.4.0` can parse Loki lines. Storage Manager `0.3.0` rejects `loki` on pipeline creation and replacement through its API. Use a Storage Manager build containing [the Loki configuration change](https://github.com/logarys/logarys-storage-manager/commit/c45b99d78bbf5e68ae825d9a4fe9deac99cc121b) for this workflow.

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

A successful batch returns `accepted`, `pipelineId`, `subject`, `count` and `normalizedLogs`. Expect `count: 2` here. Each line is published separately. Retrying a failed batch may duplicate lines already published. Use JSON for this endpoint. Binary Loki push payloads are unsupported.

## Publish

Each JetStream message carries `pipelineId`, the routing `source`, `receivedAt` and `normalizedLog`. The Ingestor sets headers `x-pipeline-id`, `x-source` and `x-log-level`. Its default stream `LOGS` covers `logs.>`. Keep `publish.subject` within the configured stream and the Storage Manager consumer's filter.

## Security

| `security.mode` | What the producer sends |
|---|---|
| `header` | `x-token` header matching `security.token`. Prefer this mode over HTTPS. |
| `query` | `token` query parameter matching `security.token`. URLs can appear in access logs. |
| `none` | No token. Restrict this mode to isolated, trusted environments. |

For `header` and `query`, configure a nonempty `security.token`. Missing or incorrect tokens yield HTTP 403 even if the configuration passed syntax checks. Treat pipeline documents, mirrors and administrative responses as sensitive.

## Pipeline configuration API

All Ingestor routes below require `Authorization: Bearer <INGESTOR_API_TOKEN>`. The service falls back to `API_TOKEN` if `INGESTOR_API_TOKEN` is unset. Keep these endpoints private.

| Method | Path | Effect |
|---|---|---|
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

The outer `defaults` applies to pipeline configuration. The inner `defaults` supplies event fields. Local pipeline values take precedence. The loader merges `parser`, `defaults`, `publish` and `security` by key. A local `mapping` replaces the global mapping.

- **Local files only.** With no `STORAGE_MANAGER_URL` or fallback `PIPELINE_CONFIG_URL`, keep one document per `<id>.json`. Use the Ingestor API or restart after editing files. Direct edits do not automatically refresh the active cache.
- **Storage Manager configured.** At startup, a nonempty remote collection takes precedence. An empty collection triggers import of local definitions if present. Startup may fail if the import cannot reach Storage Manager. Changes made in the UI reach Ingestor replicas through polling. `PIPELINE_CONFIG_REFRESH_MS` defaults to `30000` milliseconds. A nonpositive value disables periodic refresh.

!!! warning "Use a dedicated directory for each replica"
    Successful remote synchronization replaces all `.json` files in `CONF_PIPELINES_DIR` with copies named from the sanitized source. Keep backups elsewhere. Local defaults do not override the active remote documents. To change a managed pipeline, edit it in the UI or use the API.
