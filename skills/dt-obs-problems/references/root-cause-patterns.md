# Root Cause Patterns Across Problems

Patterns for questions about many problems at once: which entities cause problems most often,
recurring root causes, blast radius per root cause, and summaries of causes and categories. For a
single problem, start from Specific Problem Details in SKILL.md instead.

Every query reads the root cause from both fields: `root_cause.smartscape_entity` on newer
problems, `root_cause_entity_id` and `root_cause_entity_name` on older ones. Affected entities
come from `smartscape.affected_entities` or, on classic-entity environments, from
`affected_entity_ids`, `affected_entity_types` and `affected_entity_names`.

## Contents

- [Root Cause by Entity Type](#root-cause-by-entity-type)
- [Infrastructure Root Cause with Service Impact](#infrastructure-root-cause-with-service-impact)
- [Problem Blast Radius](#problem-blast-radius)
- [Recurring Root Causes](#recurring-root-causes)
- [Cause Category vs. Root Cause Entity](#cause-category-vs-root-cause-entity)
- [Problem Cause Summaries](#problem-cause-summaries)

## Root Cause by Entity Type

Identify which entity types most frequently cause problems:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter not(dt.davis.is_duplicate)
| fieldsAdd root_cause_id = coalesce(toString(root_cause.smartscape_entity[id]), root_cause_entity_id),
    root_cause_name = coalesce(root_cause.smartscape_entity[name], root_cause_entity_name),
    root_cause_type = root_cause.smartscape_entity[type]
| filter isNotNull(root_cause_id)
| summarize problem_count = count(), by:{root_cause_type, root_cause_name}
| sort problem_count desc
| limit 20
```

## Infrastructure Root Cause with Service Impact

```dql
fetch dt.davis.problems, from:now() - 30m
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd root_cause_id = coalesce(toString(root_cause.smartscape_entity[id]), root_cause_entity_id),
    root_cause_name = coalesce(root_cause.smartscape_entity[name], root_cause_entity_name),
    root_cause_type = root_cause.smartscape_entity[type]
| filter root_cause_type == "HOST" or startsWith(root_cause_id, "HOST-")
| filter iAny(smartscape.affected_entities[][type] == "SERVICE")
    or iAny(affected_entity_types[] == "dt.entity.service")
| fields display_id, event.name, root_cause_name, smartscape.affected_entities, affected_entity_names
```

## Problem Blast Radius

Calculate entity impact per root cause:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter not(dt.davis.is_duplicate)
| fieldsAdd root_cause_id = coalesce(toString(root_cause.smartscape_entity[id]), root_cause_entity_id),
    root_cause_name = coalesce(root_cause.smartscape_entity[name], root_cause_entity_name),
    root_cause_type = root_cause.smartscape_entity[type]
| filter isNotNull(root_cause_id)
| fieldsAdd affected_count = arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids)))
| summarize
    avg_affected = avg(affected_count),
    max_affected = max(affected_count),
    problem_count = count(),
    by:{root_cause_name}
| sort avg_affected desc
```

## Recurring Root Causes

Identify entities repeatedly causing problems:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| fieldsAdd root_cause_id = coalesce(toString(root_cause.smartscape_entity[id]), root_cause_entity_id),
    root_cause_name = coalesce(root_cause.smartscape_entity[name], root_cause_entity_name),
    root_cause_type = root_cause.smartscape_entity[type]
| filter isNotNull(root_cause_id)
| summarize
    problem_count = count(),
    first_occurrence = min(event.start),
    last_occurrence = max(event.start),
    by:{root_cause_id, root_cause_name}
| filter problem_count > 3
| sort problem_count desc
```

## Cause Category vs. Root Cause Entity

These are different questions: pick the right approach:

- **"What causes problems?"** / **"most common cause"** → Summarize by `event.category`
  (SLOWDOWN, ERROR, RESOURCE_CONTENTION, AVAILABILITY, CUSTOM_ALERT). Explain what triggers each category.
- **"Which entity causes problems?"** / **"root cause entity"** → Group by
  `root_cause_name` (see Root Cause by Entity Type above). Lists specific services, hosts, or apps.

**Cause category breakdown** (use when asked about common causes, patterns, or types):

```dql
fetch dt.davis.problems, from:now() - 30d
| filter not(dt.davis.is_duplicate)
| summarize problem_count = count(), by: {event.category}
| sort problem_count desc
```

Then for each category, explain what triggers it using the Problem Categories table and
cite specific entities from the tenant data as examples.

## Problem Cause Summaries

When summarizing problem causes, categories, or patterns, provide a **comprehensive
breakdown** across all standard categories present in the data: AVAILABILITY, ERROR,
SLOWDOWN, RESOURCE_CONTENTION, and CUSTOM_ALERT. For each category found:

1. **Category name** and count of problems
2. **What triggers it**: brief explanation (e.g., RESOURCE_CONTENTION = CPU/memory/disk threshold
   exceeded; AVAILABILITY = service or entity became unreachable)
3. **Specific examples** from the tenant's data (affected entity names, problem IDs)

Do not stop after the first two categories: users expect the full picture. Reference
the Problem Categories table in SKILL.md for trigger descriptions.
