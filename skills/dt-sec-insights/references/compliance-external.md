# External Compliance Queries — `security.events`

Compliance findings ingested from CSPM / VSPM and other external posture tools (`COMPLIANCE_FINDING` with the external
taxonomy: `compliance.standards` / `compliance.policy` / `compliance.control`). Split out of
[compliance.md](compliance.md), which owns Dynatrace SPM / KSPM (scope, routing, status semantics, the latest-scan
pipeline) and the best practices; load it for the status and field rules these queries rely on.

> **Runecast Analyzer is not an external provider here.** It normally arrives without `dt.openpipeline.source`, so it is native by
> decision ([compliance.md](compliance.md) reports it apart), and every query below, which filters on the external source values, does
> not return it. The Runecast notes in this file apply only to a tenant whose Runecast rows do carry one of those source values: they then
> come through these queries, and the field notes (standard in `compliance.standard.short_name`, severity in `compliance.rule.severity.level`,
> no risk score, a new `finding.id` per scan) describe those rows.

## External Compliance Queries (CSPM / VSPM / external posture tools)

```dql
fetch security.events, from:now()-24h
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| fieldsAdd statusNormalized = coalesce(compliance.result.status.level, compliance.status)
| filterOut statusNormalized == "NOT_RELEVANT"
| summarize findings=count(), by:{event.provider, product.name, dt.security.risk.level, statusNormalized}
| sort findings desc
```

When users ask for "violations", "failed controls", or "misconfigurations",
filter to `statusNormalized == "FAILED"` only if that field is present. Some
external providers send findings without a pass/fail status; for those, treat
each row as a provider-reported finding, count it separately from the confirmed
failures and group by `finding.title` / `finding.type` (the fallback variant below does this).

### External compliance taxonomy fields

External `COMPLIANCE_FINDING` rows carry their own taxonomy namespace (distinct from KSPM's
`compliance.rule.*` / `compliance.standard.*`):

| Field | Shape | Example | Notes |
|---|---|---|---|
| `compliance.standards` | **array of string** | `["standards/cis-aws-foundations-benchmark/v/5.0.0"]`, `["Azure CSPM"]` | The standards/benchmarks a finding maps to. `expand` it for per-standard rollups. |
| `compliance.control` | string | `"S3.8"` | Provider control identifier. |
| `compliance.policy` | string | _(provider policy name)_ | Present on some providers, absent on others. |
| `compliance.status` | string | `"PASSED"` / `"FAILED"` | Top-level status; external rows usually leave `compliance.result.status.level` null. |
| `compliance.requirements` | array **or** `""` | `["CIS AWS Foundations Benchmark v5.0.0/2.1.4.2"]` | Type-inconsistent across providers — surface only, don't build filters/grouping on it. |

**External compliance by standard/framework** (expand the `compliance.standards` array):

```dql
fetch security.events, from:now()-24h
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| fieldsAdd statusNormalized = coalesce(compliance.result.status.level, compliance.status)
| filterOut statusNormalized == "NOT_RELEVANT"
| fieldsAdd standardList = coalesce(compliance.standards, array(compliance.standard.short_name)),
            riskLevel = coalesce(dt.security.risk.level, compliance.rule.severity.level)
| expand compliance.standard = standardList
| filter isNotNull(compliance.standard)
| summarize {
    Findings=count(),
    Failed=countIf(statusNormalized == "FAILED"),
    Critical=countIf(riskLevel == "CRITICAL" AND statusNormalized == "FAILED"),
    High=countIf(riskLevel == "HIGH" AND statusNormalized == "FAILED"),
    SampleTitles=collectDistinct(coalesce(finding.title, compliance.rule.title), maxLength: 10),
    AffectedObjects=countDistinctExact(object.id)
  }, by:{event.provider, product.name, compliance.standard}
| sort Critical desc, High desc, Failed desc, Findings desc
```

> **The standard lives in different fields per provider.** Defender-style CSPM fills the
> `compliance.standards` array; Runecast fills only `compliance.standard.short_name` (plus
> `compliance.rule.id` / `.title` / `.severity.level`) and leaves `compliance.standards`,
> `dt.security.risk.level`, `compliance.control` and `compliance.policy` null. The `coalesce` above
> covers both; filtering on `compliance.standards` alone silently drops Runecast. Providers with
> neither field (e.g. AWS Security Hub "Coverage" findings) would be dropped by `isNotNull(compliance.standard)`;
> use the fallback variant below.

**Discovery — which standard field does each external provider populate?** Run this first when the by-standard
result lacks a provider you expect, or when the provider set is unknown. One row per provider shows how many
`COMPLIANCE_FINDING` rows carry `compliance.standards`, `compliance.standard.short_name`, or neither:

