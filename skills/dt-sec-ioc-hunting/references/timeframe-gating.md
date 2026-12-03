# Timeframe Gating

Log and span hunt queries default to a 30-minute window, matching the Dynatrace
UI default view. This reference defines when and how to retry on timeout and
when to widen on empty results.

## Contents

- [Default Windows](#default-windows)
- [Event-Anchored Hunts](#event-anchored-hunts)
  - [Optional Scope Pre-Filtering for Logs](#optional-scope-pre-filtering-for-logs)
- [Interactive Mode (standalone agent use)](#interactive-mode-standalone-agent-use)
- [Autonomous Mode (sub-agent invocation)](#autonomous-mode-sub-agent-invocation)
- [Scan Cost Reference](#scan-cost-reference)

## Default Windows

| Data source | Default window | Rationale |
|---|---|---|
| `fetch logs` | `from:now()-30m` | Matches DT UI default. Use `matchesPhrase(content, "<ioc>")` as the unscoped prefilter; raw `contains(content, ...)` across all logs may hit Grail's 10-second limit. |
| `fetch spans` | `from:now()-30m` | Matches DT UI default. High volume; root-span fan-out. Even 1h can exceed read limits. |
| `security.events` detections | `from:now()-2h` | Hunt leg 3 via `hunt-security-events.md`; field semantics and drill-down owned by `dt-sec-insights` (low-volume: zero rows widen automatically to 24h; wider, such as 7d, or a window tied to the hunt is fine without approval, state it) |
| `security.events` RVA vulnerabilities | `from:now()-30m` | Snapshot window; never widen it. Zero rows is a valid no-exposure result for Dynatrace RVA findings |
| `security.events` third-party `VULNERABILITY_FINDING` (CVE step) | `from:now()-24h` | One-shot events re-reported per scan, not a snapshot; run together with the RVA row above. Never 7d: it multiplies the scanned volume. Beyond 24h needs approval |

## Event-Anchored Hunts

When IoCs are extracted from a specific detection, security event, log line,
span, or other timestamped record, do **not** start with `from:now()-30m` if that
would miss the source event. Use the source timestamp as the anchor and search a
surrounding evidence window first.

Default anchored window:
`from:<event_time - 30m>, to:<event_time + 30m>`

Use this for fields such as `finding.time.created`, event `timestamp`, log
`timestamp`, span `timestamp`, or any user-provided event time.

Rationale:
- The 30 minutes before the event can reveal reconnaissance, scanning, or setup.
- The event time covers the triggering activity itself.
- The 30 minutes after the event can reveal follow-up requests, exfiltration, or
  lateral movement.
- The bounded absolute window is often cheaper and more reliable than a broad
  `now()-1h` query.

Rules:
1. Keep the same log/span hunt template; replace only the `from:` / `to:` range.
2. Never set `to:` in the future. If `event_time + 30m` is later than now, use
   `to:now()` or omit `to:`.
3. If multiple source events are supplied, either run one window per event or use
   a combined bounded window from the earliest `event_time - 30m` to the latest
   `event_time + 30m`; report which choice was used.
4. If the anchored window returns zero rows and the user wants broader discovery,
   then follow the interactive expansion protocol from that point.
5. If the anchored window hits `FETCH_EXEC_TIME_LIMIT`, treat it as
   INCONCLUSIVE and prefer entity scoping or smaller per-event windows before
   widening.

Example (a minimal IP-only body to show the anchored window; run the full template from
`hunt-logs.md` or `hunt-spans.md` with only the first line changed):

**Placeholders** (substitute before running; the query is executable afterwards):

- `<window_start>`: `event_time - 30m`, an ISO 8601 UTC timestamp from the source event, for example
  `2026-10-15T11:23:27Z` for an event at `11:53:27Z`. The event time comes from the `ioc-intake.md`
  output (the timestamped detection, log, or event the IoCs were derived from).
- `<window_end>`: `event_time + 30m`, for example `2026-10-15T12:23:27Z`; never later than now (use
  `to:now()` or omit `to:` instead, rule 2).
- `<ip1>`: a normalized IP from `ioc-intake.md`, for example `192.0.2.11`. Add one
  `matchesPhrase(content, "<ipN>")` clause per further IP, within the clause budget in `hunt-logs-large-sets.md`.

```dql-template
fetch logs, from:toTimestamp("<window_start>"), to:toTimestamp("<window_end>")
| filter matchesPhrase(content, "<ip1>")
| summarize by:{log.source}, {
    log_count = count(),
    minTime   = takeMin(timestamp),
    maxTime   = takeMax(timestamp)
  }
| sort log_count desc
| limit 25
```

### Optional Scope Pre-Filtering for Logs

Raw `contains(content, ...)` has no column index. On high-volume tenants unscoped
15-minute windows can hit Grail's 10-second execution limit. Prefer the
`matchesPhrase(content, "<ioc>")` prefilter from `hunt-logs.md` for broad
unscoped discovery before considering entity scoping.

**Unscoped hunts are valid** when the user has only IoCs and no entity context.
`FETCH_EXEC_TIME_LIMIT` is INCONCLUSIVE, not a failure. Never add a scope filter
that the user did not provide — it narrows the lookup domain and can miss evidence.

When `FETCH_EXEC_TIME_LIMIT` occurs on `fetch logs` or `fetch spans`:

**Automatic timeout retry (no user approval required — narrowing, not widening):**
1. Confirm the query uses literal `matchesPhrase(content, "<ioc>")` clauses, not
   raw `iAny(contains(content, allObservables[]))` as the first content filter.
2. If the query form is correct and the 30m run timed out, automatically retry
   at **15m** without asking the user.
3. If 15m still times out, automatically retry at **5m**.
4. If 5m times out, the leg is **INCONCLUSIVE** — stop retrying.

At each retry, record the reduced window and continue. After INCONCLUSIVE, ask
the user whether to narrow by entity scope or accept INCONCLUSIVE.
If the user provides entity context (namespace, host, service): re-run with
the appropriate scope pre-filter.
See `hunt-logs.md` → "Scoped vs Unscoped Hunting" for filter examples.
Do NOT widen the window as a substitute for scoping — widening increases scan
volume further.

## Interactive Mode (standalone agent use)

The default initial window is `from:now()-30m` for unanchored hunts. For hunts
derived from a timestamped detection/log/event, use the event-anchored window
above as the initial window. When the user explicitly requests a specific initial
window — whether narrower (e.g. "last 5m") or wider (e.g. "last hour", "last 3
hours") — honor that request directly and use it as the starting window. Never
use a window different from what the user specified; apply the default 30m only
when no window is given.

**Timeout retry (automatic, no approval needed):** If the initial 30m run hits
`FETCH_EXEC_TIME_LIMIT`, retry at 15m, then 5m. Only mark INCONCLUSIVE if 5m
also times out. See "Optional Scope Pre-Filtering for Logs" above for details.

**Expansion (zero-match, requires approval):** Expansion is step-by-step and
requires explicit user approval to move beyond the current window. If the user
gives blanket approval (e.g. "expand if nothing shows up"), treat that as
approval for the full step sequence below (still report each window used).
1. Run hunt at the initial window (default `from:now()-30m`, or the
   user-requested window if one was specified).
2. Report result and ask approval before the next step (`from:now()-1h`).
3. If approved, run `from:now()-1h` and report the result.
4. If still empty, ask approval before `from:now()-3h`.
5. If approved, run `from:now()-3h` and report the result.
6. If still empty, ask approval before `from:now()-24h`.
7. If approved, run `from:now()-24h` and report the result.
8. Stop at 24h by default. Go beyond (up to 7d) only if the user explicitly
requests it.

Never run a wider query without explicit approval for that step.
Never run two window sizes in parallel.

Expansion sequence:
`30m -> 1h -> 3h -> 24h -> 7d (only if explicitly requested)`

## Autonomous Mode (sub-agent invocation)

When this skill is loaded by a parent agent programmatically (no human in the
loop), the approval gate is bypassed:

1. Run hunt at `from:now()-30m`.
2. If `FETCH_EXEC_TIME_LIMIT`, automatically retry at 15m, then 5m.
3. If zero rows (at whichever window completed), do not auto-expand. Report:

"No matches found in the last 30 minutes (searched window: now()-30m).
Expansion to 1h, 24h, or 7d would require user approval."

4. Surface the empty result so the user can decide whether to widen later.

Default mode is autonomous unless set otherwise by the orchestrator.

## Scan Cost Reference

| Window | Relative data volume |
|---|---|
| 5 minutes | ~0.3x |
| 15 minutes | 1x |
| 30 minutes | 2x (default) |
| 1 hour | 4x |
| 3 hours | 12x |
| 24 hours | 96x |
| 7 days | 672x |

Source: `dt-dql-essentials` `references/optimization.md` section
"Time Optimization".
