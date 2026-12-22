# Manage pipelines in the UI

Sign in as an administrator and open **Pipelines** (`/pipelines`) in the sidebar. The UI uses Console Manager. To propagate changes to producers, configure Console Manager and Storage Manager to use the same MongoDB database and point the Ingestor at Storage Manager.

!!! note "Version compatibility"
    These steps use the [updated UI](https://github.com/logarys/ui/commit/7f09ec2eb52f70edefac0ac5a8eac3394a32789c) and [Console Manager](https://github.com/logarys/logarys-console-manager/commit/5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29) on `main`. UI `0.9.5` omits `name` on submission, which Console Manager `0.4.2` requires on creation. If you see `Pipeline name is required` with that combination, use the [Ingestor API](overview.md#create-a-disabled-pipeline) or upgrade both services.

## Create a pipeline

1. Set **Technical id** to `orders`, **Name** to `Order processing` and **Source** to `orders-api`. The technical ID is fixed after creation. The source determines the ingestion URL.
2. Choose **HTTP** and **Regex**. Clear **Enabled** to keep the pipeline inactive while preparing the producer.
3. Paste the following into **Runtime pipeline JSON** and replace the token with a unique secret. Keep `id`, `source` and `enabled` in their separate form controls.

```json
{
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

Select **Check syntax**, then **Create pipeline**. The editor checks the JSON structure and that `parser.type` matches the selected parser. The [full pipeline document and sample input](configuration.md#complete-pipeline-example) show what to send after activation.

**Apply HTTP template** replaces the editor contents, including any token, and sets `security.mode` to `none`. If you use the template, enter the source first, add `parser.pattern` for Regex and set authentication before enabling the pipeline. The Syslog, File and NATS options label the input in the console. Selecting them does not start a listener, tail a file or subscribe to NATS.

## Find, edit and enable

Use **Search** to filter by name, ID or description, input type and enabled status. **Reset** clears all filters. If a new pipeline is missing, clear the filters first.

Select **Edit**, check **Enabled** and choose **Save changes**. Wait for the next [configuration refresh](configuration.md#configuration-loading-model), then send a sample to `POST /ingest/orders-api` with the configured `x-token`. Verify the event in **Logs**. To pause ingestion, clear **Enabled** and save. Deletion is available through the [Ingestor API](configuration.md#pipeline-configuration-api).

## Console Manager permissions

The UI uses a signed-in user's access token. On `main`, authenticated users can read pipeline summaries via `GET /pipelines` and `GET /pipelines/:id` for log filtering. Summaries include ID, name, source, status, input type and parser type. Only administrators receive the full configuration or can create (`POST`) and edit (`PUT` or `PATCH`) pipelines. Console Manager `0.4.2` restricts reads to administrators as well.
