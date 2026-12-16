# Verify

Steps to confirm that the setup works. If a step fails, see [troubleshooting.md](troubleshooting.md#when-a-verification-step-fails). Report a step as passed only if you ran it and it passed. Never print log lines, the application ID or the beacon URL: the agent log contains them, so only count matches. If the user shares the log with support, tell them to review it for IDs and URLs first.

## Contents

- [Build](#build)
- [Launch on a device and check the agent](#launch-on-a-device-and-check-the-agent)
- [Confirm the first session in your tenant](#confirm-the-first-session-in-your-tenant)

## Build

Find the assemble task from the build files, so that projects with custom build types or product flavors work. Do not list tasks with `./gradlew tasks`: it creates every task of the project, so it fails on any broken task that has nothing to do with this setup (for example a Compose preview task), even when the build itself works.

1. **Read the variants.** In the app module build file (`APP_MODULE/build.gradle.kts` or `build.gradle`, never the root file), find `buildTypes`, `productFlavors` and `flavorDimensions`, and read those blocks.

   macOS / Linux:

   ```bash
   grep -nE "buildTypes|productFlavors|flavorDimensions" APP_MODULE/build.gradle*
   ```

   Windows (cmd):

   ```text
   findstr /n /r /c:"buildTypes" /c:"productFlavors" /c:"flavorDimensions" APP_MODULE\build.gradle*
   ```

   Windows (PowerShell):

   ```text
   Select-String -Path APP_MODULE\build.gradle* -Pattern 'buildTypes|productFlavors|flavorDimensions' | ForEach-Object { "$($_.LineNumber): $($_.Line.Trim())" }
   ```

   The build types are `debug`, `release` and every one declared in `buildTypes` (`create("staging")`, `register("staging")`, or `staging { }` in Groovy). The flavors are the names declared in `productFlavors`, grouped by `flavorDimensions`.

2. **Build the task name.** The task is `assemble` + the variant name. A variant is one flavor per dimension, in the order of `flavorDimensions`, followed by the build type, each part with a capital first letter: build type `staging` is `assembleStaging`, flavor `free` with build type `debug` is `assembleFreeDebug`, flavors `free` (dimension `tier`) and `eu` (dimension `region`) with `release` is `assembleFreeEuRelease`.

3. **Choose.** If there are no flavors and no build types besides `debug` and `release`, use `assembleDebug` without asking, because the launch check needs the debug variant, and tell the user. Otherwise list the variants you found, ask which one to build, and suggest the debug variant (for example `assembleFreeDebug`). With flavors, `assembleDebug` also exists, but it builds every flavor, so ask instead of using it.

4. **Check that the task exists.** `--dry-run` builds the task graph for this one task and runs nothing, so unrelated broken tasks do not matter. Use the Gradle path of `APP_MODULE` (its directory with `/` written as `:`, usually `:app`), and replace `:app` in the commands below with it. If it reports that the task was not found, correct the name or ask the user.

   - macOS / Linux: `./gradlew :app:CHOSEN_TASK --dry-run`
   - Windows (cmd): `gradlew.bat :app:CHOSEN_TASK --dry-run`
   - Windows (PowerShell): `.\gradlew.bat :app:CHOSEN_TASK --dry-run`

5. **If the variants cannot be read.** Build types or flavors can be defined outside the app module file (a convention plugin, `buildSrc`, an included build, or `apply from:`). Then do not guess: ask the user which variant to build, suggest `assembleDebug`, and check the answer with `--dry-run`.

Run the chosen task:

- macOS / Linux: `./gradlew CHOSEN_TASK`
- Windows (cmd): `gradlew.bat CHOSEN_TASK`
- Windows (PowerShell): `.\gradlew.bat CHOSEN_TASK`

A passing build shows that the project compiles with the Dynatrace plugin. It does not show that the agent starts.

## Launch on a device and check the agent

Use a debuggable variant, normally `debug`. If the chosen task builds a variant that cannot be installed (for example an unsigned release), use the debug variant for these steps.

1. **Device.** Run `adb devices` before asking anything. If no device is listed, stop this section and report the launch check as not run (see [When a verification step fails](troubleshooting.md#when-a-verification-step-fails)). If several are listed, ask which one and add `-s SERIAL` to every `adb` command below.
2. **Ask the customer.** The log check needs debug logging, which must not stay on in production. Ask, and do not turn it on without a yes:

   > To check in the device log that the agent started, I need to turn on Dynatrace debug logging temporarily. It is meant for development only: it can slow the app down and write sensitive information to the log, so it must be off in anything you release. I will remove it right after the check and tell you when it is gone. Do you want me to run this check? (yes/no) More details: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-03-configuration#debug-logging (RUM Classic: https://docs.dynatrace.com/docs/observe/digital-experience-classic/rum-classic/mobile-applications/instrument-android-app/debug-logging-oneagent)

   If the answer is no, skip steps 3 to 7, report the launch and agent check as not run (declined by the customer), and continue with the tenant check. If yes, turn on agent logging for this check only, as described in [configure.md](configure.md#debug-logging-for-verification).
3. **Install.** Run the install task of the variant: `install` + the variant name used in the build step, for example `./gradlew installDebug` (`gradlew.bat installDebug` on Windows), or `installFreeDebug` for the flavor `free`. With flavors, plain `installDebug` does not exist. Check the name with `--dry-run` first, as in the build step, and do not list tasks with `./gradlew tasks`.
4. **Package name.** Read `applicationId` (and `applicationIdSuffix` of the debug build type, if any) from the app module build file only, never from the root build file.
5. **Launch.** Do not clear the device log (`adb logcat -c`): it wipes the whole buffer, including logs the user may need for something else. Instead, first run the count command from step 6 once and note the number as `BEFORE`. Then stop any running instance, so the agent starts again, and start the app:

```text
adb shell am force-stop PACKAGE_NAME
adb shell monkey -p PACKAGE_NAME -c android.intent.category.LAUNCHER 1
```

6. **Agent log.** With debug logging on, the agent writes log lines whose tag starts with `dtx` (see the debug logging page). Count the lines with such a tag, every 3 seconds for up to 15 seconds. Do not depend on the text of a line. The command prints only a number, never log lines, because the agent log contains the application ID and the beacon URL. A count above `BEFORE` means the agent started. The device log is a ring buffer: on a busy device, old lines can be dropped while new ones arrive, so the count may not rise even though the agent started. Before reporting a failure, run steps 5 and 6 once more.

macOS / Linux:

```bash
adb logcat -d -v tag | grep -cE "^[VDIWEF]/dtx"
```

Windows (cmd):

```text
adb logcat -d -v tag | findstr /r /c:"^[VDIWEF]/dtx" | find /c /v ""
```

Windows (PowerShell):

```text
(adb logcat -d -v tag | Select-String -Pattern '^[VDIWEF]/dtx').Count
```

7. **Remove debug logging** from the root build file, whatever the result. Tell the user it is removed and that it must stay off in production builds. If you cannot remove it, say so and ask them to delete the `debug { agentLogging }` block themselves. Links: https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-03-configuration#debug-logging and, for RUM Classic, https://docs.dynatrace.com/docs/observe/digital-experience-classic/rum-classic/mobile-applications/instrument-android-app/debug-logging-oneagent

## Confirm the first session in your tenant

This skill cannot read the tenant, so it does not report this step as done. The steps to send and confirm the first session are in the Summary, under "Check your first session" (see Phase 7 in [SKILL.md](../SKILL.md#phase-7-summary)).
