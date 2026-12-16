# Feature support

## Contents

- [Prerequisites](#prerequisites)
- [Minimum versions](#minimum-versions)
  - [Flutter, Dart and Java](#flutter-dart-and-java)
  - [Gradle and AGP](#gradle-and-agp)
  - [Android minSdk](#android-minsdk)
  - [iOS deployment target](#ios-deployment-target)
  - [When a requirement is not met](#when-a-requirement-is-not-met)
- [Features per generation](#features-per-generation)
- [External references](#external-references)

## Prerequisites

- Flutter SDK installed and `flutter` available on `PATH`
- An existing Flutter project with a `pubspec.yaml` at the project root
- A Dynatrace environment with access to Experience Vitals (to obtain `applicationId` and `beaconUrl`, or to download `dynatrace.config.yaml`)
- Console access to Experience Vitals → Mobile to configure app settings (Data Privacy, Enablement and Cost Control)
- `dart` CLI available (comes with Flutter SDK; used to run the plugin configuration script)

## Minimum versions

Source: [Support and limitations](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-02-support-and-limitations#supported-versions). Check every requirement below before asking the user anything and before changing any file. A version equal to the minimum is met. Compare versions number by number (`8.9` is below `8.14`).

| Requirement | Minimum | Where to read it |
| ----------- | ------- | ---------------- |
| Flutter | 3.24.0 | First line of `flutter --version` |
| Dart | 3.0.0 | `Tools • Dart` line of `flutter --version` |
| Java | 17 | `Java version` line of `flutter doctor -v` (Android toolchain) |
| Gradle | 8.14 | `distributionUrl` in `android/gradle/wrapper/gradle-wrapper.properties` |
| Android Gradle Plugin (AGP) | 8.1.1 | `android/settings.gradle(.kts)` or `android/build.gradle(.kts)` |
| Android API level (`minSdk`) | 23 | `android/app/build.gradle(.kts)` |
| iOS deployment target | 15.0 | `ios/Podfile` and `ios/Runner.xcodeproj/project.pbxproj` |

### Flutter, Dart and Java

Run `flutter --version`. The first line is `Flutter <version> • channel …`; the Dart version is on the `Tools • Dart <version>` line. For Java, run `flutter doctor -v` and read the `Java version` line in the Android toolchain section. This is the JDK Flutter uses for Android builds, which may differ from `java -version`; do not use `java -version`.

If a command cannot run, or its output has no such line, do not guess: tell the user which version could not be verified and what the documented minimum is, then continue. Say it in the first message after the checks, before the Phase 2 questions.

### Gradle and AGP

Read the Gradle version from `distributionUrl` (for example `gradle-8.14.3-all.zip` is Gradle 8.14.3). Read the AGP version from the `com.android.application` plugin in `android/settings.gradle(.kts)` (newer projects), or from the `com.android.tools.build:gradle:` classpath in `android/build.gradle(.kts)` (older projects).

If the version is a variable whose literal value is set in the same file (for example `ext.agp_version = "8.7.0"`), use that value. If a file is missing, or the version is not written as a literal anywhere in that file (for example a variable set elsewhere, or a version catalog entry in `gradle/libs.versions.toml`), do not guess and do not treat it as not met: tell the user which version could not be verified and its documented minimum, then continue.

macOS / Linux:

```bash
grep -n "distributionUrl" android/gradle/wrapper/gradle-wrapper.properties
grep -rnE "com\.android\.application[\"']?\)?[[:space:]]+version|com\.android\.tools\.build:gradle:" --include="*.gradle" --include="*.gradle.kts" android
```

Windows (PowerShell):

```text
Select-String -Path android\gradle\wrapper\gradle-wrapper.properties -Pattern 'distributionUrl'
Get-ChildItem -Path android -Recurse -Include "*.gradle","*.gradle.kts" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'com\.android\.application["'']?\)?\s+version|com\.android\.tools\.build:gradle:' | ForEach-Object { "$($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
```

### Android minSdk

Read `minSdk` (or `minSdkVersion`) in `defaultConfig` of `android/app/build.gradle(.kts)` and in every product flavor. Judge the value each build variant ends up with: a flavor's `minSdk` overrides the one in `defaultConfig`. The requirement is not met if any variant ends up below 23. A lower `defaultConfig` value that every flavor overrides with 23 or higher is met.

If the value is `flutter.minSdkVersion`, it comes from the Flutter SDK and is not written in the project. If it is another variable, or you cannot tell which value a variant ends up with, also treat it as not verified. Do not guess it: tell the user that `minSdk` could not be verified and must be 23 or higher, then continue.

macOS / Linux:

```bash
grep -rnE "minSdk(Version)?[[:space:]=(]" --include="*.gradle" --include="*.gradle.kts" android/app
```

Windows (PowerShell):

```text
Get-ChildItem -Path android\app -Recurse -Include "*.gradle","*.gradle.kts" | Select-String -Pattern 'minSdk(Version)?[\s=(]' | ForEach-Object { "$($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
```

### iOS deployment target

Read the `platform :ios` line in `ios/Podfile` (ignore it when it is commented out with `#`) and the `IPHONEOS_DEPLOYMENT_TARGET` values in `ios/Runner.xcodeproj/project.pbxproj`. Judge the value the `Runner` target ends up with in each build configuration: a target-level value overrides the project-level default. The requirement is not met if the Podfile platform or the `Runner` target's value in any build configuration is below 15.0. A lower project-level default that `Runner` overrides with 15.0 or higher is met; ignore values of unrelated targets such as `RunnerTests`.

If the value comes from an `.xcconfig` file or a variable, or you cannot tell which value applies to `Runner`, do not guess: tell the user that the iOS deployment target could not be verified and must be 15.0 or higher, then continue.

macOS / Linux:

```bash
grep -nE "^[[:space:]]*platform :ios" ios/Podfile
grep -n "IPHONEOS_DEPLOYMENT_TARGET" ios/Runner.xcodeproj/project.pbxproj
```

Windows (PowerShell):

```text
Select-String -Path ios\Podfile -Pattern '^\s*platform :ios'
Select-String -Path ios\Runner.xcodeproj\project.pbxproj -Pattern 'IPHONEOS_DEPLOYMENT_TARGET'
```

### When a requirement is not met

Do not change any file. In one message, list every requirement that is not met, with the version found, the documented minimum and what to upgrade, and give the link to the Support and limitations page above. Then stop.

## Features per generation

- Session Replay requires Dynatrace 3rd gen (Grail). See [session-replay.md](session-replay.md).

TODO(owner): The features supported per target are not defined yet.

## External references

- [dynatrace_flutter_plugin on pub.dev](https://pub.dev/packages/dynatrace_flutter_plugin) — package changelog, API docs, and latest version
- [Dynatrace Flutter Installation Docs](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-01-initial-setup) — initial setup docs
- [Dynatrace Flutter Support and limitations](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-02-support-and-limitations) — supported versions and known limitations
