# Hunt Security Events (Detections + Vulnerabilities)

Leg 3 of the hunt: correlate IoCs through `security.events` — attacker IPs /
domains / URLs against **detections** (`DETECTION_FINDING`, `actor.*`), and CVEs
against **vulnerabilities** (Runtime Vulnerability Analytics state reports). This
is the only surface where RAP and external security tools record attacker IPs,
and the only surface that maps CVEs to affected entities.
IoCs come either from a literal list (the rollups below, after `ioc-intake.md`) or from
ingested `THREAT_REPORT` events (§ Report-driven correlation, join form).

## Contents

- [Ownership boundary — read first](#ownership-boundary--read-first)
- [Summarize-first (hunt output contract)](#summarize-first-hunt-output-contract)
- [Family-split collectors (mandatory)](#family-split-collectors-mandatory)
- [Detection hunt rollup (IPs / domains / URLs)](#detection-hunt-rollup-ips--domains--urls)
  - [Domain / URL variant](#domain--url-variant)
  - [MITRE technique variant](#mitre-technique-variant)
- [Vulnerability hunt rollup (CVEs)](#vulnerability-hunt-rollup-cves)
- [External scanner findings (same CVEs)](#external-scanner-findings-same-cves)
- [Vulnerability feed context (same CVEs)](#vulnerability-feed-context-same-cves)
- [Report-driven correlation (join form)](#report-driven-correlation-join-form)
  - [Report CVEs → vulnerabilities](#report-cves--vulnerabilities)
  - [Report IPs → detections](#report-ips--detections)
  - [Report MITRE techniques → detections](#report-mitre-techniques--detections)
- [Correlation join keys (feed scoring + contextualization)](#correlation-join-keys-feed-scoring--contextualization)
- [Drill-down (full records)](#drill-down-full-records)
- [Default Timeframe and Widening](#default-timeframe-and-widening)
- [Field-name notes](#field-name-notes)

## Ownership boundary — read first

`security.events` field semantics, the data model, event families, provider
scoping, and the **generic** summarization idioms are owned by **dt-sec-insights**
(one home per pattern). This file does **not** re-teach them. Load
`dt-sec-insights` and reference:

- `references/data-model.md` — event families, entity namespaces, RVA vs
  `*_FINDING` field split.
- `references/detections.md` — detection retrieval, provider routing, and the MITRE
  technique filter. It does **not** own the IoC-list filters (IP, domain/URL): those live
  in this file (§ Detection hunt rollup and § Drill-down).
- `references/vulnerabilities-dynatrace.md` — RVA snapshot pipeline, CVE filtering,
  and the full-record listing (drill-down).
- `references/vulnerability-feed.md` — the Dynatrace Library Vulnerability Feed (a lookup table): field model,
  KEV flag, freshness and the `UNKNOWN_TABULAR_FILE` rule. The hunt's feed lookup is § Vulnerability feed context
  (same CVEs) below.
- `references/common-patterns.md` **§15 Default Summarization Recipe** and
  **§17 entity-identifier preservation** — the generic summarize guidance this
  file specializes for the hunt.

**What lives here (and only here):** the hunt-specific, IoC-scoped
**summarize-first rollups** tuned for exposure scoring and cross-evidence
correlation — the IoC-list filter clauses (IP, domain/URL), the family-split collector
sets, correlation join keys, and the IoC-scoped drill-down listings. This is the narrow
carve-out to `SKILL.md` Best Practice #10. Behavior-based (non-IoC) detection
investigation lives in `detection-investigation.md`.

## Summarize-first (hunt output contract)

Return an aggregated rollup — **one row per affected entity** — collecting entity
identifiers, matched observables/CVEs, counts, and first/last-seen timestamps. Do
**not** return raw per-finding rows by default. Fetch full records only via the
drill-down (see below) when a single finding's raw context is needed.
Summarize-first ≠ truncation: the rollup keeps every affected entity and matched
IoC, so the exposure report stays complete. If a rollup returns exactly its `limit`, treat it
as possibly truncated: re-run with a higher limit (or split the IoC chunk) before reporting
the leg as complete, and state the truncation otherwise.

## Family-split collectors (mandatory)

Entity namespaces differ by event family — never apply one collector list to both:

| Family | Event | Entity namespaces (populate) | Null here |
|---|---|---|---|
| Cross-provider finding | `DETECTION_FINDING` | `object.*`, `dt.smartscape_source.id`, `dt.process_group.id`, `dt.smartscape.*`, `k8s.*`, `aws.resource.id` / `azure.resource.id` | `affected_entity.*`, `related_entities.*` |
| RVA state report | `VULNERABILITY_STATE_REPORT_EVENT` | `affected_entity.*`, `related_entities.*.ids`, `affected_entity.reachable_data_assets.ids` | generic `k8s.*` / `dt.smartscape*` |

## Detection hunt rollup (IPs / domains / URLs)

The IoC-filter clauses are owned by this file:
- IPs → `isNotNull(actor.ips)` + `in(iCollectArray(ip(actor.ips[])), array(toIp("<ip1>"), toIp("<ip2>")))` — `actor.ips` is an array (string or ip elements, tenant-dependent); `actor.ips[]` iterates elements, `ip()` types each, `iCollectArray` reassembles, `in(array,array)` checks intersection without an expand step.
- Domains/URLs → `contains(url.full|url.domain|server.address, …, caseSensitive:false)` / `contains(url.full|url.path, …)`
  clauses (never `lower()` on the field) (see § Domain / URL variant below).

Default window: `from:now()-2h`. On zero rows, re-run automatically at `from:now()-24h` (no approval needed) and report both windows. Detections are low-volume, so a wider window (for example 7d) or one tied to the hunt (the report date, an event anchor) is fine without approval; state the window used.

**Placeholders** (substitute before running; the template is executable afterwards):

- `<ip1>`, `<ip2>`: normalized public IPs from `ioc-intake.md`, for example `192.0.2.11`. Each IP is one
  `toIp("<ipN>")` element in the single `in(...)` clause, so the filter does not grow per IP; for very
  large lists split into chunks and merge by `object.id`.
- Window: `from:now()-2h` is the detection default; on zero rows re-run at `from:now()-24h` (see Default
  Timeframe and Widening), or use the anchored window from `timeframe-gating.md`.

```dql-template
fetch security.events, from:now()-2h
| filter event.type == "DETECTION_FINDING"
| filter isNotNull(actor.ips)
| filter in(iCollectArray(ip(actor.ips[])), array(toIp("<ip1>"), toIp("<ip2>")))
| summarize by:{object.id, object.name, davis_risk=dt.security.risk.level},
  {
    detectionsNum = countDistinctExact(finding.id),
    FindingId     = takeAny(finding.id),
    minTime       = takeMin(finding.time.created),
    maxTime       = takeMax(finding.time.created),
    detections    = collectDistinct(finding.title, maxLength:100),
    providers     = collectDistinct(event.provider, maxLength:20),
    attack_types  = collectDistinct(finding.type, maxLength:20),
    risk_score    = toDouble(takeMax(dt.security.risk.score)),
    actor_ips     = arrayRemoveNulls(collectDistinct(actor.ips, expand:true, maxLength:100)),
    actor_fqdns   = arrayRemoveNulls(collectDistinct(actor.fqdns, expand:true, maxLength:100)),
    process_groups     = collectDistinct(dt.process_group.id, maxLength:100),
    smartscape_sources = collectDistinct(dt.smartscape_source.id, maxLength:100),
    smartscape_hosts   = collectDistinct(dt.smartscape.host, maxLength:100),
    k8s_namespaces     = collectDistinct(k8s.namespace.name, maxLength:100),
    k8s_workloads      = collectDistinct(k8s.workload.name, maxLength:100),
    k8s_pods           = collectDistinct(k8s.pod.name, maxLength:100),
    aws_resource_ids   = collectDistinct(aws.resource.id, maxLength:100),
    azure_resource_ids = collectDistinct(azure.resource.id, maxLength:100)
  }
| sort detectionsNum desc
| limit 200
```

### Domain / URL variant

Use this template for Domain and URL IoCs. It is the same rollup with a domain/URL filter and a
`Matched observables` attribution so the exposure report can say which IoC matched. Fill
`Domains` and `URLs`; omit the class with no values (and its `matched*` line, using
`Matched observables = matchedDomains` or `= matchedURLs` directly when only one class
remains). `host.fqdn` is the affected host's own FQDN, not an attacker observable, so it is
not part of the hunt filter. Domains are matched case-insensitively and as substrings of
`url.full`; URL/path IoCs are matched as-is.

Not every provider populates every URL field, so the filter is a broad OR across the fields that may
carry the evidence:

| Field | Notes |
|---|---|
| `url.full` | Full URL; provider-dependent. RAP findings never carry it |
| `url.path` | HTTP path of the request; provider-dependent. RAP findings never carry it — RAP's `entry_point.url.path` is the victim endpoint the attacker hit, not an attacker indicator, so it is deliberately not matched in IoC hunts |
| `url.domain` | Domain component of the URL; provider-dependent |
| `server.address` | Target server domain/hostname; provider-dependent |

For external providers, headers such as `http.request.header.Host` may exist only in `dt.raw_data` — if the
fields above are null, `parse dt.raw_data, "JSON:raw"`.

**Safety:** DQL-escape IoC values before inserting them into string literals (`\` → `\\`, `"` → `\"`); see
`ioc-intake.md` § URL Cleaning step 7.

**Casing:** domains are case-insensitive — `contains(..., caseSensitive:false)` ignores case, so apply no
`lower()` to the fields (it would defeat the index). URL/path IoCs are matched as-is (paths can be case-sensitive).

**Placeholders** (substitute before running; the template is executable afterwards):

- `<domain1>`, `<domain2>`: normalized lowercase domains and hostnames from `ioc-intake.md`, for
  example `example.test`. One element each in `Domains`; matched case-insensitively against `url.full`,
  `url.domain`, and `server.address`.
- `<url1>`: cleaned, DQL-escaped URL or path from `ioc-intake.md`, for example `/admin/login.php`. One
  element in `URLs` per URL; matched against `url.full` and `url.path`.
- Window: as in the IP template above (`from:now()-2h`, then `now()-24h` on zero rows).
- Omit a class with no values together with its array and its `matched*` line, as described above.

```dql-template
fetch security.events, from:now()-2h
| filter event.type == "DETECTION_FINDING"
| fieldsAdd Domains = array("<domain1>", "<domain2>"),
            URLs    = array("<url1>")
| fieldsAdd matchedDomains = arrayRemoveNulls(iCollectArray(
    if(contains(url.full, Domains[], caseSensitive:false)
       OR contains(url.domain, Domains[], caseSensitive:false)
       OR contains(server.address, Domains[], caseSensitive:false),
       Domains[]
    )))
| fieldsAdd matchedURLs = arrayRemoveNulls(iCollectArray(
    if(contains(url.full, URLs[]) OR contains(url.path, URLs[]),
       URLs[]
    )))
| fieldsAdd `Matched observables` = arrayConcat(matchedDomains, matchedURLs)
| filter isNotNull(`Matched observables`[0])
| summarize by:{object.id, object.name, davis_risk=dt.security.risk.level},
  {
    detectionsNum = countDistinctExact(finding.id),
    FindingId     = takeAny(finding.id),
    minTime       = takeMin(finding.time.created),
    maxTime       = takeMax(finding.time.created),
    matched_observables = arrayRemoveNulls(collectDistinct(`Matched observables`, expand:true, maxLength:100)),
    detections    = collectDistinct(finding.title, maxLength:100),
    providers     = collectDistinct(event.provider, maxLength:20),
    attack_types  = collectDistinct(finding.type, maxLength:20),
    risk_score    = toDouble(takeMax(dt.security.risk.score)),
    actor_ips     = arrayRemoveNulls(collectDistinct(actor.ips, expand:true, maxLength:100)),
    actor_fqdns   = arrayRemoveNulls(collectDistinct(actor.fqdns, expand:true, maxLength:100)),
    process_groups     = collectDistinct(dt.process_group.id, maxLength:100),
    smartscape_sources = collectDistinct(dt.smartscape_source.id, maxLength:100),
    smartscape_hosts   = collectDistinct(dt.smartscape.host, maxLength:100),
    k8s_namespaces     = collectDistinct(k8s.namespace.name, maxLength:100),
    k8s_workloads      = collectDistinct(k8s.workload.name, maxLength:100),
    k8s_pods           = collectDistinct(k8s.pod.name, maxLength:100),
    aws_resource_ids   = collectDistinct(aws.resource.id, maxLength:100),
    azure_resource_ids = collectDistinct(azure.resource.id, maxLength:100)
  }
| sort detectionsNum desc
| limit 200
```

When both IP and domain/URL IoCs are retained, run the IP template and this template as two
queries and merge by `object.id` outside DQL; do not OR the filters into one query.

### MITRE technique variant

For user-supplied techniques (a report's TTPs, or a pasted list), hunt every detection that carries
MITRE tags, from any provider. Dynatrace Automated Detections rules fill `threat.attack.*` when a rule is
tagged, and so do ingested detections: CrowdStrike carried technique IDs on every detection on three
tenants (wis70100 18 of 18 in 24 h, demo-live 168 of 168 in 7 d, uan 126 of 126 in 7 d), and `Agentic SIEM
report rules` on uan. Other providers leave them null (RAP, GuardDuty, Defender for Cloud, Sentinel). Do not
filter on `event.provider`: the provider restriction that this template once had returned zero rows where a
CrowdStrike detection matched, and dropping it costs no extra bytes (37.1 MB either way, wis70100, 24 h).
`providers` in the rollup says who detected each technique. Sub-technique IDs (`T1059.001`) live in their
own array: `threat.attack.technique.ids` never matches them, so the filter checks both arrays with the same
ID list.

**Placeholders** (substitute before running; the template is executable afterwards):

- `<tech1>`, `<tech2>`: technique and sub-technique IDs from `ioc-intake.md`, upper case, exactly as
  given (`T1190`, `T1059.001`). Put every ID, parent or sub-technique, in the one `array(...)`; each
  array is matched against both fields. A parent ID does not match its sub-techniques: to hunt a
  parent plus all its sub-techniques, use the `startsWith` filter in `dt-sec-insights` `detections.md`
  (§ Filter detections by technique) in place of the `in(...)` line.
- Window: `from:now()-2h` is the detection default; on zero rows re-run at `from:now()-24h` (same rule
  as the rollup above) and report both windows.

```dql-template
fetch security.events, from:now()-2h
| filter event.type == "DETECTION_FINDING"
| filter in(threat.attack.technique.ids, array("<tech1>", "<tech2>"))
      OR in(threat.attack.subtechnique.ids, array("<tech1>", "<tech2>"))
| summarize by:{object.id, object.name, davis_risk=dt.security.risk.level},
  {
    detectionsNum = countDistinctExact(finding.id),
    FindingId     = takeAny(finding.id),
    minTime       = takeMin(finding.time.created),
    maxTime       = takeMax(finding.time.created),
    detections    = collectDistinct(finding.title, maxLength:100),
    providers     = collectDistinct(event.provider, maxLength:20),
    attack_types  = collectDistinct(finding.type, maxLength:20),
    risk_score    = toDouble(takeMax(dt.security.risk.score)),
    techniques    = arrayRemoveNulls(collectDistinct(threat.attack.technique.ids, expand:true, maxLength:100)),
    subtechniques = arrayRemoveNulls(collectDistinct(threat.attack.subtechnique.ids, expand:true, maxLength:100)),
    process_groups     = collectDistinct(dt.process_group.id, maxLength:100),
    smartscape_sources = collectDistinct(dt.smartscape_source.id, maxLength:100)
  }
| sort detectionsNum desc
| limit 200
```

A zero result can mean the tenant has no MITRE-tagged detections (no tagged Automated Detections rule and no
external provider that ships ATT&CK) rather than no activity: say so, and point to the untagged-rules audit in
`dt-sec-insights` `detections.md`.

## Vulnerability hunt rollup (CVEs)

CVE filtering and the RVA snapshot pipeline (Dynatrace-generated scope `(dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))`,
three-event-type union, `event.level == "ENTITY"`, per-`{vulnerability.display_id,
affected_entity.id}` dedup, `OPEN` resolution) are owned by `dt-sec-insights`
`vulnerabilities-dynatrace.md`. The hunt adds the CVE-list scope
`in(vulnerability.references.cve, array("<cve1>", "<cve2>"))` and the
`affected_entity`-keyed rollup.

**Two sources, always both.** A CVE hunt queries Dynatrace RVA (this section's rollup) **and** third-party
scanner findings (§ External scanner findings below) in the same turn. Runtime vulnerabilities may also be
reported by vendors such as Snyk, Qualys, Tenable or Sonatype, and the RVA scope `(dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))`
does not see them, so an RVA-only run can report a false "not exposed". RVA zero rows is not a clean zero until
the external rollup has also completed. Report the two sources separately and never add their counts into one
entity count: the same workload can appear in both.

Scope with `dt.openpipeline.source` (the parenthesized `or isNull` filter for Dynatrace RVA, a positive `filter in(...)` on the ingest sources for external), **never** a default `dt.system.bucket` filter: security events land in the
default bucket `default_security` (the name varies per tenant), but users can route them to any custom bucket, and a
wrong bucket silently returns zero rows after scanning ~1 record — a false "no CVE match". Filter by bucket only when the user explicitly names one.

**Placeholders** (substitute before running; the template is executable afterwards):

- `<cve1>`, `<cve2>`: CVE identifiers from `ioc-intake.md`, upper case, for example `CVE-2021-44228`.
  Each is one element of the single `in(vulnerability.references.cve, array(...))` clause, so the
  filter does not grow per CVE; split very large lists into chunks and merge by `affected_entity.id`.
- Window: `from:now()-30m` is deliberate. The RVA state report is a snapshot, so 30m already holds the
  latest state per entity; do not widen it.

**Which model: the finding model is the default.** Dynatrace RVA reports in two models, and the hunt uses the finding
model (`VULNERABILITY_FINDING`), which every tenant emits. The state-report model (the second template below) is emitted
only on some tenants: where it is not, it returns **zero rows, which is not a clean result**. Measured on wis70100
2026-12-01: the state-report join returned 0 rows for CVE-2023-44487 while the finding model held it on 3 entities.
Use the state-report variant only when the user asks for the Davis runtime assessment or the mute and resolution status
of a vulnerability, and say which model a figure used.

**RVA on the finding model (the hunt's RVA query).** One row per affected entity and level, CVE list in one `in()`,
30m snapshot (findings are re-emitted every scan, about every 15 minutes), muted vulnerabilities excluded through the
state-report lookup (when it matches nothing, every finding counts as not muted; nothing is said about mutes). Field
semantics: `dt-sec-insights` `vulnerabilities-dynatrace.md` § DT RVA vulnerabilities on the finding model. Validated on
wis70100 (21.5 MB, 6 entity rows for two CVEs) and live-demo (the lookup matched 2270 of 2270 findings).

```dql-template
fetch security.events, from:now()-30m
| filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
| filter event.type == "VULNERABILITY_FINDING" and product.name == "Runtime Vulnerability Analytics"
| filter in(vulnerability.references.cve, array("<cve1>", "<cve2>"))
| dedup {finding.id}, sort:{timestamp desc}
| lookup [
    fetch security.events, from:now()-30m
    | filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
    | filter event.type == "VULNERABILITY_STATE_REPORT_EVENT" and event.level == "VULNERABILITY"
    | dedup {vulnerability.id}, sort:{timestamp desc}
    | fields vulnerability.external_id, muteStatus = vulnerability.mute.status, davisLevel = vulnerability.risk.level
  ], sourceField:vulnerability.id, lookupField:vulnerability.external_id, prefix:"sr."
| filter isNull(vulnerability.mute.status) or vulnerability.mute.status != "MUTED"
| filter isNull(sr.muteStatus) or sr.muteStatus != "MUTED"
| fieldsAdd EntityKey = toString(coalesce(dt.smartscape_source.id, object.id)), EntityLinkable = isNotNull(dt.smartscape_source.id), EntityType = coalesce(dt.smartscape_source.type, object.type)
| summarize {
    findings          = countDistinctExact(finding.id),
    FindingId         = takeAny(finding.id),
    vulnerabilities   = countDistinctExact(vulnerability.id),
    CVEs              = arrayRemoveNulls(collectDistinct(vulnerability.references.cve, expand:true, maxLength:100)),
    titles            = collectDistinct(vulnerability.title, maxLength:20),
    risk_score        = takeMax(dt.security.risk.score),
    cvss_base_score   = takeMax(vulnerability.cvss.base_score)
  }, by:{EntityKey, EntityLinkable, EntityName = object.name, EntityType,
         risk_level = dt.security.risk.level, davis_risk_level = sr.davisLevel}
| sort findings desc
| limit 200
```

- **Risk level.** `davis_risk_level` is the Dynatrace runtime assessment (from the state-report lookup; null on a
  tenant that emits no state reports). `risk_level` and `risk_score` of the finding mirror CVSS (`risk_score` equals
  `cvss_base_score`). Both levels are group keys, so each level on a row describes every finding of that row and an
  entity with findings at several levels appears on several rows: count entities by distinct `EntityKey`, never by
  rows, and sum `findings` only within one entity. Report `davis_risk_level` as the level when it is present; when it
  is null, report `risk_level` labelled "CVSS-based, no runtime assessment on this tenant". A CVSS score is never a
  level of its own.
- **No fix version here.** The finding model has no remediation field (`vulnerability.remediation.description` is
  null). A fix version comes only from the feed (`dt-sec-insights` `vulnerability-feed.md` § Fix guidance) when the
  user asks, never from memory.
- The entity is the process (or process group instance) the finding names; `EntityKey` is its Smartscape id when
  `EntityLinkable` is true. When it is false the key fell back to `object.id`, possibly a classic id: write the entity as
  plain text or resolve it first (`dt-sec-insights` `deep-links.md` § Resolve classic ids before linking).

**State-report variant** (explicit runtime-assessment or mute questions only; zero rows on a tenant without state
reports is not a clean result):

```dql-template
fetch security.events, from:now()-30m
| filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
| filter in(event.type, {"VULNERABILITY_STATE_REPORT_EVENT",
                          "VULNERABILITY_STATUS_CHANGE_EVENT",
                          "VULNERABILITY_TRACKING_LINK_CHANGE_EVENT"})
| filter event.level == "ENTITY"
| dedup {vulnerability.display_id, affected_entity.id}, sort:{timestamp desc}
| filter vulnerability.resolution.status == "OPEN"
| filter in(vulnerability.references.cve, array("<cve1>", "<cve2>"))
| summarize by:{affected_entity.id, affected_entity.name,
                risk_level=vulnerability.risk.level},
  {
    vulnerabilitiesCount = countDistinctExact(vulnerability.id),
    risk_score = takeMax(vulnerability.risk.score),
    cvss_base_score = takeMax(vulnerability.cvss.base_score),
    vulnerabilities = collectDistinct(vulnerability.title, maxLength:100),
    CVEs = arrayRemoveNulls(collectDistinct(vulnerability.references.cve, expand:true, maxLength:100)),
    vulnerable_components      = collectDistinct(affected_entity.vulnerable_component.package_name, maxLength:100),
    vulnerable_component_names = collectDistinct(affected_entity.vulnerable_component.name, maxLength:100),
    kubernetes_clusters = arrayRemoveNulls(collectDistinct(related_entities.kubernetes_clusters.ids, expand:true, maxLength:100)),
    hosts               = arrayRemoveNulls(collectDistinct(related_entities.hosts.ids, expand:true, maxLength:100)),
    services            = arrayRemoveNulls(collectDistinct(related_entities.services.ids, expand:true, maxLength:100)),
    reachable_data_assets = arrayRemoveNulls(collectDistinct(affected_entity.reachable_data_assets.ids, expand:true, maxLength:100))
  }
| sort vulnerabilitiesCount desc
| limit 200
```

The rollup is keyed on `affected_entity.id` **and** `affected_entity.name`, so every row carries both
for the report's `name (ID)` list (`exposure-scoring.md` § Section 6 entity rendering). Render all
rows; the 200-row `limit` is the only cap.

**Severity (state-report variant):** report `risk_level` and `risk_score` (`vulnerability.risk.level` / `.score`, the Dynatrace
contextual assessment) as the entity's risk. `cvss_base_score` is the raw CVSS and is context only: label
it "CVSS base score", and never derive a level from it (CVSS 7.5 can be a MEDIUM risk with score 4.3).
Do not take the risk from Dynatrace-generated `VULNERABILITY_FINDING` events: their `dt.security.risk.*`
mirrors CVSS, not this assessment.

`maxLength:` on every `collect*` call is required to bound row size on high-fanout
entities. Omit any collector class with no values in your environment (they are
harmlessly null when absent, e.g. `k8s.*` outside Kubernetes, `reachable_data_assets`
when Davis data-flow is not configured).

## External scanner findings (same CVEs)

The second source of the CVE step: ingested `VULNERABILITY_FINDING` events from third-party scanners
(field semantics and the double-counting guard are owned by `dt-sec-insights`
`vulnerabilities-external.md` and `all-security-events.md`). Run it together with the RVA rollup above, with the
same CVE list.

- **Window:** `from:now()-24h`, the documented default for cross-provider summaries. External findings are
  one-shot events re-reported on each scan, not a 30m snapshot. "Resolved" is not modeled, so a row means
  "reported by that provider in the window": say so, and do not call it open. Zero rows at 24h is a valid
  no-match for the window; widening follows `timeframe-gating.md`.
- **Scope:** first filter, own line: `filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})` (positive filter on the known
  ingest sources; an integration using another source value is missed: list the values with
  `summarize count(), by:{dt.openpipeline.source}` and add it), never a `dt.system.bucket` filter.
- **Guard:** the identity guard `isNotNull(finding.id) AND isNotNull(object.id) AND isNotNull(vulnerability.id)`,
  not the nine-field SD guard. The nine fields are the contract of the Vulnerabilities app. A hunt looks beyond
  what that app shows, and the full guard drops whole providers that leave one of them null (Amazon ECR leaves
  `finding.type` null, Microsoft Defender for Cloud `finding.title`), which would turn a real finding into a
  false "not exposed". The identity guard keeps the three fields that the `dedup` and the rows need, the same
  guard that `dt-sec-insights` uses for its distinct-vulnerability rankings. The `dedup` key here also carries
  `event.provider` and `product.name`, unlike those rankings: a hunt reports which source saw the CVE, so two
  scanners reporting the same object and CVE must both stay visible. Like those rankings it keeps
  `component_version` (`component.version`), so two vulnerable versions of one package on one object stay two
  findings.
- **Reading the rows:** `object.type` says what the finding is on. A `HOST` object is running infrastructure.
  A container-image, `CODE_ARTIFACT` or repository object is a build- or registry-time finding and is not, by
  itself, evidence the component runs: registry scanners also report images that were never deployed. Treat an
  image as running only once `external-finding-verification.md` ties its digest to a running container. Report
  `object.type` per row. To map findings to runtime entities,
  load `dt-sec-contextualization` `external-finding-verification.md`; do not sum external objects with RVA
  entities.

**Placeholders:** `<cve1>`, `<cve2>`: the same upper-case CVE identifiers as the RVA template, one element each
of a single `in(vulnerability.references.cve, array(...))` clause; split very large lists into chunks. In a
report-driven hunt the list is the report CVEs matched by either join (RVA or external, their union), never only
the RVA-matched ones: a CVE that only a scanner reports still needs this rollup, and a report CVE counts as
"no match in either source" only when neither source matched it.

```dql-template
fetch security.events, from:now()-24h
| filter in(dt.openpipeline.source, {"/platform/ingest/v1/security.events", "data_extraction"})
| filter event.type == "VULNERABILITY_FINDING"
| filter in(vulnerability.references.cve, array("<cve1>", "<cve2>"))
// Identity guard (hunt) - not the nine-field SD guard: Amazon ECR leaves finding.type null
| filter isNotNull(finding.id) AND isNotNull(object.id) AND isNotNull(vulnerability.id)
| fieldsAdd component_name = coalesce(software_component.name, component.name), component_version = component.version
| dedup {event.provider, product.name, object.id, vulnerability.id, component_name, component_version}, sort:{timestamp desc}
| summarize {
    findings = count(),
    FindingId = takeAny(finding.id),
    CVEs = arrayRemoveNulls(collectDistinct(vulnerability.references.cve, expand:true, maxLength:100)),
    titles = collectDistinct(finding.title, maxLength:100),
    components = collectDistinct(component_name, maxLength:100),
    lastReported = takeMax(timestamp)
  }, by:{event.provider, product.name, object.id, object.name, object.type, risk_level=dt.security.risk.level}
| sort findings desc
| limit 200
```

Render the rows as `object.name (object.id)`, grouped by `event.provider`, after the RVA entities and under a
heading that names the source. The 200-row `limit` is the only cap.

## Vulnerability feed context (same CVEs)

The third query of the CVE step, and the only one that is **context, not exposure**. The Dynatrace Library
Vulnerability Feed (`/dt/security/vulnerabilities/libraries`, a Grail lookup table read with `load`; model,
freshness and availability are owned by `dt-sec-insights` `vulnerability-feed.md`) says what the CVE *is* and whether
it is known to be exploited, which neither the RVA rollup nor the scanner rollup can say. Run it together with the
other two, with the same CVE list; it needs no window and does not wait for them.

What it adds to the hunt: whether CISA lists the CVE as exploited in the wild (`kev_records` of `feed_records`, with
the catalog's due date), the feed's own severity, the ecosystems and packages the CVE affects, when it was published
and when the feed record last changed, and whether a record was withdrawn.

**How to read it (all of these are mandatory):**

- **Context only.** It is not a leg of the evidence combination, it adds no entity, and it never moves the score
  between bands. A KEV flag means exploitation is known somewhere; it does not mean this environment is exposed. Only
  the RVA and scanner rollups prove exposure. It may inform the `Threat severity` line of the score rationale
  (`exposure-scoring.md`) that positions the score inside the band the evidence assigned, and nothing else. A CVE with
  a KEV flag and zero RVA and scanner matches is still a clean zero.
- **Never summed.** Do not add feed record counts to RVA entity counts or scanner object counts; they count different
  things (a CVE has one record per ecosystem, and `kev_records` counts records, not CVEs).
- **Absence is not "unknown CVE".** A CVE with no row has no record in this feed as of `feed_modified` of the other
  rows (run no second query to get a date). The feed holds application-library ecosystems only, so an OS CVE
  legitimately has no record; say that rather than reporting the CVE as unknown to Dynatrace.
- **Feed severity is not a risk level.** `feed_severities` describes the vulnerability in the abstract. The RVA
  `vulnerability.risk.level` is the environment's assessment; give both and label each.
- **Withdrawn.** `withdrawn_records > 0` means the feed retracted or superseded a record: say so, never present it as
  a current advisory. The lookup deliberately does not filter withdrawn records, as for any identifier lookup in
  `vulnerability-feed.md`.
- **Unavailable feed.** `UNKNOWN_TABULAR_FILE` means the feed is not provisioned on this tenant, and a permission
  error means no Grail file read access (`storage:files:read`). Report the context as INCONCLUSIVE with that reason,
  run no substitute (not RVA, not a threat report, not general knowledge), and let the other two sources stand. It
  never turns the CVE step INCONCLUSIVE.
- **Fix versions only on request.** The hunt volunteers none. When the user asks how a matched CVE is fixed, take the
  fix version from the RVA state report when this tenant emits it (`vulnerabilities-lifecycle.md` § DT RVA:
  Fix-Available Filter). The default finding model has no remediation field, so when state reports are unavailable
  (the state-report lookup matched nothing) the feed's package-specific fix guidance is the supported route
  (`vulnerability-feed.md` § Fix guidance): name the package and the fixed version it lists, label it "Dynatrace
  Vulnerability Feed", and say it is not tied to the version the entity runs. A package or CVE with no feed row has
  no fix guidance to give; never fill it from memory.
- **Verify the field name.** The KEV flag is `vulnerability.exploit.is_in_cisa_kev` (verified on three tenants,
  2026-11-10). Never type `in_cisa_kev`; after `FIELD_DOES_NOT_EXIST`, read the field table in
  `vulnerability-feed.md` and retry once from this template.

**Placeholders:** `<cve1>`, `<cve2>`: the same upper-case CVE identifiers as the RVA template. Put every CVE in both
`array(...)` clauses of the single query; the first clause is the cheap prefilter that must come before the `expand`
(an `expand` of the whole table first scans every record). Split lists beyond 50 CVEs into chunks and concatenate the
rows. In a report-driven hunt the list is the report CVEs, as for the external rollup.

```dql-template
load "/dt/security/vulnerabilities/libraries"
| filter iAny(in(vulnerability.cve_ids[], array("<cve1>", "<cve2>")))
| expand cve = vulnerability.cve_ids
| filter in(cve, array("<cve1>", "<cve2>"))
| summarize {
    feed_records = countDistinctExact(vulnerability.id),
    feed_ids = collectDistinct(vulnerability.id, maxLength:20),
    ecosystems = collectDistinct(vulnerability.ecosystem, maxLength:20),
    feed_severities = arrayRemoveNulls(collectDistinct(vulnerability.severity.normalized, maxLength:10)),
    packages = arrayRemoveNulls(collectDistinct(vulnerability.package_names, expand:true, maxLength:20)),
    kev_records = countIf(vulnerability.exploit.is_in_cisa_kev == true),
    kev_due_date = takeMax(vulnerability.exploit.cisa_kev_due_date),
    withdrawn_records = countIf(isNotNull(vulnerability.withdrawn)),
    origin_published = min(toTimestamp(vulnerability.origin_published)),
    feed_modified = max(toTimestamp(vulnerability.modified))
  }, by:{cve}
| sort cve asc
| limit 200
```

Render one row per CVE under a heading that names the source ("Threat context: Dynatrace Vulnerability Feed"),
after the RVA and scanner blocks: KEV status with due date, feed severity, ecosystems, the first 5 packages, published and
feed-modified dates. `packages` is capped at 20 per CVE with no separate count: show the length as the total only when
it is below 20, and write "20 or more packages" when it is 20. A CVE the feed has no row for is listed as "no feed record".

## Report-driven correlation (join form)

Use this when the user names **no indicators** and asks *"am I exposed to what the recent threat
reports describe?"*: the IoCs are the CVEs, IPs and techniques held in **ingested `THREAT_REPORT`
events**, correlated with detections and vulnerabilities in one self-contained query. When the user
pastes or links a report, extract the IoCs with [ioc-intake.md](ioc-intake.md) and use the rollups
above instead; logs and spans are [hunt-logs.md](hunt-logs.md) and [hunt-spans.md](hunt-spans.md).

Reading the reports themselves (listing, filtering by actor / technique / TLP, top observables
across reports) is plain `security.events` access and stays in `dt-sec-insights`
(`threat-intelligence.md`). The reverse direction (a matched IoC → which reports mention it) is in
`dt-sec-contextualization` `ioc-enrichment.md`.

The two sides live in different event families, so correlate with **`join` on a shared key**, not
`in(x, [subquery])` (an execution block is not a valid `in()` argument). Dashboards pre-compute the
IOC list into a variable and use `in(field, $Var)`; a self-contained query uses `join`. Reports are
re-ingested on update: dedup or aggregate by `threat.report.id`, and never use finding / entity / risk
fields on the report side (all null on `THREAT_REPORT`).

### Report CVEs → vulnerabilities

"Am I running anything with a CVE named in recent threat intel?" — join report CVEs to
`VULNERABILITY_FINDING` (external scanners) on the CVE. The outer fetch is the expensive scan, so it keeps
the external-scanner window of 24h; the 7d applies only to the small `THREAT_REPORT` subquery (a 7d outer
fetch of `VULNERABILITY_FINDING` multiplies the scanned volume):

```dql
fetch security.events, from:now()-24h
| filter event.type == "VULNERABILITY_FINDING"
| filter isNotNull(vulnerability.references.cve)
| expand cve = vulnerability.references.cve
| join [
    fetch security.events, from:now()-7d
    | filter event.type == "THREAT_REPORT"
    | filterOut isNull(threat.report.id)
    | expand cve = threat.observables.cves
    | filterOut isNull(cve)
    | summarize {reports = countDistinctExact(threat.report.id), reportNames = collectDistinct(threat.report.name)}, by: {cve}
  ], on: {cve}, kind: inner, prefix: "tr."
| summarize {
    findings = count(),
    affectedObjects = countDistinctExact(object.id)
  }, by: {cve, event.provider}
| sort findings desc
```

For **Dynatrace RVA** matches, join the RVA finding-model query (the hunt's RVA query above, `VULNERABILITY_FINDING`
with the muted-exclusion lookup) to the same report subquery on the CVE. The finding model is emitted on every tenant;
the state-report model is not, so a join built on `VULNERABILITY_STATE_REPORT_EVENT` returns zero on a findings-only
tenant even when matching RVA findings exist. The outer fetch keeps the 30m RVA window; the 7d applies only to the
report subquery. The dedup, the lookup and both muted filters run before the `expand`, so a muted finding never reaches
the join:

```dql
fetch security.events, from:now()-30m
| filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
| filter event.type == "VULNERABILITY_FINDING" and product.name == "Runtime Vulnerability Analytics"
| filter isNotNull(vulnerability.references.cve)
| dedup {finding.id}, sort:{timestamp desc}
| lookup [
    fetch security.events, from:now()-30m
    | filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
    | filter event.type == "VULNERABILITY_STATE_REPORT_EVENT" and event.level == "VULNERABILITY"
    | dedup {vulnerability.id}, sort:{timestamp desc}
    | fields vulnerability.external_id, muteStatus = vulnerability.mute.status
  ], sourceField:vulnerability.id, lookupField:vulnerability.external_id, prefix:"sr."
| filter isNull(vulnerability.mute.status) or vulnerability.mute.status != "MUTED"
| filter isNull(sr.muteStatus) or sr.muteStatus != "MUTED"
| fieldsAdd EntityKey = toString(coalesce(dt.smartscape_source.id, object.id))
| expand cve = vulnerability.references.cve
| join [
    fetch security.events, from:now()-7d
    | filter event.type == "THREAT_REPORT"
    | filterOut isNull(threat.report.id)
    | expand cve = threat.observables.cves
    | filterOut isNull(cve)
    | summarize {reports = countDistinctExact(threat.report.id), reportNames = collectDistinct(threat.report.name, maxLength:100)}, by: {cve}
  ], on: {cve}, kind: inner, prefix: "tr."
| summarize {
    findings = countDistinctExact(finding.id),
    vulnerabilities = countDistinctExact(vulnerability.id),
    affectedEntities = countDistinctExact(EntityKey),
    reports = takeMax(tr.reports),
    reportNames = takeAny(tr.reportNames),
    entityNames = collectDistinct(object.name, maxLength:100)
  }, by: {cve}
| sort affectedEntities desc
| limit 200
```

Count entities by distinct `EntityKey` (`affectedEntities`), never by `findings`: one entity can carry several findings
of a CVE. Entity identity, `EntityKey` fallback and the risk-level reading are those of the RVA finding-model query
above. A state-report join (the second RVA template above) is for explicit runtime-assessment or mute questions only,
and its zero is not a clean result on a tenant without state reports. Validated on live-demo (6 report-matched CVEs on
up to 19 entities each).

When either join returns no rows, tell an empty correlation from missing intelligence with this check
(reports in the window, and how many name a CVE):

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(threat.report.id)
| summarize {
    reports = countDistinctExact(threat.report.id),
    reportsWithCves = countDistinctExact(if(isNotNull(threat.observables.cves), threat.report.id))
  }
```

`reportsWithCves = 0` means there is no CVE intelligence to correlate, not that the environment is
clean; report it that way. The check covers the report side only and cannot show that exposure data is missing: the
RVA join runs on the finding model so that a tenant without state reports still returns its matches. Report the RVA
and external-scanner results separately; the external join reads a 24h window and a zero there is a no-match for that
window only.

> **CISA KEV vs `THREAT_REPORT` — they answer different questions.** The Dynatrace Library
> Vulnerability Feed carries a CISA KEV flag per vulnerability. KEV is **binary**: it tells you
> *that* exploitation is known, and nothing more. Threat reports carry the **evidence and detail** —
> which campaign, which actor, which IOCs, what was observed.
>
> - *"Is CVE-X known to be exploited?"* / *"which of my vulnerabilities are actively exploited?"* — a
>   KEV hit is a sufficient answer on its own. Use
>   `dt-sec-insights` `vulnerability-feed.md` § KEV in your environment
>   (RVA snapshot + `lookup` of the feed's KEV entries); no `THREAT_REPORT` needed.
> - **No KEV flag, or the user wants the concrete threat** — who is exploiting it, in what campaign,
>   with which indicators — fall back to `THREAT_REPORT` as described in this reference. Absence of a
>   KEV flag is not evidence that nothing is exploiting it; it only means CISA has not catalogued it.
>
> Report which source the answer came from, and never present a KEV flag as campaign detail.

### Report IPs → detections

"Have any IPs flagged in threat intel shown up as attackers?" — join report IPs to
`DETECTION_FINDING` `actor.ips` on a shared string key:

```dql
fetch security.events, from:now()-7d
| filter event.type == "DETECTION_FINDING"
| filter isNotNull(actor.ips)
| expand ioc = actor.ips
| fieldsAdd ioc = toString(ioc)
| join [
    fetch security.events, from:now()-7d
    | filter event.type == "THREAT_REPORT"
    | expand ioc = threat.observables.ips
    | filterOut isNull(ioc)
    | fieldsAdd ioc = toString(ioc)
    | summarize reportNames = collectDistinct(threat.report.name), by: {ioc}
  ], on: {ioc}, kind: inner, prefix: "tr."
| summarize matchedDetections = count(), matchedIPs = countDistinctExact(ioc),
            reports = collectDistinct(tr.reportNames)
| fieldsRemove reports  // drop if you want the report names projected
```

Zero matches is a valid, meaningful answer ("none of the reported IPs have attacked us in this
window") — report it truthfully with the window used.

### Report MITRE techniques → detections

Same join shape, keyed on the technique ID: expand `threat.attack.technique.ids` on the report side
and on the detection side (any provider that fills it), join `on:{technique}`.

## Correlation join keys (feed scoring + contextualization)

Call these out in the hunt output so `dt-sec-contextualization`
`correlation.md` and `exposure-scoring.md` can match entities across
legs:

| From leg | Key | Joins to |
|---|---|---|
| Detection | `object.id` / `dt.smartscape_source.id` | log/span `dt.smartscape_source.id` (3rd-gen) |
| Detection | `dt.process_group.id` (`PROCESS_GROUP-*`) | RVA `affected_entity.id`, log/span `dt.process_group.id` |
| Vulnerability | `affected_entity.id` (`PROCESS_GROUP-*`) | detection `dt.process_group.id`, log/span `dt.process_group.id` |
| Vulnerability | `related_entities.hosts.ids` / `.services.ids` | Smartscape host/service topology |

## Drill-down (full records)

When a single finding's raw record is needed (e.g. inspecting one detection's
`actor.*` context, or one vulnerability's full field set), list the matched records
instead of summarizing. Explicit request only — the rollup is the default output.

**Detections, IP IoCs** — same filter and placeholders as the IP rollup, raw projection:

```dql-template
fetch security.events, from:now()-2h
| filter event.type == "DETECTION_FINDING"
| filter isNotNull(actor.ips)
| filter in(iCollectArray(ip(actor.ips[])), array(toIp("<ip1>"), toIp("<ip2>")))
| fields timestamp, finding.id, finding.title, dt.security.risk.level,
         finding.type, finding.action, actor.ips, actor.geo.country.name,
         object.id, object.name, object.type, event.provider, product.name
| sort timestamp desc
| limit 100
```

**Detections, Domain / URL IoCs** — take the Domain / URL variant template and replace everything
from `| summarize` onward with:

```dql-snippet
| fieldsKeep timestamp, finding.id, finding.title, dt.security.risk.level,
         finding.type, finding.action, event.provider, product.name,
         `Matched observables`, url.full, url.path, url.domain, server.address,
         object.id, object.name, object.type,
         actor.ips, actor.fqdns, "dt.smartscape*"
| sort timestamp desc
| limit 100
```

Zero matches is a valid answer ("none of the IoCs appear in detections in this window") — report it with
the window used; apply the widening rule in § Default Timeframe and Widening.

**Vulnerabilities** — use the owned full-record query in `dt-sec-insights`:

- Vulnerabilities → `vulnerabilities-dynatrace.md` raw state-report listing
  (`| fieldsKeep timestamp, "affected_entity*", "related_entities*", ... `).

## Links and Notebooks in a hunt report

When the reply lists entities or findings, the report carries links, copied and never built
(`dt-sec-insights` `deep-links.md`). Which columns hold what the links need:

| Leg | Entity ids (Smartscape) | Finding id | Finding category |
|---|---|---|---|
| Dynatrace RVA (finding model) | `EntityKey` where `EntityLinkable` is true | `FindingId` | `vulnerabilities` |
| Third-party scanner findings | none usable (the object is the scanner's asset: plain text) | `FindingId` | `vulnerabilities` |
| Detections (IP, domain/URL, technique) | the values of `smartscape_sources` | `FindingId` | `detections` |
| Logs and spans | `smartscape_sources`, `smartscape_containers` (logs), `smartscape_services` (spans) | none (logs and spans are not findings) | none |

`FindingId` is one sample finding of the row (`takeAny(finding.id)`), enough to open the finding in its app.
Each finding record also carries `window`, the duration of the `from:now()-<window>` of the leg that returned the finding
(`30m` for the RVA snapshot, `24h` for third-party scanners, the window actually used for detections: `2h`, `24h`, `7d`),
so the app opens on a timeframe that contains it (`deep-links.md` § Link builder for ids a query returned).
A hunt finding link is an app route (the legs return `FindingId`, not the `EventId` and `EventTs` the finding intents need), and an
app route does not open from an Assist chat. The builder therefore returns a finding link only with an environment URL
(`<has-environment-url>` is `true`); without one every finding `Path` is `null` and the finding titles stay plain text.
Entity links are intent routes and do not depend on it.
After the legs, one `execute-dql` call builds every entity and finding link when something matched
(`deep-links.md` § Link builder for ids a query returned), and one Notebook call per query whose figures the reply states
builds that query's Notebook link (§ Notebook link encoder), all in the same turn. **The Notebook links are the evidence
behind the answer, so they do not depend on a match:** a leg that returned no rows (a clean zero) gets its link too, so the
reader can re-run the search that found nothing, and so do the threat-reports query that supplied the hunted indicators and
the feed lookup whose figures the reply states. A query that failed (inconclusive) has no link. An id of a type without a
verified path stays plain text.

## Default Timeframe and Widening

- Detections default `from:now()-2h`; on zero rows, re-run automatically at `from:now()-24h`
  (no approval needed) and report both windows. Going wider (for example 7d) or using a window tied to
  the hunt is also fine for detections, without approval; state the window used.
- Vulnerabilities (RVA) are a state snapshot — `from:now()-30m` captures the latest reported
  state per entity, so zero rows on the 30m snapshot **is** a valid no-exposure result for
  Dynatrace RVA findings. Do not widen it.
- CVE step windows are fixed: RVA `from:now()-30m` (snapshot), third-party scanners `from:now()-24h`.
  Never run the CVE step at 7d: a 7d window is only the `THREAT_REPORT` subquery of the join form. Widening
  the scanner window beyond 24h needs approval; the RVA window is never widened.
- `FETCH_EXEC_TIME_LIMIT` on a leg = INCONCLUSIVE, not no-match. Record it and
  continue. Follow `timeframe-gating.md` for anchored windows on IoCs derived
  from timestamped events.

## Field-name notes

- `aws.arn` is not a `security.events` field — use `aws.resource.id`
  (and `azure.resource.id`). Deep hyperscaler fields belong to the cloud skills.
- `actor.fqdns` is the **attacker** FQDN array (parallel to `actor.ips`) — collect
  it. `host.fqdn` is a different field (the affected host's own FQDN), not an
  attacker observable.
- `dt.source_entity` is a legacy identifier (`PROCESS_GROUP_INSTANCE-*` or a cluster
  id, never `PROCESS_GROUP-*`) and does not join RVA `affected_entity.id`. Use
  `dt.smartscape_source.id` (`PROCESS-*`) as the primary detection entity key and
  `dt.process_group.id` (collected as `process_groups`) as the RVA join key.
