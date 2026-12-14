# Log pattern changes of a Problem

Finds the log patterns that are new, missing or changed (for example a spike) for the entity behind a log anomaly event,
compared with the period before. Each finding has the pattern, the change, the counts and a Logs app link. Run it once per Problem and entity.

This reference is only for the root cause analysis of a Problem and is read from `dt-obs-problems`.

## Before you start

1. **Find the log anomaly event.** There are two kinds. Root cause analysis events have `event.provider` =
   `ROOT_CAUSE_ANALYSIS` and an `event.evidence_type` that contains `LOG`, for example
   `SERVICE_LOG_ERROR_SPIKE_EVIDENCE`. Metric events have a `dt.query` that reads `dt.log.status_per_entity_count`.
   If you already looked at the events of the Problem, use what you have. Otherwise this query finds them. If it returns no row, run it once more exactly as written, with the `from` of the lookup of the Problem and without any extra filter, before you conclude that there is none. If it still returns no row, stop and say nothing about log patterns.
   Use the same `from` as the lookup of the Problem in `SKILL.md` (7 days, or the date derived from the display ID when the Problem is older): a 30-day lookup can read hundreds of GB.
   If the display ID matches two Problems, keep the events of the one the request is about (see Specific Problem Details in `SKILL.md`).
   Do not add the `dt.davis.is_duplicate` filter of the Essential Rules to this query: the field is empty on `dt.davis.events`, so the filter removes every row and the analysis ends without an event. Use `event.id in [...]` with the square brackets of the query as written.

```dql-template
fetch dt.davis.events, from: {{from}}
| filter contains(toString(event.evidence_type), "LOG") or contains(toString(dt.query), "dt.log.status_per_entity_count")
| filter event.id in [
    fetch dt.davis.problems, from: {{from}}
    | filter display_id == "{{problem_id}}"
    | expand dt.davis.event_ids
    | fields dt.davis.event_ids
  ]
| fields event.id, event.provider, event.evidence_type, event.start, event.end, dt.smartscape_source.id
| sort event.start asc
```

2. **Take the entity and the windows from the event.** The entity is `dt.smartscape_source.id` of the event, ignoring
   rows where it is empty. Only `SERVICE-...` and `K8S_DEPLOYMENT-...` are supported, so ignore any other type.
   Use the first two different supported IDs, ordered by `event.start`, and handle each one separately. If none is left, stop.
   The analysis window runs from the earliest `event.start` of that entity's rows, truncated to the minute, to the
   latest `event.end` (the current time, truncated to the minute, if it is empty). If it is longer than 3 hours, keep
   the last 3 hours. The baseline window has the same length and ends where the analysis window starts. Never take the windows from the
   start and end of the Problem itself: the log anomaly event usually starts earlier, and its pattern would then fall into
   the baseline. Write the four
   timestamps down once as absolute ISO values (for example `2026-10-06T13:09:00Z`) and reuse them. Never use
   `now()` inside the queries.
3. **Do not narrate.** Write at most one short sentence about a result between the steps. Do not mention ids,
   queries or tool names there, do not list records, and do not reason aloud about the instructions.
4. **Save calls.** Start independent calls in the same turn, for example the event query (it filters on the display ID)
   together with the other lookups of the Problem, and never repeat a lookup whose result you already have. Do this
   procedure before the optional checks of the report, and do those only with the calls that are left.

Once the event is known, a run makes 6 calls, 7 for a Kubernetes deployment, and nothing is queried per pattern.
If a query fails, retry it once. If it fails again, or the pattern extractor is not available to you, say which step
failed and stop. Do not guess patterns from log lines.

Put the result into the root cause analysis next to the log anomaly event. If nothing differs, add nothing.

## Step 1: entity to log filter

These are the filters the Logs app builds, so the counts match the app. `{{entity_id}}` is the entity ID. The result
is `{{entity_filter}}` for the other steps.

