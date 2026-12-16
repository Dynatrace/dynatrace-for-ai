---
name: dt-setup-android
description: 'Instruments an existing Android project (Kotlin or Java) with the Dynatrace Mobile Agent for basic monitoring. Covers zero-to-first-event setup only on a fresh project: Gradle plugin, agent config, and user privacy opt-in. Reads the pre-filled setup prompt from the Experience Vitals setup page when present. Stops if Dynatrace is already set up. Do not use for advanced Dynatrace configuration beyond initial instrumentation, for querying Dynatrace data (use dt-obs-frontends), for non-Android projects such as React Native, iOS or Flutter (use the matching dt-setup skill), or for non-Dynatrace monitoring tools.'
license: Apache-2.0
argument-hint: Paste the setup prompt from the Experience Vitals setup page, or provide the application ID and beacon URL
---

# Android Dynatrace Instrumentation

> **Scope:** Basic setup only — from zero to first event, plus a short explanation of automatic vs. manual user actions. This skill only works on a fresh setup: it does not repair or change an existing Dynatrace setup. For anything beyond initial instrumentation (writing manual user action code, crash grouping, data privacy policies, etc.) refer to the Dynatrace documentation directly.

If the user only asks how user actions work (automatic or manual), answer from [references/user-actions.md](references/user-actions.md): do not run the phases below and change no file.

## Phase 1: Detect