```dql
fetch security.events, from:now()-24h
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| summarize {
    Findings=count(),
    withStandards=countIf(isNotNull(compliance.standards)),
    withShortName=countIf(isNotNull(compliance.standard.short_name)),
    withNeither=countIf(isNull(compliance.standards) and isNull(compliance.standard.short_name))
  }, by:{event.provider, product.vendor, product.name}
| sort Findings desc
```

> **Reading the result.** A provider with `withStandards` or `withShortName` > 0 is covered by the by-standard
> query (its `coalesce` handles both). A provider whose rows are all `withNeither` is dropped by
> `isNotNull(compliance.standard)`: report it with the fallback variant below (group by `finding.type` /
> `finding.title`, no standard column) and state in the answer which providers were grouped that way.
> `event.provider` can be null (a Runecast row with an external source), so identify providers by `product.name` as well.

**Fallback variant — providers with neither `compliance.standards` nor `compliance.standard.short_name`.**
Run it in addition to the by-standard query only when a provider is missing from that result. It groups by
`finding.type` and lists `coalesce(finding.title, compliance.rule.title)` as the sample titles, with the same
`riskLevel` coalesce (no `compliance.standard` column exists for these rows). Rows whose status is `FAILED` are
confirmed failures (`Failed`); rows with no pass/fail status are kept as provider-reported findings (`ProviderReported`)
and counted separately (`Critical` and `High` count confirmed failures only), and rows with another status (for example `PASSED`) are left out. Report the two counts side
by side and never add `ProviderReported` to the confirmed failures:

```dql
fetch security.events, from:now()-24h
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| filter isNull(compliance.standards) and isNull(compliance.standard.short_name)
| fieldsAdd statusNormalized = coalesce(compliance.result.status.level, compliance.status),
            riskLevel = coalesce(dt.security.risk.level, compliance.rule.severity.level),
            findingTitle = coalesce(finding.title, compliance.rule.title)
| filter statusNormalized == "FAILED" or isNull(statusNormalized)
| summarize {
    Failed=countIf(statusNormalized == "FAILED"),
    ProviderReported=countIf(isNull(statusNormalized)),
    Critical=countIf(riskLevel == "CRITICAL" AND statusNormalized == "FAILED"),
    High=countIf(riskLevel == "HIGH" AND statusNormalized == "FAILED"),
    SampleTitles=collectDistinct(findingTitle, maxLength: 5),
    AffectedObjects=countDistinctExact(object.id)
  }, by:{event.provider, product.name, finding.type}
| sort Critical desc, High desc, Failed desc, ProviderReported desc
```

**Top failing controls** — variant: after `filter isNotNull(compliance.standard)` in the by-standard query, keep only
FAILED rows and group by one coalesced control key. `compliance.control` (Defender-style), `compliance.rule.id`
(Runecast) and `compliance.policy` are populated per provider, and Runecast has no `dt.security.risk.score`, so the
sort falls back to `AffectedObjects` (`coalesce(maxScore, 0)` keeps null-score rows from sorting first). The final `limit 10`
ranks scored providers ahead of Runecast, so for an all-provider answer rank per provider
(`filter product.name == "<product>"`) instead of relying on one global limit:

```dql-snippet
// …after `filter isNotNull(compliance.standard)` in the by-standard query, replace summarize + sort with:
| filter statusNormalized == "FAILED"
| fieldsAdd control = coalesce(compliance.control, compliance.rule.id, compliance.policy)
| summarize {
    Findings=count(),
    SampleTitles=collectDistinct(coalesce(finding.title, compliance.rule.title), maxLength: 5),
    maxScore=takeMax(dt.security.risk.score),
    AffectedObjects=countDistinctExact(object.id)
  }, by:{event.provider, product.name, compliance.standard, riskLevel, control}
| sort coalesce(maxScore, 0) desc, AffectedObjects desc
| limit 10
```