### Service

For a `SERVICE-...` ID the filter needs no query. Replace `{{entity_id}}` and use it as `{{entity_filter}}`:

```dql-template
(matchesValue(dt.smartscape_source.id, "{{entity_id}}") OR matchesValue(dt.smartscape.service, "{{entity_id}}"))
```

### Kubernetes deployment

Use this when the entity is a `K8S_DEPLOYMENT-...` ID (`dt.smartscape.k8s_deployment`).

1. Read the metadata. Keep the `from` and `to` of the baseline and analysis windows: without them the lookup sees
   only the last hours and returns no row for a deployment that no longer exists. If it still returns no row, say
   that step 1 failed and stop.

```dql-template
smartscapeNodes {K8S_DEPLOYMENT}, from: "{{baseline_from}}", to: "{{analysis_to}}" | filter matchesValue(id, "{{entity_id}}") | fields id, k8s.cluster.name, k8s.namespace.name, k8s.workload.name = name
```

2. Replace the placeholders with the values of the row:

```dql-template
matchesValue(k8s.cluster.name, "{{k8s.cluster.name}}") AND matchesValue(k8s.namespace.name, "{{k8s.namespace.name}}") AND (matchesValue(k8s.workload.name, "{{k8s.workload.name}}") OR in(k8s.pod.name, lookup([
  smartscapeEdges "is_part_of", from: "{{baseline_from}}", to: "{{analysis_to}}"
  | filter target_id == toSmartscapeId("{{entity_id}}") and source_type == "K8S_POD"
  | fields k8s.pod.name = getNodeName(source_id)
], sourceField:k8s.pod.name, lookupField:k8s.pod.name)[k8s.pod.name]))
```

## Step 2: pre-flight

One query estimates the ERROR logs of the whole range, as the Logs app does before it runs the analyzer. It samples at
ratio 100000, so `count` is rough. The analyzer reads at most 50000 records, so `count_ratio` is the
sampling ratio that keeps the range within that. Copy it, do not calculate. It is the sampling ratio from now on.

```dql-template
fetch logs, scanLimitGBytes: 500, samplingRatio: 100000, from: "{{baseline_from}}", to: "{{analysis_to}}" | filter matchesValue(status, "ERROR") | filter stringLength(content) <= 1500 | filter {{entity_filter}}
| summarize sample = count()
| fieldsAdd count = sample * 100000
| fieldsAdd count_need = count * (1 + 0.05) / 50000
| fieldsAdd count_steps = if(count_need > 1, ceil(log10(count_need)), else: 0)
| fieldsAdd count_ratio = toLong(power(10, if(count_steps > 5, 5, else: count_steps)))
| fields count, count_ratio
```

`{{baseline_from}}` and `{{analysis_to}}` are the start of the baseline window and the end of the analysis window, as
absolute ISO timestamps. `{{entity_filter}}` comes from step 1. Logs longer than 1500 characters are left out, as in the Logs
app.

A 0 estimate gives ratio 1. The estimate moves in steps of 100000, so between 50000 and a few hundred thousand records it can read 0 and the extractor then sees only part of the range, which makes the counts lower bounds.

## Step 3: extract patterns

Run the pattern extractor once, over the whole range from the start of the baseline window to the end of the analysis
window. One run gives both windows the same patterns, and `extendedOutput` adds to every pattern a series of when it
occurred, so no further query is needed.

Expression for ratio 1 (no sampling):

```dql-template
fetch logs, scanLimitGBytes: 500 | filter {{entity_filter}} | filter matchesValue(status, "ERROR") | filter stringLength(content) <= 1500
```

Expression for a ratio above 1:

```dql-template
fetch logs, scanLimitGBytes: 500, samplingRatio: {{sampling_ratio}} | filter {{entity_filter}} | filter matchesValue(status, "ERROR") | filter stringLength(content) <= 1500
```

Call the `log-pattern-extractor` tool of the Dynatrace MCP server with this input:

