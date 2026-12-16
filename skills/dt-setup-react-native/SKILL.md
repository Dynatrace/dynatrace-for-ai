---
name: dt-setup-react-native
license: Apache-2.0
description: >-
  Integrate the Dynatrace React Native Plugin and Session Replay into a React Native or Expo project —
  dependency setup, dynatrace.config.js, Babel registration, npx instrumentation,
  navigation tracking, Session Replay, user privacy options, and verification. Handles both bare
  React Native and Expo (babel-preset-expo) Babel configuration automatically.
  Use when the user says: "add Dynatrace to React Native", "React Native plugin setup", "instrument React Native app",
  "integrate Dynatrace RN", "mobile observability React Native", "react-native-plugin",
  "dynatrace react native", "add Dynatrace to Expo", "instrument Expo app", "Dynatrace Expo setup",
  "React Native session replay", "react-native-session-replay", "enable session replay in React Native".
  Also use it when the user asks about Dynatrace user actions in a React Native app.
  Do NOT use for: querying RN RUM data (use dt-obs-frontends), non-React Native mobile setups,
  or Dynatrace server-side configuration.
---

# Dynatrace React Native Plugin Integration Skill

This skill integrates the Dynatrace React Native Plugin (and optionally Session Replay) into a React Native or Expo project — from zero to first event.

Use this skill when:

- The user wants to add Dynatrace monitoring to their React Native or Expo app
- The user asks to integrate, install, or set up the Dynatrace React Native Plugin
- The user wants to enable Session Replay in a React Native app

Work through the phases below in order, interacting with the user at each decision point. Read actual project files before suggesting changes — do not assume the current state.

If the user asks for something outside this setup (querying React Native RUM data, a non-React Native mobile app, or Dynatrace server-side configuration), say that it is outside this setup procedure, name `dt-obs-frontends` for RUM data, and do not start the phases.

If the user only asks how user actions work (automatic or manual), or asks for manual user action code, answer from [references/user-actions.md](references/user-actions.md): do not run the phases below and change no file. Show the example and let the user place it.

## Phase 1: Detect

