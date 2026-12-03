# Problem Impact Analysis

Assess business and technical impact of problems by analyzing affected users, entities, service dependencies, and problem scope to prioritize incident response.

## Contents

- [Overview](#overview)
- [Key Impact Fields](#key-impact-fields)
- [Largest Impact](#largest-impact)
- [Active Problem Triage](#active-problem-triage)
- [User Impact Analysis](#user-impact-analysis)
- [Service Impact Analysis](#service-impact-analysis)
- [Entity Impact Analysis](#entity-impact-analysis)
- [Impact Level Analysis](#impact-level-analysis)
- [Combined Impact Scoring](#combined-impact-scoring)
- [Time-Based Impact Analysis](#time-based-impact-analysis)
- [Best Practices](#best-practices)
- [Investigation Workflow](#investigation-workflow)
- [Common Pitfalls](#common-pitfalls)
- [Related Documentation](#related-documentation)

## Overview

Impact analysis helps answer critical questions:
- **How many users are affected?** (`dt.davis.affected_users_count`)
- **Which services are impacted?** (`SERVICE` entries in `smartscape.affected_entities`, or `dt.entity.service`)
- **What is the blast radius?** (count of affected entities)
- **At what system layer?** (`dt.davis.impact_level`)
- **How critical is this?** (combination of users + services + category)

## Key Impact Fields

| Field | Description | Type | Usage |
|-------|-------------|------|-------|
| `dt.davis.affected_users_count` | Estimated users impacted | integer | Prioritization metric |
| `dt.davis.impact_level` | System layers (Application, Services, Infrastructure, Environment, Synthetic) | array of string | Determines user visibility. A problem can carry more than one level, so compare with `in(<value>, dt.davis.impact_level)`, not `==` |
| `smartscape.affected_entities` | Record array of directly impacted entities, each with `id`, `type`, and `name` | record[] | Blast radius via `arraySize()`; project members with `[][id]` / `[][type]` |
| `dt.entity.service` | Affected service IDs on classic-entity environments | array | Business criticality. On Smartscape-native environments take the `SERVICE` entries of `smartscape.affected_entities`; `dt.smartscape.service` is empty on problems |
| `affected_entity_ids`, `affected_entity_types`, `affected_entity_names` | Affected entities on classic-entity environments | string[] | Read them as well as `smartscape.affected_entities`; see the skill's Two Field Families |
| `event.category` | Problem type (AVAILABILITY, ERROR, etc.) | string | Severity indicator |

## Largest Impact

For "which problem has the largest impact": rank the problems, then estimate the users of the top
ones. `dt.davis.affected_users_count` never decides the order; show it only as a column labelled
recorded estimate. It is empty on platform-engine problems (`rca_engine == "platform"`), and on a
problem that reaches only the Synthetic impact level it does not count users of a real
application.

**Ranking:** active problems first, problems that reach only the Synthetic impact level (a failing
monitor) after the others, then problems on a service or an application, then by the number of
affected entities in either field family, then the earliest started. Problems without any affected
entity drop out, and so do problems that name only `ENVIRONMENT-0000000000000001`:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| fieldsAdd classic_ids = arrayRemoveNulls(iCollectArray(
      if(affected_entity_ids[] != "ENVIRONMENT-0000000000000001", affected_entity_ids[])))
| fieldsAdd impact_radius = coalesce(arrayMax(array(
      arraySize(smartscape.affected_entities), arraySize(classic_ids))), 0),
    user_facing = coalesce(iAny(in(smartscape.affected_entities[][type], {"SERVICE", "FRONTEND"})), false)
      or coalesce(iAny(in(affected_entity_types[], {"dt.entity.service", "dt.entity.application"})), false),
    synthetic_only = coalesce(arraySize(dt.davis.impact_level) == 1
      and in("Synthetic", dt.davis.impact_level), false)
| filter impact_radius > 0
| fields display_id, event.id, event.name, event.status, event.start, event.end, synthetic_only,
    user_facing, impact_radius, recorded_estimate = dt.davis.affected_users_count,
    smartscape.affected_entities
| sort event.status asc, synthetic_only asc, user_facing desc, impact_radius desc, event.start asc
| limit 10
```

When the first problems all have one affected entity, nothing stands out by scope: say so, and
let the user estimate below name the largest.

**Users of the top problems:** for the problems among the first 10 with a `FRONTEND` entity (at
most 5), count the users active on that application during the problem. Set `interval:` to the problem's duration; the
buckets snap to fixed sizes around the window, so report the highest bucket as "about N users
active on the application in a <bucket size> period around the problem", next to the ranking:

```dql
timeseries users = countDistinct(dt.frontend.user.active.estimated_count),
    from:"2026-11-17T01:13:00Z", to:"2026-11-17T01:52:00Z", interval:39m,
    filter: dt.smartscape_source.id == toSmartscapeId("FRONTEND-55699DF56A65481D")
| fields bucket_size = interval, timeframe, users, highest = arrayMax(users)
```

- The count is users of the application, not only those who saw the failure: call it potential
  user impact.
- Never add the counts of several problems or buckets: the same users appear in each.
- A problem that lists the application only under its classic `APPLICATION-` ID has no
  `FRONTEND` ID to filter by: say the user count is not available, do not report 0.

## Active Problem Triage

### Active Problems by Category

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| filter event.status == "ACTIVE"
| summarize problem_count = count(), by: {event.category}
| sort problem_count desc
```

### High-Impact Active Problems (affecting many users)

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| filter event.status == "ACTIVE"
| filter dt.davis.affected_users_count > 100
| fields event.start, display_id, event.name, dt.davis.affected_users_count, event.category
| sort dt.davis.affected_users_count desc
```

### High-Impact Active Problems (affecting many smartscape entities)

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| filter event.status == "ACTIVE"
| filter arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids))) > 5
| fields event.start, display_id, event.name, event.category,
    smartscape_names = smartscape.affected_entities[][name], affected_entity_names,
    impacted_entity_count = arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids)))
| sort impacted_entity_count desc
```

## User Impact Analysis

### High-Impact Problems

Problems affecting many users:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| filter dt.davis.affected_users_count > 0
| fields
    display_id,
    event.name,
    event.category,
    dt.davis.affected_users_count,
    dt.davis.impact_level
| sort dt.davis.affected_users_count desc
```

### User Impact Threshold Categorization

Classify problems by user impact severity:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| filter isNotNull(dt.davis.affected_users_count)
| fieldsAdd impact_severity = if(dt.davis.affected_users_count > 1000, "CRITICAL",
    else: if(dt.davis.affected_users_count > 100, "HIGH",
    else: if(dt.davis.affected_users_count > 10, "MEDIUM", else: "LOW")))
| summarize problem_count = count(), by:{impact_severity, event.category}
| sort impact_severity asc
```

### User Impact Trending

Track user impact over time:

```dql
fetch dt.davis.problems, from:now() - 14d
| filter not(dt.davis.is_duplicate)
| filter isNotNull(dt.davis.affected_users_count)
| summarize
    total_users_affected = sum(dt.davis.affected_users_count),
    avg_users_per_problem = avg(dt.davis.affected_users_count),
    max_users_in_problem = max(dt.davis.affected_users_count),
    by:{time_bucket = bin(event.start, 1h)}
| sort time_bucket asc
```

### Active Problem Impact Dashboard

Real-time impact view:

```dql
fetch dt.davis.problems, from:now() - 2h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| summarize
    total_problems = count(),
    total_affected_users = sum(dt.davis.affected_users_count),
    total_affected_entities = sum(arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids)))),
    critical_problems = countIf(dt.davis.affected_users_count > 100),
    availability_issues = countIf(event.category == "AVAILABILITY"),
    error_issues = countIf(event.category == "ERROR")
```

## Service Impact Analysis

### Multi-Service Impact

Problems affecting multiple services:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd services = arrayRemoveNulls(iCollectArray(if(smartscape.affected_entities[][type] == "SERVICE",
    smartscape.affected_entities[][name])))
| fieldsAdd smartscape_services = coalesce(arraySize(services), 0),
    classic_services = coalesce(arraySize(dt.entity.service), 0)
| fieldsAdd service_count = if(classic_services > smartscape_services, classic_services,
    else: smartscape_services)
| filter service_count > 1
| fields display_id, event.name, service_count, services, dt.entity.service
| sort service_count desc
```

### Business-Critical Service Problems

Focus on specific critical services:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| filter iAny(smartscape.affected_entities[][id] == toSmartscapeId("SERVICE-CRITICAL-APP"))
    or iAny(dt.entity.service[] == "SERVICE-CRITICAL-APP")
| fields
    event.start,
    display_id,
    event.name,
    event.status,
    event.category,
    dt.davis.affected_users_count
| sort event.start desc
```

### Service Problem History

Identify services with recurring problems:

```dql
fetch dt.davis.problems, from:now() - 30d
| filter not(dt.davis.is_duplicate)
| expand e = smartscape.affected_entities
| filter e[type] == "SERVICE"
| summarize
    problem_count = count(),
    unique_categories = collectDistinct(event.category),
    total_users_affected = sum(dt.davis.affected_users_count),
    avg_users_per_problem = avg(dt.davis.affected_users_count),
    by:{service = e[name]}
| filter problem_count > 5
| sort problem_count desc
```

On classic-entity environments, problems without `smartscape.affected_entities` list their
services in `dt.entity.service`. Their names are in `affected_entity_names`:

```dql
fetch dt.davis.problems, from:now() - 30d
| filter not(dt.davis.is_duplicate)
| filter coalesce(arraySize(smartscape.affected_entities), 0) == 0
| expand dt.entity.service
| filter isNotNull(dt.entity.service)
| summarize problem_count = count(), by:{dt.entity.service}
| filter problem_count > 5
| sort problem_count desc
```

### Service Dependency Impact

When one service affects many others:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd root_cause_name = coalesce(root_cause.smartscape_entity[name], root_cause_entity_name)
| filter isNotNull(root_cause_name)
| fieldsAdd services = arrayRemoveNulls(iCollectArray(if(smartscape.affected_entities[][type] == "SERVICE",
    smartscape.affected_entities[][name])))
| fieldsAdd smartscape_services = coalesce(arraySize(services), 0),
    classic_services = coalesce(arraySize(dt.entity.service), 0)
| fieldsAdd service_count = if(classic_services > smartscape_services, classic_services,
    else: smartscape_services)
| filter service_count > 1
| fields
    display_id,
    event.name,
    root_cause_name,
    service_count,
    services,
    dt.entity.service
| sort service_count desc
```

## Entity Impact Analysis

### Problem Blast Radius

Calculate how many entities each problem affects:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd affected_count = coalesce(arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids))), 0)
| filter affected_count > 0
| fields display_id, event.name, event.category, affected_count
| sort affected_count desc
```

### Scope Categorization

Categorize by breadth of impact:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| fieldsAdd affected_count = coalesce(arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids))), 0)
| fieldsAdd scope = if(affected_count == 0, "None", else: if(affected_count == 1, "Single",
    else: if(affected_count <= 5, "Limited",
    else: if(affected_count <= 20, "Moderate", else: "Wide"))))
| summarize problem_count = count(), by:{scope, event.category}
| sort scope asc
```

### Entity Type Impact

Which entity types are most frequently affected:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter not(dt.davis.is_duplicate)
| expand smartscape.affected_entities
| fieldsAdd entityType = smartscape.affected_entities[type]
| summarize
    problem_count = count(),
    avg_users_affected = avg(dt.davis.affected_users_count),
    by:{entityType}
| sort problem_count desc
```

### Cross-Entity Problems

Entities appearing in multiple problems, from both entity field families:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| fieldsAdd entityId = arrayDistinct(arrayConcat(
      iCollectArray(toString(smartscape.affected_entities[][id])), affected_entity_ids))
| expand entityId
| filter isNotNull(entityId) and entityId != "ENVIRONMENT-0000000000000001"
| summarize
    problem_count = countDistinct(event.id),
    categories = collectDistinct(event.category),
    total_user_impact = sum(dt.davis.affected_users_count),
    by:{entityId}
| filter problem_count > 1
| sort problem_count desc
```

## Impact Level Analysis

### Distribution by Impact Level

Analyze problems by system layer:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter not(dt.davis.is_duplicate)
| summarize
    problem_count = count(),
    avg_affected_users = avg(dt.davis.affected_users_count),
    total_affected_users = sum(dt.davis.affected_users_count),
    by:{dt.davis.impact_level, event.category}
| sort problem_count desc
```

### Application-Level Problems

Focus on user-facing issues:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| filter in("Application", dt.davis.impact_level)
| fields
    display_id,
    event.name,
    event.category,
    dt.davis.affected_users_count,
    smartscape.affected_entities,
    affected_entity_names
| sort dt.davis.affected_users_count desc
```

## Combined Impact Scoring

### Priority Score Calculation

Create a composite priority score:

```dql
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd
    user_score = coalesce(dt.davis.affected_users_count, 0) / 10,
    entity_score = coalesce(arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids))), 0) * 5,
    category_score = if(event.category == "AVAILABILITY", 100,
        else: if(event.category == "ERROR", 50,
        else: if(event.category == "SLOWDOWN", 25, else: 10)))
| fieldsAdd priority_score = user_score + entity_score + category_score
| fields display_id, event.name, priority_score, event.category, dt.davis.affected_users_count
| sort priority_score desc
| limit 20
```

### Critical Problem Identification

Multi-criteria critical problem detection:

```dql
fetch dt.davis.problems, from:now() - 4h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| fieldsAdd classic_ids = arrayRemoveNulls(iCollectArray(
      if(affected_entity_ids[] != "ENVIRONMENT-0000000000000001", affected_entity_ids[])))
| fieldsAdd affected_entity_count = coalesce(arrayMax(array(
      arraySize(smartscape.affected_entities), arraySize(classic_ids))), 0)
| fieldsAdd
    is_high_user_impact = coalesce(dt.davis.affected_users_count, 0) > 100,
    is_availability_issue = event.category == "AVAILABILITY",
    is_wide_scope = affected_entity_count > 10
| fieldsAdd is_critical = is_high_user_impact or is_availability_issue or is_wide_scope
| filter is_critical
| fields
    display_id,
    event.name,
    recorded_estimate = dt.davis.affected_users_count,
    event.category,
    affected_entity_count,
    event.start
| sort affected_entity_count desc, event.start asc
```

## Time-Based Impact Analysis

### Problem Duration vs Impact

Analyze if high-impact problems take longer to resolve:

```dql
fetch dt.davis.problems, from:now() - 30d
| filter not(dt.davis.is_duplicate) and event.status == "CLOSED"
| filter isNotNull(dt.davis.affected_users_count)
| fieldsAdd
    duration_minutes = (event.end - event.start) / 60000000000,
    impact_category = if(dt.davis.affected_users_count > 100, "High",
        else: if(dt.davis.affected_users_count > 10, "Medium", else: "Low"))
| summarize
    avg_duration = avg(duration_minutes),
    p95_duration = percentile(duration_minutes, 95),
    problem_count = count(),
    by:{impact_category}
```

### Peak Impact Hours

When do high-impact problems occur:

```dql
fetch dt.davis.problems, from:now() - 7d
| filter not(dt.davis.is_duplicate)
| filter dt.davis.affected_users_count > 50
| fieldsAdd hour_of_day = formatTimestamp(event.start, format:"HH")
| summarize
    problem_count = count(),
    avg_users_affected = avg(dt.davis.affected_users_count),
    by:{hour_of_day}
| sort hour_of_day asc
```

## Best Practices

### Prioritization Strategy

1. **User-facing first**: `affected_users_count > 0` = highest priority
2. **Impact level**: `Application` level indicates end-user visibility
3. **Scope**: More affected entities = wider blast radius
4. **Category**: `AVAILABILITY` typically more urgent than `SLOWDOWN`
5. **Root cause**: Infrastructure problems may have cascading effects

### Query Optimization

```dql
// ✅ GOOD - Filter early, calculate later
fetch dt.davis.problems, from:now() - 4h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| filter dt.davis.affected_users_count > 50
| fieldsAdd priority_score = dt.davis.affected_users_count * 10
```

```dql
// ❌ BAD - Calculating before filtering
fetch dt.davis.problems, from:now() - 4h
| fieldsAdd priority_score = dt.davis.affected_users_count * 10
| filter not(dt.davis.is_duplicate)
```

### Handle Null Values

```dql
// ❌ WRONG - Nulls sort first, skew results
fetch dt.davis.problems
| sort dt.davis.affected_users_count desc
```

```dql
// ✅ CORRECT - Filter nulls first
fetch dt.davis.problems, from:now() - 24h
| filter isNotNull(dt.davis.affected_users_count)
| sort dt.davis.affected_users_count desc
```

```dql
// ✅ CORRECT - Use coalesce for calculations
fetch dt.davis.problems, from:now() - 24h
| fieldsAdd user_score = coalesce(dt.davis.affected_users_count, 0) * 10
```

### Array Field Handling

```dql
// ✅ CORRECT - Count affected entities in either field family
fetch dt.davis.problems, from:now() - 24h
| fieldsAdd entity_count = arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids)))
| filter entity_count > 0
```

```dql
// ✅ CORRECT - Check an entity in either field family
fetch dt.davis.problems, from:now() - 24h
| filter iAny(smartscape.affected_entities[][id] == toSmartscapeId("SERVICE-ABC"))
    or iAny(affected_entity_ids[] == "SERVICE-ABC")
```

```dql
// ✅ CORRECT - Expand array for aggregation
fetch dt.davis.problems, from:now() - 24h
| expand e = smartscape.affected_entities
| summarize count(), by:{type = e[type]}
```

## Investigation Workflow

### Step 1: Identify High-Impact Active Problems

```dql
fetch dt.davis.problems, from:now() - 2h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| filter dt.davis.affected_users_count > 10 or arrayMax(array(arraySize(smartscape.affected_entities), arraySize(affected_entity_ids))) > 5
| fields display_id, event.name, event.category, dt.davis.affected_users_count
| sort dt.davis.affected_users_count desc
```

### Step 2: Assess Service Impact

```dql
fetch dt.davis.problems, from:now() - 7d
| filter display_id == "P-XXXXXXXXXX"
| sort timestamp desc | limit 1
| fields display_id, smartscape.affected_entities, affected_entity_ids, affected_entity_names,
    dt.entity.service, dt.davis.impact_level
```

### Step 3: Calculate Blast Radius

```dql
fetch dt.davis.problems, from:now() - 7d
| filter display_id == "P-XXXXXXXXXX"
| sort timestamp desc | limit 1
| fieldsAdd smartscape_total = coalesce(arraySize(smartscape.affected_entities), 0),
    classic_total = coalesce(arraySize(affected_entity_ids), 0)
| fieldsAdd total_entities = if(classic_total > smartscape_total, classic_total,
    else: smartscape_total)
| fieldsAdd services = arrayRemoveNulls(iCollectArray(if(smartscape.affected_entities[][type] == "SERVICE",
    smartscape.affected_entities[][name])))
| fieldsAdd smartscape_services = coalesce(arraySize(services), 0),
    classic_services = coalesce(arraySize(dt.entity.service), 0)
| fieldsAdd service_count = if(classic_services > smartscape_services, classic_services,
    else: smartscape_services)
| fields display_id, total_entities, service_count, services, dt.entity.service
```

### Step 4: Correlate with Business Context

- Map affected services to business functions
- Check if critical services are impacted
- Consider time of day (business hours vs off-hours)
- Assess compliance/SLA implications

## Common Pitfalls

### Not Filtering Duplicates

```dql
// ❌ WRONG - Counts duplicate problems
fetch dt.davis.problems, from:now() - 24h
| summarize total_users = sum(dt.davis.affected_users_count)
```

```dql
// ✅ CORRECT
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate)
| summarize total_users = sum(dt.davis.affected_users_count)
```

### Ignoring Active vs Closed Status

```dql
// ❌ WRONG - Includes resolved problems in "current impact"
fetch dt.davis.problems, from:now() - 24h
| summarize current_impact = sum(dt.davis.affected_users_count)
```

```dql
// ✅ CORRECT
fetch dt.davis.problems, from:now() - 24h
| filter not(dt.davis.is_duplicate) and event.status == "ACTIVE"
| summarize current_impact = sum(dt.davis.affected_users_count)
```

### Not Considering Time Context

```dql
// ❌ BAD - Too broad, includes old problems
fetch dt.davis.problems
| filter event.status == "ACTIVE"
```

```dql
// ✅ GOOD - Recent problems only
fetch dt.davis.problems, from:now() - 4h
| filter event.status == "ACTIVE"
```

## Related Documentation

- **problem-correlation.md**: Correlating problems with logs and telemetry
- **../SKILL.md**: Core problem analysis concepts
