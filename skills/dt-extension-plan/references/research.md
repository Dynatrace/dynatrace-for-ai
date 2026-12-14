# Research


Floor, always: OTel receivers checked and at least one vendor primary source read. Add sources until they stop yielding new metrics (two agree, a third adds nothing). If the vendor source is unavailable, that is an Open Question, not licence to fill from memory.

## Sourcing rules

1. Every metric carries a Source: a URL, MIB name, or doc section actually read.
2. Label anything unverified `UNVERIFIED — validate against a live system`; never drop it or leave it unmarked.
3. Never invent an OID, MBean name, table/column name or API field. If a doc is paywalled or unavailable, say so.
4. When sources disagree on a name, note both and recommend one.

## Report template

Keep every section and metrics-table column. A non-applicable section reads `Not applicable — {reason}`, not deletion, so "considered and rejected" differs from "forgotten".

````markdown
# Research Report: {Technology}

Vendor: {vendor} · Researched: {YYYY-MM-DD}

## Summary
{3-5 sentences: what it is, recommended datasource, rough metric count, open risks.}

## Recommended datasource
{Datasource and why; collection location REMOTE or LOCAL; rejected alternatives with reasons.
If an OTel path exists, say whether it is preferred.}

## Metrics

### Feature set: {name} (basic | advanced | ...)
{One line: what it covers and why a user would toggle it.}

| Metric key | Display name | Description | Unit | Dimensions | Type | Suggested alert | How to collect | Source |
|---|---|---|---|---|---|---|---|---|
| `net.if.in` | Interface bytes in | ... | Byte | `interface` | count | — | OID `1.3.6.1.2.1.2.2.1.10` | [MIB](url) |
| `session.duration` | Session duration | ... | Second | `session_id` (!) high cardinality | gauge | — | session table | [API](url) |

