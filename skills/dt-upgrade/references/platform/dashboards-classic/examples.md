# Dashboards Classic examples

<!-- Worked cases from test runs on a dev tenant. Load when you need to see what a finished plan looks like. -->

Three dashboards of different shapes. Each shows what the classic side and the migrate intent held, what the plan proposed, and the verdict.

## 1. A copy already exists: backfill, leave converted tiles alone

**Classic.** "Message queue overview", 10 Data Explorer tiles, a team-owned preset, shared with everyone in the environment (`ALL`/`VIEW`), no filters, no external link, no report. Five tiles filter on the tag `Capability:queue` through entity selectors.

**Found.** Step 1 found a gen3 copy made with the in-product Upgrade button: no label, summary tile with a UUID tile ID, "Upgraded **partially**". So no new migration, only the backfill path.

**Intent.** `partial`, 11 elements. Two placeholders read "The metric `builtin:containers.cpu.usagePercent` (and `memory.usagePercent`) can't be converted automatically to DQL". The five tag tiles converted, still using `classicEntitySelector(...tag("Capability:queue"))`. One converted tile carried `/* Warning: Agent version 1.285+ is required for container metrics. */`.

**Plan.**
- Rebuild CPU usage from `dt.containers.cpu.usage_user_time` plus `usage_system_time` as percent of one core, and Memory usage % from `resident_set_bytes` over `limit_bytes`. Split by `dt.smartscape.container`, names from `smartscapeNodes CONTAINER`, `percent` unit. Drop the tag part of their filter (no Grail field) and say so.
- Leave the five converted tag tiles as they are. List them as a Phase 3 risk and offer the entity-queries reference as a follow-up.
- Update the summary tile, add `upgraded-from-classic`, keep the copy's other tiles.
- Step 5: `makePublic`, with its own yes. Steps 6 and 7: skip.

**Verdict.** Backfilled. CPU matched the classic values to two decimals. Five tiles carry a Phase 3 risk for the dashboard owner.

## 2. Filters, zone, shares, link and report

**Classic.** "Service health", 19 tiles: Problems tiles, an SLO, a service tile, RUM tiles, an image, a browser monitor, and three Data Explorer tiles (request count, server-side response time split by service, Core Web Vitals). Seven dynamic filters (`HOST_VIRTUALIZATION_TYPE`, `APPLICATION_INJECTION_TYPE`, `SERVICE_TAG_KEY:service`, `HOST_TAG_KEY:name`, `CUSTOM_DIMENSION:Web application`, `CUSTOM_DIMENSION:Service`, one `genericTagFilters` entry), a default management zone, shares to a group, a user and `ALL`/`VIEW`, one anonymous link, and a weekly report with one subscriber.

**Intent.** `partial`. 15 placeholders, four converted tiles (image, browser monitor, request count, server-side response time). No filters, zone, shares, link or report anywhere in it.

**Plan.**
- Rebuild Problems as honeycombs per `event.status` (ACTIVE red, CLOSED green) with a "Show problems" link into the new Problems app that carries the tile's filters and the service tile (`dt.smartscape.service`). Rebuild eight RUM tiles from their configured applications on `user.sessions` and `user.events` and mark them `needs review` (session duration 2.2 s against 7.7 s in classic). Bounce rate is rebuilt from `characteristics.is_bounce` and marked `needs review`, because it reads differently from classic. Top conversion goals stays a placeholder. Key user action overview becomes an Apdex rating per user action, because key user actions have no equivalent in the new RUM data. Keep the rest as placeholders: the SLO tile waits until the SLO is upgraded. The `text` tile matches the title and links with the Name filter, and `entityTags` filter on `entity_tags`, which only classic-engine problems carry.
- `CUSTOM_DIMENSION:Service` matches the display name of `dt.entity.service` on both service metrics, so it becomes a `Service` variable listing service names. It's wired into the two converted service tiles with a `getNodeName(dt.smartscape.service)` filter inside `timeseries`, and their `by:` stays unchanged. The first version matched only a third of the requests with all selected: the variable query stopped at 1,000 of 1,917 names, a name with a backslash broke the tile once the limit was raised, and 12% of the requests had no service name. `| limit 10000`, `$Service:triplequote` and list entries for unnamed services fixed it: 1.38B of 1.39B requests with all selected. The Problems tiles take no dynamic filter.
- `CUSTOM_DIMENSION:Web application` matches no dimension: the RUM metrics call it `Application`, and that tile is a placeholder anyway. `HOST_VIRTUALIZATION_TYPE` maps to `hypervisor.type`, but no data tile has a host dimension. Both are dropped, like the tag and injection-type filters, which have no Grail field.
- The zone stays out. Show the candidate segments and ask which one replaces it.
- Step 5: group and user already shared on the copy, so share nothing new. `ALL`/`VIEW` becomes `makePublic`.
- Step 6: name the classic external link as a customer action for the owner; the skill creates no external links.
- Step 7: one workflow, weekly task only, recipient in `bcc`, timezone from the user.

**Verdict.** Migrated with gaps. Five placeholders (two out of scope), six dropped filters and the zone need decisions from the user. The link is a customer action.

## 3. Fresh migration that reports success

**Classic.** "Kubernetes cluster overview". No gen3 copy exists.

**Intent.** `success`, 25 elements (18 query tiles, 7 markdown tiles including the summary), no placeholders. 13 warning comments say the Kubernetes metrics need a DPS license with Kubernetes Monitoring, and 5 query tiles still use `classicEntitySelector`.

**Plan.** Reshape into a version-22 document, keep every tile, validate, store with `upgraded-from-classic`. List the 13 DPS warnings and confirm the tenant has the license. List the 5 entity-selector tiles as a Phase 3 risk. Steps 3b and 5 to 7 then depend on what the classic JSON, share settings and report config hold.

**Verdict.** Migrated. `success` does not mean done: without DPS the warned tiles show no data.
