# Problem Merging Guidance

Understand when individual alert events (`dt.davis.events`) are merged into one problem and why they may stay separate.

## Contents

- [Overview](#overview)
- [Events Usually Merge When](#events-usually-merge-when)
- [Events Usually Do Not Merge When](#events-usually-do-not-merge-when)
- [Matched Event Correlation Rules](#matched-event-correlation-rules)
- [Field Checklist](#field-checklist)
- [Investigation Tips](#investigation-tips)

## Overview

Dynatrace can merge multiple events into one problem when they look like the same incident context.

Merging decisions are mainly driven by:
- Time overlap of active event windows
- Shared source entity context
- Topology relationship (for example, vertical stack relationships, horizontal trace dependency relationship)
- Merge policy flags on the events

## Events Usually Merge When

1. Active time windows overlap
- The active duration of both events overlaps from `event.start` to `event.end`.
- In practice, event start times should be close (roughly within about 3 minutes).

2. Source entity is the same
- Preferred field: `dt.smartscape_source.id` is the same.
- Deprecated field: `dt.source_entity` is the same. This field is deprecated and will be removed in the future: use `dt.smartscape_source.id` instead. During the migration many events carry only `dt.source_entity`, so read it as a fallback.

3. Events are in the same vertical deployment stack
- Example: a process runs on a host.
- A CPU-high event on the process and a CPU-high event on the host can merge because both describe the same stack context.

## Events Usually Do Not Merge When

1. Time windows do not overlap
- If active intervals are separate (no overlap), events typically remain in different problems.

2. Start times are too far apart
- If starts are not close (outside the rough ~3 minute proximity), events are less likely to merge.

3. Merging is explicitly disabled
- If an event has `dt.davis.is_merging_allowed == false`, that event is not merged into other problems.

## Matched Event Correlation Rules

Event correlation rules (settings schema `builtin:event-correlation-rules`) group alert events into
one problem when the events have identical values for **all** of a rule's grouping fields within
its time window. Several grouping fields are not a fallback list: every one of them has to match.

The problem record lists the rules that matched:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter display_id == "P-XXXXXXXXXX"
| sort timestamp desc
| limit 1
| expand ref = dt.settings.references
| filter ref[`dt.settings.relationship`] == "matched_correlation_rule"
| fields display_id, rule_object_id = ref[`dt.settings.object_id`], rca_engine, duplicate_problem_ids
```

- Each entry is a settings object ID. Resolve it to the rule name through the event correlation
  rules settings; DQL does not return the name.
- An object ID of `CLASSIC` means the classic engine formed the problem, so no correlation rule
  applies. Older problems can carry IDs that no longer resolve: say so instead of guessing a rule.
- `duplicate_problem_ids` lists problems marked as duplicates of this one.
- The record does not say which rule grouped which event. Infer it from the events: events in
  one correlation group share `dt.event.correlation_tag`, and the grouping field that is constant
  across them (for example `dt.smartscape_source.id` or `dt.smartscape.k8s_deployment`) points to
  the rule.

```dql
fetch dt.davis.events, from:now() - 7d
| filter event.id in [
    fetch dt.davis.problems, from:now() - 7d
    | filter display_id == "P-XXXXXXXXXX"
    | sort timestamp desc
    | limit 1
    | fields dt.davis.event_ids
]
| summarize events = count(),
    sources = countDistinct(coalesce(toString(dt.smartscape_source.id), dt.source_entity)),
    by:{dt.event.correlation_tag}
| sort events desc
```

A problem can combine many correlation groups, and events without a correlation tag, through
topology. Do not attribute the whole problem to a single rule.

## Field Checklist

Use these fields when investigating merge behavior:
- `event.start`
- `event.end`
- `dt.smartscape_source.id`
- `dt.source_entity` (deprecated, use `dt.smartscape_source.id`)
- `dt.davis.is_merging_allowed`
- `dt.settings.references` (matched correlation rules, on the problem)
- `dt.event.correlation_tag` (correlation group, on the events)
- `duplicate_problem_ids`

## Investigation Tips

1. Compare event intervals first
- Check if active windows overlap.

2. Compare entity identity next
- Check `dt.smartscape_source.id` (preferred) and `dt.source_entity` (deprecated; still readable but will be removed).

3. Validate topology relationship
- If entities differ, check whether they are still part of the same vertical stack (for example process on host).
- If entities differ, check whether they are still part of the same horizontal stack (for example service calls service or frontend calls service).

4. Check merge policy flags
- Confirm whether `dt.davis.is_merging_allowed` is false on any involved event.

5. Check matched correlation rules
- List the rules on the problem record and map each to the event groups that share a correlation
  tag (see Matched Event Correlation Rules).
