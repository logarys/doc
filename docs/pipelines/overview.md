# Pipelines

A pipeline tells the Ingestor which HTTP requests to accept, how to parse each line and where to publish it in NATS JetStream. Storage Manager consumes the messages and manages MongoDB collections, indexes and retention.

Two identifiers matter when you send a log or change a pipeline.

| Value | Used for | Example |
|---|---|---|
| `source` | Routing a producer's request | `POST /ingest/checkout-api` |
| `id` | Managing the pipeline and filtering stored logs by `pipelineId` | `GET /pipelines/checkout-errors` |

The URL selects the pipeline even if the body contains a different `source`. That field can change the normalized event's source. Use a unique value for each identifier and keep the ID stable.

For a first installation, follow [Send your first log](../install/first-log.md). To work in the browser, see [Manage pipelines in the UI](ui-access.md).

## Create a disabled pipeline

Use a test instance with the IDs below available. The Ingestor can **overwrite an existing pipeline** with the same ID. The example uses Bash, `curl` and `jq`. Run all steps in the same shell.

Export `INGESTOR_API_TOKEN` with the Ingestor's management token. Export `PIPELINE_TOKEN` with a separate nonempty secret for this producer. Never give producers the management token. Use HTTPS for remote endpoints.

```bash
export INGESTOR_URL="${INGESTOR_URL:-http://127.0.0.1:3000}"
: "${INGESTOR_API_TOKEN:?Export the Ingestor management token}"
: "${PIPELINE_TOKEN:?Export a separate producer token}"
export PIPELINE_TOKEN

jq -n '{
  id: "checkout-errors",
  source: "checkout-api",
  enabled: false,
  parser: {type: "json"},
  defaults: {service: "checkout", env: "test"},
  publish: {subject: "logs.checkout-api.normalized"},
  security: {mode: "header", token: env.PIPELINE_TOKEN}
}' | curl -fsS "$INGESTOR_URL/pipelines" \
  -H @<(printf 'Authorization: Bearer %s\n' "$INGESTOR_API_TOKEN") \
  -H 'Content-Type: application/json' --data-binary @- \
  | jq '{id, source, enabled}'
```

Check that the response shows `checkout-errors`, `checkout-api` and `enabled: false`. The `jq` projection keeps the token out of the displayed response. A disabled pipeline rejects ingestion with HTTP 409.

## Enable and send a JSON log

```bash
curl -fsS -X POST "$INGESTOR_URL/pipelines/checkout-errors/enable" \
  -H @<(printf 'Authorization: Bearer %s\n' "$INGESTOR_API_TOKEN") \
  | jq '{id, enabled}'
```

Once the pipeline is enabled, send a JSON envelope. The `raw` field holds the log as a **string**. Here `tojson` escapes the inner object for you.

```bash
jq -n '{host: "web-01", raw: ({
  level: "error", message: "Checkout timeout", orderId: 42
} | tojson)}' | curl -fsS "$INGESTOR_URL/ingest/checkout-api" \
  -H @<(printf 'x-token: %s\n' "$PIPELINE_TOKEN") \
  -H 'Content-Type: application/json' --data-binary @-
```

Expect HTTP 201, `accepted: true`, `pipelineId: "checkout-errors"` and `normalizedLog.level: "ERROR"`. The default metadata policy keeps `orderId` under `normalizedLog.context.extra`. Add an [idempotency key](configuration.md#event-identity-and-retries) for automatic retries.

JetStream acknowledges publication before Storage Manager writes to MongoDB. To verify storage, open **Logs**, select the pipeline and [search](../query/rsql.md) for `message=contains=Checkout`. If the event is missing, check the stream's subjects, Storage Manager consumption and the search time window.

## Pause ingestion

```bash
curl -fsS -X POST "$INGESTOR_URL/pipelines/checkout-errors/disable" \
  -H @<(printf 'Authorization: Bearer %s\n' "$INGESTOR_API_TOKEN") \
  | jq '{id, enabled}'
```

Disabling the pipeline keeps its configuration and stored logs. Allow time for other Ingestor replicas to [refresh their caches](configuration.md#configuration-loading-model) before assuming every replica has stopped accepting logs.