## Version support
{Versions to support, ideally the vendor's actively supported ones; how determined.}

## Logs
{Log records and fields to collect, with examples, or `Not applicable — {reason}`.}

## Open questions
{Anything needing a live system, vendor contact, or product decision. Do not state a deployment target (Classic, Platform or Both) here; the plan step asks for it.}
````

Table rules:
- **Feature sets:** group metrics by set; expensive or high-volume ones in an advanced set, critical ones basic. A metric in no set is always reported.
- **Metric key and unit:** follow [plan-metrics](plan-metrics.md) (naming, reserved prefixes/suffixes, valid `metadata.unit` enum, `metric.type` values, histograms). Use the enum identifiers (case-sensitive, `Unspecified` when nothing fits), not the lowercase ingest-protocol vocabulary. A coined unit is the same failure as a coined OID.
- **Suggested alert:** a recommendation for a separate alert definition (metric metadata has no threshold field). Direction and value (`above 80`, `below 5`) or `—`. Most rows are `—`; only actionable breaches (health, saturation). Here `—` means no alert; the plan step records it as `none`.
- **High cardinality:** mark in the Dimensions cell with the literal ASCII `(!) high cardinality`, and say why it is needed and the cheaper alternative (server-side aggregation, or an opt-in advanced set). Unbounded: per-session/request IDs, ports, timestamps, free-text labels. Bounded (interface index on fixed hardware, status enum) is fine. The plan step moves each flagged key to its `**High-cardinality dimensions:**` line and removes the marker from the cell.
- **Markdown:** GFM tables, `*italic*` (not `_italic_`, which mangles snake_case keys), fenced code. No inline HTML or multi-line cells. Escape a literal pipe in a cell as `\|`; a bare `|` silently adds a column, even inside backticks.

## Workflow

1. Extract the technology, vendor, deployment context and any named datasource from the input.
2. Choose the datasource (below). If the input names one, focus on it but state in the report when a materially better option exists. PUSH vs PULL stays open: a device pollable over SNMP may have a vendor-recommended REST API exposing far more.
3. Research what the technology exposes (sources below).
4. Write the report with a source for every metric.

## Datasource selection

Work down the list and stop at the first option that can collect the data. The result is a recommendation: the plan step confirms the extension kind with the user, and the report never states it as decided.

1. **An existing OpenTelemetry component** (receiver/exporter). That suggests a **metadata extension**: no datasource, only topology, screens, alerts, dashboards over data ingested elsewhere. Say what settles it, for example that the user confirms the data already arrives. Dynatrace accepts OTLP and ships an OTel Collector.
2. **A declarative datasource.** No Python.
3. **The Python datasource.** Only when neither can collect the data.

Document metrics and logs regardless of the path; the metadata work is identical.

| Datasource | Runs on | Collects | Notes |
|---|---|---|---|
| `snmp` | Remote | Metrics | Poll an SNMP device |
| `snmptraps` | Remote | Trap count metric + log events | Listens on a UDP port |
| `sql*` | Remote | Metrics, logs | Built-in: `sqlOracle`, `sqlServer`, `sqlDb2`, `sqlMysql`, `sqlPostgresql`, `sqlHana`, `sqlSnowflake` |
| `jdbc` | Remote | Metrics, logs | Any DB outside `sql*` (MariaDB, Sybase, Informix, ...); the user uploads the JDBC driver to the ActiveGate |
| `wmi` | Remote and local | Metrics only | Windows via WMI |
| `prometheus` | Remote and local | Metrics | Scrape a Prometheus endpoint |
| `jmx` | Local | Metrics | Java application via JMX |
| `python` | Remote and local | Metrics, logs, events | Last resort; custom code |

Remote = ActiveGate (REMOTE), local = OneAgent on the host (LOCAL). Prefer REMOTE for network devices, appliances, managed services, or one collector covering many targets; LOCAL when the signal exists only on the host (JMX endpoint, local process, host-local WMI). Where either works (WMI, Prometheus), recommend one and say why; the report must state the collection location because the plan cannot be written without it. The deployment target (Classic, Platform or Both) is not a research output: the plan step asks for it.

Log needs decide the shape:

| Logs needed and the technology is | Use |
|---|---|
| a database | `sql*` or `jdbc` (both ingest logs) |
| an SNMP device | `snmptraps`, not `snmp` |
| a Windows system | `wmi` cannot do logs: `python` |
| anything else | `python` is the only general-purpose log route |

Needing logs does not by itself force Python; rule out `sql*`/`jdbc`/`snmptraps` first.

### `snmptraps`

Prefer over `snmp` when the signal is asynchronous notifications. ActiveGate only; binds a configured UDP port; emits one metric (traps captured per interval). With the **Events** feature set enabled it sends trap records to log ingest: device IP, OID translated via MIB files, trap message, `event.type=LOG`, `log.source=snmptraps`, `loglevel=NONE`, `snmp.version` (`1`/`2c`/`3`), and all variable bindings. Research value is in documenting which traps matter and their variable bindings: treat it as a logs/events design.

## MINT and key-collision facts

Rarely needed; use when a key collides with a reserved suffix or the exact ingest line format matters.

- Metadata lines accept exactly three keys: `dt.meta.displayName`, `dt.meta.description`, `dt.meta.unit` (the wire `unit` uses the lowercase ingest vocabulary, unlike the extension `metadata.unit` enum). Types on the wire: `count`, `gauge`, `histogram`.
- Line forms: payload `key,dim=val ... value [timestamp]`; metadata `# key type dt.meta.unit=...`; resource line `+ dim=val,...`. Payload may be `gauge,min=,max=,sum=,count=` or `count,delta=`.
- Metric-selector (Metrics v2) ingest renames misleading suffixes: a count named `x.gauge` becomes `x.gauge.count`; a gauge named `x.count` becomes `x.count.gauge`. Grail-only ingest does not apply this renaming.
- Grail-key renaming when a reserved suffix does not match the ingested type: the key is kept and extended. Sketch data appends `.sketch`, histogram data appends `.hist` (`x.count` as histogram becomes `x.count.hist`; `x.summary` as sketch becomes `x.summary.sketch`). A gauge or count whose key ends `.sketch`, `.hist` or `.histogram` appends `.summary` (`x.hist.summary`). Matching type and suffix is unchanged; `.gauge`/`.count`/`.summary` on a gauge or count are unchanged. Practical rule: never end a key with a reserved suffix unless the type matches.
- Dimension keys clashing with semantic keys get `orig.` prefixed, case-insensitively (`metric.KEY` stored as `orig.metric.KEY`); avoid dimension keys equal to `metric.key`, `value`, `timeframe`, `timestamp`, or starting with `dt.system.`.
- Grammar essentials: identifier starts `[A-Za-z_]`, rest printable ASCII (escape `,` and `\`); dimension values are boolean, number, string, quoted string, or a bracketed list of quoted strings; numbers may be scientific; timestamps are unsigned integers.


Turns a technology description (optionally with sample data) into a research report: which datasource to use, and exactly which metrics, dimensions, units, feature sets and log records to collect. The report is the input to the plan step ([plan](plan.md)). Prerequisite: a named technology; without one there is nothing to research.

The report is a Markdown file written to the working directory as `{technology}-research.md`. Out of scope: extension code and YAML, topology/entity design, dashboards, alert files (the report only recommends alerts).

**Research, not recall.** Every metric key, SNMP OID, JMX MBean, SQL query and API field must come from a source actually read. A plausible OID generated from memory is worse than an omission: it gets built and fails on real systems.

## Sources

| Source | Use for |
|---|---|
| Vendor docs, MIBs, API references | Authoritative names, OIDs, units, payloads, versions |
| [OpenTelemetry receivers](https://opentelemetry.io/docs/collector/components/receiver) / [exporters](https://opentelemetry.io/docs/collector/components/exporter) | Whether an OTel path exists; check before designing a datasource extension |
| [Prometheus exporters](https://prometheus.io/docs/instrumenting/exporters/) | Metric sets and naming |
| Existing open-source extensions and integrations for the technology | Prior art, conventions |
