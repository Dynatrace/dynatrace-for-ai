# Feature support (React Native)

## Contents

- [Minimum versions](#minimum-versions)
- [When a requirement is not met](#when-a-requirement-is-not-met)
- [Kotlin below the minimum](#kotlin-below-the-minimum)
- [Other requirements](#other-requirements)

## Minimum versions

The values are the ones the plugin itself declares (`@dynatrace/react-native-plugin` README, `package.json` and podspec), except the Kotlin Gradle plugin, which follows the native Android requirement. Check every requirement that applies before changing any file.

| Requirement | Minimum | Where to read it |
| ----------- | ------- | ---------------- |
| React Native | 0.62 | `node_modules/react-native/package.json`, else `package.json` |
| React | 16.11 | `node_modules/react/package.json`, else `package.json` |
| Expo (Expo projects only) | SDK 44 | `node_modules/expo/package.json`, else `package.json` |
| Node.js | 16.0 | `node -v` |
| Node.js required by Expo (Expo projects only) | the `engines.node` range of the installed Expo SDK | `engines.node` in `node_modules/expo/package.json`; skip the row if it declares none |
| Android API level (`minSdk`) | 23 | see [Android values](#android-values) |
| Android Gradle Plugin (AGP) | 8.1.1 | see [Android values](#android-values) |
| Kotlin Gradle plugin (warning only) | 2.2.10 | see [Android values](#android-values) |
| Gradle | 8.1.1 | `distributionUrl` in `android/gradle/wrapper/gradle-wrapper.properties` |
| Java | 17 | JVM line of `cd android && ./gradlew --version` |
| Jetpack Compose (only if the project declares it) | 1.4 - 1.10 | Android build files or version catalog |
| iOS deployment target | 15.0 | every `IPHONEOS_DEPLOYMENT_TARGET` in `ios/*.xcodeproj/project.pbxproj`, and `platform :ios` in `ios/Podfile` |
| Xcode (macOS only) | 26.0 | `xcodebuild -version` |

The Expo Node.js row is a range such as `^22.13.0 || ^24.3.0`: it is met if `node -v` satisfies any alternative. Newer Expo SDKs need a newer Node.js than the plugin does, and an older Node.js makes Metro fail on start with errors like `fs.promises.glob is not a function`.

Session Replay needs more: see section 0 of [session-replay.md](session-replay.md).

### Android values

React Native templates often declare no version in the project's own build files. Read the first of these that has a value:

1. `android/app/build.gradle` (`minSdkVersion` or `minSdk` set directly, not through `rootProject.ext`), then `android/build.gradle` or `android/gradle.properties` (`minSdkVersion`, `kotlinVersion`, the AGP classpath or plugin version).
2. `node_modules/react-native/gradle/libs.versions.toml` (`minSdk`, `agp`, `kotlin`).

For Java, read the `Daemon JVM:` line of `./gradlew --version` if it contains a version number, else the `Launcher JVM:` line, else the `JVM:` line. The `Daemon JVM:` line can hold only a path (for example `/Library/Java/JavaVirtualMachines/zulu-17.jdk/Contents/Home (no Daemon JVM specified, using current Java home)`): in that case use `Launcher JVM:`. Do not use `java -version`: it can report a different JDK than the build uses.

Skip the Android rows if the user does not target Android, and the iOS rows if the user does not target iOS.

## When a requirement is not met

This applies to every row except Kotlin. Check all rows first, then stop before changing any file. Tell the user, for every failed row, the version found, the minimum, and the file or tool to update. Do not update versions yourself and do not offer a workaround.

If a value cannot be determined (for example no `node_modules`, no `android/` and `ios/` folders yet, or a command cannot run), do not treat it as failed: say that it could not be verified and which minimum applies, and continue. In an Expo project without native folders, run `npx expo prebuild` first (Phase 1, step 3) and check the Android and iOS rows right after it, before anything else is written, so that a stop leaves only the generated folders behind.

## Kotlin below the minimum

Do not stop. Tell the user the Kotlin version found and that the minimum is Kotlin Gradle plugin 2.2.10, that React Native templates often use an older Kotlin by default, and that if the Android build fails on Kotlin metadata they should see the Kotlin compatibility note in the plugin README. Then continue the setup without changing the Kotlin version.

## Other requirements

- npm available on `PATH`
- An existing React Native or Expo project with a `package.json` at the project root
- `android/` and `ios/` platform folders present (an Expo project without them gets them from `npx expo prebuild`, see Phase 1)
- A Dynatrace environment with access to Experience Vitals (to obtain `applicationId` and `beaconUrl`, or to download `dynatrace.config.js`)
- Console access to Experience Vitals → Mobile to configure app settings (Data Privacy, Enablement and Cost Control)
- macOS with CocoaPods for iOS builds
