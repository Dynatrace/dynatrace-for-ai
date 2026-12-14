# Dashboards Classic

**Gen3 replacement**: Dashboards

**Phase 2 required**: no

## What changes

Phase 3 removes Dashboards Classic. Classic dashboards move to the Dashboards app, where the in-product upgrade recreates the layout and the tile types it supports.

What that upgrade hands back to the customer is the work this reference covers: dynamic filters become variables, management zone filters become segments, unsupported built-in tiles are rebuilt as DQL tiles instead of markdown warnings, permissions are reassigned through document sharing, external links are named for the owner to recreate, and report subscriptions are rebuilt as workflows.

Data Explorer and Metrics are also removed in Phase 3 but need no migration work here. A Data Explorer result is only stored when it sits on a dashboard tile, and the in-product upgrade converts those tiles. Anything else is transient, and "Open with" opens a result in another app such as Notebooks. Requests about Data Explorer or Metrics route here.

## Prerequisites

- **Grail data availability per data type.** Not every classic data source exists on Grail yet. Before migrating a dashboard, check that each data type its tiles depend on is actually queryable on Grail — RUM is preview-only, and metric coverage is partial (see [Built-in Metrics on Grail](https://docs.dynatrace.com/docs/analyze-explore-automate/metrics/built-in-metrics-on-grail) for the classic-to-Grail metric mapping). A tile whose data type isn't on Grail cannot be rebuilt as a DQL tile no matter how the migrate intent maps it.
- **DPS licensing.** Kubernetes-based dashboards upgrade "successfully" but render no data without Dynatrace Platform Subscription (DPS) — the new Kubernetes metrics require DPS and its rate cards. This is a silent failure: nothing in the migrate response signals it. Confirm the tenant is DPS-enabled, and has opted into the rate cards the dashboard's tiles need, before treating a migration as done.
- **RUM preview enablement.** If a dashboard relies on RUM data, confirm the tenant is part of the RUM-on-Grail preview and has the new RUM agent enabled (frontend application settings: *Enablement and cost control > Enable new Real User Monitoring Experience*). Without it, RUM-based tiles have nothing to query on Grail regardless of migration logic.
- **A classic access token for the classic side.** Classic dashboards, their share settings, report subscriptions, classic SLOs and classic metrics are only on the classic API, and dtctl can't reach those endpoints. Call `https://<env-id>.live.dynatrace.com/api/...` directly with an access token (`dt0c01.*`) with `ReadConfig`, `slo.read` and `metrics.read`. Ask the user to put it in `DT_API_TOKEN`. Never print it, and never write it into a file you show.
- **Name the tenant on every dtctl call.** In the local CLI, pass `--context <target>` on each `dtctl` command. If `dtctl config current-context` is not the tenant the user named, stop and say so, because the current context can point at a production tenant. This guard applies to the local CLI only: the server has no config or context, and the caller fixes the tenant. Leave `--context` out there.
- **Dashboard validation needs the Dashboards app's `validate-dashboard` function.** Validation happens per app. Check that the tenant has it with `dtctl get functions --app dynatrace.dashboards`. Without it, treat any client-side parse as a syntax check only. Never describe it as validation, and say so explicitly to the user.
- **Management zones are a separate migration.** This reference only links a segment that already exists; it never builds one. Zones go through [management-zones.md](../management-zones/management-zones.md), which produces a plan the customer carries out and can merge several zones into one segment. A zone on the dashboard doesn't block the dashboard migration.

## Instructions

Migrate one dashboard at a time. In the local CLI every `dtctl` command below needs `--context <target>` before the subcommand; the examples leave it out for brevity. The classic dashboard is never changed, so reverting a migration means deleting the new gen3 dashboard. Steps 5 to 7 apply only when the classic dashboard had that feature. Skip them cleanly when it did not.

1. **Select the classic dashboard.** Rank candidates by `lastViewed` within the last 30 days, then by `popularity`. Show the top candidates and let the user pick one. Leave out dashboards that have both `dashboardMetadata.preset: true` and `owner: Dynatrace`. Those are built-in presets: their `shareSettings` return `403`, and the new Dashboards app ships its own ready-made dashboards. A preset owned by a user or team migrates like any other dashboard.

   Before you migrate, check whether the classic dashboard already has a gen3 copy. List gen3 dashboards with the label and with the upgrade summary tile, and match the classic ID in its link:
   ```dtctl
   dtctl get dashboards --add-fields labels --filter "labels contains 'upgraded-from-classic'" -o json
   ```
   The in-product Upgrade button adds no label, and the copy's name can differ from the classic one. So also list the user's own dashboards (`dtctl get dashboards --mine -o json`), fetch each, and look for a markdown tile with the classic ID in a link that reads `Upgraded **successfully** from [this classic dashboard](...id=<classicId>)` (or `**partially**`). The tile is not always tile `0`. If a copy exists, don't migrate again. Offer the backfill path below instead.

   Also search all gen3 dashboards for the classic name (`dtctl get dashboards -o json --limit 0`, match `name`). A dashboard with the same name but no summary tile is not an upgrade copy. Someone may have rebuilt it by hand, or a tool may deploy it. Don't treat it as a copy and don't skip it silently. Name it in the plan, with its ID and last modified date, and ask whether it already replaces the classic dashboard before you create a second one with the same name. Don't change, label or backfill it. If its ID starts with `monaco-`, Monaco deploys it from a config repository, so a manual change would be overwritten on the next deployment. Say so and leave it to the owner of that repository.

   List the classic dashboards, then fetch the chosen one and keep the response as `classic.json`. Both calls need a shell with `curl` and the classic token, so they run in the local CLI. The server runtime may not be able to make this call: check first, and if it cannot, ask the user to run it and hand over the JSON.
   ```bash
   curl -s -H "Authorization: Api-Token $DT_API_TOKEN" "https://<env-id>.live.dynatrace.com/api/config/v1/dashboards"
   curl -s -H "Authorization: Api-Token $DT_API_TOKEN" "https://<env-id>.live.dynatrace.com/api/config/v1/dashboards/<dashboardId>"
   ```
   The list returns `id`, `name`, `owner` and `lastModified` for every dashboard, and `lastViewed` (epoch ms) and `popularity` only for dashboards that have them. Treat a missing `lastViewed` as not viewed recently.

2. **Call the migrate endpoint.** It returns an intent, not a stored document, and changes nothing on the classic dashboard. Requires dtctl 0.45.0 or later. Keep the result as `intent.json`. dtctl may print a hint to use another command for this path; ignore it for this call. `exec api` is not available on the dtctl server, so on the server ask the user to run this call and hand over the result.
   ```dtctl
   dtctl exec api /platform/classic/environment-api/v2/dashboards/migrateTo3rdGen/<dashboardId>
   ```
   - A missing ID returns `500`, not `404`. On a `500`, check the ID before you retry.
   - The tiles are under the literal key `result["dt.elements"]` and the title under `result.document.title`. Read `result["migration-status"]` (`success` or `partial`).
   - On `partial`, find the tiles that were not converted. Each is a `singleValue` element whose `dt.query` is `data record(info = "...")` and whose `description` reads `Tile type <CLASSIC_TYPE> cannot be converted automatically.`, `Found no direct mapping for metric ...` or `The metric <key> can't be converted automatically to DQL ...`. Element 0 is a summary markdown tile that lists the same tiles.
   - The intent has no variables, segments or management zones. The upgrade drops dynamic filters.
   - A third placeholder wording, `Could not upgrade the tile: The tile is not configured yet or the metric does not exist in Grail.`, names no metric. Read the tile's metric from the classic JSON. If the metric no longer exists in classic either, the tile was already broken, so offer to drop it. This applies to tiles whose rebuild needs the configured metric. Tile types that tile-rebuilds.md rebuilds from the tile type alone (`NETWORK`, `NETWORK_MEDIUM`, `PURE_MODEL`, `AWS`, `UEM_ACTIVE_SESSIONS`, `THIRD_PARTY_MOST_ACTIVE`) are rebuilt whatever `configured` says.
   - A fourth wording, `Required field(s) missing. Current dimensions: ...; Missing dimensions: '<dimension>'`, means the Grail metric exists but lacks a dimension the classic tile splits or filters by. Offer a rebuild without that dimension and say what the tile no longer shows, or keep the placeholder. Don't substitute a different dimension.
   - Converted tiles can carry warnings as `/* Warning: ... */` comments at the top of `dt.query`, even when `migration-status` is `success`. Seen so far: `Rollup <x> is not supported in DQL` (the tile now aggregates differently), `These metrics are currently not available in Grail: [...]` (the tile returns no data), the Kubernetes DPS licensing note, and `Agent version 1.285+ is required for container metrics`. List every warning in the step 4 plan, and run each warned query once before you count the tile as converted.

3. **Convert the intent into a gen3 document** in `dashboard.json`. The intent is not storable. Gen3 needs `version`, `variables`, and `tiles` and `layouts` maps keyed by ID. Set `version` to the highest schema version `validate-dashboard` accepts. A rejected version returns a message naming the accepted ones (21 and 22 in November 2026). See the shape under Outcome.

   a. Reshape `result.dt.elements`. Give each element the next ID (`"0"`, `"1"`, and so on) and create one entry in `tiles` and one in `layouts` per ID. Keep element 0, the summary tile. Its link to the classic dashboard is the only record of where the new dashboard came from.
      - `{dt.markdown}` becomes `{ "type": "markdown", "content": <dt.markdown> }`.
      - `{dt.query}` becomes `{ "type": "data", "query": <dt.query>, ... }`. Copy `title`, `description`, `visualization`, `visualizationSettings` and `querySettings` (use `{}` when absent). Copy the element's `dt.timeframe` to `timeframe`.
      - Leave every tile the upgrade converted exactly as it is: its query, timeframe and filters belong to the upgrade. The only edits allowed are wiring a variable (step 3b), the fixes validation requires (step 3d), and a title the Titles rule in tile-rebuilds.md replaces. Many converted queries still depend on classic entities, through `classicEntitySelector(...)` or `dt.entity.*`. They work today but break when classic entities go away in Phase 3. List them in the step 4 plan as a Phase 3 risk, and don't rewrite them as part of the migration. Offer the [entity-queries](../entity-queries/entity-queries.md) reference as a separate follow-up for those tiles. It rewrites entity selectors and checks the result against the original query.
      - Copy `layout` to `layouts[<id>]` unchanged. Copy `settings.dt.gridLayout` to `content.settings.gridLayout`. Gen3 grids carry a `columnsCount` (72 is common), so do not rescale to 24 columns. If the intent has none, leave it out: the layouts keep their canvas coordinates.
      - Copy `settings.dt.timeframe` to `content.settings.defaultTimeframe` as `{ "value": <dt.timeframe>, "enabled": true }`.

   b. Convert filters. Dynamic filters become `variables`. A management zone filter becomes a segment in `content.settings.defaultSegments` (`{ "enabled": true, "value": [{ "id": <segmentId>, "variables": [] }] }`).
      - The default timeframe carries over in the intent. The default management zone does not, and `migration-status` stays `success` without it.
      - For a default management zone, find the segment that the management-zone migration built for it. That migration is not 1:1 and can merge zones, so never pick a segment by name alone. List the candidates and ask the user which one replaces the zone:
        ```dtctl
        dtctl get segments -o json --limit 0
        ```
        Put the chosen `uid` in `content.settings.defaultSegments`. If no segment exists yet, leave the zone out and offer the [management-zones](../management-zones/management-zones.md) reference as a follow-up. Once the segment exists, link it through the backfill path. Apply the same rule to tile-level zones and to the zone on an anonymous link.
      - Read the filters from the classic dashboard JSON, not the intent. `dashboardMetadata.dashboardFilter.managementZone` holds the default zone (`id`, `name`). `dashboardMetadata.dynamicFilters.filters` holds strings of three shapes: a built-in dimension (`HOST_VIRTUALIZATION_TYPE`), an entity tag key (`SERVICE_TAG_KEY:<key>`, `HOST_TAG_KEY:<key>`) and a custom dimension (`CUSTOM_DIMENSION:<name>`). `dynamicFilters.genericTagFilters` holds objects with `displayName`, `tagKey`, `entityTypes` and `suggestionsFromEntityType`.
      - Turn each dynamic filter into one multi-select query variable: `version: 3`, `key` and `name` set, `type: "query"`, `visible: true`, `editable: true`, `multiple: true`, `defaultValue: ["3420b2ac-f1cf-4b24-b62d-61ba1ba8ed05*"]` (all selected). `validate-dashboard` accepted version 3 with an array default in November 2026, while the dt-app-dashboards `variables.md` still shows version 2 with a string default. The query returns exactly one field, so a variable that should show names returns names and never IDs. Then wire it into every tile whose data has that entity or dimension. Wire after the data command (`| filter ... in [...]`), because `timeseries filter:` does not accept a subquery. On a `timeseries` tile that means keeping the dimension in `by:` (for example `by: { dt.smartscape.host }`), filtering on it right after the command, and aggregating after the filter (`| summarize usage = avg(usage[]), by: { timeframe, interval }`). Checked in the UI on a test tenant: selecting one hypervisor type changed the host CPU line (about 16% for VMware against 7% for all hosts), and selecting all values matched the unfiltered query. If the tile has no `by:` at all (one total across all entities), the dimension is not in the result and cannot be filtered: add it to `by:`, filter, then aggregate again across it (`sum` for counts and rates, `avg` for averages, where an average of per-entity averages is approximate, so say so in the tile description). Fetch tiles need nothing extra: the `| filter ... in [...]` after the `fetch` command works as written.
        | Classic filter | Variable `input` | Tile wiring |
        | - | - | - |
        | Built-in dimension, `<ENTITY>_<ATTRIBUTE>` | Distinct values of the matching Smartscape attribute. Find it in [auto-tagging-field-mapping.md](../entity-queries/auto-tagging-field-mapping.md). `HOST_VIRTUALIZATION_TYPE` is `hypervisor.type` on `HOST`. Hosts without a value (physical hosts) would drop out, so list `coalesce(hypervisor.type, "(none)")`. | `\| filter dt.smartscape.host in [smartscapeNodes HOST \| filter in(coalesce(hypervisor.type, "(none)"), array($Var:triplequote)) \| fields id]` |
        | Entity tag key, `<ENTITY>_TAG_KEY:<key>` and `genericTagFilters` | Smartscape nodes carry no classic tags. Resolve the tag to a field or primary tag with [mass-data-filtering-strategy.md](../entity-queries/mass-data-filtering-strategy.md), then list that field's values. Name a `genericTagFilters` variable after its `displayName`. | Same pattern on the resolved field. If the tag resolves to nothing, drop the filter and say so. |
        | Custom dimension, `CUSTOM_DIMENSION:<name>` | `<name>` is the dimension's display name, not its key. Find the key in each tile metric's `dimensionDefinitions` (`GET /api/v2/metrics/<key>` with the classic token): `Service` is `dt.entity.service` on `builtin:service.*`. For a string dimension, list its distinct values. For an `ENTITY` dimension, list node names, with the ID for unnamed nodes and one `(no service)` entry for data without a node: `smartscapeNodes SERVICE \| fieldsAdd label = if(isNull(name) or name == "", toString(id), else: name) \| fields label \| append [data record(label = "(no service)")] \| dedup label \| sort label \| limit 10000`. | String: `filter: { in(<dimension>, array($Var:triplequote)) }` inside `timeseries`. Entity: `filter: { in(coalesce(if(getNodeName(dt.smartscape.service) == "", toString(dt.smartscape.service), else: getNodeName(dt.smartscape.service)), toString(dt.smartscape.service), "(no service)"), array($Var:triplequote)) }` inside `timeseries`. This keeps the converted `by:` and needs no subquery. |
        "All selected" is not "no filter". The dashboard substitutes every value the variable query returned, so the filter must match all the data. A classic filter with nothing selected showed everything. Three things break that:
        - A variable query returns at most 1,000 values unless it ends in `| limit <n>`. With 1,917 service names, "all" covered about a third of the requests.
        - `array($Var)` inserts values unescaped, so one name with a backslash fails the whole tile with a DQL syntax error. Use `array($Var:triplequote)`.
        - Data with no matching value (unnamed nodes, or records without the entity) drops out. Give them an entry in the list, as in the entity pattern above.

        Wire a variable only into tiles whose data has that entity or dimension, and not into Problems counts, where it would hide every problem outside that dimension. If no tile qualifies, don't add the variable; list the filter as dropped. Show the user each variable and the tiles it wires into in the step 4 plan. Validation in step 3d rejects a reference to an undefined variable (`dangling_variable_reference`).
      <!-- TODO: confirm the Grail key for classic custom dimension names, and filters on RUM attributes such as APPLICATION_INJECTION_TYPE, which need RUM on Grail. -->

   c. Rebuild the unsupported tiles found in step 2 as DQL tiles. Follow [tile-rebuilds.md](./tile-rebuilds.md) and replace `query`, `visualization` and `visualizationSettings` in place. Keep the layout. Then update the "What hasn't been upgraded" list in the summary tile to what is still left, add a second list "Rebuilt by the upgrade skill, please check" with one line per rebuilt tile and what differs from classic, and keep its link to the classic dashboard. The intent puts a backslash before every backtick in that tile (and before parentheses, on some tenants), so remove those backslashes.
      Name every placeholder you could not rebuild in the step 4 plan.

   d. Validate the document with the Dashboards app. Wrap the content as `{ "document": <content> }` in `validate.json`:
      ```dtctl
      dtctl exec function dynatrace.dashboards/validate-dashboard --method POST --data validate.json
      ```
      dtctl returns the function's response as a JSON string in `result.body`; parse it to read `success`. On `false`, `error.issues` lists each problem with a JSON `path`, a `message` and a `code` (for example `invalid_dql` at `$.tiles["1"].query`). Fix the tile at that path and validate again. Stop after three rounds and show the user what is still rejected.
      The function checks the schema (version, tile types, field types) and DQL syntax and variable references. It does not check visualization names or that every tile has a layout, and it does not run queries, so it can't tell whether a tile returns data. Running each rebuilt or warned query once (steps 2 and 3c) covers that. `dtctl query` does not know the dashboard variables: replace `$dt_timeframe_from` and `$dt_timeframe_to` with literals and drop the `$dt_filter_segments` lines before you run a tile. dtctl writes a large result to a `result-file` instead of printing it, which looks like 0 rows in a quick check, and its compact output hides zero values, which look like null. `dtctl apply --dry-run` is a client-side preview only and is not validation.

4. **Get approval, then store the dashboard.** Show the user the plan: the classic title and ID, `migration-status`, the new dashboard name, how many tiles were converted, rebuilt and left as placeholders, everything not carried over (dynamic filters, management zones), the validation result, and which of steps 5 to 7 apply. Write nothing before they say yes. Then store it:
   ```dtctl
   dtctl apply -f dashboard.json --label upgraded-from-classic -o yaml
   ```
   For a new dashboard, don't set `id`; the server assigns it. To update an existing one (backfill), pass `--id <id>`. Record the returned `id` and URL. The `upgraded-from-classic` label marks every dashboard this skill stores. The classic ID stays in the tile 0 link. `--label` replaces all labels on a document, so when you update an existing dashboard, read its labels first and pass them again with this one.

5. **Reapply permissions (conditional).** Skip when `dashboardMetadata.shared` is `false`.
   - Read `GET /api/config/v1/dashboards/<dashboardId>/shareSettings`. Each `permissions` entry has a `type`, an `id` and `permission` (`VIEW` or `EDIT`). A `GROUP` `id` is the IAM group UUID, so pass it to `dtctl share` unchanged. A `USER` `id` is the user's login (an email), so resolve it to the IAM user ID with `dtctl get users --filter <login>` first. A service identity has an id like `<uuid>@service.sso...`: filter by the uuid part, and tell the user it is a service identity, not a person, before you share with it. Map `VIEW` to `read` and `EDIT` to `read-write`.
   - `{ "type": "ALL", "permission": "VIEW" }` means everyone in the environment can view. The gen3 match is making the document public, which gives every user read-only access:
     ```dtctl
     dtctl exec api "/platform/document/v1/documents/<newDashboardId>:makePublic" -X POST
     ```
     Get a yes first, since it opens the dashboard to every user. `makePublic` leaves direct shares in place: on a test tenant the user, group and read-write shares were all still there after it. `ALL` with `EDIT` has no gen3 match: say so, and offer group shares instead.
   - Sharing with a group notifies every member. Ask the user whether to notify, and pass `--no-notify` if not.
   dtctl can't look up a group by its UUID, so show the group IDs as they are. Show the user each grant you intend to make and get a yes. Where the classic and gen3 models do not line up, say so and do not guess. Then reapply:
   ```dtctl
   dtctl share dashboard <newDashboardId> --group <group-uuid> --access read [--no-notify]
   dtctl share dashboard <newDashboardId> --user <user-uuid> --access read-write [--no-notify]
   ```
   `share` is not yet available on the dtctl server port, and neither are `dtctl get users` (the USER lookup) and `exec api` (the `makePublic` call and the direct-share listing). In DT Assist, make the whole step a customer action and list the grants.

6. **Report the external link (conditional).** Skip when the classic dashboard had no anonymous access link. Don't create a gen3 external link, ever: it opens the dashboard to people without a Dynatrace account, so whether and how to share it is the dashboard owner's decision. This step is descoped to reporting.
   - The same `shareSettings` response holds the classic link under `publicAccess`. `managementZoneIds` lists one entry per link (`default` means no management zone). Never print the classic `urls`, because each one carries an access token.
   - Name the link in the plan and the final report as a customer action, with its zone. Tell the user that tiles on a gen3 external link run under the data access of the user who creates it, and that only a user who owns and created the dashboard can create one.

7. **Recreate report subscriptions (conditional).** Skip when reporting was off on the classic dashboard. A classic report is an email with a link to the dashboard. Weekly subscribers get it every Monday morning, monthly subscribers on the first Monday of the month. Gen3 has no report subscriptions, so create one workflow per dashboard that covers both cadences. Ask the user for the timezone, and name the workflow and the email after the gen3 dashboard.
   - Read reporting from the classic Configuration API. List `GET /api/config/v1/reports` and keep the entry whose `dashboardId` matches. Then read `GET /api/config/v1/reports/<reportId>`. Act only when `enabled` is `true`. `subscriptions.WEEK` and `subscriptions.MONTH` hold the subscriber email lists. Make both calls with the classic token, as in step 1. A dashboard with no report entry, or with both lists empty, skips this step.
   - The migrate intent says nothing about reports and reports `success` even when reports are on. Check the reports config for every dashboard, whatever `migration-status` says.
   - Copy the subscribers once, at migration time. Later changes go through the workflow owner, because gen3 has no self-service subscription. Say so in the plan.
   - Add a task only for a cadence that has subscribers. Put recipients in `bcc` and leave `to` empty; the send-email action accepts that. The send-email action takes at most 10 addresses per field, so split a longer list into extra tasks (`weekly_report_2`, and so on).
   - Write the email from the template below. Link the dashboard itself and say "You'll need to sign in to Dynatrace." Never use an external link in a report email. Write `now()` in the link as `now%28%29`, or Markdown ends the link early. Use `now()-30d` for the monthly task. Don't name a person or mention the classic dashboard; the platform adds an "Automated by" link to the workflow under the body.
   - Show the plan (workflow title, schedule, every recipient with their cadence) and get a yes before you apply it.
   ```yaml
   title: "Report: <dashboard name>"
   trigger:
     schedule:
       isActive: true
       timezone: "<timezone>"
       trigger: { type: cron, cron: "0 6 * * 1" }
   tasks:
     weekly_report:
       action: dynatrace.email:send-email
       input:
         bcc: <subscriptions.WEEK>
         subject: "Weekly report: <dashboard name>"
         content: |
           **Weekly report for <dashboard name>**
           {{ now('<timezone>').strftime('%B') }} {{ now('<timezone>').day }}, {{ now('<timezone>').year }}

           Go to [<dashboard name>](<link>#from=now%28%29-7d&to=now%28%29) to see the last 7 days. You'll need to sign in to Dynatrace.

           You're subscribed to this report. To unsubscribe, contact the owner of the workflow linked below.
     monthly_report:
       action: dynatrace.email:send-email
       conditions: { custom: "{{ now('<timezone>').day <= 7 }}", else: SKIP }
       input: { bcc: <subscriptions.MONTH>, subject: "Monthly report: <dashboard name>", content: <as weekly, "Monthly", -30d, "the last 30 days"> }
   ```
   ```dtctl
   dtctl apply -f report-workflow.yaml -o yaml
   ```

**Backfill an already-upgraded dashboard.** A dashboard upgraded with the in-product button has tiles and layout, but nothing the upgrade hands back. Pair it with its classic dashboard through the summary tile link. If the user deleted that tile, suggest a match by name and ask. Then run steps 3b to 7 against the existing gen3 dashboard: read its current JSON, change only what those steps add, keep its tiles and its existing labels, and add `upgraded-from-classic`. If the copy holds only the summary tile, fill it from the migrate intent as in step 3a and say so. Before step 5, list the copy's existing direct shares (`dtctl exec api /platform/document/v1/direct-shares`, then `/direct-shares/<id>/recipients`; filter by `documentId` yourself) and share only what is missing. Get a yes before each write, as in the normal flow.

When the user wants another dashboard, start again at step 1.

## Customer actions

- Migrate Dashboards Classic to Dashboards using the provided migration functionality in the Dashboards Classic app
- Open the new dashboard next to the classic one and compare them. A tile can load with no data, for example Kubernetes without DPS or RUM without the preview.
- Rebuild every tile left as a placeholder. The agent lists them in the step 4 plan.
- Recreate dynamic filters as variables and management zone filters as segments if step 3b was not completed.
- Reapply sharing in Dashboards when the agent cannot run `dtctl share`. Use the grants the agent listed.
- Recreate the external link. Open the migrated dashboard in Dashboards, select Share externally, and create a link. Set Segments to the segment that replaces the classic link's management zone. Do it last, as the user whose data access the link should reflect.
- Recreate report subscriptions as a workflow if step 7 could not.
- Delete the classic dashboard only after you accept the result. The agent never deletes it.

## Examples

Three worked cases are in [examples.md](./examples.md): a backfill on an existing copy, a dashboard with filters, shares, a link and a report, and a fresh migration that reports `success` with warnings.

## Outcome

Each migrated classic dashboard has one new gen3 dashboard. The classic dashboard is unchanged. `dashboard.json` is the deployment-agnostic artifact. Apply it with dtctl, Monaco, Terraform or the UI.

```json
{
  "name": "<document.title>",
  "type": "dashboard",
  "content": {
    "version": 22,
    "settings": { "gridLayout": { "mode": "canvas" } },
    "variables": [],
    "tiles": { "1": { "type": "data", "title": "...", "query": "...", "visualization": "...", "visualizationSettings": {}, "querySettings": {} } },
    "layouts": { "1": { "x": 0, "y": 0, "w": 8, "h": 8 } }
  }
}
```

End with one row per dashboard. Fill `Sharing`, `Link` and `Report` with `done`, `customer action` or `n/a`:

| Classic ID | New ID | Status | Converted | Rebuilt | Placeholders | Filters | Sharing | Link | Report |
| - | - | - | - | - | - | - | - | - | - |

## Validation

A dashboard counts as migrated when all of these hold:
- `validate-dashboard` returned `success` for the stored document, and the stored version read back matches it.
- Every rebuilt or warned query ran once, and each tile is marked `rebuilt`, `rebuilt, needs review` or `left as placeholder`.
- The dashboard carries `upgraded-from-classic`, and its summary tile still links to the classic ID.
- Every share, `makePublic` and workflow you created reads back as planned, and the workflow is active only if the user asked for that.
- The final report names every placeholder, dropped filter, segment question, Phase 3 risk tile and customer action.
- The classic dashboard is unchanged.

To track progress across a tenant, list the migrated dashboards and compare their classic IDs (from the summary tile links) with the classic list from step 1 (leave out `--context` on the server):
```dtctl
dtctl get dashboards --add-fields labels --filter "labels contains 'upgraded-from-classic'" -o json --limit 0 --context <target>
```

The Readiness Dashboard will include a link to a page with the popular dashboards to prioritize migration. New dashboards usage can be included as a success metric.

## References

- [Dashboards](https://docs.dynatrace.com/docs/analyze-explore-automate/dashboards-and-notebooks/dashboards-new)
- [Dashboards Classic upgrade guide](https://docs.dynatrace.com/docs/analyze-explore-automate/dashboards-classic/upgrade-guide-dashboards)
- [Gen3 tile types and visualization fields](../../../../dt-app-dashboards/references/tiles.md)
- [Gen3 variables](../../../../dt-app-dashboards/references/variables.md)
