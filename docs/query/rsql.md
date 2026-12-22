# RSQL filters

Use an RSQL expression in the `filter` parameter of a [log search](console.md#search-the-api). For example, find timeouts from the checkout service at either of two severity levels.

```text
service==checkout;level=in=(ERROR,CRITICAL);message=contains=timeout
```

<span id="basic-syntax"></span>
<span id="logical-operators"></span>

## Combine conditions

| Expression | Meaning |
| --- | --- |
| `service==checkout;environment==prod` | Both conditions must match. |
| `level==ERROR,level==CRITICAL` | Either condition can match. |
| `(host==api-01,host==api-02);level==ERROR` | Require an error on either host. |
| `source=out=(health,metrics)` | Exclude the two listed sources. |
| `message=contains="timeout, retrying"` | Keep the comma inside the search text. |

AND (`;`) binds more tightly than OR (`,`). Use parentheses to change the grouping. Both `=in=` and `=out=` require a parenthesized list. Enclose values containing separators or parentheses in single or double quotes. Escape a matching quote with a backslash.

## Match text

Plain equality and list membership use the stored case. Use `level=in=(ERROR,error)` for a mix of normalized and legacy errors.

| Expression | Match |
| --- | --- |
| `host==api-*` | A host beginning with `api-` |
| `service!=*-test` | Exclude services ending in `-test` |
| `message=contains="connection refused"` | A literal phrase anywhere |
| `source=starts=worker` | A literal prefix |
| `message=ends=failed` | A literal suffix |
| `message=regex="^HTTP 5[0-9]{2}"` | A regular expression at the start of the message |

Wildcard equality and inequality match the entire string, with `*` standing for any sequence of characters. Wildcards, the three literal text operators and `=regex=` are case-insensitive. Prefer `=contains=` for ordinary text. The adapter passes a regex pattern directly to MongoDB.

<span id="recommended-fields"></span>

## Choose a field

The Console Manager checks each field and operator before running a query. The comparison operators `>`, `>=`, `<` and `<=` also accept the aliases `=gt=`, `=ge=`, `=lt=` and `=le=`.

| Field | Accepted operators |
| --- | --- |
| `level`, `service`, `environment` | `==`, `!=`, `=in=`, `=out=` |
| `host`, `source` | `==`, `!=`, `=in=`, `=out=`, `=contains=`, `=starts=` |
| `message`, `normalizedMessage` | `==`, `!=`, `=contains=`, `=starts=`, `=ends=`, `=regex=` |
| `timestamp` | `==`, `!=` and comparisons |
| `errorType`, `errorCode` | `==`, `!=`, `=in=`, `=out=`, `=contains=` |
| `traceId`, `requestId` | `==`, `!=`, `=exists=` |

Use `environment` for the normalized environment. The API accepts `pipelineId` as a separate search parameter. Top-level RSQL selectors such as `env`, `pipelineId` and `statusCode` produce HTTP 400.

!!! tip "Searching daily collections"
    For `logs_YYYY_MM_DD`, the console maps `level`, `host`, `source`, `service`, `environment`, `message` and `normalizedMessage` to nested fields. Use the API's `from` and `to` for dates. RSQL casts timestamps to MongoDB dates, while normalized events store ISO strings. The console displays the nested context but leaves `context.*`, request IDs and error fields at their original paths when filtering. A valid filter on these fields can return no results.

## Filter flat records by context

For records with a top-level `context` object, use a dotted path. Each component starts with a letter or underscore, followed by letters, digits or underscores. The adapter rejects unsafe names such as `constructor` and `__proto__`.

| Type | How the final component is recognized | Example |
| --- | --- | --- |
| Boolean | Starts with `is`, `has` or `can` followed by an uppercase letter or underscore | `context.isRetry==true` |
| Number | Ends in `count`, `index`, `size`, `total`, `duration`, `elapsed` or `latency` (the last three also accept `Ms`), ignoring case | `context.durationMs>=250` |
| String | All other names | `context.requestId=starts=req-` |

All three types accept `==` and `!=`. Numbers also support comparisons and lists. Strings support lists, `=contains=`, `=starts=` and `=ends=`. Use `context.requestId=exists=true` or `context.requestId=exists=false` to check a string field. For numeric fields, the adapter tries to parse the value as a number first, so `=exists=true` fails.

<span id="pagination-and-sorting"></span>

## Page through results

Use `limit=50&skip=0` for the first 50 matches, then `limit=50&skip=50`. Results are sorted newest first. See the [API examples](console.md#search-the-api) for URL encoding, date ranges and free-text searches.

## Validate a filter

[Sign in from a shell](../security/user-management.md#sign-in-from-a-shell) to set `CONSOLE_URL` and `TOKEN`. Send the expression in `query` to preview its MongoDB filter without reading logs.

```bash
printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsS -H @- "$CONSOLE_URL/query/convert" \
  -H 'Content-Type: application/json' \
  -d '{"language":"rsql","target":"mongodb","query":"level=in=(ERROR,CRITICAL)"}'
```

```json
{"filter":{"level":{"$in":["ERROR","CRITICAL"]}}}
```

On HTTP 400, read `details`. **Invalid RSQL syntax** points to a malformed expression, such as a trailing separator. **Invalid query filter** indicates a disallowed field, operator or value. Check the returned `allowedFields` list. Conversion validates syntax and field rules. Use a search to check that the data matches.
