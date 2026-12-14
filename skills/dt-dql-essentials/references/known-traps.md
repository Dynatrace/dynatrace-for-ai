# Known DQL and Grail Traps

Traps that agents hit repeatedly, each verified against a live tenant. The short syntax traps live in the
**Syntax Pitfalls** table of `SKILL.md`; this file holds the aggregation, timeseries, and limit traps, which
often fail **silently** (empty or partial results with no error).

- [Aggregation and arrays](#aggregation-and-arrays)
- [Timeseries](#timeseries)
- [Limits and silent truncation](#limits-and-silent-truncation)

## Aggregation and arrays

| ❌ Wrong | ✅ Right | Issue |
| --- | --- | --- |
| `summarize n = count(), label = "B0"` | `summarize n = count()` then `fieldsAdd label = "B0"` | Every `summarize` parameter must be an aggregation or a `by:` key — a constant fails with `PARAMETER_MUST_BE_AN_AGGREGATION`. Add constants after the `summarize`. |
| `fieldsAdd total = sum(a)` (share of total per row) | `lookup` a one-row `summarize` on a constant key (example below) | Aggregations are not allowed in `fieldsAdd` (`PARAMETER_MUST_NOT_BE_AN_AGGREGATION`). |
| `arr[i]` where `i` is a field | `arrayElement(arr, i)` | Bracket indexes must be constants; a field index fails with `INNER_FIELD_OF_FIELD_DOES_NOT_EXIST`. |
| `rows.component` or `rows[component]` on `rows = collectArray(record(component = …))` | `rows[][component]` (an array of the members), or `expand rows` and then `rows[component]` | A dotted name is read as one field called `rows.component` → `FIELD_DOES_NOT_EXIST`. `rows` is an **array** of records, so `rows[component]` fails with `INNER_FIELD_OF_FIELD_DOES_NOT_EXIST`: address the elements with `[]` first, or expand the array to one record per row. |
| `arrayMax(arr[] * 2)` / `arraySum(arr[] * 2)` | `arrayMax(iCollectArray(arr[] * 2))` | Array functions need an array, not an iterative expression (`DATATYPE_MISMATCH_…`). Wrap it in `iCollectArray()`. |
| `summarize s = sum(misspelled_field)` | `describe <table>` first, then use the real field name | A field that does not exist raises no error on `fetch`: `sum()` returns `0` and `avg()`/`max()` return null, which reads as "no data". |

Share of total per row, using a `lookup` on a constant key:

```dql
data record(a = 1), record(a = 3)
| fieldsAdd k = 1
| lookup [data record(a = 1), record(a = 3) | summarize total = sum(a) | fieldsAdd k = 1], sourceField: k, lookupField: k, fields: {total}
| fieldsAdd share = a / total
```

## Timeseries

| ❌ Wrong | ✅ Right | Issue |
| --- | --- | --- |
| `timeseries countDistinct(<gauge or count metric>)` | `timeseries avg(m), by:{dim}` then `summarize countDistinct(dim)` | `countDistinct` works only on cardinality metrics. On any other metric it returns **zero records** with only the warning "timeseries implicitly excluded data of some rollup types". |
| `timeseries {a = avg(m1), b = sum(m2)}, by:{dim}` where `m1` lacks `dim` | one `timeseries` per metric, combined with `append` if needed | The `by:` split **silently collapses**: the query returns a single series with `dim` null instead of one series per value. Query metrics that do not share every `by:` dimension separately. |
| `filter: { k8s.container.name != "istio-proxy" }` | `filter: { isNull(k8s.container.name) or k8s.container.name != "istio-proxy" }` | Comparisons with a null dimension are null, so `!=` also drops every series where the dimension is missing (common on `dt.kubernetes.container.*` and limits/requests metrics). |
| `timeseries …, scanLimitGBytes: 5` | omit it; bound the query by timeframe, `interval:`, and `by:` dimensions | `scanLimitGBytes` is a `fetch` parameter — `timeseries` rejects it with `UNKNOWN_PARAMETER_DEFINED`. |
| `metrics, from: -3d` | `metrics` | `metrics` lists metric metadata and takes no timeframe — `,` after it is a `PARSE_ERROR`. |

Null-safe dimension filter:

```dql
timeseries cpu = avg(dt.host.cpu.usage), by: {dt.smartscape.host}, filter: { isNull(dt.smartscape.host) or dt.smartscape.host != toSmartscapeId("HOST-0000000000000000") }, from: -30m
| limit 5
```

## Limits and silent truncation

| ❌ Wrong | ✅ Right | Issue |
| --- | --- | --- |
| `fetch logs, from: -2d \| filter contains(content, "x")` with no bucket | `fetch logs, bucket: {"<bucket>"}, from: -5m, …` — pin the bucket and start with a short window | When the scan limit is reached the query still **succeeds** and returns partial results (e.g. `count() = 0`); the only signal is the warning "Your execution was stopped after N gigabytes of data were scanned". Always check warnings before trusting a count. |
| `fetch metric.series, from: -30d` | `from:` within the last 10 days | `metric.series` only serves the last 10 days — older ranges fail with `INVALID_METRICS_TIMEFRAME`. |
| one query with >1,000 expressions (generated per-item `fieldsAdd`/`if` chains) | a long-format driver table (`data record(…), …` or a `lookup`) joined once | Fails with `TOO_MANY_EXPRESSIONS_IN_QUERY … [1000]`. Turn per-item expressions into rows. |
| searching `QUERY_EXECUTION_EVENT` `query_string` for a literal you queried | match on query structure (commands, field names) instead, or on the unmasked parts | Masking is partial. String literals in filter expressions are masked: `contains(content, "abc")` is stored as `contains(content, "*")`, and `in(f, {"a", "b"})` as `in(f, {"*", "*"})`. Bucket names (`bucket: {"default_logs"}`) and `toTimestamp("…")` arguments in `from:`/`to:` are stored as written, so they can be matched. |
