# Detect

Commands to check for an existing setup and to locate the files to edit.

## Contents

- [Check for an existing setup](#check-for-an-existing-setup)
- [Other monitoring tools](#other-monitoring-tools)
- [Finding the app module](#finding-the-app-module)
- [Finding the entry-point file](#finding-the-entry-point-file)

## Check for an existing setup

This skill only works on a fresh setup. Before anything else, search the project for these signs of an earlier Dynatrace setup:

| Sign | Where to look |
| ---- | ------------- |
| Dynatrace Gradle plugin | `com.dynatrace.tools.android` (classpath) or `com.dynatrace.instrumentation` (plugin id) in any `*.gradle`, `*.gradle.kts`, or `*.toml` file, including `settings.gradle*`, `buildSrc/`, and `gradle/libs.versions.toml` |
| Dynatrace configuration block | `dynatrace {` or `DynatraceExtension` in any `*.gradle` or `*.gradle.kts` file |
| OneAgent API in source code | `com.dynatrace.android.agent`, `com.dynatrace.agent.api`, `Dynatrace.startup`, or `DynatraceConfigurationBuilder` in any `*.kt` or `*.java` file (manual instrumentation) |

The Kotlin DSL form `configure<DynatraceExtension> { ... }` also counts.

Ignore matches under `build/` and `.gradle/` directories. The macOS / Linux commands print only the matched text (`grep -o`), so no configuration values are shown; with the Windows commands, report only the file and line number, not the matching line. A match counts even if the values are placeholders such as `YOUR_APPLICATION_ID` or if the plugin is declared with `apply false`.

macOS / Linux:

```bash
grep -rnoE "com\.dynatrace\.(tools\.android|instrumentation)" --include="*.gradle" --include="*.gradle.kts" --include="*.toml" --exclude-dir=build --exclude-dir=.gradle .
grep -rnoE "dynatrace[[:space:]]*\{|DynatraceExtension" --include="*.gradle" --include="*.gradle.kts" --exclude-dir=build --exclude-dir=.gradle .
grep -rnoE "com\.dynatrace\.(android\.)?agent|Dynatrace\.startup|DynatraceConfigurationBuilder" --include="*.kt" --include="*.java" --exclude-dir=build --exclude-dir=.gradle .
```

Windows (cmd; ignore results under `build\` and `.gradle\`):

```text
findstr /s /n /r /c:"com\.dynatrace\.tools\.android" /c:"com\.dynatrace\.instrumentation" *.gradle *.gradle.kts *.toml
findstr /s /n /r /c:"dynatrace *{" /c:"DynatraceExtension" *.gradle *.gradle.kts
findstr /s /n /r /c:"com\.dynatrace\.android\.agent" /c:"com\.dynatrace\.agent\.api" /c:"Dynatrace\.startup" /c:"DynatraceConfigurationBuilder" *.kt *.java
```

Windows (PowerShell):

```text
Get-ChildItem -Recurse -Include "*.gradle","*.gradle.kts","*.toml" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'com\.dynatrace\.(tools\.android|instrumentation)' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Get-ChildItem -Recurse -Include "*.gradle","*.gradle.kts" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'dynatrace\s*\{|DynatraceExtension' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Get-ChildItem -Recurse -Include "*.kt","*.java" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'com\.dynatrace\.(android\.)?agent|Dynatrace\.startup|DynatraceConfigurationBuilder' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
```

If none is found, continue with the minimum requirements.

If any is found:

- Tell the user which signs were found and in which files (file and line).
- Do not show the values of `applicationId` or `beaconUrl`.
- Say that this skill only works on a fresh setup and does not repair or change an existing one.
- If the only signs are in source code (`Dynatrace.startup` or `DynatraceConfigurationBuilder`), also say that manual instrumentation is not supported by this skill and that it only sets up the Dynatrace Android Gradle plugin. Do not offer to migrate.
- Stop. Do not change any file.

## Other monitoring tools

Look in the Gradle build files and the version catalog for other crash reporting, performance or analytics SDKs, for example Firebase (Crashlytics, Performance Monitoring, Analytics), Sentry, Bugsnag, Datadog, New Relic, AppDynamics, Instabug or Embrace:

macOS / Linux:

```bash
grep -rnoiE "firebase[-.](crashlytics|perf|analytics)[a-z-]*|io\.sentry[a-z.-]*|bugsnag|datadoghq|dd-sdk-android[a-z-]*|newrelic|appdynamics|instabug|io\.embrace" --include="*.gradle" --include="*.gradle.kts" --include="*.toml" --exclude-dir=build --exclude-dir=.gradle .
```

Windows (cmd; ignore results under `build\` and `.gradle\`):

```text
findstr /s /n /i /r /c:"firebase-crashlytics" /c:"firebase\.crashlytics" /c:"firebase-perf" /c:"firebase-analytics" /c:"io\.sentry" /c:"bugsnag" /c:"datadoghq" /c:"dd-sdk-android" /c:"newrelic" /c:"appdynamics" /c:"instabug" /c:"io\.embrace" *.gradle *.gradle.kts *.toml
```

Windows (PowerShell):

```text
Get-ChildItem -Recurse -Include "*.gradle","*.gradle.kts","*.toml" | Where-Object { $_.FullName -notmatch '\\(build|\.gradle)\\' } | Select-String -Pattern 'firebase[-.](crashlytics|perf|analytics)|io\.sentry|bugsnag|datadoghq|dd-sdk-android|newrelic|appdynamics|instabug|io\.embrace' | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
```

Never stop because of a finding. Name each tool found in the Summary. The documentation gives an action for other performance monitoring plugins (Gradle plugins that instrument the app, for example Firebase Performance Monitoring, New Relic, Datadog or Sentry): use only one performance monitoring plugin, or check with manual testing that the plugins work together.

## Finding the app module

The application module is not always named `app`. Read `settings.gradle.kts` or `settings.gradle` to find all included modules, then find the module whose build file applies the Android application plugin. The plugin is applied in one of two ways:

- Directly: `id("com.android.application")`, `id 'com.android.application'`, or `apply plugin: 'com.android.application'`.
- Through a version catalog alias: `alias(libs.plugins.android.application)` in Kotlin DSL, or `alias libs.plugins.android.application` (without parentheses) in Groovy DSL. The alias name comes from `gradle/libs.versions.toml`, where the `[plugins]` entry with `id = "com.android.application"` has a key such as `android-application`. In build files a key with dashes is written with dots (`android-application` becomes `libs.plugins.android.application`), and a camelCase key stays as it is (`androidApplication` becomes `libs.plugins.androidApplication`). The commands below match both. If the key in the catalog is different, or the project names its catalog something other than `libs`, replace the accessor in the command with the one built from the key found in `libs.versions.toml`.

Discard any match where the line contains `apply false` — those are plugin declarations in the root build file, not applications. Also discard matches under `buildSrc/`, `build/`, and `.gradle/`, and in `*.toml` files. Use the directory of the first module with a remaining match as `APP_MODULE`. If no module remains, there is no application module.

macOS / Linux:

```bash
grep -rnE "com\.android\.application|libs\.plugins\.android(\.|)[Aa]pplication" --include="*.gradle" --include="*.gradle.kts" --exclude-dir=buildSrc --exclude-dir=build --exclude-dir=.gradle . | grep -v "apply false"
grep -n "com.android.application" gradle/libs.versions.toml
```

Windows (cmd):

```text
findstr /s /n /r /c:"com\.android\.application" /c:"libs\.plugins\.android\.application" /c:"libs\.plugins\.androidApplication" *.gradle *.gradle.kts | findstr /v /c:"apply false"
findstr /n "com.android.application" gradle\libs.versions.toml
```

Windows (PowerShell):

```text
Get-ChildItem -Recurse -Include "*.gradle","*.gradle.kts" | Where-Object { $_.FullName -notmatch '\\(buildSrc|build|\.gradle)\\' } | Select-String -Pattern 'com\.android\.application|libs\.plugins\.android(\.|)[Aa]pplication' | Where-Object { $_.Line -notmatch 'apply false' } | ForEach-Object { "$($_.Path):$($_.LineNumber)" }
Select-String -Path gradle\libs.versions.toml -Pattern 'com\.android\.application'
```

## Finding the entry-point file

Search the source tree for a class that extends `Application` using the appropriate command for the OS:

macOS / Linux:

```bash
grep -r -l --include="*.java" "extends Application" APP_MODULE/src
grep -r -l --include="*.kt" ": Application()" APP_MODULE/src
```

Windows (cmd):

```text
findstr /s /m "extends Application" APP_MODULE\src\*.java
findstr /s /m ": Application()" APP_MODULE\src\*.kt
```

Windows (PowerShell):

```text
Get-ChildItem -Recurse -Path APP_MODULE/src -Include "*.java" | Select-String "extends Application" | Select-Object -ExpandProperty Path
Get-ChildItem -Recurse -Path APP_MODULE/src -Include "*.kt" | Select-String ": Application()" | Select-Object -ExpandProperty Path
```
