# Feature support

## Contents

- [Minimum requirements](#minimum-requirements)
  - [Gradle and Java](#gradle-and-java)
  - [AGP](#agp)
  - [minSdk](#minsdk)
  - [Kotlin and Compose](#kotlin-and-compose)
  - [When a requirement is not met](#when-a-requirement-is-not-met)
- [Captured automatically](#captured-automatically)
- [Known limitations](#known-limitations)

## Minimum requirements

Source: [Support and limitations](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-02-support-and-limitations#supported-versions). Check every requirement below before changing any file.

| Requirement | Minimum | Where to read it |
| ----------- | ------- | ---------------- |
| Gradle | 8.0 | `./gradlew --version` |
| Android Gradle Plugin (AGP) | 8.1.1 | Version catalog or root build file |
| Java | 17 | JVM line of `./gradlew --version` (see below) |
| Android API level (`minSdk`) | 23 | App module build file, after the app module is found |
| Kotlin Gradle plugin | 2.2.10 | Only if the project declares a Kotlin version |
| Jetpack Compose | 1.4 - 1.12 | Only if the project uses Compose: an explicit library version, or the version a Compose BOM resolves to (see below) |

### Gradle and Java

Run `./gradlew --version` (or `gradlew.bat --version` on Windows). The output covers both Gradle and the JVM it runs on, which may differ from the system Java when the project is opened in Android Studio or IntelliJ. Do not use `java -version` — it may report a different JDK than what the build actually runs on.

Read the Java version from the first of these lines that exists:

1. `Daemon JVM:` — the JVM the build runs on (Gradle 8.9 and later).
2. `Launcher JVM:` — if there is no `Daemon JVM:` line.
3. `JVM:` — older Gradle versions print only this line, the JVM that launched Gradle. The daemon uses the same JVM unless `org.gradle.java.home` is set in `gradle.properties`. If it is set, treat Java as not verified, as in the next paragraph.

If the command cannot run, read the Gradle version from `distributionUrl` in `gradle/wrapper/gradle-wrapper.properties`. For Java, if `gradle/gradle-daemon-jvm.properties` sets `toolchainVersion` below 17, Java is not met. Otherwise, and also when none of the three lines above exists, tell the user the Java version could not be verified and must be 17 or higher, and continue. Say it in the first message after the checks, before the Phase 2 questions.

### AGP

The AGP version is declared in one of these places. In the version catalog, find the `[plugins]` entry with `id = "com.android.application"`; if it uses `version.ref`, read that key in `[versions]` (it is usually `agp`).

macOS / Linux:

```bash
grep -nE "^(agp|androidGradlePlugin|android-gradle-plugin)[[:space:]]*=" gradle/libs.versions.toml
grep -rnE "com\.android\.tools\.build:gradle:|com\.android\.(application|library)[\"']?\)?[[:space:]]+version" --include="*.gradle" --include="*.gradle.kts" --exclude-dir=build --exclude-dir=.gradle .
```

Windows (cmd):

```text
findstr /n /r "^agp ^androidGradlePlugin ^android-gradle-plugin" gradle\libs.versions.toml
findstr /s /n /r /c:"com\.android\.tools\.build:gradle:" /c:"com\.android\.application.*version" *.gradle *.gradle.kts
```

Windows (PowerShell):

```text
Select-String -Path gradle\libs.versions.toml -Pattern '^(agp|androidGradlePlugin|android-gradle-plugin)\s*='
Get-ChildItem -Recurse -Include "*.gradle","*.gradle.kts" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'com\.android\.tools\.build:gradle:|com\.android\.(application|library)["'']?\)?\s+version' | ForEach-Object { "$($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
```

### minSdk

Read `minSdk` (or `minSdkVersion`) in `defaultConfig` of the app module build file, and in any product flavor. If the value comes from the version catalog, read it from `gradle/libs.versions.toml`. A value below 23 anywhere is not met.

macOS / Linux:

```bash
grep -rnE "minSdk(Version)?[[:space:]=(.]" --include="*.gradle" --include="*.gradle.kts" APP_MODULE
grep -nE "^minSdk" gradle/libs.versions.toml
```

Windows (cmd):

```text
findstr /s /n /r /c:"minSdk" APP_MODULE\*.gradle APP_MODULE\*.gradle.kts
findstr /n /r "^minSdk" gradle\libs.versions.toml
```

Windows (PowerShell):

```text
Get-ChildItem -Recurse -Path APP_MODULE -Include "*.gradle","*.gradle.kts" | Select-String -Pattern 'minSdk(Version)?[\s=(.]' | ForEach-Object { "$($_.Path):$($_.LineNumber): $($_.Line.Trim())" }
Select-String -Path gradle\libs.versions.toml -Pattern '^minSdk'
```

### Kotlin and Compose

A version equal to the minimum (or, for Compose, the maximum) is met. Compare Compose on major.minor only: `1.12.3` is within `1.4 - 1.12`, `1.13.0` is not.

**Kotlin.** Check it only if the version is written in the project (a declared Kotlin version counts even when it is used only for the Compose compiler plugin): `kotlin` in `gradle/libs.versions.toml` or the `org.jetbrains.kotlin.*` plugin version. If it is not written there (for example, built-in Kotlin with AGP 9), do not guess: say in one sentence that it could not be verified and what the documented minimum is, then continue.

**Compose.** Read the version from the first of these that applies:

1. A Compose library with an explicit version (not a BOM): read it from the build file or the version catalog.
2. A Compose BOM: `platform(libs.androidx.compose.bom)`, `platform("androidx.compose:compose-bom:...")`, or a catalog entry for `androidx.compose:compose-bom`. The BOM decides the library versions, and the BOM version is a date, not a Compose version, so do not guess from it. Resolve the version with Gradle, as described below.
3. No Compose library anywhere: there is nothing to check.

To resolve it, print the resolved Compose runtime of the app module. On Android it is published as `androidx.compose.runtime:runtime-android` in current Compose versions and as `androidx.compose.runtime:runtime` in older ones, so match both. Replace `:app` with the Gradle path of `APP_MODULE` (its directory with `/` written as `:`). The command only reads dependencies and changes no file:

macOS / Linux:

```bash
./gradlew :app:dependencies | grep -E "androidx\.compose\.runtime:runtime(-android)?[ :]" | sort -u
```

Windows (cmd):

```text
gradlew.bat :app:dependencies | findstr /r /c:"androidx\.compose\.runtime:runtime"
```

Windows (PowerShell):

```text
.\gradlew.bat :app:dependencies | Select-String -Pattern 'androidx\.compose\.runtime:runtime(-android)?[ :]' | ForEach-Object { $_.Line.Trim() }
```

On each line the resolved version is the last version number: the one after `->` if there is one, otherwise the one after the last `:`. Ignore lines of other artifacts (for example `runtime-saveable` or `runtime-annotation`, which the Windows cmd command also prints) and lines without a version. If lines show different versions, use the highest. Compare it with 1.4 - 1.12.

If the command fails, prints no such line, or Gradle cannot run, do not guess the Compose version. Say in one sentence that it could not be verified, name the BOM version you found, give the documented range 1.4 - 1.12 and the [BOM to library version mapping](https://developer.android.com/develop/ui/compose/bom/bom-mapping), and continue.

Put the "could not be verified" sentences (Kotlin, Compose) in the same first message as the Java notice (after the checks, before the Phase 2 questions), or in the stop message if the run stops at step 5. Do not repeat them in the final summary.

### When a requirement is not met

Do not change any file. A Compose version below 1.4 or above 1.12 is not met. In one message, list every requirement that is not met, with the version found, the documented minimum and what to upgrade, and give the link to the Support and limitations page above. Then stop.

## Captured automatically

What OneAgent for Android captures after the Gradle plugin setup, with the condition to mention to the user. Details: [App performance](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-05-app-performance), [Web request performance](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-06-web-request-performance), [Error and crash reporting](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-07-error-and-crash-reporting), [User actions](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-10-user-actions).

| Feature | Condition |
| ------- | --------- |
| Crash reporting | In opt-in mode only after the crash reporting opt-in; otherwise on by default. Sent right after the crash, in some cases only when the app is reopened within 10 minutes. |
| ANRs and native crashes | Android 11 or higher, not supported in RUM Classic. Sent only if the app is restarted within 10 minutes. |
| App start and lifecycle | None. |
| Views and navigations | Activities only. Fragments, Compose screens and other UI need `Dynatrace.startView(...)`. |
| Web requests | `HttpURLConnection` and `OkHttp` (and libraries built on them, such as Retrofit). Other frameworks, WebSocket and non-HTTP protocols need manual instrumentation. |
| Automatic user actions | See [user-actions.md](user-actions.md). User interactions must be enabled in the Dynatrace UI. |

Without opt-in mode, data is collected without consent. In opt-in mode, nothing is collected until the app calls `applyUserPrivacyOptions(...)`; the data collection level then decides what is collected (see [privacy-opt-in.md](privacy-opt-in.md#data-collection-levels)).

## Known limitations

Source: [Support and limitations](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-02-support-and-limitations).

| Limitation | When it applies |
| ---------- | --------------- |
| Other performance monitoring plugins can conflict with the Dynatrace plugin | Another such plugin was found, see [detect.md](detect.md#other-monitoring-tools) |
| Only application modules are instrumented | The project has library modules; they are instrumented when the app module depends on them |
| Android Custom Tabs are not supported | The app opens web content in Custom Tabs; use `WebView` for session correlation |
| Native (NDK) code is not instrumented | The app has C/C++ code; native crashes are still reported (see the table above) |
| Third-party obfuscation tools need their own keep rules | The project uses an obfuscation tool other than R8, for example DexGuard or a standalone ProGuard. Do not mention it for R8 (including `optimization { enable = true }`) or when no obfuscation is set up |
| Events per minute are limited (default 1,000) | High-traffic apps |
