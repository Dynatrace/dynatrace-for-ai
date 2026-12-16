# Detect (iOS)

## Check for an existing setup

This skill only works on a fresh setup. Before anything else, search the project for these signs of an earlier Dynatrace setup:

| Sign | Where to look |
|---|---|
| Dynatrace SPM package | `project.pbxproj` or `Package.swift` references `github.com/Dynatrace/swift-mobile-sdk` |
| `Dynatrace.plist` | Any `Dynatrace.plist` file in the project |
| Dynatrace keys in `Info.plist` | Any `Info.plist` with a `DTX` key (e.g. `DTXApplicationID`, `DTXBeaconURL`) |
| `import Dynatrace` | Any `.swift` file (also `import DynatraceSessionReplay`), or `#import <Dynatrace/...>` in Objective-C files |
| Dynatrace pod | `Podfile` with `pod 'Dynatrace'` (or a `Dynatrace/...` subspec) |

```bash
grep -rlE 'Dynatrace/swift-mobile-sdk' --include=project.pbxproj --include=Package.swift .
find . -name Dynatrace.plist -not -path '*/DerivedData/*'
grep -rl '<key>DTX' --include=Info.plist .
grep -rlE '^\s*(import Dynatrace|#import <Dynatrace/)' --include='*.swift' --include='*.m' --include='*.h' .
grep -rlE "pod ['\"]Dynatrace" --include=Podfile .
```

If none is found, continue with the prerequisites.

If any is found:

- Tell the user which signs were found and in which files.
- Do not show the values of `DTXApplicationID` or `DTXBeaconURL`.
- Say that this skill only works on a fresh setup and does not repair or change an existing one.
- If the Dynatrace pod was found, also say that CocoaPods is not supported and this skill only supports Swift Package Manager. Do not offer to migrate.
- Stop. Do not change any file.

## Check for the Xcode MCP server

Look through all of the Xcode MCP server's tools, and search for them if your client loads tools on demand. Don't rely on tool names: they change between Xcode versions and clients.

- Server available: Phase 3, Phase 4 and Phase 6 run through it.
- Server missing: tell the user that the setup continues with manual Xcode steps, then continue. Never stop because the server is missing.

## Check prerequisites

Actively verify each prerequisite before proceeding. If any check fails, inform the user and stop.

### a) iOS deployment target >= 15.0

Read the deployment targets with `grep` in the terminal:

```bash
grep 'IPHONEOS_DEPLOYMENT_TARGET' <path/to/project.pbxproj>
```

Check that all deployment target values are >= 15.0. If any are below 15.0, tell the user to update them.

### b) Xcode version >= 26.0

Run `xcodebuild -version` in the terminal to verify. If below 26.0, tell the user to update Xcode.

## Check for other monitoring tools

Look in `Package.resolved`, `project.pbxproj`, `Package.swift` and `Podfile` for other crash reporting, performance or analytics SDKs, for example Firebase (Crashlytics, Performance Monitoring, Analytics), Sentry, Bugsnag, Datadog, New Relic, AppDynamics, Instabug, Embrace or mPaaS.

```bash
grep -rhoiE 'firebase[a-z-]*|crashlytics|sentry[a-z-]*|bugsnag[a-z-]*|datadog|dd-sdk-ios|newrelic|appdynamics|instabug|embrace|mpaas' \
  --exclude-dir=.build --exclude-dir=Pods --exclude-dir=DerivedData \
  --include=Package.resolved --include=project.pbxproj --include=Package.swift --include=Podfile . | sort -u
```

Never stop because of a finding. Name each tool found in the Summary. The documentation gives an action for these two:

- Firebase Performance Monitoring: either turn off Firebase Performance Monitoring completely, or turn off automatic web request instrumentation in OneAgent. Not both.
- mPaaS: either turn off automatic web request instrumentation in OneAgent, or don't use the `MPNebulaAdapter` framework. Not both.
