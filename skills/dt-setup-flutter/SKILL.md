---
name: dt-setup-flutter
license: Apache-2.0
description: >-
  Integrate the Dynatrace Flutter Plugin into a Flutter project — dependency setup, config,
  SDK bootstrap, navigation tracking, Session Replay, and verification. Works on a fresh
  project only; stops if Dynatrace is already set up.
  Trigger: "add Dynatrace to Flutter", "Flutter plugin setup", "instrument Flutter app",
  "integrate Dynatrace Flutter", "mobile observability Flutter", "dynatrace_flutter_plugin",
  "Flutter session replay", "dynatrace_flutter_plugin_replay".
  Also use it when the user asks about Dynatrace user actions in a Flutter app.
  Do NOT use for: querying Flutter RUM data (use dt-obs-frontends), non-Flutter mobile setups,
  or Dynatrace server-side configuration.
---

# Dynatrace Flutter Plugin Integration Skill

Work through the phases below in order, interacting with the user at each decision point. Read actual project files before suggesting changes — do not assume the current state.

> **Scope:** This skill only works on a fresh setup. It does not repair or change an existing Dynatrace setup.

If the user only asks how user actions work (automatic or manual), or asks for manual user action code, answer from [references/user-actions.md](references/user-actions.md) and do not run the phases below. Change no file, unless the user explicitly asks to add the user action code and says where; then add it only there, as described in that file.

## Phase 1: Detect

