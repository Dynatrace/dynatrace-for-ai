# Detect

## Contents

- [Check for an existing setup](#check-for-an-existing-setup)
- [Existing `dynatrace.config.yaml`](#existing-dynatraceconfigyaml)
- [Check for other monitoring tools](#check-for-other-monitoring-tools)

## Check for an existing setup

This skill only works on a fresh setup. Before anything else, search the project for these signs of an earlier Dynatrace setup:

| Sign | Where to look |
| ---- | ------------- |
| Dynatrace Flutter plugin | `dynatrace_flutter_plugin` or `dynatrace_flutter_plugin_replay` in `pubspec.yaml`, under `dependencies` or `dev_dependencies` |
| Dynatrace in Dart code | `package:dynatrace_flutter_plugin`, `Dynatrace().start`, or `DynatraceNavigationObserver` in any `*.dart` file |
| Dynatrace in the Android project | `com.dynatrace.tools.android`, `com.dynatrace.instrumentation`, or a `dynatrace {` block in any `*.gradle` or `*.gradle.kts` file under `android/` |
| Dynatrace in the iOS project | A `DTX` key (e.g. `DTXApplicationID`, `DTXBeaconURL`) in any `Info.plist` under `ios/`, or `pod 'Dynatrace'` in `ios/Podfile` |

A `dynatrace.config.yaml` on its own is not a sign of an existing setup. It is the file the user downloads from the console; see [Existing `dynatrace.config.yaml`](#existing-dynatraceconfigyaml).

Ignore matches under `build/`, `.dart_tool/`, `android/.gradle/`, and `ios/Pods/`, and in `pubspec.lock`. The commands print only the matched text or the file name and line, so no configuration values are shown.

macOS / Linux:

```bash
grep -nE "^[[:space:]]*dynatrace_flutter_plugin(_replay)?[[:space:]]*:" pubspec.yaml
grep -rnoE "package:dynatrace_flutter_plugin|Dynatrace\(\)\.start|DynatraceNavigationObserver" --include="*.dart" --exclude-dir=build --exclude-dir=.dart_tool .
grep -rnoE "com\.dynatrace\.(tools\.android|instrumentation)|dynatrace[[:space:]]*\{" --include="*.gradle" --include="*.gradle.kts" --exclude-dir=build --exclude-dir=.gradle android
grep -rnoE "<key>DTX[A-Za-z]*</key>" --include="Info.plist" --exclude-dir=Pods ios
grep -rnoE "pod ['\"]Dynatrace" --include="Podfile" ios
```

Windows (PowerShell):

```text
Select-String -Path pubspec.yaml -Pattern '^\s*dynatrace_flutter_plugin(_replay)?\s*:' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Get-ChildItem -Recurse -Include "*.dart" | Where-Object { $_.FullName -notmatch '\\(build|\.dart_tool)\\' } | Select-String -Pattern 'package:dynatrace_flutter_plugin|Dynatrace\(\)\.start|DynatraceNavigationObserver' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Get-ChildItem -Path android -Recurse -Include "*.gradle","*.gradle.kts" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'com\.dynatrace\.(tools\.android|instrumentation)|dynatrace\s*\{' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Get-ChildItem -Path ios -Recurse -Include "Info.plist","Podfile" | Where-Object { $_.FullName -notmatch '\\Pods\\' } | Select-String -Pattern '<key>DTX|pod [''"]Dynatrace' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
```

If none is found, continue with the prerequisites.

If any is found:

- Tell the user which signs were found and in which files (file and line).
- Do not show the values of `applicationId`, `beaconUrl`, `DTXApplicationID`, or `DTXBeaconURL`.
- Say that this skill only works on a fresh setup and does not repair or change an existing one.
- If the only signs are in the native `android/` or `ios/` projects, also say that a native Dynatrace setup is not supported by this skill and that it only sets up the Dynatrace Flutter plugin. Do not offer to migrate.
- Stop. Do not change any file.

## Existing `dynatrace.config.yaml`

If no sign of an existing setup was found, check whether `dynatrace.config.yaml` exists at the project root.

- **File exists, no setup prompt:** Tell the user the file was found and will be used, and ask them to confirm it is the file downloaded for this app. Do not show the `applicationId` or `beaconUrl` values. Run the [`userOptIn` check](configure.md#useroptin-check) on it, and skip obtaining the config in Phase 3.
- **File exists and a [setup prompt](configure.md#setup-prompt) is present:** Compare the file with the prompt values. Name the keys that differ, without showing their values, and ask whether to overwrite the file with the prompt values. Never overwrite it silently. On yes, write the file from the prompt in Phase 3. On no, use the file as it is.
- **File does not exist:** Obtain the config in Phase 3. See [configure.md](configure.md).

## Check for other monitoring tools

Look in `pubspec.yaml` for other crash reporting, performance or analytics SDKs, for example Firebase (Crashlytics, Performance Monitoring, Analytics), Sentry, Bugsnag, Datadog, New Relic, AppDynamics, Instabug or Embrace.

```bash
grep -oiE '^[[:space:]]*(firebase_(crashlytics|performance|analytics)|sentry_[a-z_]+|bugsnag_[a-z_]+|datadog_[a-z_]+|newrelic_mobile|appdynamics_[a-z_]+|instabug_[a-z_]+|embrace[a-z_]*)[[:space:]]*:' pubspec.yaml | tr -d ' :' | sort -u
```

Never stop because of a finding. Name each tool found in the Summary.