1. Check that the current directory is an Android project root by looking for `settings.gradle.kts` or `settings.gradle`. If neither exists, **stop and tell the user this is not an Android project root**, and ask them to navigate to the correct directory.
2. Check the project for an existing Dynatrace setup, as described in [references/detect.md](references/detect.md#check-for-an-existing-setup). If one is found, tell the user what was found and where, say that this skill only works on a fresh setup, and **stop without changing any file**. If the user instead reports a symptom on a project that already has Dynatrace (no data, Session Replay missing), do not stop: go to Phase 8 and change no file unless the user agrees.
3. Read Gradle, AGP and Java versions and compare them with the minimum requirements in [references/feature-support.md](references/feature-support.md#minimum-requirements). Note every requirement that is not met, but do not stop yet. Also look for other monitoring tools, as in [references/detect.md](references/detect.md#other-monitoring-tools). Never stop because of a finding.
4. Find the application module, as described in [references/detect.md](references/detect.md#finding-the-app-module). Use the directory of the first module that applies the Android application plugin as `APP_MODULE` for all paths below. If no such module is found, **stop and report it before asking the user for anything** — no files have been modified at this point. Include any unmet requirement from step 3 in that report.
5. Verify `minSdk`, the Kotlin version if the project declares it, and the Compose version (an explicit version, or the one a Compose BOM resolves to), as described in [references/feature-support.md](references/feature-support.md#minsdk) and [references/feature-support.md](references/feature-support.md#kotlin-and-compose). Then, if any requirement from steps 3 and 5 is not met, **stop** with the message in [references/feature-support.md](references/feature-support.md#when-a-requirement-is-not-met), listing every unmet requirement. Change no file.
6. Check for a `dynatrace-mobile-sdk-setup-config` block in the user's message and validate it, as described in [references/configure.md](references/configure.md#setup-prompt). Validate an application ID and beacon URL the user wrote in the message in the same way. If a value is missing or invalid, ask the user and never guess. Ask only now, after steps 1–5 passed.

## Phase 2: Recommend

**If the message contains a setup prompt block** (see [references/configure.md](references/configure.md#setup-prompt)), do not ask for any value the block provides: application ID, beacon URL, session replay and user opt-in mode all come from it. Still ask the privacy questions the block does not cover, if opt-in mode is on, as in [references/privacy-opt-in.md](references/privacy-opt-in.md#questions). If session replay is on and opt-in mode is off, explain and ask as described in [references/privacy-opt-in.md](references/privacy-opt-in.md#session-replay-requires-opt-in-mode); never change either value silently.

**Without a setup prompt block**, ask as follows.

**First**, ask only for the values the user has not already given in the message (use a given value as it is, after the validation in Phase 1, and do not ask for it again):

1. `applicationId` — Dynatrace application ID. Tell the user this can be found in their Dynatrace tenant, inside the mobile application they have already created.
2. `beaconUrl` — Dynatrace beacon URL. Tell the user this can also be found in their Dynatrace tenant, inside the same mobile application configuration.

Once the user provides both, **then** ask — unless the user already stated their session replay preference in their initial request, in which case skip this question and use what they said:

1. Session replay — should session replay be enabled? (yes/no)

Then ask the privacy questions in [references/privacy-opt-in.md](references/privacy-opt-in.md#questions) — user opt-in mode, and, if it is on, data collection level (not asked when session replay is on), crash reporting, and where the consent call goes. Skip any question the user already answered in their initial request. Never assume an answer: opt-in mode is not enabled unless the user chooses it. Session replay requires opt-in mode; if the user wants replay without opt-in, follow [references/privacy-opt-in.md](references/privacy-opt-in.md#session-replay-requires-opt-in-mode).

## Phase 3: Install

### Files to read before editing

- **Root** `build.gradle.kts` / `build.gradle` (sibling of the settings file)
- **App** `APP_MODULE/build.gradle.kts` / `APP_MODULE/build.gradle`
- **Entry-point source file** — read it whenever opt-in mode is on; edit it only if the consent call goes at app start; see below

### Finding the entry-point file

Needed only if opt-in mode is on. If opt-in mode is off, skip this section and do not edit any source file. If the user keeps the call in their own consent flow, still locate the entry-point file and detect its language (read-only) so the call is shown in Kotlin or Java, but do not edit any source file. Only the "consent call at app start" choice (see Phase 2) edits it. If no entry-point file is found, ask the user whether their code is Kotlin or Java.

**Preferred: Application class.** Search the source tree for a class that extends `Application`, using the commands in [references/detect.md](references/detect.md). If found, use that file. The privacy opt-in call goes inside its `onCreate()`, after `super.onCreate()`.

**Fallback: Launcher activity.** If no Application class exists, find the launcher activity in `AndroidManifest.xml` — it is the `<activity>` that contains:

```text
<action android:name="android.intent.action.MAIN" />
<category android:name="android.intent.category.LAUNCHER" />
```

Read the `android:name` attribute of that activity, locate its source file; the privacy opt-in call goes inside `onCreate()`, after `setContentView(...)` (or after `setContent { ... }` in a Jetpack Compose activity).

Once the file is found, detect the language from its extension: `.kt` = Kotlin, `.java` = Java.

> Do not assume the file is named `MainActivity`.

### Instrument

Before editing any file, record its original content. If any step fails for any reason (build error, missing file, unresolvable conflict, unexpected file structure, etc.):

1. **Stop immediately** — do not attempt further changes.
2. **Report the failure** — state clearly which step failed and why.
3. **Rollback all edits** — restore every file modified in this phase to its original content. If a file was created from scratch, delete it.
4. **Confirm rollback** — tell the user which files were restored and that the project is back to its original state.

Do not leave the project in a partially instrumented state.

First check whether the root build file is `build.gradle.kts` (Kotlin DSL) or `build.gradle` (Groovy DSL) and apply the matching syntax from [references/configure.md](references/configure.md). Add `userOptIn` only if the user chose opt-in mode.

> `com.dynatrace.instrumentation` **must** be applied in the root build file, not the app module.

Write `applicationId` and `beaconUrl` only into the `dynatrace` block of the root build file. Never pass them as command arguments, Gradle properties, or environment variables, and never write them to a log or print them. Do not run any command that prints them, such as showing the block you just wrote, and if a build error contains them, do not repeat them.

## Phase 4: Privacy opt-in

If the user did not choose opt-in mode, skip this phase: add no import and no privacy call, and continue with Phase 5.

Otherwise, follow [references/privacy-opt-in.md](references/privacy-opt-in.md#add-the-consent-call) with the user's choices from Phase 2: if the call goes at app start, add the imports and the call to the entry-point file, in its language (Kotlin or Java); if the user keeps it in their own consent flow, change no source file and show the call. Include `.withScreenRecordOptedIn(true)` only if session replay is enabled.

## Phase 5: Features

No feature-specific setup is available yet. Skip this phase and continue with Phase 6.

## Phase 6: Verify

Follow [references/verify.md](references/verify.md) in this order. Report a step as passed only if you ran it and it passed.

1. **Build.** Find the assemble task from the build types and product flavors in the app module build file; do not list tasks with `./gradlew tasks`, which fails on any broken unrelated task. With only `debug` and `release`, use `assembleDebug` without asking. With flavors or extra build types, ask which variant to build and suggest the debug one, because the launch check uses it. Check the task with `--dry-run`, then run it.
2. **Launch and agent.** Install and launch the debug variant on a device or emulator, and check in the log that the agent started. Once a device is connected, ask the customer whether to run the check, because it needs debug logging, which must be off in production, and only turn it on after a yes. Remove it afterwards.
3. **First session in the tenant.** This skill cannot check it. The steps to send and confirm the first session are in the Summary.

On a failed step, stop the checks, but still remove debug logging. Say which step failed and what to do, using the table in [references/troubleshooting.md](references/troubleshooting.md#when-a-verification-step-fails). Do not roll back the setup because of a failed launch or agent log check; the build failure rule in Phase 3 still applies to a failed build.

## Phase 7: Summary

Before you give the Summary, read the app's `applicationId` (plus debug `applicationIdSuffix`) in the app module's `build.gradle(.kts)`.

Give this Summary, also when a verification step failed or was not run. Use it exactly: same headings, rows, order and wording. Fill only the `<…>` parts and pick one state per row. A check is ✅ passed when you ran it and it passed, ✅ confirmed by you only when the user ran it by hand. Config in app is ✅ passed when the agent check passed, otherwise ➖ not checked. Keep `<your application ID>` as written; never put the real application ID in the query. Reply with only this Summary: no text before it, no lines added inside it, nothing after the Next steps list. Use the docs links exactly as written; never build or guess a link.

Row states:

- Views / navigation: ✅ on when the screens are activities. ⚠️ needs setup for fragments, Jetpack Compose or other UI (they need `Dynatrace.startView(...)`).
- Web requests: ✅ on for `HttpURLConnection` and `OkHttp` (and Retrofit). ⚠️ needs setup for other HTTP frameworks.
- Crash reporting, ANR: ✅ on. With user opt-in on, ✅ only if crash reporting is opted in, else ❌ off.
- Session Replay: ✅ on with `sessionReplay.enabled`, else ❌ off.
- `<app identifier>`: package name (`applicationId` + debug `applicationIdSuffix`).

```markdown
## Dynatrace setup summary

**Project:** <app name> (Android)

### Features
| Feature | State |
|---|---|
| App start | ✅ on / ❌ off |
| Views / navigation | ✅ on / ⚠️ needs setup |
| Web requests | ✅ on / ❌ off / ⚠️ needs setup |
| Crash reporting | ✅ on / ❌ off |
| ANR | ✅ on / ❌ off |
| User actions (automatic) | ✅ on / ❌ off |
| User interactions | set in Dynatrace |
| Session Replay | ✅ on / ❌ off |
| Session Replay for crashes | set in Dynatrace |
| User opt-in (privacy) | ✅ on / ❌ off |

### Verification
| Check | Result |
|---|---|
| Build | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not run (<why>) |
| Config in app | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not checked |
| Agent started | ✅ passed / ❌ failed / ✅ confirmed by you / ➖ not run (<why>) |
| First session | see "Check your first session" |

### Support and limitations
- Other monitoring tools: none found / found: <tool>. Running another monitoring tool alongside Dynatrace isn't recommended.
- Full list: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-02-support-and-limitations

### Check your first session
In the running app:
1. Tap a few buttons or controls.
2. Navigate to another screen and back.
3. Send the app to the background, then open it again. This sends the session.

Data can take a few minutes to appear. Then, in a Notebook, run (take the application ID from the frontend's instrumentation settings in Experience Vitals):

    fetch user.events
    | filter dt.rum.instrumentation.id == "<your application ID>"

If you don't have the application ID at hand, filter by the app identifier instead:

    fetch user.events
    | filter app.bundle == "<app identifier>"

Or in Experience Vitals: Overview > Mobile > select <app name>.

If nothing shows up and user opt-in is on: no data arrives until the app runs the consent call.

More about DQL: https://docs.dynatrace.com/docs/platform/grail/dynatrace-query-language/dql-guide

### Next steps
<only the lines below that apply; add no others:>
- <consent call: where to add it> Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-04-privacy-and-data-collection
- <each "needs setup" row: the step> Docs: <https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-05-app-performance or https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-06-web-request-performance>
- User interactions: check it in Experience Vitals > frontend settings.
- <only when Session Replay is off: Session Replay for crashes has no effect while Session Replay is off>
- <only when minSdk is below 30: ANRs are captured only on Android 11 or higher>
- <only when detect.md gives an action for the tool found: that action>
- Ask me about manual user actions, custom events or other APIs if you need more than automatic capture. Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-10-user-actions, https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-03-configuration
```

### Check user actions

If the user asks how to check their user actions, give [Check user actions](references/user-actions.md#check-user-actions). Never show it otherwise.

## Phase 8: Troubleshooting

If a verification step fails, no data appears after a few minutes, or Session Replay is missing in a session, work through [references/troubleshooting.md](references/troubleshooting.md) in order. Never print or repeat the application ID or beacon URL, and do not `cat` or Read the root build file or its `dynatrace` block, because they contain both: search for setting names with `grep -noE` as in the reference. Change no file unless the user agrees.
