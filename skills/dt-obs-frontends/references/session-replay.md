# Session Replay: Configuration and Masking

How web Session Replay is switched on per application, how its privacy settings work, where masking happens, and how to find out who changed what.
For querying the recorded data in `user.replays`, see [rum-data-semantics.md → Querying `user.replays`](rum-data-semantics.md#querying-userreplays).

## Contents

- [Replay Presence Is Configuration, Not Behaviour](#replay-presence-is-configuration-not-behaviour)
- [Enablement: `builtin:rum.web.enablement`](#enablement-builtinrumwebenablement)
- [Privacy: `builtin:sessionreplay.web.privacy-preferences`](#privacy-builtinsessionreplaywebprivacy-preferences)
- [Reading the Current Values](#reading-the-current-values)
- [Mapping a Settings Scope to a Frontend](#mapping-a-settings-scope-to-a-frontend)
- [Finding Settings Changes in Audit Events](#finding-settings-changes-in-audit-events)
- [Masking at Recording Time vs Playback Time](#masking-at-recording-time-vs-playback-time)
- [`user.replays` Is Immutable](#userreplays-is-immutable)

## Replay Presence Is Configuration, Not Behaviour

Whether a session has a replay is decided by per-application settings: Session Replay must be enabled for the application, and only a configured percentage of sessions is recorded.
When comparing sessions with and without replays, or frontends with and without replay data, check the configuration first. Do not explain the difference by user activity until you have ruled out configuration.

## Enablement: `builtin:rum.web.enablement`

Scopes: `APPLICATION` (one web application) or `environment` (default for all applications).

| Property | Meaning |
|----------|---------|
| `rum.enabledOnGrail` | New Real User Monitoring Experience (writes `user.events`, `user.sessions`) |
| `rum.enabled` | Real User Monitoring Classic |
| `rum.costAndTrafficControl` | Percentage (0–100) of user sessions captured by RUM |
| `sessionReplay.enabledOnGrail` | New Session Replay Experience (writes `user.replays`) |
| `sessionReplay.enabled` | Session Replay Classic |
| `sessionReplay.costAndTrafficControl` | Percentage (0–100) of RUM-captured sessions that are recorded |
| `experienceAnalytics.enabled` | User interactions |

The two percentages multiply: 50% for RUM and 50% for Session Replay records 25% of all sessions.

Rules the schema validates when an object is **written**:

- RUM Classic and the New RUM Experience must be enabled or disabled together; the same applies to Session Replay Classic and the New Session Replay Experience.
- The New Session Replay Experience requires the New RUM Experience.

Stored objects do not always satisfy these rules. `rum.enabledOnGrail` and `sessionReplay.enabledOnGrail` are nullable and are often **absent** from objects written by older clients or by configuration as code: on one tenant, 16 of 170 objects had `sessionReplay.enabled: true` and no `sessionReplay.enabledOnGrail`.
An absent value is null (not set). Do not read it as `true` because the Classic flag is on, or as `false`. Confirm whether the New Session Replay Experience is recording by checking the frontend in `user.replays` (see the last query in [rum-data-semantics.md](rum-data-semantics.md#querying-userreplays)).

## Privacy: `builtin:sessionreplay.web.privacy-preferences`

Scopes: `APPLICATION` or `environment`.

| Property | Meaning |
|----------|---------|
| `enableOptInMode` | Opt-in mode for Session Replay |
| `urlExclusionPatternList` | URLs that are never recorded |
| `maskingPresets.recordingMaskingPreset` | Masking applied in the user's browser while recording |
| `maskingPresets.playbackMaskingPreset` | Additional masking applied while a replay is played back |
| `maskingPresets.recordingMaskingAllowListRules`, `maskingPresets.playbackMaskingAllowListRules` | Rules for the `ALLOW_LIST` preset |
| `maskingPresets.recordingMaskingBlockListRules`, `maskingPresets.playbackMaskingBlockListRules` | Rules for the `BLOCK_LIST` preset |

Presets: `MASK_ALL`, `MASK_USER_INPUT` (default for both recording and playback), `ALLOW_LIST`, `BLOCK_LIST`.

Each rule has a `target`:

- `ELEMENT` rules use `cssExpression`, a CSS selector.
- `ATTRIBUTE` rules use `attributeExpression`, a pattern matched against attribute **names**.

Block-list rules can also set `hideUserInteraction`. No rule type matches on text content.

## Reading the Current Values

Neither schema is exposed in Grail, so DQL cannot read the current values. Read the settings objects of schema `builtin:rum.web.enablement` (or `builtin:sessionreplay.web.privacy-preferences`) through the Settings API:

- `GET /api/v2/settings/objects?schemaIds=builtin:rum.web.enablement&scopes=APPLICATION-<id>` returns the object stored on that application, if any. Without `scopes`, it lists every stored object of the schema, page by page (`nextPageKey`).
- `GET /api/v2/settings/effectiveValues?schemaId=builtin:rum.web.enablement&scope=APPLICATION-<id>` returns the value that actually applies, including the inherited `environment` default when the application has no object of its own.

Reading settings requires the `settings:objects:read` permission (`settings.read` for an API token).
The audit events below show how a value changed, but not the value in force today if the last change is older than the query window.

## Mapping a Settings Scope to a Frontend

Settings objects and audit events identify the application by an entity ID, not by `frontend.name`:

- In settings objects, the scope is `APPLICATION-<id>`, which matches `dt.rum.application.entity` on `user.events`.
- In audit events, `details.dt.settings.scope_id` is either `APPLICATION-<id>` or `FRONTEND-<id>`. The latter matches `dt.smartscape.frontend`.

Build the lookup from `user.events`:

```dql
fetch user.events, from: -3m, scanLimitGBytes: 20
| summarize events = count(), by: {frontend.name, dt.rum.application.entity, dt.smartscape.frontend}
| sort events desc
| limit 50
```

## Finding Settings Changes in Audit Events

Every change to these settings is an `AUDIT_EVENT` from the `SETTINGS` provider in `dt.system.events` (requires `storage:system:read`).
`details.json_patch` holds the change and `details.json_after` the resulting value. `details.json_before` is usually absent.

Two traps inflate the raw event list:

- **Every change is logged twice**, once for the `APPLICATION-<id>` scope and once for the matching `FRONTEND-<id>` scope (`details.dt.settings.scope_type`). The `FRONTEND` copy points back to the original through `details.primary_event.id`. Keep only events where `details.primary_event.id == event.id`, or counts double.
- **Configuration-as-code re-applies look like creations.** A tool that re-applies settings on every run produces a `CREATE` event with a single `{"op":"replace","path":"/"}` patch each time, even when nothing changed. On one tenant, every one of 8,520 events in 30 days was such a `CREATE`. Group by the resulting value instead of listing events, so each distinct state appears once with the time it was first seen.

```dql
fetch dt.system.events, from: -30d, scanLimitGBytes: 20
| filter event.kind == "AUDIT_EVENT" and event.provider == "SETTINGS"
| filter in(details.dt.settings.schema_id, {"builtin:rum.web.enablement", "builtin:sessionreplay.web.privacy-preferences"})
| filter details.primary_event.id == event.id
| summarize first_seen = min(timestamp), last_seen = max(timestamp), applies = count(), users = collectDistinct(user.id),
    by: {details.dt.settings.schema_id, details.dt.settings.scope_id, details.json_after}
| sort first_seen desc
| limit 100
```

A scope that alternates between two states with a high `applies` count is usually two writers (for example, a pipeline and the UI) overwriting each other. Key order in `details.json_after` can differ between writers, so the same state can appear on two rows.

Use this before attributing a change in replay volume, or in what replays show, to user behaviour. A change in `sessionReplay.costAndTrafficControl`, or a new masking rule, explains a step change at a single point in time.

## Masking at Recording Time vs Playback Time

Masking happens at two different points, with different settings:

**Recording (in the end user's browser).**

- The RUM JavaScript evaluates the recording rules for each DOM node once, when the node is added to the page, using `Element.matches()` with the configured CSS selectors.
- The decision is inherited by descendants and is **not re-evaluated** when the node's classes or attributes change later. An element that only matches a selector after a later class change is recorded unmasked.
- An element with the `data-dtrum-mask` attribute is always masked, together with its descendants.
- Masked content is replaced before it leaves the browser. Content that the recording rules did not mask is stored in `user.replays` as recorded.

**Playback (in the viewer's browser).**

- When someone opens a replay, the player loads the **current** effective `builtin:sessionreplay.web.privacy-preferences` for that application, not the settings in force when the session was recorded.
- The player applies the recording and playback rules on top of the recorded content. Masking only adds up, so playback rules can make a replay stricter but never reveal content that was masked at recording time.
- A new playback rule therefore applies retroactively to old recordings, while a new recording rule affects only sessions recorded after the change.
- Playback masking runs in the viewer's browser, on content that has already been delivered to it. It is a display control, not an access control. Users with the `session-replay:sessions:replay-without-masking` permission see the replay without playback rules.

To keep sensitive data out of storage, fix the **recording** rules. Playback rules only hide data that has already been stored.

## `user.replays` Is Immutable

Records in `user.replays` cannot be edited after ingest. Nothing is re-masked or rewritten in storage when the privacy settings change.
Content recorded under a weak recording rule stays stored until it ages out of the bucket's retention period. Until then, only playback masking hides it in the player.
