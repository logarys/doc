# Search logs and report errors

Open **Logs** to see the newest 100 events. Try `message=contains=timeout`, leave **All levels** selected and click **Search**. Each row shows the timestamp, level, source, message and JSON context. Select a pipeline to narrow the results or click **Reset** to clear the filters and restore the default limit.

!!! tip "Missing errors after choosing a level?"
    The level selector sends lowercase values such as `error`. The Ingestor normalizes levels to uppercase, and the table displays both forms in uppercase. Keep **All levels** selected and search for `level=in=(ERROR,error)` to cover both cases.

## Check your version

| Component | Search behavior |
| --- | --- |
| [UI source at `7f09ec2`](https://github.com/logarys/ui/commit/7f09ec2eb52f70edefac0ac5a8eac3394a32789c) | The search box sends `query`. Enter free text such as `timeout` or an RSQL expression. |
| UI tag `0.9.5` | The box sends `filter` and expects RSQL. Use `message=contains=timeout` for text. |
| [Console Manager source at `5befdfe`](https://github.com/logarys/logarys-console-manager/commit/5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29) | Signed-in users can list pipeline summaries for the selector. Administrators can edit pipelines. |
| Console Manager tag `0.4.2` | Log searches include daily collections, but only administrators can list pipelines. Other users can still pass a known `pipelineId` to the log API. |
| Console Manager tag `0.5.0` | This tag predates `0.4.2`. Searches read only the flat `logs` collection and ignore the separate `from` and `to` parameters. |

The examples below use the source revisions from the [Compose guide](../install/docker-compose.md).

## Search the API

[Sign in from a shell](../security/user-management.md#sign-in-from-a-shell) to set `CONSOLE_URL` and `TOKEN`. Use the **Console Manager** URL and the user's access token. This request finds up to 25 errors containing “timeout”. The `--data-urlencode` options preserve the RSQL punctuation.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsSG -H @- "$CONSOLE_URL/logs" \
  --data-urlencode 'filter=level=in=(ERROR,error)' \
  --data-urlencode 'q=timeout' \
  --data-urlencode 'limit=25' \
  --data-urlencode 'skip=0'
```

For longer searches, send the same parameters as JSON. Adjust the dates and pipeline ID to your data.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsS -H @- "$CONSOLE_URL/logs/search" \
  -H 'Content-Type: application/json' \
  -d '{
    "pipelineId": "checkout",
    "filter": "environment==prod",
    "from": "2026-04-01T00:00:00Z",
    "to": "2026-04-02T00:00:00Z",
    "limit": 25,
    "skip": 0
  }'
```

`GET /api/logs` and `POST /api/logs/search` are aliases for `GET /logs` and `POST /logs/search`. The API combines the supplied criteria with AND.

| Parameter | How to use it |
| --- | --- |
| `filter`, `language` | Structured expression and query language. The default is [RSQL](rsql.md). |
| `q` or `search` | Case-insensitive literal text across message, source, host, service and other fields depending on storage format. |
| `query` | With a separate `filter`, this is the text to find. Otherwise the API detects RSQL using operators such as `==`, `>=` and `=in=`. A lone `>` or `<` does not trigger detection. Use `filter` for explicit RSQL and `q` for literal text. |
| `pipelineId` | Pipeline ID. For daily collections this can also match the stored or normalized source. |
| `level` | Exact, case-sensitive level. |
| `from`, `to` | ISO 8601 timestamps. The start is inclusive and the end is exclusive. Supply both bounds for a date range. |
| `limit`, `skip` | Return 1–1,000 items (default 100), skipping an initial number of matches (default 0). |

The response contains `items` sorted by descending timestamp. Each includes a formatted `humanMessage`. The `count` is the number of items on this page. For the next 25 results set `skip=25`, then `skip=50`. The API ignores `page` and `sort`. New arrivals can shift offsets, so keep the same time range when paging.

### When a search misses events

1. Check that the Console Manager and Storage Manager use the same MongoDB database. Searches cover `logs` and `logs_YYYY_MM_DD`. To keep new events visible, use the `logs` prefix and daily rotation. Hourly, weekly, monthly and custom collection names fall outside this search.
2. Check both dates. With only one bound, the console searches just that UTC day's rotated collection plus `logs`. Storage Manager rotates on receipt by default, while the search filters by event time. For late arrivals, expand the range to include both dates.
3. Start with a distinctive phrase in `q`, then add filters one at a time. See [field mapping](rsql.md#choose-a-field) for differences between flat and daily records.

## Error reports

The **Dashboard** shows an overview. Use the following Console Manager API routes for aggregate counts.

!!! warning "Report coverage"
    Reports read only the flat `logs` collection and count the lowercase levels `error` and `critical`. A deployment using daily collections can return empty reports even when **Logs** shows errors. Use the log search to investigate those events.

| GET route | Result |
| --- | --- |
| `/reports/errors/by-type` | Count by `errorType` |
| `/reports/errors/by-host` | Count by host |
| `/reports/errors/by-source` | Count by source |
| `/reports/errors/progression` | Count per UTC hour by default, or per UTC day with `groupBy=day` |

All four accept `filter`, `language`, `from` and `to`. **Both report time bounds are inclusive.** Grouped reports return an array of `value` and `count` pairs, highest count first. Progression returns `date` and `count` pairs in chronological order.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsSG -H @- "$CONSOLE_URL/reports/errors/progression" \
  --data-urlencode 'groupBy=day' \
  --data-urlencode 'filter=service==checkout' \
  --data-urlencode 'from=2026-04-01T00:00:00Z' \
  --data-urlencode 'to=2026-04-30T23:59:59.999Z'
```

## Manage query adapters

Administrators can inspect `GET /query-adapters` to see registered language and target pairs. The console registers RSQL for MongoDB at startup. Use [query conversion](rsql.md#validate-a-filter) to test a pair before running searches.

| Admin route | Required input |
| --- | --- |
| `POST /query-adapters/load` | `packageName` for a package already installed in the Console Manager runtime. |
| `POST /query-adapters/install` | `gitUrl` and optionally `branch` (default `main`). The server clones the repository, runs `npm ci --omit=dev` and `npm run build`, then imports `dist/index.js`. |

Only load reviewed code. These operations execute code in the Console Manager process or its build environment. The module must export `createAdapter()`. Git installation requires Git, npm and a writable `QUERY_ADAPTERS_DIR` (default `/var/lib/logarys/query-adapters`). Restrict the comma-separated `QUERY_ADAPTER_ALLOWED_GIT_PREFIXES` (default `https://github.com/logarys/`) to trusted repositories. Registration is local to one process. Check each replica and reload custom adapters after restarts.
