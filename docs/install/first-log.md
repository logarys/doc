# Send and find your first log

Use this check on a new [Compose installation](docker-compose.md) or the [Kubernetes example](kubernetes.md) with its port forwards running. You will create one pipeline, send one event and verify it reached MongoDB. Use Bash, curl, OpenSSL and jq in the directory containing the generated `.env`.

## 1. Sign in

[Sign in from a shell](../security/user-management.md#sign-in-from-a-shell) with your current administrator password. Keep the same terminal open. The sign-in command sets `CONSOLE_URL` and `TOKEN`.

Read only the producer credential from `.env`. The console session authorizes the configuration change. The producer uses a separate token to submit logs.

```bash
INGESTOR_URL=http://127.0.0.1:3000
PIPELINE_TOKEN=$(sed -n 's/^PIPELINE_TOKEN=//p' .env)
: "${TOKEN:?Sign in to Console Manager first}"
: "${PIPELINE_TOKEN:?Missing producer credential}"
```

## 2. Create the pipeline

Run this once. The ID `demo-errors` identifies the pipeline in the console. The source `demo-api` selects it in the ingestion URL. Use a fresh ID and source if either is already taken.

```bash
printf '%s' "$PIPELINE_TOKEN" | jq -Rs '{
  id: "demo-errors",
  source: "demo-api",
  enabled: true,
  parser: {type: "regex", pattern: "^(?<level>[A-Z]+) (?<message>.*)$"},
  defaults: {host: "demo-01", service: "checkout", env: "test"},
  publish: {subject: "logs.demo-api.normalized"},
  security: {mode: "header", token: .}
}' | curl -fsS "$CONSOLE_URL/pipelines" \
  -H @<(printf 'Authorization: Bearer %s\n' "$TOKEN") \
  -H 'Content-Type: application/json' --data-binary @- |
  jq '{id, source, enabled}'
```

Check for `enabled: true`. Wait one refresh interval for the Ingestor to load the change. Both examples set this to five seconds. The application default is 30 seconds.

## 3. Publish one event

Generate a fresh key for this event. If the response is lost, repeat only the `curl` command with the **same key and payload**.

```bash
EVENT_KEY=$(openssl rand -hex 16)
curl -fsS "$INGESTOR_URL/ingest/demo-api" \
  -H "Idempotency-Key: $EVENT_KEY" \
  -H @<(printf 'x-token: %s\n' "$PIPELINE_TOKEN") \
  -H 'Content-Type: application/json' \
  -d '{"raw":"ERROR Checkout timeout"}' |
  jq '{accepted, pipelineId, subject, level: .normalizedLog.level,
       message: .normalizedLog.message}'
```

The response includes a pipeline-scoped `eventId`. The regular expression captures the first word as the level and the rest of the line as the message. Expect this projection of the response.

```json
{
  "accepted": true,
  "pipelineId": "demo-errors",
  "subject": "logs.demo-api.normalized",
  "level": "ERROR",
  "message": "Checkout timeout"
}
```

## 4. Verify storage

`accepted: true` confirms that JetStream acknowledged the publication. Storage Manager writes events asynchronously. After a few seconds, open **Logs**, select **All levels**, enter `level==ERROR;message=contains=timeout` and click **Search**. Look for `Checkout timeout`. You can also run this query directly.

```bash
curl -fsSG "$CONSOLE_URL/logs" \
  -H @<(printf 'Authorization: Bearer %s\n' "$TOKEN") \
  --data-urlencode 'pipelineId=demo-errors' \
  --data-urlencode 'filter=level==ERROR;message=contains=timeout' \
  --data-urlencode 'limit=10' |
  jq '.items[] | {pipelineId, level, message}'
```

On a fresh demo pipeline, repeat the publish request with the original key, then repeat the search. Expect one matching event. Check the [error report API](../query/console.md) for the same time range. See [identity and retries](../pipelines/configuration.md#event-identity-and-retries) before testing a batch.

| Symptom | What to check |
|---|---|
| `401` or `403` when creating the pipeline | Check the console token and the account's administrator flag. |
| `409` when sending the event | Check the source in the URL, the enabled flag, and the [refresh interval](../pipelines/configuration.md#configuration-loading-model). |
| `401` or `403` during ingestion | Send the producer's `x-token` header, separate from the console JWT and Ingestor management token. |
| Event accepted but no rows appear | Retry the search, then check the [consumer and MongoDB writes](../maintenance/best-practices.md). Verify the pipeline ID, account scope and time range. |

When finished, revoke the API session and clear the shell variables.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsS -X POST -H @- "$CONSOLE_URL/auth/logout"
unset TOKEN PIPELINE_TOKEN EVENT_KEY
```

To stop the demo pipeline, disable it in [Pipelines](../pipelines/ui-access.md). Continue with [JSON and Loki inputs](../pipelines/configuration.md) or the [RSQL reference](../query/rsql.md).
