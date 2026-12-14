# RUM Data Semantics and Query Traps

Facts about how `user.events` and `user.replays` are structured that change query results or cost.
Read this before analysing sessions across frontends, sampling `user.events`, filtering by session ID, or querying `user.replays`.

## Contents

- [RUM Identifiers](#rum-identifiers)
- [Embedded Frontends: Frames Are Not Tabs](#embedded-frontends-frames-are-not-tabs)
- [Session-ID Filters and Scan Cost](#session-id-filters-and-scan-cost)
- [Sampling `user.events`](#sampling-userevents)
- [Querying `user.replays`](#querying-userreplays)

## RUM Identifiers

RUM identifiers live under the `dt.rum.*` namespace. There is no top-level `session.id` field: a filter or `countDistinct()` on `session.id` silently returns nothing.

| Field | Meaning | Example shape |
|-------|---------|---------------|
| `dt.rum.session.id` | Session | Depends on the agent; see the next table |
| `dt.rum.instance.id` | One running instance of the RUM agent | Web: a 13-digit millisecond timestamp followed by uppercase letters and digits. Mobile: digits only |
| `dt.rum.application.entity` | Application the event belongs to | `APPLICATION-<16 hex>` |
| `dt.smartscape.frontend` | Smartscape frontend entity | `FRONTEND-<16 hex>` |
| `browser.tab.instance_id`, `browser.frame.instance_id` | Browser tab and frame (web) | 16 lowercase hex |

The shape of `dt.rum.session.id` depends on `dt.rum.agent.type` and `dt.rum.user_type`:

| Source | Example `dt.rum.session.id` | Shape |
|--------|-----------------------------|-------|
| Web real users and robots (`dt.rum.agent.type == "javascript"`) | `MABKKTFSMKQACIAAWQCFFFFTMFEPULVD-0` | 32 uppercase letters, a dash, and a sequence number |
| Android (`dt.rum.agent.type == "android"`) | `315491200_961-0` | `<instance id>_<session number>-<sequence>`, digits only |
| iOS (`dt.rum.agent.type == "ios"`) | `9285039253569793_1-0` | `<instance id>_<session number>-<sequence>`, digits only |
| Synthetic (`dt.rum.user_type == "synthetic"`) | `164112045355` | Digits only, no dash |

No format contains lowercase hex, so hash-style predicates such as `endsWith(dt.rum.session.id, "a7")` match nothing.
A letter prefix such as `startsWith(dt.rum.session.id, "Q")` selects roughly 1/26 of **web** sessions only: it never matches mobile or synthetic sessions, so a "sample" built this way silently drops them.

## Embedded Frontends: Frames Are Not Tabs

A web page can host other monitored applications in iframes, and each one reports as its **own frontend** with its own `frontend.name`.
The Dynatrace platform UI works this way: the AppShell frontend hosts each platform app (Dashboards, Notebooks, Logs, and so on) in a frame, and every app is a separate frontend.

Consequences:

- One user session usually spans several frontends. `user.sessions.frontend.name` is an array for this reason.
- A browser tab can contain several frames, so `browser.frame.instance_id` is **not** a tab. Use `browser.tab.instance_id` when the question is about tabs, and expect more frames than tabs.
- Time spent in a container frontend overlaps with the time spent in the frontends it hosts. Do not add per-frontend durations together, and do not assign the container's time to the hosted apps (or the other way round) without deciding which one owns it.
- `browser.frame.parent_instance_id` exists in the schema, but it is usually empty, including on embedded frames. Do not rely on it to rebuild the frame tree; correlate frames through `dt.rum.session.id` and `browser.tab.instance_id` instead.

On a busy tenant, `user.events` scans several GB per minute, so the queries below use a 3-minute window. If the result carries the warning "Your execution was stopped after 20 gigabytes of data were scanned", the counts are partial: shorten the window or filter on `frontend.name` first.

Compare frames, tabs, and how often the parent frame is populated per frontend:

```dql
fetch user.events, from: -3m, scanLimitGBytes: 20
| summarize events = count(),
    frames = countDistinct(browser.frame.instance_id),
    tabs = countDistinct(browser.tab.instance_id),
    with_parent_frame = countIf(isNotNull(browser.frame.parent_instance_id)),
    by: {frontend.name}
| sort events desc
| limit 20
```

Share of sessions that touch more than one frontend:

```dql
fetch user.events, from: -3m, scanLimitGBytes: 20
| filter isNotNull(dt.rum.session.id)
| summarize frontends = countDistinct(frontend.name), by: {dt.rum.session.id}
| summarize sessions = count(), multi_frontend_sessions = countIf(frontends > 1)
```

## Session-ID Filters and Scan Cost

`user.events` is not stored in session-ID order, so a session-ID **prefix** filter (`startsWith`, `endsWith`, `contains`) does not reduce the data scanned. A `startsWith(dt.rum.session.id, "Q")` filter costs about the same as no filter at all, while selecting only ~4% of web sessions (and no mobile or synthetic ones).

Exact matches are much cheaper: `dt.rum.session.id == "<id>"` or `in(dt.rum.session.id, {"<id1>", "<id2>"})` let Grail skip most of the data.
Prefer them whenever you already know the session IDs (see the two-phase pattern below).

To sample sessions cheaply over a long window, use `samplingRatio` on `fetch` instead of a session-ID prefix filter, and select every field you need in a single pull so you do not have to re-scan the window.

## Sampling `user.events`

`samplingRatio` on `fetch` samples **individual records**, not sessions. Syntax, allowed values and extrapolation with `dt.system.sampling_ratio` are covered in the **`samplingRatio` Parameter** section of the `dt-dql-essentials` skill (load it before writing sampled queries). Grail never extrapolates for you.

**Count sessions on `user.sessions`, not on `user.events`.** `user.sessions` holds about one record per session, so `count()` there is the session count, and sampling it extrapolates correctly: a sampled record *is* a sampled session.
The table is small compared with `user.events`, so an unsampled count over a day is usually cheap; add `samplingRatio` only when it is not.

```dql
fetch user.sessions, from: -2h, samplingRatio: 100, scanLimitGBytes: 20
| summarize sampled_records = count(), sessions_estimate = sum(dt.system.sampling_ratio)
```

On a live tenant, this estimate over 24 hours was 320,500 against an exact `count()` of 317,684.

**On `user.events`, event counts extrapolate well; distinct counts do not.** A session is found whenever *any* of its events survives sampling, so the chance of finding a session with `k` matching events is `1 − (1 − 1/ratio)^k`, not `1/ratio`.
Multiplying `countDistinct(dt.rum.session.id)` by the ratio therefore overestimates sessions, by tens of times on busy frontends, where sessions have hundreds of events.
The same bias affects `countDistinct()` of users and any per-session metric (events per session, session duration) computed from sampled data, because sampled sessions are incomplete.

| Question | Sampled data OK? |
|----------|------------------|
| Event counts (`sum(dt.system.sampling_ratio)`) | Yes |
| Averages and percentiles of per-event values (LCP, request duration) | Yes, with sampling noise (percentiles of duration fields are approximate even without sampling, see [percentile-accuracy.md](percentile-accuracy.md)) |
| Sessions counted on `user.sessions` (`sum(dt.system.sampling_ratio)`) | Yes |
| Distinct sessions or users from `user.events`, multiplied by the ratio | **No**: heavily overestimated |
| Funnels, sequences, durations, events per session | **No**: sessions are incomplete |

### Two-phase pattern: sample to find sessions, re-fetch to measure them

Phase 1: a cheap sampled scan that only discovers session IDs.

```dql
fetch user.events, from: -1h, samplingRatio: 100, scanLimitGBytes: 20
| filter characteristics.has_error
| dedup dt.rum.session.id
| fields dt.rum.session.id
| limit 50
```

Phase 2: fetch those sessions completely, without sampling.
`in()` does not accept a subquery, so paste the IDs from phase 1 as an array literal:

```dql-template
fetch user.events, from: -1h
| filter in(dt.rum.session.id, {"<id1>", "<id2>", "<id3>"})
| sort dt.rum.session.id, start_time asc
```

Phase 2 returns whole sessions, so funnels, sequences, durations and per-session counts are valid for those sessions.
Treat the sessions as a sample of sessions that had at least one matching event. Sessions with many matching events are more likely to be picked in phase 1.

## Querying `user.replays`

`user.replays` holds Session Replay recordings: one record per recorded change (DOM mutation, scroll, mouse move, click, and so on), linked to `user.events` by `dt.rum.session.id` and `frontend.name`.
Configuration and masking are covered in [session-replay.md](session-replay.md).

| Field | Notes |
|-------|-------|
| `replay.type` | `view` (start of a recorded view), `dom`, `click`, `move`, `scroll`, `scroll-visual`, `resize`, `resize-visual` |
| `replay.view_id` | Groups the records of one recorded view |
| `replay.client_time` | Client-side time of the change; use it to order records |
| `replay.beacon.index` | Sequence number of the beacon that carried the record; use it as a tiebreaker and to spot gaps |
| `start_time` | Ingest-side time of the record |
| `replay.content.binary` | Recorded content, binary and often tens to hundreds of KB per `dom` record |

Traps:

- **There is no `timestamp` field.** `min(timestamp)` and `max(timestamp)` return `null` instead of an error. Use `start_time` for time ranges, and `replay.client_time` or `replay.beacon.index` to order records.
- **`replay.client_time` comes from the user's clock**, so it can be far off on some devices. Do not use it for time-window filters.
- **Never touch `replay.content.binary` in exploratory queries.** Aggregating over it (`stringLength(toString(...))`, `collectArray`) reads the recorded content of every matching record and hits scan limits quickly. Use `fieldsRemove replay.content.binary` when inspecting records, start with a short window, and set `scanLimitGBytes`. The table is large compared with `user.events`, so even a 10-minute window can reach a 20 GB scan limit.

Inspect a record without its content:

```dql
fetch user.replays, from: -10m, scanLimitGBytes: 20
| fieldsRemove replay.content.binary
| limit 5
```

Reconstruct the order of records in one session:

```dql-template
fetch user.replays, from: -2h, scanLimitGBytes: 20
| filter dt.rum.session.id == "<session-id>"
| fields replay.view_id, replay.client_time, replay.beacon.index, replay.type, frontend.name
| sort replay.view_id asc, replay.client_time asc, replay.beacon.index asc
```

Recorded sessions per frontend (counts only, no content):

```dql
fetch user.replays, from: -10m, scanLimitGBytes: 20
| filter replay.type == "view"
| summarize views = count(), sessions = countDistinct(dt.rum.session.id), by: {frontend.name}
| sort views desc
| limit 20
```