```json
{
  "logQuery": "{{expression}}",
  "generalParameters": {
    "timeframe": {
      "startTime": "{{baseline_from}}",
      "endTime": "{{analysis_to}}"
    }
  },
  "numberOfExamples": 1,
  "extendedOutput": true
}
```

Without that tool, run the analyzer `dt.statistics.clustering.LogPatternExtractor` with the same input.

`output` lists the patterns. Each one has `patternExpression`, `numberOfMatches`, `patternOccurrences` (the series
of when it occurred) and `sampleMatches`. Step 4a cuts one sample log line out of `sampleMatches`. Do not copy it anywhere else. The
estimated count of a pattern is `numberOfMatches` times the sampling ratio.

Step 4 pastes the `output` into two queries, so keep it small. Drop the patterns with fewer than
2 matches. If more than 30 are left, keep the 30 with the largest `numberOfMatches`, and remember how many there were
for the report. Keep each pattern you keep exactly as it came, with all its fields. Call the result `output`.

## Step 4: find the changes and link

### 4a: shrink the output

One query turns the `output` of step 3 into one small row per pattern (id, label, sample log line, counts) and drops the patterns
with fewer than 5 sampled matches. Paste the `output` in place of `{{output}}`, unchanged. You paste it only here.

```dql-template
data json:"""{{output}}"""
| fieldsAdd occurrences = arrayFirst(patternOccurrences[records])
| fieldsAdd pid = toString(hashCrc32(patternExpression)), start = toString(occurrences[timeframe][start]), end = toString(occurrences[timeframe][end])
| fieldsAdd interval_s = toDouble(toLong(occurrences[interval]) / 1000000000), c = toDouble(occurrences[data][])
| fieldsAdd n = toDouble(arraySize(c)), s = arraySum(c)
| filter s >= 5
| fieldsAdd first_line = arrayFirst(splitString(patternExpression, "\n"))
| fieldsAdd label = if(stringLength(first_line) > 60, concat(substring(first_line, from: 0, to: 57), "..."), else: first_line)
| fieldsAdd sample_line = arrayFirst(splitString(arrayFirst(sampleMatches), "\n"))
| fieldsAdd sample_line = replaceString(replaceString(replaceString(sample_line, "\"", "'"), "\\", "/"), "`", "'")
| fieldsAdd sample = coalesce(if(stringLength(sample_line) > 100, concat(substring(sample_line, from: 0, to: 97), "..."), else: sample_line), label)
| summarize patterns = toDouble(count()), rows = collectArray(record(pid = pid, label = label, sample = sample, start = start, end = end, interval_s = interval_s, c = c, n = n, s = s))
```

The result is one record with `patterns` and `rows`. Call it `{{compact}}`.

### 4b: novelty analysis

Run the novelty analyzer `dt.statistics.NoveltyScoreAnalyzer` once for all patterns (in Dynatrace Assist this is the Changepoint
Agent). It is the same analysis the rest of the product uses to find spikes and changes. Its input is this time series
query on `{{compact}}`:

```dql-template
data json:"""{{compact}}"""
| expand rows
| fieldsAdd pid = rows[pid], timeframe = timeframe(toTimestamp(rows[start]), to: toTimestamp(rows[end])), interval = duration(toLong(rows[interval_s]), "s"), c = rows[c]
| fields pid, timeframe, interval, c
```

`{{series_query}}` is this query. Call the analyzer with:

```json
{
  "timeSeriesData": "{{series_query}}",
  "generalParameters": {
    "timeframe": {
      "startTime": "{{baseline_from}}",
      "endTime": "{{analysis_to}}"
    }
  },
  "analysisNoveltyType": [
    "CHANGE_IN_VALUES",
    "SPIKE",
    "TREND_IN_VALUES"
  ],
  "minNoveltyScore": 0.9,
  "detectionMode": "ALL",
  "significanceLevel": "HIGH",
  "filterSpikes": false
}
```

If you have no way to run the analyzer, skip 4b and write the single record with `pid = "none"` described below. You
then get the new and missing patterns only, without the changed ones. Do not paste the analyzer result anywhere. Read it entry by entry:
`dimensions` holds the pattern's `pid`, `novelties` lists what was found. For each pattern keep only the novelty
with the highest `noveltyScore` and write it down as one record:

`record(pid = "<pid>", novelty_type = "<noveltyType>", novelty_score = <noveltyScore>, novelty_description = "<noveltyDescription>", novelty_start = "<timeframe.startTime>", novelty_end = "<timeframe.endTime>")`

Separate the records with commas. A pattern without a novelty gets no record. Write the single record with
`pid = "none"` only when no pattern has a novelty at all. That list is `{{novelties}}` below. Write it straight
into the next query, without explaining or repeating it.

### 4c: classify

Paste the record of 4a, unchanged, in place of `{{compact}}`.

```dql-template
data json:"""{{compact}}"""
| fieldsAdd patterns = toLong(patterns), seen = arraySize(rows)
| expand rows
| fieldsAdd pid = rows[pid], label = rows[label], sample = rows[sample], counts = rows[c], interval = toLong(rows[interval_s]) * 1000000000, n = arraySize(rows[c])
| fieldsAdd copy_ok = n == toLong(rows[n]) and arraySum(counts) == rows[s], rows_ok = seen == patterns
| fieldsAdd first_ns = unixNanosFromTimestamp(toTimestamp(rows[start])), from_ns = unixNanosFromTimestamp(toTimestamp("{{analysis_from}}"))
| fieldsAdd split_raw = toLong(ceil((from_ns - first_ns) / interval - 0.5))
| fieldsAdd split = if(split_raw < 0, 0, else: if(split_raw > n, n, else: split_raw))
| fieldsAdd before = arraySlice(counts, from: 0, to: split), after = arraySlice(counts, from: split, to: n)
| fieldsAdd baseline_sample = arraySum(before), analysis_sample = arraySum(after)
| fieldsAdd active_before = arraySize(arrayRemoveNulls(iCollectArray(if(before[] > 0, 1))))
| fieldsAdd lifecycle = if(split >= 3 and baseline_sample == 0 and analysis_sample >= 5, "new", else: if(split >= 3 and analysis_sample == 0 and baseline_sample >= 5 and active_before >= 3, "missing"))
| lookup [data {{novelties}}], sourceField: pid, lookupField: pid, fields: {novelty_type, novelty_score, novelty_description, novelty_start, novelty_end}
| fieldsAdd w_start = unixNanosFromTimestamp(toTimestamp(novelty_start)), w_end = unixNanosFromTimestamp(toTimestamp(novelty_end))
| fieldsAdd i0 = toLong(floor((w_start - first_ns) / interval)), i1 = toLong(ceil((w_end - first_ns) / interval))
| fieldsAdd i0 = if(i0 < 0, 0, else: if(i0 > n, n, else: i0)), i1 = if(i1 < 0, 0, else: if(i1 > n, n, else: i1))
| fieldsAdd inside = arraySlice(counts, from: i0, to: i1), outside = arrayConcat(arraySlice(counts, from: 0, to: i0), arraySlice(counts, from: i1, to: n))
| fieldsAdd usual = if(arraySize(outside) >= 3, arrayMedian(outside), else: arrayMedian(counts))
| fieldsAdd usual1 = if(usual > 1, usual, else: 1)
| fieldsAdd words = lower(novelty_description)
| fieldsAdd up = contains(words, "up") or contains(words, "increas") or contains(words, "rise") or contains(words, "grow")
| fieldsAdd down = contains(words, "down") or contains(words, "decreas") or contains(words, "drop") or contains(words, "declin") or contains(words, "fall")
| fieldsAdd rose = arrayMax(inside) >= if(5 > 3 * usual1, 5, else: 3 * usual1)
| fieldsAdd fell = usual >= 5 and arrayMin(inside) * 3 <= usual
| fieldsAdd stands_out = if(up and not down, rose, else: if(down and not up, fell, else: rose or fell))
| fieldsAdd flagged = isNotNull(novelty_type) and w_end > from_ns and stands_out
| filter flagged or isNotNull(lifecycle) or not copy_ok
| fieldsAdd change = if(isNotNull(lifecycle), lifecycle, else: if(flagged, words, else: "copy_failed"))
| fieldsAdd lift_up = arrayMax(inside) / usual1, lift_down = usual / if(arrayMin(inside) > 1, arrayMin(inside), else: 1)
| fieldsAdd lift_novelty = if(up and not down, lift_up, else: if(down and not up, lift_down, else: if(lift_up > lift_down, lift_up, else: lift_down)))
| fieldsAdd lift_lifecycle = if(lifecycle == "new", arrayMax(after), else: arrayMedian(arrayRemoveNulls(iCollectArray(if(before[] > 0, before[])))))
| fieldsAdd significance_lift = if(flagged, lift_novelty, else: lift_lifecycle)
| fieldsAdd boost = if(lifecycle == "new", 1.5, else: if(lifecycle == "missing", 1.2, else: 1))
| fieldsAdd significance = boost * if(flagged, novelty_score, else: 1) * log10(1 + significance_lift)
| sort significance desc, pid asc
| fieldsAdd baseline = baseline_sample * {{sampling_ratio}}, analysis = analysis_sample * {{sampling_ratio}}
| fieldsAdd delta_pct = if(baseline_sample > 0, round((analysis_sample - baseline_sample) / baseline_sample * 100), else: null)
| fields pid, change, label, sample, baseline, analysis, delta_pct, copy_ok, rows_ok
```

- `{{analysis_from}}` is the start of the analysis window.
- `{{sampling_ratio}}` is `count_ratio` from step 2.

Look at `copy_ok` and `rows_ok` first. If any row has either one `false`, you copied `{{compact}}` wrongly: paste it again
from the result of 4a and run the query again. If it is still `false`, say that the copy failed and stop.

Every returned row is a finding: a pattern that is `new` or `missing` between the windows, or one the novelty
analyzer flagged inside the analysis window. The query applies these rules, so do not check them again.

The `change` of a row is `new`, `missing`, or the analyzer's description such as "upward spike". The rows are sorted
by significance. Keep the first 5 rows of `new`, of `missing` and of all other changes together. If there are no rows, say so and stop: no table, no
annotation.

### 4d: links

One query builds the Logs app link of every finding. It reads no logs. For each finding find the pattern in the
extractor output of step 3, the one whose `patternExpression` starts with the row's `label`, and write one record with
its `pid` and its full `patternExpression`, copied exactly, in three double quotes:

`record(pid = "<pid>", pattern = """<patternExpression>""")`

Separate the records with commas. That list is `{{findings}}`.

```dql-template
data {{findings}}
| fieldsAdd entity_filter = """{{entity_filter}}"""
| fieldsAdd unescaped = replaceString(pattern, "\\\"", "\"")
| fieldsAdd pid_ok = toString(hashCrc32(pattern)) == pid or toString(hashCrc32(unescaped)) == pid
| fieldsAdd pattern = unescaped
| fieldsAdd q = concat("fetch logs | filter matchesValue(status, \"ERROR\") | filter stringLength(content) <= 1500 | filter ", entity_filter, " | filter matchesPattern(content, \"", replaceString(replaceString(replaceString(replaceString(replaceString(pattern, "\\", "\\\\"), "\"", "\\\""), "\n", "\\n"), "\r", "\\r"), "\t", "\\t"), "\")")
| fieldsAdd payload = concat("{\"dt.query\":\"", replaceString(replaceString(replaceString(replaceString(replaceString(q, "\\", "\\\\"), "\"", "\\\""), "\n", "\\n"), "\r", "\\r"), "\t", "\\t"), "\",\"dt.timeframe\":{\"from\":\"{{baseline_from}}\",\"to\":\"{{analysis_to}}\"}}")
| fieldsAdd link = concat("{{environment_url}}", "/ui/intent/dynatrace.logs/view_query#", replaceString(encodeUrl(payload), "+", "%20"))
| fields pid, pid_ok, link
```

If a row has `pid_ok` `false`, you copied that pattern wrongly: copy it again and run the query again.

A pattern that contains a secret or personal data that stays the same in every line (a fixed token, key, e-mail address or user name), or that contains `"""`, gets no record in `{{findings}}` and no link: write the finding without a link and say that the link is left out. The link carries the whole pattern.

`{{environment_url}}` is the address of the Dynatrace environment you are connected to, for example
`https://abc12345.apps.dynatrace.com`, without a trailing slash. Take it from the session or from a tool that returns
it, and never guess it. If you do not know it, use an empty string, so the link has no host. The `link` of a row is
ready to use. Never build, shorten or re-encode a link yourself.

## Step 5: write the answer

Use the counts and links from the earlier steps as they are, without recounting or rounding. Show only the result described below: no working steps, queries, payloads or encoded text.

### Inside a Problem root cause analysis

When this is part of a Problem root cause analysis, the report that asked for it decides the headings, the columns and
where the findings go. Hand over only these two parts, and add no heading, summary line or interpretation of your own:

- the findings, each as an evidence item of its own, in the same list or table as the other evidence and numbered like
  it (for example `E-004`). Use the columns the report allows and put the counts of the analysis and baseline window
  together in the change column when the report limits the number of columns. Each item has the entity, the sample log
  (one line, shortened), the change and the Open in Logs link as its source;
- the line "Analysed <date> <from>-<to> UTC, compared with <from>-<to> UTC before it." with the estimates note below,
  when it applies.

Say each finding once and do not repeat it in other parts of the report. When there is nothing to report, add nothing
about log patterns to the report. Add these items only when you ran this analysis.

### Formatting

- **Sample log:** the `sample` of the row from 4c, as inline code. It is one real log line of that pattern, cut to
  100 characters, so the reader sees what the logs say without reading the pattern. Show the pattern itself nowhere.
  Write a `|` inside it as `\|`. Never use line breaks or `<br>` in a table cell.
- **Counts** are whole numbers. With a sampling ratio above 1 write them with a leading `~`.
- **Time windows:** write them as in a Problem timeline: the date once, then the times, for example
  "2026-10-06 13:19-13:25 UTC". Name only the times of the baseline window. If the windows cross midnight, write the date on both. Never show ISO timestamps with a `T` or `Z`.
- **Change:** `new`, `missing` or the signed `delta_pct` of 4c in words, for example "dropped by about two thirds, from 170 to 57".
- **Link:** the `link` of 4d for the same `pid`, always as `[Open in Logs](<link>)`. Never show the raw link.
- **Estimates note:** only when the sampling ratio is above 1, add to the "Analysed" line "Counts are estimates from sampled logs
  (ratio <ratio>)." With ratio 1 write nothing about the counts. If you kept only the largest 30 patterns, add "Analysed the 30 largest of <total> patterns."

### What never goes in the answer

- Log lines other than the one `sample` of each finding, and the patterns themselves.
- Secrets and personal data in the `sample`: replace credentials, tokens, connection strings and personal data, including user names, with `<redacted>` before you quote the line.
- Scores, such as the novelty score or the significance, and the name of the analyzer. The `change` column is all the reader sees of it.
- How the result was found: classifier, lifecycle, split, buckets, thresholds, sampling, `pid` and the names of the fields you worked with.
- Entity names or field values that you did not get from the queries.
