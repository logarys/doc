# Search logs and report errors

Open **Logs** to see the newest 100 events from the last 24 hours. Choose a preset, **All time** or **Custom range** to change the window. Custom dates use your local time. Click **Search** to refresh the window, **Next** or **Previous** to page through it, and **Reset** to restore the default filters.

Try `message=contains=timeout` and choose **Error**. The updated Console Manager matches severity regardless of case, including legacy `error` and normalized `ERROR`. Each row shows the timestamp, level, source, message and JSON context. Regular accounts see only the pipelines assigned to them. Without any assignments a regular account receives an empty list. Administrators can search all pipelines.

!!! note "Upgrading from earlier versions"
    These instructions require the coordinated changes to the console, storage and UI. The older source revisions and tags below predate these changes. With older versions, leave **All levels** selected and use `level=in=(ERROR,error)`. Legacy reports can omit rotated collections.

Regular readers receive a restricted view. Raw data and unrestricted context fields stay hidden. The same field restrictions apply when filtering searches and reports.

## Check your version

| Component | Search behavior |
| --- | --- |
| [UI source at `7f09ec2`](https://github.com/logarys/ui/commit/7f09ec2eb52f70edefac0ac5a8eac3394a32789c) | The search box sends `query`. Enter free text such as `timeout` or an RSQL expression. |
| UI tag `0.9.5` | The box sends `filter` and expects RSQL. Use `message=contains=timeout` for text. |
| [Console Manager source at `5befdfe`](https://github.com/logarys/logarys-console-manager/commit/5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29) | Signed-in users can list pipeline summaries for the selector. Administrators can edit pipelines. |
| Console Manager tag `0.4.2` | Log searches include daily collections, but only administrators can list pipelines. Other users can still pass a known `pipelineId` to the log API. |
| Console Manager tag `0.5.0` | This tag predates `0.4.2`. Searches read only the flat `logs` collection and ignore the separate `from` and `to` parameters. |

Confirm that the images you use in [Compose](../install/docker-compose.md) include these changes.

## Search the API

[Sign in from a shell](../security/user-management.md#sign-in-from-a-shell) to set `CONSOLE_URL` and `TOKEN`. Use the **Console Manager** URL and the user's access token. This request finds up to 25 errors containing “timeout”. The `--data-urlencode` options preserve the RSQL punctuation.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsSG -H @- "$CONSOLE_URL/logs" \
  --data-urlencode 'filter=level==error' \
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
| `pipelineId` | Exact pipeline ID within your permissions. A source label never grants access. |
| `level` | Exact, case-insensitive level. |
| `from`, `to` | ISO 8601 timestamps. The start is inclusive and the end is exclusive. Either bound can be omitted. |
| `limit`, `skip` | Return 1–1,000 items (default 100), skipping 0–1,000 matches (default 0). |
| `cursor` | Pass the previous response’s `nextCursor` unchanged, with the same filters and no offset. |

The response contains `items` sorted by event timestamp, newest first. Each includes a formatted `humanMessage`. The `count` is the number of items on this page. Stop when `nextCursor` is null. A cursor resumes after the last result using the partition, receipt time and document ID to break ties. It does not freeze writes or retention. The API ignores `page` and `sort`.

### When a search misses events

1. Check your pipeline assignments and the pipeline ID stored on the event. An event without an ID is visible only to administrators.
2. Check that the Console Manager and Storage Manager use the same MongoDB database. Searches cover `logs` and hourly, daily, weekly and monthly partitions. Keep the storage registry intact for custom prefixes.
3. Filter on the event date, even for messages received on a later day. Storage Manager records event bounds before insertion on new partitions. Collections without reliable bounds remain searchable.
4. Start with a distinctive phrase in `q`, then add filters one at a time. See [field mapping](rsql.md#choose-a-field). If a query times out, narrow the date range. Search and report queries have an eight-second budget.

## Error reports

The **Dashboard** shows an overview. Use the following Console Manager API routes for aggregate counts.

Reports combine legacy and rotated partitions and count `error` and `critical` events regardless of case. They use the same permissions, filters and event dates as log searches. A missing grouping field contributes to the null group.

| GET route | Result |
| --- | --- |
| `/reports/errors/by-type` | Count by `errorType` |
| `/reports/errors/by-host` | Count by host |
| `/reports/errors/by-source` | Count by source |
| `/reports/errors/progression` | Count per UTC hour by default, or per UTC day with `groupBy=day` |

All four accept `filter`, `language`, `pipelineId`, `level`, `from` and `to`. The start is inclusive and the end exclusive. Reports with more than 10,000 groups return HTTP 422. Narrow the date range and try again. Grouped reports return an array of `value` and `count` pairs, highest count first. Progression returns `date` and `count` pairs in chronological order.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsSG -H @- "$CONSOLE_URL/reports/errors/progression" \
  --data-urlencode 'groupBy=day' \
  --data-urlencode 'filter=service==checkout' \
  --data-urlencode 'from=2026-04-01T00:00:00Z' \
  --data-urlencode 'to=2026-05-01T00:00:00Z'
```

## Manage query adapters

Administrators can inspect `GET /query-adapters` to see registered language and target pairs. The console registers RSQL for MongoDB at startup. Use [query conversion](rsql.md#validate-a-filter) to test a pair before running searches.

Runtime adapter installation and loading have been retired. Administrator requests to `POST /query-adapters/load` or `POST /query-adapters/install` return HTTP 410. Review the adapter, lock its dependencies and register it in the console build. Deploy the same image to every replica.
