# Analytics and saved profiles

Open **Analytics** to see when events occurred and which services, hosts or pipelines account for them. The histogram and pie chart count every matching event across the pipelines you can read. The [filters on a page of log results](console.md#filter-columns-on-the-current-page) stay on that page.

!!! note "Which build do I need?"
    Use the [console preview](../install/docker-compose.md#try-the-console-preview). UI 0.9.6 and Console Manager 0.5.1 predate Analytics. The [error report endpoints](console.md#error-reports) remain available in those versions.

## Investigate a spike in checkout errors

1. Open **Analytics** and keep **7d**. This rolling window ends when the request runs. Choose **Refresh** to move it forward.
2. Select the `demo-errors` pipeline from [Your first log](../install/first-log.md). Enter `timeout` in **Search** and `level=in=(ERROR,CRITICAL)` in **RSQL filter**. With only the example event in that period, expect one error from `demo-01`.
3. In **Messages over time**, choose **1 h** to inspect the week hour by hour. Hover over a bar, tap it or move between intervals with the arrow keys.
4. Under **Distribution**, choose **Host** in **Group by**. Select one or more slices or legend entries to see their combined count and percentage. Use **Clear selection** to start again.
5. To examine the underlying events, open [Logs](console.md) and apply the same pipeline, dates and [RSQL conditions](rsql.md). Use a fixed range when comparing counts.

## Choose what to count

**Pipeline**, **Level**, **Search** and **RSQL filter** apply together to both charts. For example, set **Level** to **ERROR** to count only errors. Hiding a level in the histogram legend changes the visible bars while the total and pie chart stay the same. Select it again to restore it.

| Control | Effect |
| --- | --- |
| **1h**, **6h**, **24h**, **7d**, **30d**, **90d** | Recompute the period on each request. Events are counted by event timestamp. |
| **Custom** | Enter a local start and end up to 90 days apart. The start is included and the end is excluded. Refresh keeps both dates fixed. |
| **Auto** | Choose an interval that fits the period. Manual choices are limited to 180 bars. The first bar starts at the beginning of the selected period, which can fall between clock hours. |
| **Group by** | Choose level, source, service, environment, host, pipeline, error type or error code. Changing the field clears the slice selection. |

**Distribution** shows the ten largest groups separately. **Other groups** combines the remaining groups and can change on refresh. An absent level counts as **INFO**. For other groupings, **Missing** indicates an absent or null value. Selecting slices measures their share of all matches without changing the histogram.

## Save a personal profile

Choose **Save profile** and give the analysis a unique name, such as *Checkout timeouts by host*. An account can store up to 25 profiles with names of up to 80 characters.

The profile stores the period, filters, interval, hidden levels, grouping and selected slices on your account. Opening it reruns the query with your current [pipeline permissions](../security/user-management.md#permission-matrix). A rolling week moves with the date. A custom period keeps its original bounds. Results can change as events arrive or expire.

- **Save** updates or renames the selected profile. **Save as** creates a copy.
- **Reset** discards unsaved changes. An asterisk marks a modified profile.
- **Delete** removes the profile after confirmation. Stored events are unaffected.

## Query both charts from the API

[Sign in from a shell](../security/user-management.md#sign-in-from-a-shell) to set `TOKEN` and `CONSOLE_URL`. This Bash example uses jq to request the last seven days in one-hour intervals.

```bash
jq -n '
  (now | floor) as $end |
  {
    from: (($end - 7 * 86400) | todateiso8601),
    to: ($end | todateiso8601),
    intervalMinutes: 60,
    groupBy: "host",
    pipelineId: "demo-errors",
    text: "timeout",
    filter: "level=in=(ERROR,CRITICAL)"
  }' |
  curl -fsS "$CONSOLE_URL/logs/analytics" \
    -H @<(printf 'Authorization: Bearer %s\n' "$TOKEN") \
    -H 'Content-Type: application/json' --data-binary @- | jq .
```

`POST /logs/analytics` also accepts `/api/logs/analytics`. Supply `from` and `to` as ISO 8601 timestamps with `Z` or a UTC offset. Set `intervalMinutes` to `1`, `5`, `15`, `30`, `60`, `180`, `360`, `720` or `1440`. Valid `groupBy` values are `level`, `source`, `service`, `environment`, `host`, `pipelineId`, `errorType` and `errorCode`. The optional filters are `pipelineId`, `level`, `text` and `filter` (RSQL).

For one matching event, a response might look like this.

```json
{
  "total": 1,
  "histogram": [{"index": 167, "level": "ERROR", "count": 1}],
  "groups": [{"label": "demo-01", "count": 1}],
  "otherCount": 0
}
```

`index` starts at zero. Here the event falls in the final hour of the week. Treat missing interval and level pairs as zero. The sum of the group counts plus `otherCount` equals `total`.

## Manage profiles from the API

`GET /users/me/analytics-profiles` returns your saved analyses in a `profiles` array. Send the following JSON to `POST /users/me/analytics-profiles` to create one. Use the returned `id` in `PUT /users/me/analytics-profiles/{id}` with the full replacement body or `DELETE /users/me/analytics-profiles/{id}` to remove it.

```json
{
  "name": "Checkout timeouts by host",
  "settings": {
    "period": "7d",
    "intervalMinutes": 0,
    "groupBy": "host",
    "pipelineId": "demo-errors",
    "level": "",
    "text": "timeout",
    "filter": "level=in=(ERROR,CRITICAL)",
    "hiddenLevels": [],
    "selectedGroups": ["value:demo-01"]
  }
}
```

Only a saved profile accepts `0` for the automatic interval. Use a rolling period key or set `period` to `custom` and include `from` and `to` in `settings`. Selection keys are `value:<label>`, `missing` and `others`. Leave unused text filters as empty strings.

| Symptom | What to check |
| --- | --- |
| Empty charts | Check the event timestamp, pipeline assignments and filters. Remove filters one at a time. |
| HTTP 400 | Supply both dates with a time zone. Keep the range positive and within 90 days and 180 intervals. |
| HTTP 409 on save | Use a unique profile name or remove an unused profile if you have reached 25. |
| HTTP 422 or a timeout | Narrow the date range or pipeline selection. The query allows 64 levels, 10,000 group keys and eight seconds across partitions. |