**Critical/high external compliance findings newly reported in the last 7d (not in the prior 7d):** newness comes from the two
fetch windows and the anti-join, per [common-patterns.md § 18](common-patterns.md#18-lifecycle--what-counts-as-new--resolved-per-event-family),
not from `finding.time.created`: a month-old provider finding first ingested this week is newly reported to Dynatrace, and
the prior-period slice must hold every row reported in its window, whatever its created time.

```dql
// This-period findings
fetch security.events, from:-7d, to:now()
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| fieldsAdd standardList = coalesce(compliance.standards, array(compliance.standard.short_name)),
            findingKey = coalesce(compliance.rule.id, finding.id),
            riskLevel = coalesce(dt.security.risk.level, compliance.rule.severity.level)
// Dedup per finding BEFORE expanding standards (newest row wins) so every mapped standard survives
| dedup {object.id, findingKey}, sort:{timestamp desc}
// Severity after the dedup: a finding whose newest row was downgraded is judged by that row, not by an older CRITICAL one
| filter in(riskLevel, array("CRITICAL", "HIGH"))
// Anti-join the prior period at finding level: keep only findings absent a week ago
| join kind:leftOuter, on:{object.id, findingKey}, [
    fetch security.events, from:-14d, to:-7d
    | filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
    | filter event.type == "COMPLIANCE_FINDING"
    | fieldsAdd findingKey = coalesce(compliance.rule.id, finding.id)
    | dedup {object.id, findingKey}
    | fields object.id, findingKey
  ]
| filter isNull(right.findingKey)
| expand compliance.standard = standardList
| filter isNotNull(compliance.standard)
| fieldsAdd control = coalesce(compliance.control, compliance.rule.id, compliance.policy)
| summarize {
    Findings=count(),
    SampleTitles=collectDistinct(coalesce(finding.title, compliance.rule.title), maxLength: 5),
    maxScore=takeMax(dt.security.risk.score),
    AffectedObjects=countDistinctExact(object.id)
  }, by:{event.provider, product.name, compliance.standard, riskLevel, control}
| sort coalesce(maxScore, 0) desc, AffectedObjects desc, compliance.standard asc, control asc
```

> **Severity filter is applied to the current period only, after the latest-row dedup and before the join.** Filtering first would keep an older
> CRITICAL row of a finding whose newest row is MEDIUM and report it as critical. It is canonical for the
> "critical and high" question; for every severity, delete the `| filter in(riskLevel, array("CRITICAL", "HIGH"))` line. The prior-period side
> stays unfiltered on severity so a finding that merely escalated from MEDIUM to HIGH is not reported as new.
> `riskLevel` coalesces `compliance.rule.severity.level` so rows with a null `dt.security.risk.level` (a Runecast row with an external
> source) are kept. A provider without `dt.security.risk.score` sorts after every scored row through `coalesce(maxScore, 0)`. Do **not**
> append a global `limit` to this result; cap per provider instead (rerun with `filter product.name == "<product>"`), otherwise the null-score provider is cut off.

> **Dedup and anti-join are per finding; standards expand last.** `dedup {object.id, findingKey}` after
> `expand compliance.standard` kept one arbitrary standard row per finding, so a finding mapped to several
> standards was counted under only one of them. Deduping first (newest row wins via `sort:{timestamp desc}`),
> anti-joining on `{object.id, findingKey}`, then expanding gives each new finding one row per mapped standard
> and makes per-standard counts deterministic. A finding is "new" or not as a whole; a standard added to an
> existing finding does not make it new.

> **Anti-join key is `compliance.rule.id`, falling back to `finding.id`.** Runecast mints a new
> `finding.id` on every scan, so a `finding.id` join would call every finding "new"; Defender-style
> CSPM has no `compliance.rule.id` but a stable `finding.id`. The coalesced `findingKey` handles both.

### Scoping external compliance to a provider

External compliance findings come from CSPM/VSPM and other ingested posture tools, each with
its own provider string and standard coverage. To scope to one, use the shared provider pattern
in [all-security-events.md § Scoping to a Specific Provider](all-security-events.md#scoping-to-a-specific-provider-any-finding-type);
discover the active providers first (`summarize by {event.provider, product.vendor, product.name}`).
External standard names populate `compliance.standards` (array) or, for Runecast, `compliance.standard.short_name`; coalesce both (see § External compliance by standard).

### Field caveat — KSPM `compliance.rule.*` vs. external taxonomy

Most external rows (Defender-style CSPM) do **not** populate the KSPM rule/standard fields (`compliance.rule.id`,
`compliance.rule.title`, `compliance.rule.severity.level`, `compliance.standard.short_name` / `.name`) — they are
null; Runecast is the exception and fills them. Group, filter and sort by the external taxonomy documented above:
`compliance.standards` (expand the array; coalesce with `compliance.standard.short_name`), `compliance.policy`,
`compliance.control`, with `finding.title` / `finding.type` for display. For status, coalesce both fields:
`coalesce(compliance.result.status.level, compliance.status)`. The KSPM patterns (Steps 1 + 2) are
**incompatible** with external findings: they require `compliance.rule.*` and the inner join to
`COMPLIANCE_SCAN_COMPLETED`, which only DT KSPM emits.

For a cross-provider compliance view (DT KSPM + external aggregated by
`dt.security.risk.level`), see [all-security-events.md](all-security-events.md).

### Report rows: external compliance

Building blocks for a report: one row per failing external compliance finding in the common row shape of
[SKILL.md § Report rows](../SKILL.md#report-rows-building-blocks-for-reports) (`Origin`, `Provider`, `Risk`, `Item`, `Title`,
`finding.id`, `EventId`, `EventTs`, `EntityKey`, `EntityName`, `EntityType`); `Provider` is `event.provider`, `Item` and `Title` are the
`finding.title`, `Risk` is `coalesce(dt.security.risk.level, compliance.rule.severity.level)`. A finding counts as failing
only when its status is `FAILED` (a confirmed failure). Findings with no status are provider-reported and kept apart in their own variant below; other statuses
(`PASSED`, `NOT_RELEVANT`, `MANUAL`) are left out of both. Substitute `<risk-levels>` and `<period>`; change
nothing else. The variants deduplicate all rows of a finding in the window first (newest row wins) and only then apply the risk and status filters (and the created-time filter of the New variant), so a finding whose newest row is `PASSED` is not reported through an older `FAILED` row. Compose each with the [ranked summary tail](common-patterns.md#ranked-summary-tail) as its own query (one per origin; the native rows of
[compliance.md](compliance.md#report-rows-native-compliance) are another query, no `append`).

**New in `<period>`**: failing findings whose `finding.time.created` lies within `<period>` (the created-time reading; for "not
in the previous period" use the newness anti-join above).

```dql-template
fetch security.events, from:now()-<period>
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| dedup {finding.id}, sort:{timestamp desc}
| fieldsAdd Risk = coalesce(dt.security.risk.level, compliance.rule.severity.level), statusNormalized = coalesce(compliance.result.status.level, compliance.status)
| filter in(Risk, {<risk-levels>})
| filter statusNormalized == "FAILED"
| filter toTimestamp(finding.time.created) > now() - <period>
| fieldsAdd Origin = "external", Provider = event.provider, Item = finding.title, Title = finding.title, EntityKey = toString(coalesce(dt.smartscape_source.id, object.id)), EntityLinkable = isNotNull(dt.smartscape_source.id), EntityName = coalesce(object.name, object.id), EntityType = coalesce(dt.smartscape_source.type, object.type)
| fields Origin, Provider, Risk, Item, Title, finding.id, EventId = event.id, EventTs = unixMillisFromTimestamp(timestamp), EntityKey, EntityLinkable, EntityName, EntityType
```

**Current**: failing findings reported within `<period>`, deduplicated by `finding.id` before the filters.

```dql-template
fetch security.events, from:now()-<period>
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| dedup {finding.id}, sort:{timestamp desc}
| fieldsAdd Risk = coalesce(dt.security.risk.level, compliance.rule.severity.level), statusNormalized = coalesce(compliance.result.status.level, compliance.status)
| filter in(Risk, {<risk-levels>})
| filter statusNormalized == "FAILED"
| fieldsAdd Origin = "external", Provider = event.provider, Item = finding.title, Title = finding.title, EntityKey = toString(coalesce(dt.smartscape_source.id, object.id)), EntityLinkable = isNotNull(dt.smartscape_source.id), EntityName = coalesce(object.name, object.id), EntityType = coalesce(dt.smartscape_source.type, object.type)
| fields Origin, Provider, Risk, Item, Title, finding.id, EventId = event.id, EventTs = unixMillisFromTimestamp(timestamp), EntityKey, EntityLinkable, EntityName, EntityType
```

**Provider-reported (no status)**: findings the provider reports without a pass/fail status, deduplicated by `finding.id` before the
filters. Own query, composed with the ranked tail like the others; its counts are never added to the confirmed failures of the
variants above, and a report states them as provider-reported, not failed. For the created-time reading of "new", add
`| filter toTimestamp(finding.time.created) > now() - <period>` after the status filter, as in the New variant.

```dql-template
fetch security.events, from:now()-<period>
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "COMPLIANCE_FINDING"
| dedup {finding.id}, sort:{timestamp desc}
| fieldsAdd Risk = coalesce(dt.security.risk.level, compliance.rule.severity.level), statusNormalized = coalesce(compliance.result.status.level, compliance.status)
| filter in(Risk, {<risk-levels>})
| filter isNull(statusNormalized)
| fieldsAdd Origin = "external", Provider = event.provider, Item = finding.title, Title = finding.title, EntityKey = toString(coalesce(dt.smartscape_source.id, object.id)), EntityLinkable = isNotNull(dt.smartscape_source.id), EntityName = coalesce(object.name, object.id), EntityType = coalesce(dt.smartscape_source.type, object.type)
| fields Origin, Provider, Risk, Item, Title, finding.id, EventId = event.id, EventTs = unixMillisFromTimestamp(timestamp), EntityKey, EntityLinkable, EntityName, EntityType
```