1. Find the project root and check for a monorepo, and check where `dynatrace.config.js` lies. See [references/detect.md](references/detect.md#check-the-project-location).
2. Check the project for an existing Dynatrace setup. If one is found, tell the user what was found and where, say that this skill only works on a fresh setup, and stop without changing any file. See [references/detect.md](references/detect.md#check-for-an-existing-setup).
3. Check the versions in [references/feature-support.md](references/feature-support.md) before changing any file. If any is below the minimum, tell the user the version found, the minimum and what to update, and stop; Kotlin is the exception: warn and continue. If one cannot be determined, say it could not be verified and continue. See [references/feature-support.md](references/feature-support.md#when-a-requirement-is-not-met). In an Expo project with no `android/` and `ios/` folders, their versions cannot be read yet: run `npx expo prebuild` now, as the first change and before step 4, then check the Android and iOS rows. Nothing else is written before this check, so a stop leaves only the generated `android/` and `ios/` folders.
4. Look for the Experience Vitals prompt config block in the user's message and validate it. If it is present, use its values instead of asking, and ask only for keys that are missing or invalid. See [references/detect.md](references/detect.md#check-for-the-experience-vitals-prompt-config).
5. Before asking the user anything else, check whether `dynatrace.config.js` exists at the project root. It is input, not an existing setup.

   - **File exists:** Read it, show the `applicationId` and `beaconUrl`, and confirm they match the target environment. If the user already confirmed them in their message, do not show the values and do not ask again. If correct, run the `userOptIn` check and skip obtaining the config in Phase 3.
   - **File does not exist:** Obtain it in Phase 3.

6. Check the project for other monitoring tools, as described in [references/detect.md](references/detect.md#check-for-other-monitoring-tools). Never stop because of a finding.

The `userOptIn` / `DTXUserOptIn` check decides whether Phase 4 runs. See [references/detect.md](references/detect.md#check-for-dynatraceconfigjs).

## Phase 2: Recommend

**Prompt mode:** don't ask. Session Replay is on if `DTSessionReplayEnabled` or `DTSessionReplayForCrashesEnabled` is `true`. If Session Replay is on and `DTUserOptInMode` is `false`, explain that Session Replay needs User Opt-In mode, then ask whether to turn opt-in mode on or drop Session Replay. Never change either value silently.

Without the prompt, ask the user: **"Do you want to enable Session Replay?"** If they already said so, treat it as yes.

On yes, and if a config exists with `userOptIn` `false`, switch opt-in on now with the user's consent (section 4 of [references/session-replay.md](references/session-replay.md); skip its `npx instrumentDynatrace` re-run, Phase 3 runs it). If the config is obtained in Phase 3, apply section 4 right after obtaining it, so the answer is final before Phase 4. Remember the answer — Phase 4 and Phase 5 need it.

## Phase 3: Install

Details for every item are in [references/configure.md](references/configure.md).

### Obtain `dynatrace.config.js`

Only if Phase 1 found no file. In prompt mode, write it from the template with the prompt values and never offer the console download ([references/config-js.md](references/config-js.md#from-the-experience-vitals-prompt)). Without the prompt, ask the user whether to download it from the console (recommended) or to provide credentials manually (template: [references/config-js.md](references/config-js.md)). See [references/configure.md](references/configure.md#obtain-dynatraceconfigjs-only-if-no-file-was-found). Then apply the `userOptIn` check and flag Phase 4 if needed. If the user said yes to Session Replay in Phase 2, apply section 4 of [references/session-replay.md](references/session-replay.md) now.

### Install the plugin

Run:

```bash
npm install @dynatrace/react-native-plugin
```

The plugin is required at runtime, including in release builds.

### Install iOS pods (macOS only)

If on macOS and targeting iOS, run:

```bash
cd ios && pod install && cd ..
```

### Register Babel plugin and JSX runtime

For Expo, first make sure `babel-preset-expo` can be found from the project root ([details](references/configure.md#expo-only-make-sure-babel-preset-expo-can-be-found)). Then register `BabelPluginDynatrace` in `babel.config.js` ([details](references/configure.md#register-babel-plugin)), then register the JSX runtime for the project's preset, Expo or bare React Native ([details](references/configure.md#register-jsx-runtime)).

### Run `npx instrumentDynatrace`

```bash
npx instrumentDynatrace
```

Re-run it whenever `dynatrace.config.js` changes. Common mistakes and the Expo prebuild case: [references/configure.md](references/configure.md#run-npx-instrumentdynatrace).

### Manual SDK startup (only if `autoStart: false`)

Skip this if `autoStart` is `true` or absent in `dynatrace.config.js`. Otherwise follow [references/configure.md](references/configure.md#manual-sdk-startup-only-if-autostart-false) and re-run `npx instrumentDynatrace`.

## Phase 4: Privacy opt-in

**Skip this phase if `userOptIn` was not `true` after Phases 1, 2 and 3.**

Read [references/privacy-opt-in.md](references/privacy-opt-in.md) for the guidance on `DataCollectionLevel`, `crashReportingOptedIn`, Session Replay consent, and placement options. Ask the user the questions defined there, then apply the `applyUserPrivacyOptions(...)` call to the relevant file.

## Phase 5: Features

### Navigation tracking

If `@react-navigation/native` is in `package.json`, enable `react.navigation` in `dynatrace.config.js` and re-run `npx instrumentDynatrace`. See [references/navigation.md](references/navigation.md).

### Session Replay (optional)

Only if the Session Replay answer from Phase 2 is yes. Follow [references/session-replay.md](references/session-replay.md) for the Grail flags, plugin version check, package install, Android config flag, the `screenRecordOptedIn` requirement, masking, and console capability.

**Session Replay requires `userOptIn: true` and `screenRecordOptedIn: true`** (omitted or `false` means no recording; never add `SessionReplay.configure(...)` — it is deprecated and has no effect). The Android Gradle plugin also fails the build if `sessionReplay.enabled true` is set without `userOptIn`.

## Phase 6: Verify

Follow [references/verify.md](references/verify.md) in this order. Report a step as passed only if you ran it and it passed.

1. **Installed.** Check that the plugin, the Babel plugin and the native configuration are in place and match `dynatrace.config.js`.
2. **Build.** Build the app on a platform that is available.
3. **Launch and agent.** Run the app on a device, emulator or simulator and check in the log that the agent started. Ask the customer first, because the JavaScript indicators need debug logging, which must be off in production, and only turn it on after a yes. Remove it afterwards.
4. **First session in the tenant.** This skill cannot check it. The steps to send and confirm the first session are in the Summary.

On a failed step, stop the checks, but still remove debug logging. Say which step failed and what to do, using the table in [references/verify.md](references/verify.md#when-a-step-fails). If no data appears after 5 minutes, go to Phase 8.

## Phase 7: Summary

Before you give the Summary, read the app identifier of the platform you ran: `applicationId` in `android/app/build.gradle(.kts)` or `PRODUCT_BUNDLE_IDENTIFIER` in `ios/<App>.xcodeproj/project.pbxproj`.

Give this Summary, also when a verification step failed or was not run. Use it exactly: same headings, rows, order and wording. Fill only the `<…>` parts and pick one state per row. A check is ✅ passed when you ran it and it passed, ✅ confirmed by you only when the user ran it by hand. Config in app is check 3 in [verify.md](references/verify.md#check-what-is-installed); ➖ not checked with `autoStart: false`. Keep `<your application ID>` as written; never put the real application ID in the query. Reply with only this Summary: no text before it, no lines added inside it, nothing after the Next steps list. Use the docs links exactly as written; never build or guess a link.

Row states:

- Views / navigation: ✅ on when `react.navigation` is on and the app uses `@react-navigation` 5.x to 7.x. ⚠️ needs setup otherwise (views need `Dynatrace.startView(...)`).
- Web requests: ✅ on for `fetch`, `XMLHttpRequest` and libraries built on them. ⚠️ needs setup for other HTTP clients.
- Crash reporting, ANR: ✅ on. With user opt-in on, ✅ only if crash reporting is opted in, else ❌ off.
- Session Replay: ✅ on with `@dynatrace/react-native-session-replay` installed, else ❌ off.
- `<app identifier>`: the Android `applicationId` or iOS bundle identifier of the platform you ran.

```markdown
## Dynatrace setup summary

**Project:** <app name> (React Native)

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
- Full list: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-02-support-and-limitations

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
- <consent call: where to add it> Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-04-privacy-and-data-collection
- <each "needs setup" row: the step> Docs: <https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-05-app-performance or https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-06-web-request-performance>
- User interactions: check it in Experience Vitals > frontend settings.
- <only when Session Replay is off: Session Replay for crashes has no effect while Session Replay is off>
- <only when detect.md gives an action for the tool found: that action>
- Ask me about manual user actions, custom events or other APIs if you need more than automatic capture. Docs: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-10-user-actions, https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-03-configuration
```

### Check user actions

If the user asks how to check their user actions, give [Check user actions](references/user-actions.md#check-user-actions). Never show it otherwise.

## Phase 8: Troubleshooting

If no data appears after 5 minutes, or Session Replay is missing in a session, work through [references/troubleshooting.md](references/troubleshooting.md).
