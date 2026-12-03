# Percentile Accuracy on Duration Fields

`percentile()` over event-based duration fields (`web_vitals.*`, `duration`, resource and request timings in `user.events`) can deviate noticeably from the exact value and can return identical results for different groups. Read this before building dashboards, comparing segments, or reporting exact percentile values.

**Applies to:** `fetch user.events | summarize percentile(<duration field>, N)`. Examples: LCP, INP, FCP, FID, TTFB, user action duration, request duration, resource timings.

## Why it happens

`percentile()` is exact only for small inputs (up to 128 values per group). Above that it switches to a log-scale histogram, and the result is approximate: the error depends on the number of values, the value range, and the interpolation between histogram buckets.

Grail stores durations as the `duration` data type, which uses nanosecond `long` values. Timings that span a wide range (for example 104,000,000 to 12,148,000,000 ns) make the histogram coarse.

Observed consequences (expected behavior, not a bug):

- p75 LCP deviated about 4.6% (desktop) and 5.4% (mobile) from the exact value computed on the raw events.
- Two different groups (for example device types or page segments) can return the exact same percentile value, even though their raw data differs. The value is the shared histogram bucket result, not a caching or join problem.

## Workaround

Convert the duration to a `double` before aggregating. This reduces the histogram bucket count and width. In the same case it brought the error down to about 0.1% (desktop) and 1.4% (mobile).

```dql
fetch user.events, from: now() - 2h
| filter characteristics.has_page_summary
| filter isNotNull(web_vitals.largest_contentful_paint)
| fieldsAdd lcp_ms = toDouble(web_vitals.largest_contentful_paint) / toDouble(1ms)
| summarize
    p75_lcp_ms = percentile(lcp_ms, 75),
    by: {frontend.name, device.type}
| fieldsAdd
    lcp_rating = if(p75_lcp_ms < 2500, "good", else: if(p75_lcp_ms < 4000, "needs_improvement", else: "poor"))
```

The result is a plain `double`, not a duration. Choose the divisor for the unit you want and compare against plain numbers, not duration literals:

| Divisor | Result unit | Example threshold |
|---|---|---|
| `toDouble(1ms)` | milliseconds (used in the web vitals, user action web vitals and TTFB examples) | `2500` |
| `toDouble(1s)` | seconds | `2.5` |

The same pattern works for any duration field, for example resource or request timings:

```dql-template
fetch user.events, from: now() - 2h
| filter <event filter>
| fieldsAdd duration_ms = toDouble(duration) / toDouble(1ms)
| summarize p95_duration_ms = percentile(duration_ms, 95), by: {<group field>}
```

## Guidance for agents

- Use the `double` conversion for percentiles over duration fields when the numbers are shown to users, compared across segments, or used in dashboards.
- When asked to explain identical or implausible percentile values across segments, mention histogram approximation first, and suggest the conversion before investigating joins or caching.
- Do not claim the same behavior for the millisecond `dt.frontend.web.page.*` metrics. This guidance covers event-based duration fields only.
