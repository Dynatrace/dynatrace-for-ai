# Screen design: what good looks like

Best practice for the content of platform screens. Schema rules and shapes are in [screens-platform](../screens-platform.md), which wins where they differ; colours, status levels and the chart chooser are in [visual-design](../visual-design.md). The examples use `custom:dummy-demo` (node `DUMMY_DEMO_SERVICE`, metrics `dummy.demo.queue.length`, `dummy.demo.response.time`, `dummy.demo.requests`) and validate against the schema bundle.

## Contents
- [Answer three questions first](#answer-three-questions-first)
- [Inventory](#inventory)
- [Overview tab](#overview-tab)
- [Deeper tabs](#deeper-tabs)
- [Showing status](#showing-status)
- [Charts](#charts)
- [Examples](#examples)

## Answer three questions first

A screen is good when it answers, in this order: is it healthy, what is it doing, where is the problem. Every chart earns its place by answering one of these; a metric that answers none stays out of the screen.

## Inventory

- Columns: `name`, health alerts, then 2-4 metric columns that rank entities by trouble (current state, a rate, a latency), then metadata. Put metric columns in the `health` perspective and every attribute in `metadata`.
- A numeric column pairs a current value with a sparkline column for the trend; right-align numbers with `type: number` and a `unitRenderer`.
- Make the sortable column the one a user would triage by (errors, queue, latency), not alphabetical order.
- One chart above the table (state or a key metric across all nodes, one series per node via `getNodeName()`) gives the fleet shape at a glance. Do not repeat what the table shows.
- Filters: `name` plus any attribute people narrow by. No filter for a field that has one value.

## Overview tab

- Three to six charts, answering the three questions top to bottom: state or availability, throughput, latency, then errors.
- No sections. It must fit above the fold, so everything on it is worth seeing without scrolling.
- Current state is a `SINGLE_VALUE` (collapse the series with `| fieldsAdd x=array(arrayLast(x))`); anything that changes is a timeseries. Put single values in their own `chart-group` with `mode: "COMPACT"` (a KPI row above the trends): in a `NORMAL` group a single value repeats the chart title as large text. A `COMPACT` group drops every non-`SINGLE_VALUE` chart, so never mix them.
- Gate the tab on its key metric (`conditionContext`); never render empty charts.

## Deeper tabs

- Name a tab for the question it answers (`Latency`, `Queue`, not the technology name). Merge tabs that would hold fewer than four charts.
- Use `sections` to group related charts once a tab has more than a few; every chart then carries a `sectionId`. Order sections worst-first.
- Related entities go in a `dql-table` with linked names ([screens-platform](../screens-platform.md#related-entity-dql-table)).
- Put `Properties` second and `Events` last.

## Showing status

- Map each state value to a status level ([visual-design](../visual-design.md#mapping-a-state-value-to-a-level)); chart a state metric as a bar timeseries with `seriesOverrides` ([patterns](patterns.md#statestatus-charts--color-per-state-value-using-seriesoverrides)).
- A "bad" counter (errors, failures, timeouts) is a bar in the Critical token, alone on its chart or clearly named; do not colour healthy series red.
- Colour never carries meaning alone: the state name stays visible in the legend or a column.
- Colour only what needs attention. A screen where everything is coloured shows nothing.

## Charts

- Name every chart for what it measures, with the unit visible (axis, legend or title). Use `displayName`, not the raw metric key.
- Legends are hidden by default. Set `visualization.globalProperties.hideLegend: false` on charts with several named series (states, services) so colours can be read.
- A `CATEGORICAL_CHART`, pie or donut query must return a `timeframe` (or `timestamp`) field next to the category and value, or it fails with "Could not find timeframe or timestamp". A `data` query has none: derive the rows from a `timeseries` and keep `timeframe`.
- Keep a chart to about five series. Group by the smartscape dimension plus a readable label, never raw ids.
- One scale per chart: latency and throughput are two charts.
- Choose by the question: bar for events and zero-is-healthy counts, line for continuous measures, area only for parts of a total, single value for "now", donut only for a few shares at one moment ([visual-design](../visual-design.md#choosing-a-chart)).
- Scope every detail-page chart to the entity (`toSmartscapeId($(entityId))`); inventory charts group by node instead.

## Examples

Overview charts for `DUMMY_DEMO_SERVICE`: a `COMPACT` KPI group with the current queue as a single value, then a `NORMAL` group with response time as a line and requests as a bar (zero is the baseline).

```json
{ "type": "chart-group", "id": "dd-overview-kpis", "cardTitle": "Current state", "mode": "COMPACT",
  "charts": [
    { "id": "dd-overview-kpis-chart-0", "displayName": "Queue length",
      "dqlQuery": "timeseries q=avg(`dummy.demo.queue.length`), by:{`dt.smartscape.dummy_demo_service`}, filter:{`dt.smartscape.dummy_demo_service` == toSmartscapeId($(entityId))}\n| fieldsAdd q=array(arrayLast(q))",
      "visualization": { "type": "SINGLE_VALUE" } } ] }
```

```json
{ "type": "chart-group", "id": "dd-overview-charts", "cardTitle": "Service overview", "mode": "NORMAL", "searchEnabled": true,
  "charts": [
    { "id": "dd-overview-charts-chart-1", "displayName": "Response time",
      "dqlQuery": "timeseries rt=avg(`dummy.demo.response.time`), by:{`dt.smartscape.dummy_demo_service`}, filter:{`dt.smartscape.dummy_demo_service` == toSmartscapeId($(entityId))}",
      "visualization": { "type": "TIMESERIES_CHART", "variant": "line", "metrics": { "rt": { "seriesType": "line" } } } },
    { "id": "dd-overview-charts-chart-2", "displayName": "Requests",
      "dqlQuery": "timeseries r=sum(`dummy.demo.requests`), by:{`dt.smartscape.dummy_demo_service`}, filter:{`dt.smartscape.dummy_demo_service` == toSmartscapeId($(entityId))}",
      "visualization": { "type": "TIMESERIES_CHART", "variant": "bar" } } ] }
```

Inventory row: name, alerts, current value, trend sparkline, latency. One lookup returns both the value and the sparkline record; the numeric columns use `unitRenderer` with the metric's unit.

```json
{ "query": "timeseries q=avg(`dummy.demo.queue.length`, scalar:true), trend=avg(`dummy.demo.queue.length`, scalar:false), by:{`dt.smartscape.dummy_demo_service`} | fieldsAdd queue_trend=record(timeseries=trend, value=q) | fields `dt.smartscape.dummy_demo_service`, queue=q, queue_trend",
  "sourceField": "id", "lookupField": "`dt.smartscape.dummy_demo_service`", "fields": ["queue", "queue_trend"] }
```

```json
{ "id": "queue", "field": "queue", "displayName": "Queue length", "type": "number", "widthType": "auto", "sortable": true, "defaultColumn": false, "perspectives": ["health"],
  "cellRenderer": { "type": "unitRenderer", "abbreviate": true, "maximumFractionDigits": "1", "unit": "units.unspecified.count" } },
{ "id": "queue_trend", "field": "queue_trend", "displayName": "Queue trend", "widthType": "pixels", "widthValue": 200, "sortable": false, "defaultColumn": false, "perspectives": ["health"],
  "cellRenderer": { "type": "microChartV2", "variant": "line" } }
```
