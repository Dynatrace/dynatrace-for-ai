# Visual design: status, colour and chart choice

Shared by [screens-platform](screens-platform.md) and [dashboards-platform](dashboards-platform.md). Self-contained: no design-system lookup is needed. The token names are the authority; a hex next to a token is the legend/fallback colour and is approximate.

## Contents
- [Status levels](#status-levels)
- [Mapping a state value to a level](#mapping-a-state-value-to-a-level)
- [Which colour approach](#which-colour-approach)
- [Palettes](#palettes)
- [Choosing a chart](#choosing-a-chart)
- [Rules of thumb](#rules-of-thumb)
- [Standardising state colours](#standardising-state-colours)

## Status levels

Five universal levels, worst to best. Use these for health, state and threshold colouring before reaching for any other colour.

| Level | Chart token | Fallback hex | Means | Shape/symbol |
|---|---|---|---|---|
| Ideal | `--dt-colors-charts-status-ideal-default` | `#00bb7b` | Went well, running, no issue | circle, checkmark |
| Good | `--dt-colors-charts-status-good-default` | `#006ae5` | Informational, not concerning | circle, info |
| Neutral | `--dt-colors-charts-status-neutral-default` | `#36383a` | Unknown, undefined, inactive | circle, slash |
| Warning | `--dt-colors-charts-status-warning-default` | `#d7b43b` | Potential or upcoming issue | triangle, exclamation |
| Critical | `--dt-colors-charts-status-critical-default` | `#d40036` | Failed, needs immediate attention | diamond, cross |

- Write colours as `var(--token, #hex)` (see [standardising state colours](#standardising-state-colours)): the token is the design-system colour and the hex is its fixed value. Keep both at the same level. A plain hex renders too; `var()` is the convention.
- Never rely on colour alone: the state name must also appear (legend, label or table text).
- Show only what matters: highlight Warning and Critical; Ideal can stay in the default or a quiet colour. Too many coloured indicators drown the real problems.
- Negative states come first in legends, tables and sort order.

## Mapping a state value to a level

Decide by what the value means, not by its dimension name.

| Value means | Level |
|---|---|
| Running, active, healthy, completed, OK | Ideal |
| In progress, starting, monitored, informational | Good |
| Stopped on purpose, inactive, paused, unmonitored, unknown, not reported | Neutral |
| Degraded, draining, pending, nearing a limit, retrying | Warning |
| Failed, down, error, unreachable, locked out | Critical |

Distinct-category colours (not a health ordering) belong in a [palette](#palettes), not in the status tokens.

Extended tokens for states that the five levels cannot separate (for example two different kinds of "inactive" in one chart); use sparingly and keep the level order:

| Intent | Token | Fallback hex |
|---|---|---|
| Healthy, lighter green | `--dt-colors-charts-rainbow-green-default` | `#9cd575` |
| Degraded, orange | `--dt-colors-charts-rainbow-orange-default` | `#ef651f` |
| Failed, red | `--dt-colors-charts-rainbow-red-default` | `#c41425` |
| Waiting, yellow | `--dt-colors-charts-rainbow-yellow-default` | `#ffe11c` |
| Ready, not yet active | `--dt-colors-charts-rainbow-blue-default` | `#2ab6f4` |
| Mixed or in flight | `--dt-colors-charts-rainbow-purple-default` | `#c396e0` |
| Inactive, soft (dismounted, paused) | `--dt-colors-charts-sequential-grey-color04-default` | `#cccccc` |
| Inactive, graceful (powered off) | `--dt-colors-charts-sequential-grey-color06-default` | `#b7b7b7` |
| Inactive, dark emphasis | `--dt-colors-charts-sequential-grey-color05-default` | `#6d6d6d` |
| Winding down or removed | `--dt-colors-charts-sequential-grey-color07-default` | `#454646` |

## Which colour approach

| Scenario | Approach |
|---|---|
| Several unrelated series (hosts, services, regions) | Default `categorical` palette; set nothing |
| One "bad" metric (errors, failures, timeouts) | Critical token on that series only |
| A state or status series | One status level per state value |
| A value that is good or bad by size (latency, usage, queue length) | Thresholds: Ideal below, Warning above the first limit, Critical above the second |
| Series named after a known scale (log level, apdex, risk level) | Value-based palette ([below](#palettes)) |
| Comparing the same measure across a few items | One colour, vary by position, not a rainbow |

How each approach is written: screens use `visualization.metrics.{alias}.color` or `seriesOverrides` ([patterns](screens-platform/patterns.md#coloring-metric-series-in-timeseries_chart)); dashboards use `thresholds` or `chartSettings.colorPalette` in `visualizationSettings` ([dashboards-platform](dashboards-platform.md#colour-and-thresholds)). `ColorRule` is a component API: it is not available as JSON in either.

## Palettes

Names below are the schema's `colorPalette` values (screens) and the dashboard palette names. Every name has an `-inverted` variant.

| Kind | Names | Use |
|---|---|---|
| Index-based (colour by series position, repeating) | `categorical` (default), `purple-rain`, `swamps`, `fireplace`, `blue-steel`, `rainbow` | Unrelated series |
| Single hue | `blue`, `red`, `orange`, `yellow`, `pear`, `moss`, `turquoise`, `petrol`, `purple`, `magenta`, `pink`, `brown`, `grey` | One measure across items, shades of one colour |
| Two-colour ramp | `pink-purple`, `blue-turquoise`, `orange-blue`, `red-blue`, `red-purple`, `blue-moss`, `purple-yellow`, `red-green`, `orange-petrol`, `pink-green` | Ordered ranges. The name does not describe the colours: `red-green` rendered only red shades (dark to pale) on 5 categories. Render before use |
| Value-based (colour by series name, case-insensitive; unmatched names fall back to index order) | `status`, `threshold`, `log-status`, `log-level`, `apdex`, `security-risk-level`, `vulnerability-status` | Series named after a known scale |

Value-based series names: `log-status` `error` `warn` `info` `none`; `log-level` `emergency` `alert` `critical` `severe` `error` `warn` `notice` `debug` `info` `none`; `apdex` `excellent` `good` `fair` `poor` `unacceptable`; `security-risk-level` `critical` `high` `medium` `low`; `vulnerability-status` `affected` `resolved` `muted`. Tested on a tenant: `status` colours series named `ideal`, `good`, `neutral`, `warning`, `critical` with the status-level colours (green, blue, dark grey, yellow, red) and the legend matches; `log-status` colours `error`, `warn`, `info`, `none` red, yellow, blue, dark grey. `threshold` did not map those names (it coloured them by position, with repeats): do not use it for named levels. Name the series after the level (`fieldsAdd` or a `by:` label) to use `status`.

Where it goes:
- Screens: `colorPalette` on a `chart-group` or a chart-group section (tested on a group: applies to every chart in it), or `visualization.globalProperties.colorPalette` for one chart (tested on categorical charts). Per-series colours use `visualization.metrics`.
- Dashboards: `visualizationSettings.chartSettings.colorPalette` (tested with `log-status`). `colorModeType.colorPalette` had no effect, and `status` / `threshold` are screen-only names: on a dashboard the `status` palette rendered in the default colours. Use a value-based palette whose names suit the data (`log-status`, `log-level`, `apdex`, `security-risk-level`, `vulnerability-status`). For status levels use `chartSettings.seriesOverrides` (timeseries and bars) or `chartSettings.categoryOverrides` (categorical and donut) with the status tokens, or `thresholds` to colour by value ([dashboards-platform](dashboards-platform.md#colour-and-thresholds)).

## Choosing a chart

| Question | Visualization | Notes |
|---|---|---|
| How does it change over time? | Line (`TIMESERIES_CHART` `line` / dashboard `lineChart`) | Default for rates, latency, usage |
| Is it a volume or share over time? | Area, stacked only for parts of one total | Do not stack ratios or percentiles |
| Did something happen in each interval (counts, errors, availability)? | Bar | Zero is the healthy baseline |
| What is it right now? | Single value, with sparkline for trend | Collapse the series first (last or average value) |
| How full is it against a limit? | Meter bar or gauge with min and max | Needs a known maximum |
| How are a few categories split at one moment? | Donut or pie | At most about 5 slices; otherwise a categorical bar |
| Which items rank highest? | Categorical bar, sorted | Use for many items |
| Which of many entities is unhealthy? | Honeycomb | One cell per entity, coloured by value or status |
| What are the exact values per entity? | Table | Add a sparkline column for trend, link names to the entity |
| How is a value distributed? | Histogram | Only for numeric distributions |

## Rules of thumb

- One question per chart; title it with the question or the metric and unit.
- Keep a chart to roughly 5 series or fewer; group the rest (`limit`, top-N) or use a table.
- Put state and health first, then throughput, latency, errors.
- Set units explicitly so axes read `ms`, `%`, `B` rather than raw numbers.
- A zero-is-healthy metric (errors, failures) is a bar; a continuous measure is a line.
- Do not mix scales on one chart: split latency and throughput.
- Prefer the default palette over hand-picked colours; hand-pick only for state, thresholds and bad metrics.
- No data must be visible as "no data", not as a flat zero: gate the tab or tile instead of showing an empty chart.

## Standardising state colours

1. Search screen files for `seriesOverrides` entries whose `"color"` is a bare hex (not `var(...)`): they render, but move them to the `var(--token, #hex)` form so they follow the status levels.
2. Confirm in `extension.yaml` that the metric is a state metric: `value: const:1` plus a companion dimension holding the state string.
3. Map each state value with the [mapping table](#mapping-a-state-value-to-a-level) and rewrite the entry.
4. A state not covered by the table: choose the nearest level by meaning and report it as an assumption.
