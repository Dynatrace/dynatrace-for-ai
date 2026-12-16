# Troubleshooting

Use this when a verification step failed, when no data appears in Dynatrace, or when Session Replay is missing. Never print or repeat the application ID or the beacon URL while checking them, and change no file unless the user agrees. Do not print the root build file or the `dynatrace` block, because they contain both values. To check a setting, search for its name and print only the name, for example `grep -noE "userOptIn|sessionReplay|startupWithGrailEnabled|agentLogging" build.gradle.kts` (on Windows, report only the file and line number).

## Contents

- [When a verification step fails](#when-a-verification-step-fails)
- [No data after a few minutes](#no-data-after-a-few-minutes)
- [Session Replay is missing](#session-replay-is-missing)
- [Reporting a problem to support](#reporting-a-problem-to-support)

## When a verification step fails

Say which step failed and what to do. Do not report the setup as done for a step that did not pass.

| Step | Meaning | Action |
| ---- | ------- | ------ |
| Build | The Gradle task failed | Show the first error. If it points to the Dynatrace plugin or the `dynatrace` block, say so. The rollback rule in Phase 3 applies. |
| No device | `adb devices` lists nothing | The launch check was not run. Start an emulator (Android Studio Device Manager) or connect a device with USB debugging, then run the check again. |
| Install | The install task failed | Show the first error. Check that the device API level is not below the app's `minSdk` (at least 23). |
| Launch | `monkey` found no launchable activity | Check the package name, including `applicationIdSuffix`, and that the app has a launcher activity. |
| Agent log | The count of `dtx` log lines does not rise above the count before launch after 15 seconds | The agent may not have started, or the device log is busy and dropped old lines: run the check once more. If it fails again, check that `com.dynatrace.instrumentation` is applied in the root build file, that the app was rebuilt after the change, and that debug logging was on. |
| Tenant | The query returns nothing after a few minutes | Not checked by this skill. Continue with [No data after a few minutes](#no-data-after-a-few-minutes). |

## No data after a few minutes

The first launch after an install may not include the app start, so open the app a second time, use it for a minute, send it to the background and wait a few minutes. If there is still no data, work through these checks in order:

1. **Privacy mode.** With user opt-in mode on, the SDK sends nothing until the app calls `applyUserPrivacyOptions(...)` with a level other than `OFF`. Confirm that the call is reached during the test session, for example with a breakpoint or a log statement. If the consent dialog has not been built yet, no data is expected.
2. **Application ID and beacon URL.** Compare both in the `dynatrace` block of the root build file with the values in the mobile frontend's instrumentation settings in Experience Vitals. A typo or a wrong environment is not reported by the app: the agent starts, but no data arrives. Do not print the values; ask the user to compare them.
3. **Plugin applied and app rebuilt.** `com.dynatrace.instrumentation` must be applied in the root build file, not in the app module, and the app must be rebuilt after the change (a clean build rules out a stale one).
4. **Other monitoring plugins.** Another performance monitoring plugin can conflict with the Dynatrace plugin. Look for one as in [detect.md](detect.md#other-monitoring-tools) and test with only one of them.
5. **Network.** The device or emulator must reach the beacon host. Corporate proxies and emulator network limits can block it. The beacon URL query string must not be altered, and the `traceparent` and `tracestate` headers must pass through. See the [infrastructure requirements](https://docs.dynatrace.com/docs/observe/digital-experience/rum/infrastructure-requirements#pass-through).
6. **Event limit.** The agent drops events above the default limit of 1,000 events per minute. This matters only for very busy apps.
7. **Debug logging.** If the checks above find nothing, offer the check in [verify.md](verify.md#launch-on-a-device-and-check-the-agent). Debug logging is for troubleshooting only and must be removed afterwards; see [configure.md](configure.md#debug-logging-for-verification) and the [debug logging page](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-03-configuration#debug-logging).

## Session Replay is missing

Check in order:

1. Session Replay is enabled for the frontend in Experience Vitals > Overview > Mobile > select the frontend > Settings > Enablement and cost control.
2. The `dynatrace` block has `sessionReplay.enabled` set to true and `userOptIn` set to true, and the app was rebuilt.
3. The privacy call has `.withScreenRecordOptedIn(true)` and level `USER_BEHAVIOR`, and it is reached after the user consents. Without it, nothing is recorded. If the user needs the call, show it exactly as in [privacy-opt-in.md](privacy-opt-in.md#add-the-consent-call), never from memory.
4. `agentBehavior.startupWithGrailEnabled` is set to true in the block.

## Reporting a problem to support

If the checks do not help, the user can open a ticket at support.dynatrace.com with: the Gradle configuration with sensitive data removed, the OneAgent debug logs reviewed for URLs, user identifiers and application data, the OneAgent version, the operating system version and device model, the Android Studio and Gradle versions, the steps to reproduce and any error messages. See [Support and limitations](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-02-support-and-limitations#get-support).