1. Before asking the user anything, check the project for an existing Dynatrace setup, as described in [references/detect.md](references/detect.md#check-for-an-existing-setup). If one is found, tell the user what was found and where, say that this skill only works on a fresh setup, and **stop without changing any file**.
2. Check the prerequisites and read every minimum version in [references/feature-support.md](references/feature-support.md#minimum-versions): Flutter, Dart, Java, Gradle, AGP, Android `minSdk` and iOS deployment target. If any requirement is not met, **stop** with the message in [references/feature-support.md](references/feature-support.md#when-a-requirement-is-not-met), listing every unmet requirement. Change no file and ask nothing before this check passes. If a version could not be verified, say so in the first message after the checks and continue.
3. Check for a `dynatrace-mobile-sdk-setup-config` block in the user's message and validate it, as described in [references/configure.md](references/configure.md#setup-prompt). If a value is missing or looks off, ask for it in Phase 2 and never guess.
4. Check whether `dynatrace.config.yaml` exists at the project root, as described in [references/detect.md](references/detect.md#existing-dynatraceconfigyaml). If it does, use it and run the `userOptIn` check, which decides whether Phase 4 runs. With a setup prompt, compare the file with the prompt and ask before overwriting it. Otherwise obtain it in Phase 3.
5. Check the project for other monitoring tools, as described in [references/detect.md](references/detect.md#check-for-other-monitoring-tools). Never stop because of a finding.

## Phase 2: Recommend

Ask every open question in one message: missing or invalid setup prompt values, and Session Replay. Start Phase 3 once every open question is answered.

With a setup prompt, `DTSessionReplayEnabled` is the Session Replay answer. Do not ask it. Without one, ask the user: **"Do you want to enable Session Replay?"** If they already said so, treat it as yes.

On yes, run the Grail flag check and the opt-in check (sections 1 and 2) in [references/session-replay.md](references/session-replay.md) now, so the answer is final before Phase 4. If `dynatrace.config.yaml` is obtained in Phase 3, run sections 1 and 2 right after obtaining it. Remember the answer — Phase 4 and Phase 5 need it.

## Phase 3: Install

### Obtain `dynatrace.config.yaml`

Only if Phase 1 found no file, or the user agreed to overwrite it with the setup prompt values.

With a setup prompt, write the file from the base config plus the Grail flags and user opt-in blocks in [references/configure.md](references/configure.md#base-config-always-include), with the prompt values. Never offer Option A or B. Without one, ask the user which approach they prefer:

- **Option A — Download from console (recommended)**
- **Option B — Provide credentials manually:** collect all required values from the user before creating any files

Both options, the full template, and the Grail and userOptIn blocks are in [references/configure.md](references/configure.md). Then apply the [`userOptIn` check](references/configure.md#useroptin-check) and flag Phase 4 if needed. If the user said yes to Session Replay in Phase 2, run sections 1 and 2 of [references/session-replay.md](references/session-replay.md) now.

### Add the dependency

```bash
flutter pub add dynatrace_flutter_plugin
```

This adds the plugin under `dependencies` (it is required at runtime, including in release builds) and fetches dependencies. Confirm success before continuing.

### Run the Dynatrace configuration script

```bash
dart run dynatrace_flutter_plugin
```

This reads `dynatrace.config.yaml` and automatically configures Android Gradle and `ios/Runner/Info.plist`. No manual native file edits are needed. Run it without `--debug`, and never pass the application ID or beacon URL as script arguments.

Common mistakes to flag and correct:

- `flutter pub run dynatrace_flutter_plugin` — wrong, use `dart run dynatrace_flutter_plugin`
- Manual edits to `build.gradle` / `build.gradle.kts` or `Info.plist` — not needed

### Bootstrap the SDK in `main.dart`

Read `lib/main.dart`. Replace `runApp(...)` with `Dynatrace().start(...)`:

```dart
import 'package:dynatrace_flutter_plugin/dynatrace_flutter_plugin.dart';
import 'package:flutter/material.dart';

void main() {
  Dynatrace().start(const MyApp());
}
```

- `Dynatrace().start()` calls `runApp` internally — remove any separate `runApp` call
- `WidgetsFlutterBinding.ensureInitialized()` is not required by Dynatrace before `start()`, but keep it if your app needs it for other pre-start initialization (for example, plugin or platform setup)
- Do not `await` `Dynatrace().start()` itself; only use `await` for other app initialization that must complete before calling `start()`

### Add navigation tracking

In the root `MaterialApp` or `CupertinoApp`, add `DynatraceNavigationObserver()` to `navigatorObservers`:

```dart
MaterialApp(
  navigatorObservers: [DynatraceNavigationObserver()],
  ...
)
```

```dart
CupertinoApp(
  navigatorObservers: [DynatraceNavigationObserver()],
  ...
)
```

## Phase 4: Privacy opt-in

**Skip this phase if `userOptIn` was not `true` after Phases 1, 2 and 3.**

Read [references/privacy-opt-in.md](references/privacy-opt-in.md) for the full guidance on `DataCollectionLevel` (`UserBehavior`, `Performance`, `Off`), `crashReportingOptedIn`, Session Replay consent, and placement options. Ask the user the questions defined there and use their answers — do not choose the level or the crash reporting value yourself. Then apply the call to the relevant file.

## Phase 5: Features

### Session Replay (optional)

Only if the Session Replay answer from Phase 2 is yes. Read [references/session-replay.md](references/session-replay.md) (sections 3–5) for the replay package, the configuration script re-run, and the console capability.

### HTTP instrumentation (if applicable)

Check `pubspec.yaml` for the `http` package and search the codebase for `dart:io` `HttpClient` usages. If either is present, apply the instrumentation in [references/instrumentation-apis.md](references/instrumentation-apis.md). If none are present, note it for when network calls are added.

### User actions

No setup is needed: taps followed by a web request or navigation, and app starts, are captured automatically. Do not add manual user action code on your own initiative.

## Phase 6: Verify

Run the checks in [references/verify.md](references/verify.md) in order:

1. **Build:** `flutter build` for the chosen platform passes.
2. **Launch and agent start:** the app launches on a device or simulator and the agent's lines appear in the device log for the launched app's process. This needs debug logging for the checked platform: if it is not already on, turn it on only with the customer's yes, and restore the original setting afterwards.
3. **First session in the tenant:** this skill cannot read the tenant, so it never reports this step as done. The steps to send and confirm the first session are in the Summary.

Report a step as passed only if you ran it and it passed; otherwise report it as failed or not run, with the reason. On failure, say which step failed and what to do, from [references/verify.md](references/verify.md#when-a-step-fails). With level `Off`, or before consent is given, no session in the tenant is the expected result: say so, and never change the customer's privacy choice. Then give the summary in Phase 7.

## Phase 7: Summary

Before you give the Summary, read the app identifier from [verify.md](references/verify.md#app-id).

Give this Summary, also when a verification step failed or was not run. Use it exactly: same headings, rows, order and wording. Fill only the `<…>` parts and pick one state per row. A check is ✅ passed when you ran it and it passed, ✅ confirmed by you only when the user ran it by hand. Config in app is ✅ passed when the agent check passed, otherwise ➖ not checked. Keep `<your application ID>` as written; never put the real application ID in the query. Reply with only this Summary: no text before it, no lines added inside it, nothing after the Next steps list. Use the docs links exactly as written; never build or guess a link.

Row states:

- Views / navigation: ✅ on when `DynatraceNavigationObserver` was added, else ⚠️ needs setup.
- Web requests: ✅ on when every `http.Client()` was replaced with `Dynatrace().createHttpClient()`. ⚠️ needs setup for Dio (needs `dynatrace_flutter_plugin_dio`), `dart:io` `HttpClient` (manual timing) or no HTTP client yet.
- Crash reporting, ANR: ✅ on. With user opt-in on, ✅ only if crash reporting is opted in, else ❌ off.
- Session Replay: ✅ on with `dynatrace_flutter_plugin_replay` installed, else ❌ off.
- `<app identifier>`: the identifier from [verify.md](references/verify.md#app-id).

```markdown
## Dynatrace setup summary

**Project:** <app name> (Flutter)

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
- Full list: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-02-support-and-limitations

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
- <consent call: where to add it> Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-04-privacy-and-data-collection
- <each "needs setup" row: the step> Docs: <https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-05-app-performance or https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-06-web-request-performance>
- User interactions: check it in Experience Vitals > frontend settings.
- <only when Session Replay is off: Session Replay for crashes has no effect while Session Replay is off>
- <only when detect.md gives an action for the tool found: that action>
- Ask me about manual user actions, custom events or other APIs if you need more than automatic capture. Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-10-user-actions, https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-03-configuration
```

### Check user actions

If the user asks how to check their user actions, give [Check user actions](references/user-actions.md#check-user-actions). Never show it otherwise.

## Phase 8: Troubleshooting

If a verification step fails, or data is expected under the chosen privacy settings but none appears after a few minutes, or sessions appear but Session Replay is missing, work through the checks in [references/troubleshooting.md](references/troubleshooting.md) in order. No data because the customer chose level `Off` is not a fault to fix.
