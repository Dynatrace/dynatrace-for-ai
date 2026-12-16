# Verify

Steps to confirm that the setup works. Report a step as passed only if you ran it yourself and it passed; a step you could not run is "not run", with the reason. Never print log lines, the `applicationId` or the `beaconUrl`: the agent log and the native files contain them, so only count matches. If the user shares the log with support, tell them to review it for IDs and URLs first.

## Contents

- [What to expect with the chosen privacy settings](#what-to-expect-with-the-chosen-privacy-settings)
- [Choose the platform and flavor](#choose-the-platform-and-flavor)
- [App ID](#app-id)
- [Build](#build)
- [Launch and check that the agent started](#launch-and-check-that-the-agent-started)
- [Confirm the first session in your tenant](#confirm-the-first-session-in-your-tenant)
- [When a step fails](#when-a-step-fails)

## What to expect with the chosen privacy settings

Before the tenant check, check what data the privacy settings from Phase 4 allow. The customer chose them; never change the data collection level or the crash reporting value to make verification pass.

| Privacy settings | What arrives in Dynatrace |
|---|---|
| Opt-in mode off (`userOptIn` `false` or absent) | Sessions |
| Opt-in mode on, consent screen (Option 1) | Nothing until someone accepts consent in the app; then data for the level chosen there |
| Opt-in mode on, level `UserBehavior` or `Performance` applied | Sessions |
| Opt-in mode on, level `Off`, crash reporting off | Nothing. No session is expected, and this is not a setup failure |
| Opt-in mode on, level `Off`, crash reporting on | Crash reports only. No session is expected |

- **Consent screen:** tell the user to accept consent in the app before they use it for the tenant check.
- **Level `Off`:** do not present the tenant check as a pass/fail test. Tell the user that no session will appear because of the level they chose. If they want to check the data pipeline, they can apply another level in a debug build themselves, and go back to their own choice afterwards. Do not make that change for them.

The build and agent-start checks below do not depend on these settings: the agent starts in every privacy mode.

## Choose the platform and flavor

Run `flutter devices` before asking anything.

- An Android device or emulator is listed: Android can be checked. If several Android devices are listed, ask which one and add `-s DEVICE_ID` to every `adb` command below.
- An iOS simulator is listed (macOS only): iOS can be checked. If several simulators are booted, ask which one and use its UDID instead of `booted` in every `xcrun simctl` command below.
- Both: ask which platform to check.
- Neither, or `flutter` cannot run: report the build and launch checks as not run, with the reason, and continue with the tenant check. Still read the app ID below.

If the project defines flavors (`productFlavors` in `android/app/build.gradle(.kts)`, or schemes other than `Runner` in `ios/Runner.xcodeproj/xcshareddata/xcschemes`), ask which flavor to check. Add `--flavor FLAVOR` to every `flutter build` and `flutter run` command below.

## App ID

Read the app's own identifier for the chosen platform and flavor; the launch and the tenant check both need it. It is not the Dynatrace application ID.

- Android (`PACKAGE_NAME`): `applicationId` in `android/app/build.gradle(.kts)`, plus the `applicationIdSuffix` of the debug build type and of the chosen flavor, if any.
- iOS (`BUNDLE_ID`): `PRODUCT_BUNDLE_IDENTIFIER` of the `Runner` target in `ios/Runner.xcodeproj/project.pbxproj`, for the Debug configuration (of the chosen flavor, if any).

If the value is a variable that you cannot resolve from the project, tell the user which identifier to fill in instead of guessing.

## Build

- Android: `flutter build apk --debug`. The output is `build/app/outputs/flutter-apk/app-debug.apk`, or `app-FLAVOR-debug.apk` with a flavor.
- iOS (simulator): `flutter build ios --simulator --debug`. The output is `build/ios/iphonesimulator/Runner.app`.

The build passes when the command exits with 0. A passing build shows that the project compiles with the Dynatrace plugin. It does not show that the agent starts. If the build fails, report it as failed and the launch and agent check as not run (build failed); do not launch an older build.

## Launch and check that the agent started

The check reads the device log of the launched app. The agent writes its lines only with debug logging, which must not stay on in production. Check the block of the platform being checked in `dynatrace.config.yaml`:

- Android block has `debug.agentLogging true`, or iOS block has `DTXLogLevel` set to `ALL`: logging is already on. Use it, do not ask, and tell the user to remove it before a production build.
- Otherwise (absent, or another value such as `OFF`): ask, and do not turn it on without a yes.

> To check in the device log that the agent started, I need to turn on Dynatrace debug logging temporarily. It is meant for development only: it can slow the app down and write sensitive information to the log, so it must be off in anything you release. I will remove it right after the check and tell you when it is gone. Do you want me to run this check? (yes/no) More details: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-03-configuration

If the answer is no, report the launch and agent check as not run (declined by the customer) and continue with the tenant check. Otherwise run the steps below in order. If a command fails (`dart run`, the rebuild, the install or the launch), stop there: report that step as failed with its first error line, do not run the later launch and log steps, still restore debug logging (step 6), and continue with the tenant check.

1. **Turn on debug logging** (only if it was not already on), for the platform being checked: `debug.agentLogging true` inside `defaultConfig` of the Android block, or `<key>DTXLogLevel</key><string>ALL</string>` in the iOS block. If the key already exists with another value, change that value and note the original. Run `dart run dynatrace_flutter_plugin`, then build again as in [Build](#build).
2. **Stop any running instance**, so the agent starts again. Android: `adb shell am force-stop PACKAGE_NAME`. iOS: `xcrun simctl terminate booted BUNDLE_ID` (an error that the app is not running is fine).
3. **Install and launch** the build you just made, never an older one.

Android (use `app-FLAVOR-debug.apk` with a flavor):

```bash
adb install -r build/app/outputs/flutter-apk/app-debug.apk
adb shell monkey -p PACKAGE_NAME -c android.intent.category.LAUNCHER 1
```

`adb install` must print `Success`. `monkey` exits with 0 even when nothing was launched: if its output contains `No activities found` or `monkey aborted`, the launch failed.

iOS:

```bash
xcrun simctl install booted build/ios/iphonesimulator/Runner.app
xcrun simctl launch booted BUNDLE_ID
```

`xcrun simctl install` and `xcrun simctl launch` exit with a non-zero code on failure.

If the build passed but its output is not at these paths, use `flutter run -d DEVICE_ID --debug` instead, which builds, installs and launches the app. It keeps running in the foreground, so start it in the background with its output in a temporary file outside the project, wait until the app is launched, and stop the process after step 5.

4. **Process ID.** Count only the lines of the app you launched, so that other apps on the device cannot pass the check. Android: `adb shell pidof -s PACKAGE_NAME`. iOS: the number that `xcrun simctl launch` prints after the bundle ID; after `flutter run`, use `xcrun simctl spawn booted launchctl list | grep BUNDLE_ID` (first column). The process can take a moment to appear: retry every second for up to 10 seconds. No process ID after that means the app did not launch: that is a launch failure, not an agent failure.
5. **Agent log.** Count the agent lines of that process every 3 seconds for up to 15 seconds. Print only the number, never the lines. A count of 1 or more means the agent started in this launch. Do not clear the device log (`adb logcat -c`): it wipes lines the user may need.

Android: lines with a tag that starts with `dtx`.

```bash
adb logcat -d -v tag --pid=PID | grep -cE "^[VDIWEF]/dtx"
```

iOS: lines that the Dynatrace agent wrote.

```bash
xcrun simctl spawn booted log show --last 2m --debug --predicate 'processIdentifier == PID' | grep -c "(Dynatrace)"
```

The device log is a ring buffer: on a busy device, lines can be dropped. Before reporting a failure, run steps 2 to 5 once more.

6. **Restore debug logging**, whatever the result: remove the setting you added in step 1, or put back the original value you noted. Run `dart run dynatrace_flutter_plugin` again, and tell the user it is restored and that debug logging must stay off in production builds. If you cannot do it, say so and ask the user to fix `debug.agentLogging` or `DTXLogLevel` themselves.

## Confirm the first session in your tenant

This skill cannot read the tenant, so it never reports this step as done. Check the privacy settings first: if they allow no sessions, say so. The steps to send and confirm the first session are in the Summary, under "Check your first session" (see Phase 7 in [SKILL.md](../SKILL.md#phase-7-summary)).

## When a step fails

Say which step failed and what to do. Do not report the setup as done for a step that did not pass or was not run.

| Step | Meaning | Action |
| --- | --- | --- |
| No device | `flutter devices` lists no Android device or iOS simulator | Build and launch not run. Start an emulator or simulator, or connect a device with USB debugging, then run the checks again. |
| Build | `flutter build` exits with an error | Show the first error. If it asks for a flavor, ask which one and add `--flavor`. If it mentions Gradle, AGP, Java or the deployment target, compare with [feature-support.md](feature-support.md#minimum-versions). Re-run `dart run dynatrace_flutter_plugin` if `dynatrace.config.yaml` changed. |
| Launch | `adb install` did not print `Success`, `monkey` printed `No activities found` or `monkey aborted`, `simctl` exited non-zero, or there is no process ID after 10 seconds | The app did not start. Check the install output, the APK or `Runner.app` path for the chosen flavor and the app ID, then launch again. |
| Agent log | The count is 0 after 15 seconds, twice | The agent may not have started. Check that debug logging is on for this platform, that `Dynatrace().start(...)` replaces `runApp(...)` in `lib/main.dart`, and that `dart run dynatrace_flutter_plugin` ran after the last config change, then work through [troubleshooting.md](troubleshooting.md). |
| Tenant | The query returns nothing after a few minutes, although the privacy settings allow sessions | Not checked by this skill. Work through [troubleshooting.md](troubleshooting.md): credentials, opt-in gate, network access. |
