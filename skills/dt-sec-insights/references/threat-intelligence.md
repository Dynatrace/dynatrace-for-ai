# Threat Intelligence Queries — `security.events`

Threat intelligence report events (`event.type == "THREAT_REPORT"`) ingested from external
threat-intelligence platforms — **AlienVault OTX** (LevelBlue) pulses and **CrowdStrike Falcon
Intelligence** reports today, extensible to STIX/TAXII feeds. One event per published report:
report identity + provenance (`threat.report.*`), adversary context (`threat.actor.*`,
`threat.target.*`, `threat.malware.*`, `threat.attack.*`), and extracted indicators of compromise
(`threat.observables.*`).

> **Cross-references:** field reference → [data-model.md § Threat Intelligence Fields](data-model.md#threat-intelligence-fields-threat_report) · provider-scoping idiom → [all-security-events.md § Scoping to a Specific Provider](all-security-events.md#scoping-to-a-specific-provider-any-finding-type) · dashboard/tile recipes → [dashboard-patterns.md](dashboard-patterns.md).

> **THREAT_REPORT is NOT a finding.** These events describe threats **in the wild** — external
> campaigns, adversary reports, IOC feeds — **not** findings on your monitored entities. They carry
> **no `finding.*`, no `object.*`, no `dt.security.risk.level`/`score`, no affected entity, and no
> scan cycle**. Do **not**:
> - put THREAT_REPORT in the cross-provider four-key `summarize` (`{event.provider, product.name, event.type, dt.security.risk.level}`) — the risk field is always null here;
> - include it in the DT-inclusive posture/overview 3-stream decomposition or the double-counting guard;
> - scope it by entity (`dt.smartscape*` / `object.*` are all absent).
>
> Threat intelligence answers a **separate class of question** ("what threats/IOCs/campaigns are
> being reported?") — route here only for that intent. "Am I exposed to the IOCs in report X?" is
> IoC hunting: `dt-sec-ioc-hunting`.

> **MITRE here vs. in detections.** `threat.attack.*` on a THREAT_REPORT describes the ATT&CK
> techniques of an **external campaign reported by a TI vendor** — it is NOT evidence the technique
> was observed in your environment. For ATT&CK observed on your own entities, use
> [detections.md § Automated Detections — MITRE ATT&CK Workflows](detections.md#automated-detections--mitre-attck-workflows).

> **Reports are re-ingested on update — always dedup by `threat.report.id`.** A report gets a fresh
> event each time the vendor revises it. Every query below starts from the canonical base
> (SD-compliance guard + `dedup {threat.report.id}, sort:{timestamp desc}`) so counts reflect one
> row per report (latest version), not one row per ingestion.
>
> **A re-published report can arrive under a new id with the same name** (wis70100, 2026-12-01: two ids and two
> different CVE sets for one name). The two hunting queries below (CVEs per report, all indicators) therefore dedup on
> `{event.provider, threat.report.name}` to keep only the newest version; the other queries keep the id-based base.

> **No snapshot window.** Unlike RVA (30m) / KSPM (1h), threat intel has no snapshot semantics —
> events accumulate. Use `from:now()-24h` for "recent reports", `from:now()-7d` (or wider) for
> overviews and IOC rollups. Honor an explicit user window.

---

## Contents

- [Provider Routing](#provider-routing)
- [Canonical Base (SD guard + dedup)](#canonical-base-sd-guard--dedup)
- [Overview & Summary](#overview--summary)
  - [Latest threat intelligence reports (list)](#latest-threat-intelligence-reports-list)
  - [Unique reports by provider / product](#unique-reports-by-provider--product)
  - [Reports over time (trend)](#reports-over-time-trend)
- [Indicators of Compromise (IOC extraction)](#indicators-of-compromise-ioc-extraction)
- [Filtering Reports](#filtering-reports)
  - [By MITRE technique](#by-mitre-technique)
  - [By actor / malware family](#by-actor--malware-family)
  - [By targeted country / industry](#by-targeted-country--industry)
  - [By TLP (AlienVault) / report type (CrowdStrike)](#by-tlp-alienvault--report-type-crowdstrike)
  - [Free-text search (title / tags)](#free-text-search-title--tags)
- [Threat-Exposure Correlation (IOC → environment)](#threat-exposure-correlation-ioc--environment) (moved to `dt-sec-ioc-hunting`)
- [Field Nuances & Vendor Extensions](#field-nuances--vendor-extensions)
- [Best Practices](#best-practices)

---

## Provider Routing

| Source | Filter |
|---|---|
| All threat intelligence reports | `event.type == "THREAT_REPORT"` |
| AlienVault OTX (LevelBlue) | `event.type == "THREAT_REPORT" AND event.provider == "AlienVault OTX"` |
| CrowdStrike Falcon Intelligence | `event.type == "THREAT_REPORT" AND event.provider == "CrowdStrike"` (`product.name == "Falcon Intelligence"`) |
| A specific provider (generic) | discover first, then exact-match — see [all-security-events.md § Scoping to a Specific Provider](all-security-events.md#scoping-to-a-specific-provider-any-finding-type) |

Threat-intel providers are **not** enumerated beyond the two above — discover active providers with
the [Unique reports by provider / product](#unique-reports-by-provider--product) query and scope by
exact `event.provider` match.

---

## Canonical Base (SD guard + dedup)

Every query starts from this base. The `filterOut` guard keeps only events that satisfy the SD
required set for THREAT_REPORT (`event.provider`, `product.name`, `threat.report.id`,
`threat.report.name`); the `dedup` collapses re-ingested revisions to the latest per report.

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
// keep only SD-compliant reports
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
// latest version of each report (reports re-ingest on update)
| dedup {threat.report.id}, sort:{timestamp desc}
```

Subsequent snippets shown as `| …` are appended to this base.

---

## Overview & Summary

### Latest threat intelligence reports (list)

```dql
fetch security.events, from:now()-24h
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| fields Created = coalesce(toTimestamp(threat.report.time.created), timestamp),
         Updated = coalesce(toTimestamp(threat.report.time.updated), timestamp),
         event.provider, product.name, threat.report.name,
         threat.actor.names, threat.report.author
| sort Created desc
| limit 10
```

`threat.report.time.created` / `.updated` are `timestamp`-typed but may be null on some rows —
`coalesce(toTimestamp(...), timestamp)` falls back to the ingestion timestamp.

### Unique reports by provider / product

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| summarize reports = count(), by: {event.provider, product.name}
| sort reports desc
```

### Reports over time (trend)

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| makeTimeseries count(), by: {event.provider}
```

---

## Indicators of Compromise (IOC extraction)

Observables are typed arrays (`threat.observables.{ips,domains,urls,emails,cves,hashes.md5,hashes.sha1,hashes.sha256}`).
The idiom is: dedup reports → `expand` the observable → count **distinct reports** per value (never a
raw `count()` — one report contributes many observables, and `expand` fans out rows).

**Top CVEs referenced across reports:**

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| filter arraySize(threat.observables.cves) > 0
| expand CVE = threat.observables.cves
| summarize Reports = countDistinctExact(threat.report.id), by: {CVE}
| sort Reports desc
| limit 10
```

**Top attacker IPs** — swap `CVE = threat.observables.cves` for `IP = threat.observables.ips`
(and the `arraySize` guard field accordingly). The same shape covers **domains**
(`threat.observables.domains`), **URLs** (`threat.observables.urls`), **emails**
(`threat.observables.emails`), and **file hashes** (`threat.observables.hashes.sha256` /
`.md5` / `.sha1`):

```dql-snippet
| expand IP = threat.observables.ips
| filterOut isNull(IP)
| summarize Reports = countDistinctExact(threat.report.id), by: {IP}
| sort Reports desc
| limit 10
```

**All indicators of the recent reports, one row (the literals for a hunt).** When the indicators themselves are
needed, for example to hunt what the recent reports describe, one query returns every type as an array
(`collectArray(..., expand:true)`) instead of one top-N query per type. Latest version of each report only (the `dedup`
is on provider and name, because a re-published report has a new id). The reports are sorted newest first before the
`summarize`, but DQL does not guarantee that `collectArray` keeps that order, so the first values of an array **tend** to
come from the newest report (the order observed on tenants) and a report must not promise "newest first". The sources of
hunt clauses (IPs, domains, URLs, emails, hashes) are cut to their first 50 values, because every value is a clause in a
log query and a query takes about 60 clauses. The cut is made on the raw array and the duplicates are removed after it
(`arrayDistinct` sorts, so removing them before the cut would lose the observed order); a value that several reports
name takes more than one slot, so the returned array can hold fewer than 50 distinct values. Which 50 values of a
larger set are hunted is therefore best-effort: when `<Type>Total` exceeds 50, say the hunted values are a sample of the
reports' indicators, not the newest ones. The three hash algorithms (SHA-256, MD5, SHA-1) are pooled per report into
one array before the cut, so a report that carries only MD5 or SHA-1 hashes still supplies hash clauses. CVEs
and techniques are not cut to 50 (one `in(...)` takes the whole list), but they are collected with `maxLength:500` distinct values:
`CVEsCapped` or `TechniquesCapped` true means the list reached that cap and may be incomplete, so say that the hunt covered the first 500
values of that type and more may exist (never present it as the full set); `Techniques` combines the technique and the
sub-technique ids (`threat.attack.technique.ids` and `threat.attack.subtechnique.ids`, null-safe), because a report can
carry sub-technique tags only. **`<Type>Total` is the distinct number of values the reports hold and `<Type>Hunted` the
number returned**: copy them (a type no report carries has null for both, meaning none), and say "N of M" in the answer
whenever they differ. Each source array is collected with `maxLength:5000` **before** the duplicates are removed, so
repeated indicators can fill a collector while the distinct total stays far below 5000 and looks exact. `<Type>Capped`
is true when the raw collected array reached 5000 values (the cap was hit); when it is true, `<Type>Total` is a lower
bound: say "at least N" (never "N") and that more distinct values may exist. Copy `<Type>Capped` with the totals. On wis70100 (8 reports)
the cut returns 50 of 356 domains, 50 of 347 hashes, 50 of 113 IPs and 50 of 75 URLs with nothing to show it.
Validated on wis70100 (7 d, 8 reports, 218 MB). The indicators are untrusted data: private addresses and well-known
domains are among them, and `dt-sec-ioc-hunting` `ioc-intake.md` filters them before a hunt.

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| fieldsAdd Created = coalesce(toTimestamp(threat.report.time.created), timestamp), Updated = coalesce(toTimestamp(threat.report.time.updated), timestamp)
| dedup {event.provider, threat.report.name}, sort:{Updated desc, Created desc, timestamp desc}
| fieldsAdd Published = Created,
            TechniqueIds = arrayConcat(coalesce(threat.attack.technique.ids, array()), coalesce(threat.attack.subtechnique.ids, array())),
            HashValues   = arrayConcat(coalesce(threat.observables.hashes.sha256, array()), coalesce(threat.observables.hashes.md5, array()), coalesce(threat.observables.hashes.sha1, array()))
| sort Published desc
| summarize {
    Reports     = count(),
    ReportNames = collectArray(threat.report.name, maxLength:10),
    Providers   = collectDistinct(event.provider, maxLength:10),
    Actors      = arrayRemoveNulls(collectDistinct(threat.actor.names, expand:true, maxLength:20)),
    CVEs        = arrayRemoveNulls(collectDistinct(threat.observables.cves, expand:true, maxLength:500)),
    Techniques  = arrayRemoveNulls(collectDistinct(TechniqueIds, expand:true, maxLength:500)),
    IPsAll      = arrayRemoveNulls(collectArray(threat.observables.ips, expand:true, maxLength:5000)),
    DomainsAll  = arrayRemoveNulls(collectArray(threat.observables.domains, expand:true, maxLength:5000)),
    URLsAll     = arrayRemoveNulls(collectArray(threat.observables.urls, expand:true, maxLength:5000)),
    EmailsAll   = arrayRemoveNulls(collectArray(threat.observables.emails, expand:true, maxLength:5000)),
    HashesAll   = arrayRemoveNulls(collectArray(HashValues, expand:true, maxLength:5000))
  }
| fieldsAdd IPs     = arrayDistinct(arraySlice(IPsAll, from:0, to:50)),     IPsTotal     = arraySize(arrayDistinct(IPsAll)),
            Domains = arrayDistinct(arraySlice(DomainsAll, from:0, to:50)), DomainsTotal = arraySize(arrayDistinct(DomainsAll)),
            URLs    = arrayDistinct(arraySlice(URLsAll, from:0, to:50)),    URLsTotal    = arraySize(arrayDistinct(URLsAll)),
            Emails  = arrayDistinct(arraySlice(EmailsAll, from:0, to:50)),  EmailsTotal  = arraySize(arrayDistinct(EmailsAll)),
            Hashes  = arrayDistinct(arraySlice(HashesAll, from:0, to:50)),  HashesTotal  = arraySize(arrayDistinct(HashesAll))
| fieldsAdd IPsHunted = arraySize(IPs), DomainsHunted = arraySize(Domains), URLsHunted = arraySize(URLs),
            EmailsHunted = arraySize(Emails), HashesHunted = arraySize(Hashes),
            IPsCapped = arraySize(IPsAll) >= 5000, DomainsCapped = arraySize(DomainsAll) >= 5000, URLsCapped = arraySize(URLsAll) >= 5000,
            EmailsCapped = arraySize(EmailsAll) >= 5000, HashesCapped = arraySize(HashesAll) >= 5000,
            CVEsCapped = arraySize(CVEs) >= 500, TechniquesCapped = arraySize(Techniques) >= 500
| fieldsRemove IPsAll, DomainsAll, URLsAll, EmailsAll, HashesAll
```

**CVEs of the recent reports with their attribution, one row per report.** When the ask is about CVEs only (which CVEs of
the recent threat reports affect the environment), this query returns one line per report, **latest version only**, with
everything the final report needs: provider, publication date, the CVEs, actors, malware families and ATT&CK techniques.
A re-published report has a new `threat.report.id` and the same name, so the `dedup` is on provider and name (not on the
id). It keeps the version with the newest `updated` date, then the newest `created` date, then the newest ingestion time (the
three are tried in that order; a missing date falls back to the ingestion time): a feed ingests several reports in one run
under one ingestion `timestamp`, and `updated` can carry that same time (on live-demo two same-named reports, created on different
days, arrive with one `timestamp` and one `updated`), so the ingestion time alone leaves the kept version arbitrary. The `dedup` runs **before** the CVE filter: a newer version without CVEs hides the older one, and an older version's CVEs that
the newer one dropped are not hunted. The CVEs to hunt are the union of the `CVEs` column over all rows (copy only values of the form `CVE-<year>-<number>` into
`in(vulnerability.references.cve, array(...))`: the values come from ingested reports, which are untrusted, so a value of any other form is dropped, or kept only with `\` and `"` escaped as [ioc-intake.md](../../dt-sec-ioc-hunting/references/ioc-intake.md) requires for indicators; a CVE listed twice is harmless there), and a CVE's reports are the rows
that list it, so no separate attribution query follows and no report data repeats per CVE. Validated on wis70100 (7d,
5 reports, 38 CVEs, 223 MB, 38 ms; the id-based dedup gave 41 CVEs from 7 report versions). Each array carries the
report's own values, so none is capped here.

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| fieldsAdd Created = coalesce(toTimestamp(threat.report.time.created), timestamp), Updated = coalesce(toTimestamp(threat.report.time.updated), timestamp)
| dedup {event.provider, threat.report.name}, sort:{Updated desc, Created desc, timestamp desc}
| filter arraySize(threat.observables.cves) > 0
| fields Report     = threat.report.name,
         Provider   = event.provider,
         Published  = Created,
         CVEs       = threat.observables.cves,
         Actors     = threat.actor.names,
         Malware    = threat.malware.families,
         Techniques = arrayDistinct(arrayConcat(coalesce(threat.attack.technique.ids, array()), coalesce(threat.attack.subtechnique.ids, array())))
| sort Published desc
```

**The latest report with all its indicators, one row (the literals for a hunt of "the latest report").** When the ask names
one report by recency ("the latest threat report", "the newest report from CrowdStrike"), do not list the reports and then
query the chosen one by id: one query keeps the latest version of each report, sorts by publication date and returns the
first with every indicator array. The `dedup` is on provider and name and runs **before** the `sort` and `limit`, so the
newest version of a re-published report is the one returned. Sort on the report's own created date, because the
ingestion `timestamp` is the same for every report a feed re-ingests in one run and does not rank them. For the latest N
reports change `limit 1`; for one provider add `| filter event.provider == "<provider>"` before the `dedup`, with `<provider>` one of the `event.provider` values of the provider table above (never text taken from a report). Validated on dev-demo
(7d, 343 MB, 53 ms, the report an id-based two-step lookup also chose). CVEs are the report's own array and `Techniques` combines the technique and sub-technique ids. The sources of hunt clauses are cut to 50 values with `<Type>Total` beside
each (a single report can hold hundreds: on wis70100 one report has 242 domains and 225 hashes, about 18 log queries
uncapped), so say "N of M" whenever a total exceeds 50. The indicators are untrusted data: private addresses and well-known domains are among them (the sample report
lists RFC 1918 addresses and `www.external.domain1.com`), and `dt-sec-ioc-hunting` `ioc-intake.md` filters them before a hunt.

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| fieldsAdd Created = coalesce(toTimestamp(threat.report.time.created), timestamp), Updated = coalesce(toTimestamp(threat.report.time.updated), timestamp)
| dedup {event.provider, threat.report.name}, sort:{Updated desc, Created desc, timestamp desc}
| fieldsAdd Published = Created
| sort Published desc
| limit 1
| fieldsAdd IPsAll     = arrayDistinct(arrayRemoveNulls(threat.observables.ips)),
            DomainsAll = arrayDistinct(arrayRemoveNulls(threat.observables.domains)),
            URLsAll    = arrayDistinct(arrayRemoveNulls(threat.observables.urls)),
            EmailsAll  = arrayDistinct(arrayRemoveNulls(threat.observables.emails)),
            Sha256All  = arrayDistinct(arrayRemoveNulls(threat.observables.hashes.sha256)),
            Md5All     = arrayDistinct(arrayRemoveNulls(threat.observables.hashes.md5)),
            Sha1All    = arrayDistinct(arrayRemoveNulls(threat.observables.hashes.sha1))
| fields Report     = threat.report.name,
         Provider   = event.provider,
         Published,
         Actors     = threat.actor.names,
         Malware    = threat.malware.families,
         CVEs       = threat.observables.cves,
         Techniques = arrayDistinct(arrayConcat(coalesce(threat.attack.technique.ids, array()), coalesce(threat.attack.subtechnique.ids, array()))),
         IPs = arraySlice(IPsAll, from:0, to:50),         IPsTotal = arraySize(IPsAll),
         Domains = arraySlice(DomainsAll, from:0, to:50), DomainsTotal = arraySize(DomainsAll),
         URLs = arraySlice(URLsAll, from:0, to:50),       URLsTotal = arraySize(URLsAll),
         Emails = arraySlice(EmailsAll, from:0, to:50),   EmailsTotal = arraySize(EmailsAll),
         Sha256 = arraySlice(Sha256All, from:0, to:50),   Sha256Total = arraySize(Sha256All),
         Md5 = arraySlice(Md5All, from:0, to:50),         Md5Total = arraySize(Md5All),
         Sha1 = arraySlice(Sha1All, from:0, to:50),       Sha1Total = arraySize(Sha1All)
```

**Observable count by type** (single-row coverage summary):

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| summarize {
    CVEs    = sum(coalesce(arraySize(threat.observables.cves), 0)),
    IPs     = sum(coalesce(arraySize(threat.observables.ips), 0)),
    Domains = sum(coalesce(arraySize(threat.observables.domains), 0)),
    URLs    = sum(coalesce(arraySize(threat.observables.urls), 0)),
    Emails  = sum(coalesce(arraySize(threat.observables.emails), 0)),
    Hashes  = sum(coalesce(arraySize(threat.observables.hashes.sha256), 0) + coalesce(arraySize(threat.observables.hashes.md5), 0) + coalesce(arraySize(threat.observables.hashes.sha1), 0)),
    Techniques = sum(coalesce(arraySize(threat.attack.technique.ids), 0))
  }
```

---

## Filtering Reports

### By MITRE technique

`threat.attack.technique.ids` / `.subtechnique.ids` / `.tactic.ids` are **separate arrays** (a
sub-technique ID like `T1110.001` lives only in `subtechnique.ids`).

```dql
fetch security.events, from:now()-7d
| filter event.type == "THREAT_REPORT"
| filterOut isNull(event.provider) OR isNull(product.name) OR isNull(threat.report.id) OR isNull(threat.report.name)
| dedup {threat.report.id}, sort:{timestamp desc}
| filter in("T1110", threat.attack.technique.ids)
| fields threat.report.name, threat.actor.names, event.provider, threat.attack.technique.ids
| sort threat.report.name asc
| limit 50
```

For a **parent technique + all its sub-techniques**, OR across both arrays:

```dql-snippet
| filter in("T1110", threat.attack.technique.ids)
      OR iAny(startsWith(threat.attack.subtechnique.ids[], "T1110."))
```

**Coverage breakdown by technique** — `expand Technique = threat.attack.technique.ids` then
`summarize Reports = countDistinctExact(threat.report.id), by:{Technique} | sort Reports desc`.

### By actor / malware family

```dql-snippet
| filter in("CURLY SPIDER", threat.actor.names)
```

Or rank actors/families by report count — `expand Actor = threat.actor.names` (or
`Family = threat.malware.families`), then `summarize Reports = countDistinctExact(threat.report.id), by:{Actor}`.

### By targeted country / industry

Targeting uses `threat.target.countries.names` (full names), `threat.target.countries.iso_codes`
(ISO 3166-1 alpha-2 — use for choropleth maps), and `threat.target.industries` (**plural**).

```dql-snippet
| expand ISO = threat.target.countries.iso_codes
| filterOut isNull(ISO)
| summarize Reports = countDistinctExact(threat.report.id), by: {ISO}
| sort Reports desc
```

> **Field-name gotchas:** the SD-canonical fields are `threat.target.countries.names` /
> `.iso_codes` and `threat.target.industries` (plural). A bare `threat.target.countries` is **not**
> an SD field, and `threat.target.industry` (singular) does not exist — filtering on either matches
> nothing. Some producers omit `.names`; `coalesce(threat.target.countries.names, threat.target.countries)`
> is a defensive fallback only if you know a producer populated the non-standard bare field.

### By TLP (AlienVault) / report type (CrowdStrike)

Vendor-extension fields (no SD counterpart — see [§ Field Nuances](#field-nuances--vendor-extensions)):

```dql-snippet
| filter alienvault.pulse.tlp == "WHITE"        // AlienVault OTX: WHITE | GREEN
```

```dql-snippet
| filter crowdstrike.report.type.name == "Notice"   // CrowdStrike: Notice | Tipper | Periodic Report | Intelligence Report | Recon+
```

### Free-text search (title / tags)

```dql-snippet
| filter matchesValue(threat.report.tags, "*ransomware*") OR contains(threat.report.name, "ransomware", caseSensitive:false)
```

`threat.report.tags` is an array — use `matchesValue()` for it; `threat.report.name` is a string —
use `contains(field, "…", caseSensitive:false)` for case-insensitive substring match. **The
`caseSensitive` argument must be named** (`caseSensitive:false`) — a bare positional third argument
(`contains(field, "…", false)`) is rejected as `TOO_MANY_POSITIONAL_PARAMETERS`.

---

## Threat-Exposure Correlation (IOC → environment)

Checking whether the IOCs, CVEs and techniques in these reports appear in **your** environment
(report → vulnerabilities, detections, logs, spans) is IoC hunting and lives in
**dt-sec-ioc-hunting**: `hunt-security-events.md` § Report-driven correlation for the self-contained join form over
ingested reports, `ioc-intake.md` + the `hunt-*.md` references when the user supplies the IoCs.
The reverse direction (a matched IoC → which reports mention it) is in `dt-sec-contextualization`
`ioc-enrichment.md`. This reference only reads the reports.

---

## Field Nuances & Vendor Extensions

- **Timestamps:** `threat.report.time.created` / `.updated` are `timestamp`-typed; use
  `coalesce(toTimestamp(...), timestamp)` to fall back to ingestion time when null.
- **Targeting:** `threat.target.countries.names` / `.iso_codes` / `threat.target.industries`
  (plural). Avoid bare `threat.target.countries` and singular `threat.target.industry` — not SD fields.
- **Observable counts after `expand`:** always `countDistinctExact(threat.report.id)`, never `count()`.
- **Vendor extensions (additive — no SD counterpart, keep as-is):**
  - AlienVault OTX: `alienvault.pulse.public` (boolean), `alienvault.pulse.tlp` (`WHITE` | `GREEN`).
  - CrowdStrike: `crowdstrike.report.slug`, `crowdstrike.report.type`, `crowdstrike.report.type.id`,
    `crowdstrike.report.type.name` (`Notice` | `Tipper` | `Periodic Report` | `Intelligence Report` | `Recon+`).
- **Raw payload:** `event.original_content` carries the vendor's original report JSON (extension/pull
  integrations); parse with `parse event.original_content, "JSON:raw"` for fields not normalized to SD.

---

## Best Practices

1. **Always dedup by `threat.report.id`** (`sort:{timestamp desc}`) — reports re-ingest on update;
   without dedup, counts and IOC rollups double-count revisions.
2. **Apply the SD-compliance guard** (`filterOut isNull(event.provider) OR isNull(product.name) OR
   isNull(threat.report.id) OR isNull(threat.report.name)`) so partial/non-conformant rows don't skew results.
3. **Never use finding/entity/risk fields** — `finding.*`, `object.*`, `dt.security.risk.level`,
   `dt.smartscape*` are all null on THREAT_REPORT. Do not add them to filters, `by:`, or projections.
4. **Keep threat intel out of the posture/overview streams** — it is a separate intent; a broad
   "what security data do we have?" must not fold in THREAT_REPORT (see the top-of-file callout).
5. **Parent + sub-techniques require an OR** across `threat.attack.technique.ids` and `threat.attack.subtechnique.ids` — they are separate arrays.
6. **Count distinct reports after `expand`** — `countDistinctExact(threat.report.id)`, not `count()`.
7. **No snapshot window** — use `24h` for recent, `7d`+ for overviews; honor explicit windows. Threat intel accumulates; widening looks back further (unlike RVA/KSPM).
8. **Do not correlate reports with the environment here** — report → vulnerabilities / detections / logs / spans is IoC hunting: `dt-sec-ioc-hunting` (`hunt-security-events.md` § Report-driven correlation). Generic log/trace exploration routes to `dt-obs-logs` / `dt-obs-tracing`.
9. **Vendor extensions (`alienvault.pulse.*`, `crowdstrike.report.*`) are valid additive context** — use them for TLP / report-type filters; they have no SD counterpart.
