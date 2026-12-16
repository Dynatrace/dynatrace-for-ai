# Log pattern changes of a Problem

Finds the log patterns that are new, missing or changed (for example a spike) for the entity behind a log anomaly event,
compared with the period before. Each finding has the pattern, the change, the counts and a Logs app link. Run it once per Problem and entity.

This reference is only for the root cause analysis of a Problem and is read from `dt-obs-problems`.

## Before you start

1. **Find the log anomaly event.** It is a row of the events of the Problem (Events of the Problem in `SKILL.md`) with
   `is_log_anomaly` true. There are two kinds. Root cause analysis events have `event.provider` = `ROOT_CAUSE_ANALYSIS` and an
   `event.evidence_type` that contains `LOG`, for example `SERVICE_LOG_ERROR_SPIKE_EVIDENCE`. Metric events have a `dt.query` that
   reads `dt.log.status_per_entity_count`. If you have not fetched the events yet, run that query now. If it has no such row, there is no
   log anomaly event and this procedure ends. If the display ID matches two Problems, keep the events of the one the request is about
   (see Specific Problem Details in `SKILL.md`).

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
4. **Save calls.** Start independent calls in the same turn, and never repeat a lookup whose result you already have,
   for example the events of the Problem. Do this
   procedure before the optional checks of the report, and do those only with the calls that are left.

Once the event is known, a run makes 4 calls, 5 for a Kubernetes deployment, and nothing is queried per pattern.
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
of when it occurred) and `sampleMatches`. Step 4 cuts one sample log line out of `sampleMatches`. Do not copy it anywhere else. The
estimated count of a pattern is `numberOfMatches` times the sampling ratio.

Drop the patterns with fewer than 2 matches. If more than 30 are left, keep the 30 with the largest `numberOfMatches`,
and remember how many there were for the report. Call the list of the patterns you keep `output`.

Never edit a pattern: do not shorten it, do not leave out a field (`types` and `metadata` stay in) and do not retype a
value. Step 4 reads the pasted text as JSON, and a single missing or extra bracket makes the query fail.

## Step 4: find the changes and link

One query does all of it: it takes the `output` of step 3, compares the baseline with the analysis window for every pattern,
keeps the patterns that are new, missing or changed, and builds the Logs app link of each one. Paste the `output` in place of
`{{output}}`, unchanged, and run the query once. Run it right after the extractor, before you write anything else.
The query takes the text as it is and removes one closing bracket (`}]}}` becomes `}]}`) that is often added when the extractor output is copied.

```dql-template
data record(raw = """{{output}}""")
| fieldsAdd wrapped = concat("{\"x\":", replaceString(raw, "}]}}", "}]}"), "}")
| fieldsAdd parsed = parse(wrapped, "JSON:parsed")
| fields parsed
| fieldsAdd item = parsed[x]
| expand item
| fieldsAdd patternExpression = item[patternExpression], sampleMatches = item[sampleMatches], patternOccurrences = item[patternOccurrences]
| fieldsAdd occurrences = arrayFirst(patternOccurrences[records])
| fieldsAdd pid = toString(hashCrc32(patternExpression)), c = toDouble(occurrences[data][]), interval = toLong(occurrences[interval]), first_ns = unixNanosFromTimestamp(toTimestamp(occurrences[timeframe][start]))
| fieldsAdd n = arraySize(c), s = arraySum(c)
| filter s >= 5
| fieldsAdd first_line = arrayFirst(splitString(patternExpression, "\n"))
| fieldsAdd label = if(stringLength(first_line) > 60, concat(substring(first_line, from: 0, to: 57), "..."), else: first_line)
| fieldsAdd sample_line = arrayFirst(splitString(arrayFirst(sampleMatches), "\n"))
| fieldsAdd sample_line = replaceString(replaceString(replaceString(sample_line, "\"", "'"), "\\", "/"), "`", "'")
| fieldsAdd sample = coalesce(if(stringLength(sample_line) > 100, concat(substring(sample_line, from: 0, to: 97), "..."), else: sample_line), label)
| fieldsAdd from_ns = unixNanosFromTimestamp(toTimestamp("{{analysis_from}}"))
| fieldsAdd split_raw = toLong(ceil((from_ns - first_ns) / (interval * 1.0) - 0.5))
| fieldsAdd split = if(split_raw < 0, 0, else: if(split_raw > n, n, else: split_raw))
| fieldsAdd before = arraySlice(c, from: 0, to: split), after = arraySlice(c, from: split, to: n)
| fieldsAdd baseline_sample = arraySum(before), analysis_sample = arraySum(after)
| fieldsAdd active_before = arraySize(arrayRemoveNulls(iCollectArray(if(before[] > 0, 1))))
| fieldsAdd lifecycle = if(split >= 3 and baseline_sample == 0 and analysis_sample >= 5, "new", else: if(split >= 3 and analysis_sample == 0 and baseline_sample >= 5 and active_before >= 3, "missing"))
| fieldsAdd usual = arrayMedian(before)
| fieldsAdd usual1 = if(usual > 1, usual, else: 1)
| fieldsAdd rose = arrayMax(after) >= if(5 > 3 * usual1, 5, else: 3 * usual1)
| fieldsAdd fell = usual >= 5 and arrayMin(after) * 3 <= usual
| fieldsAdd change = if(isNotNull(lifecycle), lifecycle, else: if(rose, "spike", else: if(fell, "drop")))
| filter isNotNull(change)
| fieldsAdd lift = if(change == "new", arrayMax(after), else: if(change == "missing", usual, else: if(rose, arrayMax(after) / usual1, else: usual / if(arrayMin(after) > 1, arrayMin(after), else: 1))))
| fieldsAdd significance = if(change == "new", 1.5, else: if(change == "missing", 1.2, else: 1)) * log10(1 + lift)
| sort significance desc, pid asc
| limit 10
| fieldsAdd baseline = baseline_sample * {{sampling_ratio}}, analysis = analysis_sample * {{sampling_ratio}}
| fieldsAdd delta_pct = if(baseline_sample > 0, round((analysis_sample - baseline_sample) / baseline_sample * 100), else: null)
| fieldsAdd q = concat("fetch logs | filter matchesValue(status, \"ERROR\") | filter stringLength(content) <= 1500 | filter ", """{{entity_filter}}""", " | filter matchesPattern(content, \"", replaceString(replaceString(replaceString(replaceString(replaceString(patternExpression, "\\", "\\\\"), "\"", "\\\""), "\n", "\\n"), "\r", "\\r"), "\t", "\\t"), "\")")
| fieldsAdd payload = concat("{\"dt.query\":\"", replaceString(replaceString(replaceString(replaceString(replaceString(q, "\\", "\\\\"), "\"", "\\\""), "\n", "\\n"), "\r", "\\r"), "\t", "\\t"), "\",\"dt.timeframe\":{\"from\":\"{{baseline_from}}\",\"to\":\"{{analysis_to}}\"}}")
| fieldsAdd link = concat("{{environment_url}}", "/ui/intent/dynatrace.logs/view_query#", replaceString(encodeUrl(payload), "+", "%20"))
| fields pid, change, label, sample, baseline, analysis, delta_pct, link
```

- `{{analysis_from}}` is the start of the analysis window, `{{baseline_from}}` and `{{analysis_to}}` are the ends of the two windows.
- `{{sampling_ratio}}` is `count_ratio` from step 2.
- `{{entity_filter}}` is the filter of step 1.
- `{{environment_url}}` is the address of the Dynatrace environment you are connected to, for example
  `https://abc12345.apps.dynatrace.com`, without a trailing slash. Take it from the session or from a tool that returns
  it, and never guess it. If you do not know it, use an empty string, so the link has no host.

