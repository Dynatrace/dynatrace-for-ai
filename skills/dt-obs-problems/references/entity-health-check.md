# Entity Health Check

Tell whether one entity is unhealthy at a given time or now by comparing it with its own normal,
not with a fixed threshold.

## Steps

1. Count its alert events in the window and in the 7 days before it: the query starts 7 days
   before the window on purpose, as the baseline. An alert that fires every day is that entity's
   normal, not a new failure:

   ```dql
   fetch dt.davis.events, from:"2026-10-14T01:04:00Z", to:"2026-10-21T02:19:00Z"
   | filter in(dt.smartscape_source.id, {toSmartscapeId("SERVICE-29A835A543D856F4")})
       or in(dt.source_entity, {"SERVICE-29A835A543D856F4"})
   | summarize {in_window = countIf(event.start >= toTimestamp("2026-10-21T01:04:00Z")),
       previous_7d = countIf(event.start < toTimestamp("2026-10-21T01:04:00Z"))},
       by:{event.name}
   | sort in_window desc
   ```

   Put the Smartscape ID into the `toSmartscapeId()` list and the classic ID into the
   `dt.source_entity` list; for entity types other than services and hosts, follow the ID rules
   in Affected Entities: Two Field Families in SKILL.md.
2. Load the domain skill for the entity type and compare its key metric in the window with the
   same hours on the previous days.
3. Report healthy, unhealthy or unclear, with the values for the window and the baseline.
   Name the problems and alerts that are new in the window, and the ones that fire there every
   day.

If the entity has no alert events and no data for its key metric in the window, report it as
not monitored for that time, not as healthy.
