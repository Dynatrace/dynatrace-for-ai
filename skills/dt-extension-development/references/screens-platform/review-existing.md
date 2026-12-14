# Reviewing and updating existing platform screens

Two jobs on `*.screen.json` files that already exist: **polish** them to a layout standard (tab names and merging, chart grouping, filtering, metric gating, chart choice), and **apply a known update** where a property or pattern changed, or was wrong from the start (for example emitted incorrectly by an automated conversion). Both are review-and-adjust work, the opposite of building:

**Apply only the rules and updates you are given. Do not invent heuristics, and do not invent content.** Hiding, removing, renaming, regrouping and reordering what is there is in scope. Authoring new charts, columns, tables, lookups or queries is not.

To build screens from a plan use [screens-platform](../screens-platform.md). To convert classic cards use [convert-classic](convert-classic.md); to repair a broken query use [fix-queries](fix-queries.md).

## Where the rules come from

- The layout guidance and schema rules in [screens-platform](../screens-platform.md) (Detail screen, Inventory screen, Charts, `dql-table`).
- Any standard or update the user states. Apply it the same way and say that no reference here has an entry for it.
- A rule with no mapping in [Applying each guideline](#applying-each-guideline) is applied from its description; say that it has no skill-specific JSON translation.

Do not look rules up elsewhere during a run.


## Scope guardrails (read before editing)

You do **not**:

- Create new screen files, not even a small landing screen.
- Migrate old-format screens (that is [convert-classic](convert-classic.md)).
- Invent content: no new charts, inventory columns, `dql-table`s, lookups, metrics or DQL queries.
- Fill an empty tab or screen. A guideline that says to hide empty tabs means removing the tab (or gating it with `conditions`), never inventing an aggregate chart or table.
- Apply a change that no rule or update names, even one you believe is better.
- Delete an element without the user's confirmation. A rename or in-place replacement is in scope; removing whole elements is not unconfirmed.

If applying a rule seems to need new content, or a transformation nobody described, **stop and ask**. Functional bugs you notice (typos, swapped `field` / `displayName`, malformed CSS variables, duplicate ids) are out of scope: list them separately, and if the user asks you to fix a broken query, use [fix-queries](fix-queries.md).

## Applying each guideline

Keyed by what the rule does, so it still applies when the rule list is reworded. Numeric thresholds come from the rule source you are using (the layout guidance in [screens-platform](../screens-platform.md), or the standard the user gave), not from this file.

### Tabs

- **Under-populated tabs.** Count the charts across the tab's chart-groups. Below the threshold, and with no `dql-table` or other special content, move the charts into the most related tab and drop the now-empty tab. Never merge a gated tab into an ungated one: the gate is lost.
- **Tab answers a question; title style.** Rename `title` to a short, sentence-case name for the question the tab answers, without the technology name. An `EntityDetailsInjection` keeps its single entry tab titled with the extension or technology name.
- **Empty tabs.** Remove the tab or its empty `vertical-layout`, or gate it with `conditions`. Never populate it. Confirm deletions.
- **Set and order.** Reordering existing tabs is in scope. A missing Properties or Events tab is new content: report it and point to [screens-platform](../screens-platform.md).
- **Overview tab.** If the standard says it has no sections, remove `sections` from its `chart-group` (the charts stay). If it cannot fit above the fold, tell the user instead of moving charts to a new tab.
- **Related entities.** Merge related-entity tabs into one tab with a section each only where they hold plain related-entity tables. Ask before merging anything else.

### Chart grouping

- Each `chart-group` outside the Overview tab defines `sections`, every chart carries a `sectionId`, and `searchEnabled: true` is set.
- On a group with more charts than the cap in the rule source, set `defaultVisibleChartsNumber` to the cap or fewer. Use the number from the rule source, not your own.

### Inventory filtering

- Ensure each column `field` is covered by a `filtering.filters[].fieldIds` entry. Adding a missing filter to a screen that already has a `filtering` block is in scope.
- A table with no `filtering` block at all (common on injection `dql-table`s) needs the whole block authored. That is new structure: **stop and ask**.

### Metric gating

- A tab whose content is only `timeseries` DQL should be hidden when its metric is not collected: a `conditionContext` probe plus a `dql-variable` condition ([screens-platform](../screens-platform.md#tabs-and-gating)). If a tab has none, name the tab and its primary metric to the user and ask before adding the gate.
- Tabs built from smartscape queries only (Properties, resource lists) need no gate.
- One probe query and one result field per unique metric; tabs sharing a metric share the field.

### Chart design

Changing the chart type or colors of an existing chart to match the standard is in scope; adding a chart is not. Where a rule would need new content (a faked availability value, a grouped "other" series), tell the user instead of writing the query.

### Applying a documented update

An update names an old pattern, the new pattern that replaces it, and the files it targets.

1. Search the target files for the old pattern. Skip files that do not contain it.
2. Make exactly that transformation and keep every other property, id and query. A rename stays a rename.
3. Updates are often functional (a property that no longer works), so behavior changes by design. That does not open the door to unrelated fixes.
4. An update that is missing from the reference is applied the same way from the user's description (old, new, scope) and flagged as having no entry.

A missing health donut, `Events` tab or other required element is new content: report it.

## Workflow

1. Glob `**/*.screen.json` and classify each by its top-level `type`: `EntityDetailsDefinition`, `InvExTypeDefinition`, `EntityDetailsInjection`, `InvExInjection`.
2. Take the rule or update set from [Where the rules come from](#where-the-rules-come-from).
3. Ground property names in the schema bundle (SKILL.md, Schemas) and in a well-formed sibling screen. Do not guess property names.
4. Walk [Applying each guideline](#applying-each-guideline) per screen. Apply only changes a rule or update backs.
5. Keep edits minimal: preserve ids, queries and metrics unless a rule requires the change.
6. Verify each edited file parses as JSON and still validates against its `$schema`.
7. Report the changes made, per file, and separately the functional bugs you saw and left. Say if you applied a rule that has no mapping here.

## Stop signs

- "I'll add a column, chart or table to make this more useful": new content. Stop and ask.
- "This empty screen should show an overview of...": hide or remove it, or ask.
- Citing a best practice that is not in the rule source (for example "to reduce scroll fatigue"): stop and apply only the documented rule.
- About to create a `*.screen.json`, write a query that did not exist, or delete an element unconfirmed: stop.