If the query fails with a JSON error, you pasted the `output` wrongly (shortened, retyped or with a changed character). Paste it again exactly as the extractor returned it, between the three
double quotes, and run the query again. Do not run the extractor again for this. If it fails a second time, say that the
comparison failed and stop.

Every returned row is a finding: a pattern that is `new` or `missing` between the windows, or that has a `spike` or a `drop`
inside the analysis window. The query applies these rules, so do not check them again. The rows are sorted by significance.
If there are no rows, say so and stop: no table, no annotation.

The `link` of a row is ready to use. Never build, shorten or re-encode a link yourself. A pattern that contains a secret or
personal data that stays the same in every line (a fixed token, key, e-mail address or user name), or that contains `"""`,
gets no link: write the finding without a link and say that the link is left out. The link carries the whole pattern.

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

- **Sample log:** the `sample` of the row from step 4, as inline code. It is one real log line of that pattern, cut to
  100 characters, so the reader sees what the logs say without reading the pattern. Show the pattern itself nowhere.
  Write a `|` inside it as `\|`. Never use line breaks or `<br>` in a table cell.
- **Counts** are whole numbers. With a sampling ratio above 1 write them with a leading `~`.
- **Time windows:** write them as in a Problem timeline: the date once, then the times, for example
  "2026-10-06 13:19-13:25 UTC". Name only the times of the baseline window. If the windows cross midnight, write the date on both. Never show ISO timestamps with a `T` or `Z`.
- **Change:** `new`, `missing`, `spike`, `drop` or the signed `delta_pct` of step 4 in words, for example "dropped by about two thirds, from 170 to 57".
- **Link:** the `link` of step 4 for the same `pid`, always as `[Open in Logs](<link>)`. Never show the raw link.
- **Estimates note:** only when the sampling ratio is above 1, add to the "Analysed" line "Counts are estimates from sampled logs
  (ratio <ratio>)." With ratio 1 write nothing about the counts. If you kept only the largest 30 patterns, add "Analysed the 30 largest of <total> patterns."

### What never goes in the answer

- Log lines other than the one `sample` of each finding, and the patterns themselves.
- Secrets and personal data in the `sample`: replace credentials, tokens, connection strings and personal data, including user names, with `<redacted>` before you quote the line.
- Scores, such as the novelty score or the significance, and the name of the analyzer. The `change` column is all the reader sees of it.
- How the result was found: classifier, lifecycle, split, buckets, thresholds, sampling, `pid` and the names of the fields you worked with.
- Entity names or field values that you did not get from the queries.
