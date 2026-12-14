# Deep Links — Findings, Entities and Notebooks in Reports

> **Scope:** build clickable Dynatrace links for a security report (email, chat answer, document): a finding opened
> by its event in the app that owns it, an affected entity opened in its explorer, and a Notebook that reproduces a
> summary. Load it when a report lists findings or entities, or the caller asks for links. It does not say which
> findings to query — see the capability references in [SKILL.md](../SKILL.md).

> **Link fields from a query are copied, never built.** When a query returns link fields (the ranked tail's
> `TopItems[].path`, `TopItems[].topEntities[].path` and `TopEntities[].path`, see [common-patterns.md § Ranked summary tail](common-patterns.md#ranked-summary-tail);
> the `NotebookPath` of the [Notebook encoder](#notebook-link-encoder); or any `topEntities[].path`), the report writes
> `<environment-url>` + the field character by character and builds nothing: no decoding, re-encoding, shortening or
> retyping, and no link for an entity whose `path` is null (its name stays plain text). The tables and the encoding rules
> below are for queries that return only ids, and the DQL in [Building links in DQL](#building-links-in-dql) implements them.

## Rules

1. **Link only what a query returned.** The ID in a link is copied exactly from a result row. Never build an ID, never
   guess a path, and never link an entity type that is not in the entity table below.
2. **Show names, not IDs.** The visible link text is the finding title or the entity name; the ID appears only inside
   the URL. Return the name in the same query as the ID. Entity names: see
   [dt-sec-contextualization entity-enrichment.md](../../dt-sec-contextualization/references/entity-enrichment.md).
   Show an ID as text only when no name exists, and say the name is unavailable.
3. **Base URL.** With a caller-supplied environment URL, an absolute link is `<environment-url>` + path (drop a
   trailing `/`). Without one, write the path alone, starting with `/ui/`; never invent a host name. The one exception is a
   finding link that is an **app route** (`/ui/apps/…`, the finding branch of the [link builder](#link-builder-for-ids-a-query-returned)):
   it is emitted only with an environment URL, and without one the builder returns `null` and the finding title stays plain text.
4. **No verified path, no link.** Write the name as plain text. Leave a link out rather than emit one you are unsure of.
5. **Escape an id before it goes into a string, then percent-encode.** A `finding.id` is vendor-reported and can be a URL or carry
   `"`, `\`, `&`, `+`, `?`, `#` or spaces. Where the id sits inside a quoted string (the JSON payload of an intent, the quoted value of
   an app filter), first escape `\` as `\\` and `"` as `\"` (and, in a JSON payload, every control character such as a newline), then
   `encodeUrl()` the whole payload: a raw id changes the filter value or breaks the URL. `encodeUrl()` writes a space as `+`, so replace `+` with `%20` after encoding (the `+` of the id itself is already `%2B`).
   The expressions below do both.

> **Why intent routes.** Without an `environment-url` (an Assist chat has none) a report link is the path alone, starting `/ui/`. Assist rewrites a root-relative
> **app route** (`/ui/apps/<app-id>/…`) onto its own app (`/ui/apps/dynatrace.davis.copilot/apps/<app-id>/…`), so that link does not open
> (observed 2026-12-04, wis70100). A platform **intent route** `/ui/intent/<app-id>/<intent-id>#<percent-encoded JSON payload>` is left
> alone (the Notebook links open), and the platform resolves it to the owning app's page. Every entity link and every finding link built
> from `EventId` and `EventTs` is an intent route. The only app-route link is the hunting builder's finding link (a hunting leg returns a
> `FindingId`, not the event the finding intents need): it opens only from an absolute link, so the builder returns it only with an
> environment URL.

## Finding links

A finding is opened by the **event** that reported it: its `event.id` and that event's `timestamp` as epoch milliseconds, which the
report rows carry as `EventId` and `EventTs` (the kept, latest event of the finding: both come from the same row, see
[SKILL.md § Report rows](../SKILL.md#report-rows-building-blocks-for-reports)). The link has **no timeframe**: the intent opens the
event by id and timestamp, so a finding older than an app's default window still opens. The payload is compact JSON, percent-encoded
once (`encodeUrl()` of the compact text; it has no spaces).

| Category | Intent | Payload |
|---|---|---|
| Vulnerability (`VULNERABILITY_FINDING`, Dynatrace RVA and external) | `/ui/intent/dynatrace.security.vulnerabilities/view_vulnerability_finding_via_id` | `{"event.id":"<event-id>","timestamp":<epoch-ms>,"event.type":"VULNERABILITY_FINDING"}`: the timestamp is a **number**, unquoted |
| Detection (`DETECTION_FINDING`, RAP, Automated Detections and external) | `/ui/intent/dynatrace.security.threats.exploits/view-detection-finding` | `{"event.id":"<event-id>","timestamp":"<epoch-ms>","event.type":"DETECTION_FINDING"}`: the timestamp is a **string** |
| Compliance (`COMPLIANCE_FINDING`, SPM and external) | `/ui/intent/dynatrace.security.posturemanagement/view-compliance-finding` | `{"finding.id":"<finding-id>","event.type":"COMPLIANCE_FINDING"}`: no timestamp |

**The finding must be one the app can show.** For an ingested (external) finding the Vulnerabilities app lists it only when it carries every SD-required field
(`event.id`, `event.provider`, `finding.type`, `dt.security.risk.level`, `dt.security.risk.score`, `finding.id`, `finding.title`,
`object.id`, `object.type`, `finding.time.created`: the check in [vulnerabilities-external.md](vulnerabilities-external.md)).
That list is not the rule for Dynatrace RVA findings: `finding.type` is null on every native RVA finding of four tenants checked, so native rows are not run through it and
count as linkable. A native finding with a null `event.provider` (see [data-model.md](data-model.md); not seen on those four tenants) was not tested, and neither was whether the app lists it. An external finding can miss one (for example Amazon ECR rows with a null `finding.type`) and then
the link opens an empty app: keep such a finding in the report as plain text. The external vulnerability rows carry `FindingLinkable` (true when
every required field is present); the [ranked summary tail](common-patterns.md#ranked-summary-tail) takes the sample finding of an item only from
linkable rows, so an item whose findings are all incompatible has no `EventId` and its finding path is `null` (the finding link expressions
return `null` when `EventId`, or `FindingId` for compliance, is null). For findings listed outside the report rows, run the check of
[vulnerabilities-external.md](vulnerabilities-external.md) for the listed ids (add `in(finding.id, {<finding-ids>})`, each id escaped as in
rule 5, and the window of the producing query) and link only the `finding.id` values it returns.

The link is the intent, then `#`, then the encoded payload. The three payloads are not interchangeable: vulnerabilities and detections
key on the event and type the timestamp differently, compliance keys on `finding.id`. The three expressions are in
[Building links in DQL](#building-links-in-dql).

## Entity links

An entity opens on its **own detail page** through the intent of its type. The route is `/ui/intent/<intent>#<payload>`, the payload a one-key JSON
object around the id (ids hold only letters, digits, `_` and `-`, so the encoded text needs no `encodeUrl()`). The type is the part of the id before the first `-`:

| Linkable type (id prefix) | Intent | Payload |
|---|---|---|
| `HOST` | `dynatrace.infraops/view_host` | `{"meId":"<id>"}` |
| `PROCESS` (classic `PROCESS_GROUP_INSTANCE-…` is the same process, see below) | `dynatrace.infraops/view_smartscape_process` | `{"nodeId":"<id>"}` |
| `K8S_CLUSTER`, `K8S_DEPLOYMENT`, `K8S_NODE`, `K8S_POD`, `CONTAINER` | `dynatrace.kubernetes/view-node-<TYPE>` (the type of the id, for example `view-node-K8S_POD`) | `{"nodeId":"<id>"}` |
| `AWS_EC2_INSTANCE` | `dynatrace.clouds/view_aws_service` | `{"nodeId":"<id>"}` |
| `PROCESS_GROUP` (classic id as it is; the [link builder](#link-builder-for-ids-a-query-returned) only) | `dynatrace.infraops/view_process_group` | `{"meId":"<id>"}` |

The link shapes of this section and of the [finding table](#finding-links) were copied from the apps in a real environment ([Verification status](#verification-status)).
A type without a dedicated page would fall back to the generic Smartscape intent `dynatrace.smartscape/view_topology_in_context` (payload `{"id":"<id>"}`), which lands on
the Smartscape app, not on a detail page; every type above has a page, so nothing uses the fallback today.

No link shape exists for other entity types (for example the other AWS and Azure resource types, other Kubernetes workload types such as
StatefulSets, DaemonSets and Jobs, Kubernetes roles, hostnames). Security problems are not yet a generally available entity type, so
they have no link either: write the name as plain text.

### Resolve classic ids before linking

The paths above take 3rd-generation (Smartscape) ids. Findings often carry classic ids (`affected_entity.id`, `object.id`).
A leg built with the entity tail ([SKILL.md § Entity tail](../SKILL.md#entity-tail-top-entities-per-entity-type-with-smartscape-ids))
already returns Smartscape ids; use the lookup below only for ids a query did not resolve (for example a single entity).
Resolve every listed entity in **one lookup** through `id_classic` on `smartscapeNodes` (all ids of the report together).
Decide whether an id needs it by the **field that supplied it**, never by its prefix: a classic and a Smartscape `HOST-…` id have the
same shape (`HOST-` and 16 hex digits). Ids from `dt.smartscape_source.id`, `dt.smartscape.*` or the entity tail's Smartscape
columns are Smartscape ids and skip the lookup; ids from `affected_entity.id`, `related_entities.*` or `object.id` are classic until a
lookup shows otherwise (a row where `id` equals the id, not only `id_classic`, proves it is already a Smartscape id).

```dql-template
smartscapeNodes "PROCESS", "K8S_NODE", "K8S_POD", "K8S_DEPLOYMENT", "K8S_STATEFULSET", "CONTAINER", "HOST", "K8S_CLUSTER"
| filter in(id_classic, {<classic-id-list>})
| fields id, id_classic, type, name, k8s.cluster.name
```

`<classic-id-list>` is the quoted ids, comma-separated (for example `"KUBERNETES_NODE-ABC", "CLOUD_APPLICATION-DEF"`). Insert only ids
that match `<TYPE>-<16 hex digits>` (`[A-Z0-9_]+-[0-9A-F]{16}`) and skip every other value: `object.id` of an external finding is
vendor-reported, and a value with a `"` would break out of the quoted literal. For an id you keep, escape `\` and `"` anyway (rule 5).
Link the returned `id` with the path of its `type` when that type is in the [entity table](#entity-links); show the returned `name`. A
classic id that returns no row, or a type outside the table (StatefulSets), stays plain text.

| Classic id as findings carry it (`object.type`) | Smartscape type |
|---|---|
| `PROCESS_GROUP_INSTANCE-…` | `PROCESS` |
| `KUBERNETES_NODE-…` | `K8S_NODE` |
| `CLOUD_APPLICATION_INSTANCE-…` | `K8S_POD` |
| `CLOUD_APPLICATION-…` (`KUBERNETES_DEPLOYMENT`) | `K8S_DEPLOYMENT` |
| `CLOUD_APPLICATION-…` (`KUBERNETES_STATEFUL_SET`) | `K8S_STATEFULSET` |

Never derive one id from the other: the hex suffix is shared only for processes. For nodes, pods and workloads it differs
(`KUBERNETES_NODE-BB2DFF7805CCE8C0` is `K8S_NODE-94A5D7C814DE9393`), so only the lookup gives the id the link needs.

## Notebook link for a summary

A Notebook link under a summary section lets the reader re-run exactly the query behind its numbers.
The [Notebook link encoder](#notebook-link-encoder) produces it in DQL; the rules below say what it encodes.

- Path: `/ui/intent/dynatrace.notebooks/view-query#<encoded payload>`.
- Payload: the JSON object `{"title": "<short title>", "dt.query": "<query>"}`, where `<query>` is the text of the
  summarizing query you ran for that section, as a JSON string (every `\`, `"` and control character escaped, so a newline is `\n` and a
  tab `\t`). Never put in a query you did not run.
- Encoding: percent-encode the whole payload, every character other than letters, digits, `-`, `_`, `.` and `~`:
  including `"`, `(`, `)`, `\`, `{`, `}`, `:`, `,`, `|`, `=`, spaces and the `\n` and `\t` sequences. The result is one line
  with no spaces or raw quotes.

Worked example. The query is the open-findings snapshot of
[vulnerabilities-dynatrace.md § Snapshot counts by risk level](vulnerabilities-dynatrace.md#snapshot-counts-by-risk-level) (the
latest `30m`, deduplicated by `finding.id`, muted vulnerabilities excluded, `<risk-levels>` set to `"CRITICAL"`), so its counts are
distinct open findings and not event emissions:

```
fetch security.events, from:now()-30m
| filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
| filter event.type == "VULNERABILITY_FINDING" and product.name == "Runtime Vulnerability Analytics"
| dedup {finding.id}, sort:{timestamp desc}
| filter in(dt.security.risk.level, {"CRITICAL"})
| lookup [
    fetch security.events, from:now()-30m
    | filter (dt.openpipeline.source == "built-in-security-events" or isNull(dt.openpipeline.source))
    | filter event.type == "VULNERABILITY_STATE_REPORT_EVENT" and event.level == "VULNERABILITY"
    | dedup {vulnerability.id}, sort:{timestamp desc}
    | fields vulnerability.external_id, muteStatus = vulnerability.mute.status
  ], sourceField:vulnerability.id, lookupField:vulnerability.external_id, prefix:"sr."
| filter isNull(vulnerability.mute.status) or vulnerability.mute.status != "MUTED"
| filter isNull(sr.muteStatus) or sr.muteStatus != "MUTED"
| summarize { Findings = count(), Vulnerabilities = countDistinctExact(vulnerability.id), AffectedEntities = countDistinctExact(object.id) }, by:{dt.security.risk.level}
| sort dt.security.risk.level asc
```

with the title `Open critical findings by risk level` becomes

`%7B%22title%22%3A%22Open%20critical%20findings%20by%20risk%20level%22%2C%20%22dt.query%22%3A%22fetch%20security.events%2C%20from%3Anow%28%29-30m%5Cn%7C%20filter%20%28dt.openpipeline.source%20%3D%3D%20%5C%22built-in-security-events%5C%22%20or%20isNull%28dt.openpipeline.source%29%29%5Cn%7C%20filter%20event.type%20%3D%3D%20%5C%22VULNERABILITY_FINDING%5C%22%20and%20product.name%20%3D%3D%20%5C%22Runtime%20Vulnerability%20Analytics%5C%22%5Cn%7C%20dedup%20%7Bfinding.id%7D%2C%20sort%3A%7Btimestamp%20desc%7D%5Cn%7C%20filter%20in%28dt.security.risk.level%2C%20%7B%5C%22CRITICAL%5C%22%7D%29%5Cn%7C%20lookup%20%5B%5Cn%20%20%20%20fetch%20security.events%2C%20from%3Anow%28%29-30m%5Cn%20%20%20%20%7C%20filter%20%28dt.openpipeline.source%20%3D%3D%20%5C%22built-in-security-events%5C%22%20or%20isNull%28dt.openpipeline.source%29%29%5Cn%20%20%20%20%7C%20filter%20event.type%20%3D%3D%20%5C%22VULNERABILITY_STATE_REPORT_EVENT%5C%22%20and%20event.level%20%3D%3D%20%5C%22VULNERABILITY%5C%22%5Cn%20%20%20%20%7C%20dedup%20%7Bvulnerability.id%7D%2C%20sort%3A%7Btimestamp%20desc%7D%5Cn%20%20%20%20%7C%20fields%20vulnerability.external_id%2C%20muteStatus%20%3D%20vulnerability.mute.status%5Cn%20%20%5D%2C%20sourceField%3Avulnerability.id%2C%20lookupField%3Avulnerability.external_id%2C%20prefix%3A%5C%22sr.%5C%22%5Cn%7C%20filter%20isNull%28vulnerability.mute.status%29%20or%20vulnerability.mute.status%20%21%3D%20%5C%22MUTED%5C%22%5Cn%7C%20filter%20isNull%28sr.muteStatus%29%20or%20sr.muteStatus%20%21%3D%20%5C%22MUTED%5C%22%5Cn%7C%20summarize%20%7B%20Findings%20%3D%20count%28%29%2C%20Vulnerabilities%20%3D%20countDistinctExact%28vulnerability.id%29%2C%20AffectedEntities%20%3D%20countDistinctExact%28object.id%29%20%7D%2C%20by%3A%7Bdt.security.risk.level%7D%5Cn%7C%20sort%20dt.security.risk.level%20asc%22%7D`

Decoding that text (`json.loads(urllib.parse.unquote(text))`) returns the title and exactly the query above.

## Building links in DQL

A query that ranks findings returns its links itself, so the report copies them. The expressions below are what the
placeholders `<entity-path-expression>` of the
[Entity tail](../SKILL.md#entity-tail-top-entities-per-entity-type-with-smartscape-ids) and of the
[ranked summary tail](common-patterns.md#ranked-summary-tail), and `<finding-path-expression>` of the latter, take; the Notebook link comes from a separate call.

#### Link fields

**Entity link.** `EntityKey` is `toString(coalesce(dt.smartscape_source.id, object.id))` (`dt.smartscape_source.id` is a
`smartscape_id` type: `toString()` it **before** splitting it, which returns null on the raw field). `EntityLinkable` is
`isNotNull(dt.smartscape_source.id)`: the key is a Smartscape id only when it came from that field. When it fell back to `object.id` it can be
a classic id (a classic and a Smartscape `HOST-…` id share the shape), so such an entity stays plain text; resolve it first as in
[Resolve classic ids before linking](#resolve-classic-ids-before-linking) if a link is wanted. One `in()` on the id prefix picks the
linkable types of the [entity table](#entity-links) (the Kubernetes types share one intent name built from the type, `HOST` and `PROCESS_GROUP` take `meId` where the others take `nodeId`); any other type ends in `null`, so the expression never returns a half-built path.

```dql-snippet
if(EntityLinkable and in(splitString(EntityKey, "-")[0], {"HOST", "PROCESS", "K8S_NODE", "K8S_CLUSTER", "K8S_DEPLOYMENT", "K8S_POD", "CONTAINER", "AWS_EC2_INSTANCE"}), concat("/ui/intent/", if(startsWith(EntityKey, "HOST-"), "dynatrace.infraops/view_host", else: if(startsWith(EntityKey, "PROCESS-"), "dynatrace.infraops/view_smartscape_process", else: if(startsWith(EntityKey, "AWS_EC2_INSTANCE-"), "dynatrace.clouds/view_aws_service", else: concat("dynatrace.kubernetes/view-node-", splitString(EntityKey, "-")[0])))), "#%7B%22", if(startsWith(EntityKey, "HOST-"), "meId", else: "nodeId"), "%22%3A%22", EntityKey, "%22%7D"), else: null)
```

**Finding link.** The intent of the [finding table](#finding-links) with its encoded payload. `EventId` and `EventTs` are the
`event.id` and `unixMillisFromTimestamp(timestamp)` of the kept event, `FindingId` the `finding.id` (compliance only). `EventId` and
`FindingId` are vendor-reported for external findings, so each expression builds the payload with `toString(record(...))` (the Notebook
encoder's method below): it escapes `\`, `"`, newlines, tabs and every other control character, and writes the last as `\xHH`, which JSON
does not allow, so the expression turns that form into `\u00HH` (escaped backslash pairs are set aside during that step, so an id that
itself contains `\x` is preserved). `encodeUrl()` of that payload gives the percent-encoded text the intent takes, with `+` written as
`%20` (tested on live-demo with ids holding a quote, a backslash, a literal `\x41`, a newline, a tab, a control character, a space and a
plus: each payload parses as JSON and returns the id unchanged). The JSON has a space after each comma, which a JSON parser ignores. The timestamp is a
number for vulnerabilities and a string for detections, as the intents take it. One expression per category:

Vulnerabilities:

```dql-snippet
if(isNull(EventId), null, else: concat("/ui/intent/dynatrace.security.vulnerabilities/view_vulnerability_finding_via_id#", replaceString(encodeUrl(replaceString(replaceString(replaceString(toString(record(`event.id` = EventId, timestamp = EventTs, `event.type` = "VULNERABILITY_FINDING")), "\\\\", "\u0000"), "\\x", "\\u00"), "\u0000", "\\\\")), "+", "%20")))
```

Compliance:

```dql-snippet
if(isNull(FindingId), null, else: concat("/ui/intent/dynatrace.security.posturemanagement/view-compliance-finding#", replaceString(encodeUrl(replaceString(replaceString(replaceString(toString(record(`finding.id` = FindingId, `event.type` = "COMPLIANCE_FINDING")), "\\\\", "\u0000"), "\\x", "\\u00"), "\u0000", "\\\\")), "+", "%20")))
```

Detections:

```dql-snippet
if(isNull(EventId), null, else: concat("/ui/intent/dynatrace.security.threats.exploits/view-detection-finding#", replaceString(encodeUrl(replaceString(replaceString(replaceString(toString(record(`event.id` = EventId, timestamp = toString(EventTs), `event.type` = "DETECTION_FINDING")), "\\\\", "\u0000"), "\\x", "\\u00"), "\u0000", "\\\\")), "+", "%20")))
```

#### Notebook link encoder

A Notebook link under a report section lets the reader re-run the query behind its numbers. It is produced by a **separate
`execute-dql` call per section after the report queries ran**, never inside a report query: one `record`, `q` is the query
text **exactly as it ran** (copy it from the result's `metadata.grail.query`; an executor that returns no metadata, such as `dtctl query -o json`, has none: copy the exact text of the query that was sent, byte for byte, never a retyped or reformatted copy) and the title. Both are escaped to valid JSON by
`toString(record(...))`: it escapes `\`, `"`, newlines, tabs, carriage returns and the other control characters, and writes the
last as `\xHH`, which JSON does not allow, so the template turns that form into `\u00HH` (escaped backslash pairs are set aside
during that step, so a query that itself contains `\x` is preserved). Send the calls
of all sections in the same turn. One call per section, because the tool result echoes the query text: three long report
queries in one call returned about 58k characters, over a tool-result limit, while one query per call stays near 27k. Each
call scans no data. Copy the `NotebookPath` of each result as it is.

```dql-template
data record(title = "<title>", q = """<query>""")
| fieldsAdd p = toString(record(title = title, dt.query = q))
| fieldsAdd payload = replaceString(replaceString(replaceString(p, "\\\\", "\u0000"), "\\x", "\\u00"), "\u0000", "\\\\")
| fields title, NotebookPath = concat("/ui/intent/dynatrace.notebooks/view-query#", replaceString(encodeUrl(payload), "+", "%20"))
```

#### Link builder for ids a query returned

A hunting query returns one row per entity with Smartscape ids and one sample `FindingId`, not link fields. One separate
`execute-dql` call turns all of them into links: `data record` rows, one per id the report lists (copy each id exactly
from a result row), and the same entity expression as above. It scans no data (0 bytes, validated on wis70100) and is sent in the
same turn as the Notebook encoder calls. Copy each `Path`; an id of an unlinkable type returns `null`, and its entity
stays plain text. `kind = "entity"` takes a Smartscape id (`PROCESS-…`, `HOST-…`, `K8S_…-…`, `CONTAINER-…`,
`AWS_EC2_INSTANCE-…`, or a classic `PROCESS_GROUP-…`); `kind = "finding"` takes a `finding.id` with `category` set to
`vulnerabilities` or `detections`.

**Entity links are intent routes; finding links in this builder are app routes** (a hunting leg returns `FindingId` only, not the event
the finding intent needs). An app route does not open from an Assist chat, only from an absolute link in an email or a workflow report,
so the builder returns a finding link only when `<has-environment-url>` is `true`. Set it to `true` when the caller supplied an
environment URL (the report then writes `<environment-url>` + `Path`) and to `false` otherwise: every finding `Path` is then `null` and the
finding title stays plain text (rule 3). Entity paths do not depend on it.

A finding record carries the **window of the query that produced it** in `window` (the app opens on that timeframe, and a finding
outside it cannot be found): the duration of the leg's `from:now()-<window>` (`30m`, `24h`, `7d`), as written there. When the leg ran on
an interval that is not relative to now (an event-anchored or historical interval), use a duration that reaches back past the start
of that interval (whole days, rounded up). An entity record has `window = ""`. `window` is a duration (digits and `m`, `h` or `d`),
never free text.

```dql-template
data <records>
| fieldsAdd HasEnvironmentUrl = <has-environment-url>
| fieldsAdd FindingKey = replaceString(replaceString(key, "\\", "\\\\"), "\"", "\\\"")
| fieldsAdd Path = if(kind == "entity",
    if(in(splitString(key, "-")[0], {"HOST", "PROCESS", "PROCESS_GROUP", "K8S_NODE", "K8S_CLUSTER", "K8S_DEPLOYMENT", "K8S_POD", "CONTAINER", "AWS_EC2_INSTANCE"}), concat("/ui/intent/", if(startsWith(key, "HOST-"), "dynatrace.infraops/view_host", else: if(startsWith(key, "PROCESS-"), "dynatrace.infraops/view_smartscape_process", else: if(startsWith(key, "PROCESS_GROUP-"), "dynatrace.infraops/view_process_group", else: if(startsWith(key, "AWS_EC2_INSTANCE-"), "dynatrace.clouds/view_aws_service", else: concat("dynatrace.kubernetes/view-node-", splitString(key, "-")[0]))))), "#%7B%22", if(startsWith(key, "HOST-") or startsWith(key, "PROCESS_GROUP-"), "meId", else: "nodeId"), "%22%3A%22", key, "%22%7D"), else: null),
    else: if(HasEnvironmentUrl and category == "vulnerabilities", concat("/ui/apps/dynatrace.security.vulnerabilities/findings?perspective=Overview&sort=finding.time.created%3Adescending&tf=", encodeUrl(concat("now()-", window, ";now()")), "#filtering=", replaceString(encodeUrl(concat("\"Finding ID\" = \"", FindingKey, "\"")), "+", "%20")),
      else: if(HasEnvironmentUrl and category == "detections", concat("/ui/apps/dynatrace.security.threats.exploits/?perspective=Overview&sort=finding.time.created%3Adescending&tf=", encodeUrl(concat("now()-", window, ";now()")), "#filtering=", replaceString(encodeUrl(concat("\"Finding ID\" = \"", FindingKey, "\"")), "+", "%20")), else: null)))
| fields kind, key, Path
```

`<records>` is the rows, comma-separated and `<has-environment-url>` is `true` or `false` (a `false` makes DQL warn that the
finding branch can only return null: expected). For example
`record(kind = "entity", key = "PROCESS-581CA4C652420392", category = "", window = ""), record(kind = "finding", key = "<finding-id>", category = "vulnerabilities", window = "24h")`.
The key of a finding record is the raw `finding.id`: the template escapes it for the quoted filter value and percent-encodes it
(rule 5). A hand-typed chain easily loses a closing parenthesis and then fails to parse: copy the template and change only `<records>` and `<has-environment-url>`.

## Verification status

The intent routes and their payload shapes (the three finding intents and the entity intents) were copied from the apps in a real
environment (author-reported) and cross-checked against the intent registry of a Dynatrace dev tenant (wis70100, 2026-12-04). The vulnerability finding
intent opens the finding in the Vulnerabilities app. The author opened the entity intents of the nine types of the entity table and each landed on the
detail page of the entity (host explorer, process, process group, Kubernetes cluster / deployment / node / pod / container, AWS EC2 instance). The author opened the `PROCESS_GROUP` intent separately (the process-group page of a demo process group). The expression and the builder template were run on `demo-live`: they return
the detail paths and `null` for any other type (for example `K8S_DAEMONSET`) and for a non-linkable entity. The detection timestamp is a string of epoch milliseconds, the form the
security dashboards ship. The `id_classic` lookup and the type table above were run on a dev tenant (2026-11-26): all five classic ids
resolved to the Smartscape id and name of the same object. The finding apps do not take a timeframe from these links; the intent opens the
event by id and timestamp. No link shape exists for the entity types outside the entity table, so they have no link (rule 4).
The builder's finding branch is the app route of 2026-11-11 (copied from working URLs on a dev tenant); it does not open from an Assist chat,
so it is emitted only with an environment URL. Intent ids and payloads can change between releases; if a link stops opening, a maintainer
re-checks the intent registry with the full local dtctl CLI (`dtctl get intents`; the server dtctl subset has no `intent` resource, so the agent does not run it)
before editing this file.
