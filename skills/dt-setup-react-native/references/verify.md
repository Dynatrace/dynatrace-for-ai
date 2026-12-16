# Verify (React Native)

Steps to confirm that the setup works. Report a step as passed only if you ran it and it passed. Never print log lines, the `applicationId` or the `beaconUrl`: the agent log and the native files contain them, so only count matches and report match or mismatch. If the user shares the log with support, tell them to review it for IDs and URLs first.

## Contents

- [Check what is installed](#check-what-is-installed)
- [Build](#build)
- [Launch and check that the agent started](#launch-and-check-that-the-agent-started)
- [Confirm the first session in your tenant](#confirm-the-first-session-in-your-tenant)
- [When a step fails](#when-a-step-fails)

## Check what is installed

Run these checks yourself before building. Each one is passed or failed:

1. The plugin is installed: `npm ls @dynatrace/react-native-plugin` exits 0.
2. `babel.config.js` contains `BabelPluginDynatrace`.
3. `applicationId` and `beaconUrl` in `dynatrace.config.js` match the native files written by `npx instrumentDynatrace`: `DTXApplicationID` and `DTXBeaconURL` in `ios/<AppName>/Info.plist`, and the `dynatrace {}` block in `android/app/build.gradle`. Report only match or mismatch, never the values. With manual startup (`autoStart: false`) these values are intentionally absent: report the check as not applicable.
4. If `@react-navigation/native` is in `package.json` and `react.navigation.enabled` is set, report that navigation tracking is on.

## Build

Choose the platforms to check from what is available, using the requirements in [feature-support.md](feature-support.md): Android needs a connected device or emulator (`adb devices`), iOS needs macOS, CocoaPods and a simulator. If both are available, ask which one to check. If neither is available, run the static checks above only and report the build and launch as not run.

- Android: `cd android && ./gradlew assembleDebug`
- iOS: `npm run ios` builds, installs and launches the app on the simulator, so the build and launch happen together.

A passing build shows that the project compiles with the Dynatrace plugin. It does not show that the agent starts.

## Launch and check that the agent started

The check reads the app log. The indicators need debug logging in the plugin (`react.debug`) and in the native agent (`agentLogging` on Android, `DTXLogLevel` on iOS), which must not stay on in production. A config downloaded from the console already ships with `react.debug: true` and `DTXLogLevel` `ALL`. Otherwise ask, and do not turn it on without a yes:

> To check in the app log that the agent started, I need to turn on Dynatrace debug logging temporarily. It is meant for development only: it can slow the app down and write sensitive information to the log, so it must be off in anything you release. I will remove it right after the check and tell you when it is gone. Do you want me to run this check? (yes/no)

If the answer is no, report the launch and agent check as not run (declined by the customer) and continue with the tenant check. If yes:

1. Set `react: { debug: true }` in `dynatrace.config.js`. For the native agent also add `debug { agentLogging true }` to the Android block and `<key>DTXLogLevel</key><string>ALL</string>` to the iOS block, as described in [troubleshooting.md](troubleshooting.md). Re-run `npx instrumentDynatrace` and reset the Metro cache with `npx react-native start --reset-cache`.
2. On Android only, take a baseline before the app is launched: stop it with `adb shell am force-stop PACKAGE_NAME` (`PACKAGE_NAME` is the `applicationId` in `android/app/build.gradle`), count the native agent lines with the Android command below, and note the number as `BEFORE`.
3. Run the app with `npm run android` or `npm run ios` and save its output to a temporary file outside the project. The JavaScript lines of the plugin appear in this output (the Metro output), not in the device log.
4. Count the matches of each indicator below, every 3 seconds for up to 15 seconds. Print only the numbers, never the lines.

JavaScript indicator, in the saved output of `npm run android` or `npm run ios` (replace `RUN_OUTPUT_FILE` with the file from the previous step):

```bash
grep -cF "Dynatrace React Native Plugin started!" RUN_OUTPUT_FILE
```

Native agent indicator, in the device log. On iOS, count the lines that the native agent wrote (they carry `(Dynatrace)`). Replace `APP_PROCESS_NAME` with the name of the app target:

```bash
xcrun simctl spawn booted log show --last 2m --debug --predicate 'process == "APP_PROCESS_NAME"' | grep -c "(Dynatrace)"
```

On Android, count the lines from the native agent with the tag `dtxCore`. The device log keeps lines from earlier runs, so a count of 1 or more alone can pass on stale lines: only a count above `BEFORE` means the agent started in this launch. Do not clear the device log (`adb logcat -c`), because it also wipes lines the user may need.

```bash
adb logcat -d -v tag | grep -cE "^[VDIWEF]/dtxCore"
```

| Indicator | Where | Meaning |
| --- | --- | --- |
| `Dynatrace React Native Plugin started!` | Metro output | The plugin started. This is the pass condition. |
| Lines with `(Dynatrace)` (iOS) or tag `dtxCore` (Android) | Device log | The native agent is active. |
| `Duplicated startup blocked` | Metro output | The plugin was started twice. Passed with a warning: look for a second `Dynatrace.start(...)` call. |
| `Navigation will not be reported` | Metro output | Navigation tracking is on but the plugin did not start. |
| `3rd gen event suppressed:` or `3rd gen crash suppressed:` | Metro output | Events or crashes are suppressed. With `userOptIn: true` this is expected until `applyUserPrivacyOptions(...)` runs with a non-`Off` level. |
| `[ReactNavigation]: startViewinternal(` | Metro output | A navigation change was reported, so navigation tracking works. |

A count of 1 or more for the JavaScript indicator, and on Android a native count above `BEFORE`, means the plugin and the native agent started. Report each one on its own. The device log is a ring buffer, so on a busy device old lines can be dropped: before reporting a failure, run the app and count once more.

Whatever the result, remove the debug logging you added (`react: { debug: true }`, `debug { agentLogging true }`, `DTXLogLevel`), re-run `npx instrumentDynatrace`, and tell the user it is removed and that it must stay off in production builds. If the config came from the console with `react.debug: true` and `DTXLogLevel` `ALL`, tell the user to remove them before a production build.

## Confirm the first session in your tenant

This skill cannot read the tenant, so it does not report this step as done. The steps to send and confirm the first session are in the Summary, under "Check your first session" (see Phase 7 in [SKILL.md](../SKILL.md#phase-7-summary)).

## When a step fails

Say which step failed and what to do. Do not report the setup as done for a step that did not pass.

| Step | Meaning | Action |
| --- | --- | --- |
| Installed | A check in "Check what is installed" failed | Say which one. Re-run `npx instrumentDynatrace` after a config mismatch, and see [troubleshooting.md](troubleshooting.md). |
| Build | The Gradle task or `npm run ios` failed | Show the first error. For a Kotlin metadata error see the Kotlin compatibility note in [feature-support.md](feature-support.md). |
| No device | `adb devices` lists nothing, or no simulator is available | The launch check was not run. Start an emulator or simulator, or connect a device with USB debugging, then run the check again. |
| Agent log | An indicator count is 0 after 15 seconds | The agent may not have started, or the log is busy: count once more. If the JavaScript indicator is 0 but the native one is above 0, check that `react: { debug: true }` is set and that the Metro cache was reset. If it fails again, work through [troubleshooting.md](troubleshooting.md). |
| Tenant | The query returns nothing after a few minutes | Not checked by this skill. Check `applicationId` and `beaconUrl` against the console, the privacy mode (opt-in), and that the device has network access. |
