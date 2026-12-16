# Privacy opt-in

Questions, Gradle setting and entry-point code for user opt-in mode. Nothing here is assumed: every choice comes from the user.

## Contents

- [Questions](#questions)
- [Data collection levels](#data-collection-levels)
- [Session Replay requires opt-in mode](#session-replay-requires-opt-in-mode)
- [Add the consent call](#add-the-consent-call)

## Questions

Ask in this order. Skip a question the user already answered, including through the setup prompt (`DTUserOptInMode` answers question 1; `DTSessionReplayEnabled` is the session replay choice).

1. **"Do you want to enable user opt-in mode?"** Explain in one or two sentences: without it, OneAgent collects data and reports crashes by default, with no consent; with it, nothing is collected and crashes are not reported until the app calls `applyUserPrivacyOptions(...)` with the user's consent. Dynatrace provides no consent dialog; the app must have its own.
2. Only if opt-in mode is on: **data collection level** — see the table below. If session replay is on, use `USER_BEHAVIOR` and tell the user why; do not ask.
3. Only if opt-in mode is on: **"Should crash reporting be opted in?"** Recommend yes, but do not assume it: write `withCrashReportingOptedIn(true)` or `(false)` only after the user answers explicitly. If there is no answer, ask again.
4. Only if opt-in mode is on: **where the consent call goes** — see [Add the consent call](#add-the-consent-call).

If the user answers no to question 1, `userOptIn` is not added to the Gradle configuration and Phase 4 is skipped.

## Data collection levels

| Level | What is collected |
| ----- | ----------------- |
| `OFF` | Nothing. |
| `PERFORMANCE` | Anonymous performance data such as web requests, errors, and user actions. Nothing that identifies the user, such as `Dynatrace.identifyUser(...)`. |
| `USER_BEHAVIOR` | Performance data and user data. Allows `Dynatrace.identifyUser(...)`. |

Crash reporting is a separate setting: the level has no influence on it. In opt-in mode, crashes and ANRs are reported only if crash reporting is opted in.

## Session Replay requires opt-in mode

Session replay needs the screen recording consent, which is a user privacy option (`withScreenRecordOptedIn(true)`), so this skill sets it up together with user opt-in mode. Because replay records user behavior, use level `USER_BEHAVIOR`.

This also applies when the setup prompt has `DTSessionReplayEnabled: true` and `DTUserOptInMode: false`. If the user chose session replay but not opt-in mode, explain that session replay requires opt-in mode, and that the app then collects no data until it calls `applyUserPrivacyOptions(...)` with the user's consent. Ask whether to turn opt-in mode on or drop session replay. Never change either value silently, and write nothing to the build file before the answer. Then:

- If the user accepts: opt-in mode is on. Continue with the data collection level (`USER_BEHAVIOR`) and crash reporting questions.
- If the user declines: session replay is off. Do not add `sessionReplay.enabled` or `.withScreenRecordOptedIn(true)`.

## Add the consent call

The user chooses where the call goes (question 4):

1. **In the user's consent flow (recommended for production).** The call must run only after the user accepts a consent dialog. This skill does not write consent UI. Do not edit the entry-point file; show the user the call below, with their chosen values, to add to their dialog's accept handler.
2. **At app start (testing only).** Tell the user this grants consent to every user silently and is not suitable for production. Insert the call in the entry-point file: after `super.onCreate()` for an Application subclass, or after `setContentView(...)` (or `setContent { ... }` in a Compose activity) for a launcher activity.

Use the language of the entry-point file (`.kt` Kotlin, `.java` Java). Replace the level and the crash reporting value with the user's choices. Include `.withScreenRecordOptedIn(true)` only if session replay is enabled. Add only the imports not already present.

### Kotlin

```text
import com.dynatrace.android.agent.Dynatrace
import com.dynatrace.android.agent.conf.DataCollectionLevel
import com.dynatrace.android.agent.conf.UserPrivacyOptions
```

```text
Dynatrace.applyUserPrivacyOptions(
    UserPrivacyOptions.builder()
        .withDataCollectionLevel(DataCollectionLevel.USER_BEHAVIOR) // OFF, PERFORMANCE or USER_BEHAVIOR
        .withCrashReportingOptedIn(true) // true or false
        // .withScreenRecordOptedIn(true) — only if session replay is enabled
        .build()
)
```

### Java

```text
import com.dynatrace.android.agent.Dynatrace;
import com.dynatrace.android.agent.conf.DataCollectionLevel;
import com.dynatrace.android.agent.conf.UserPrivacyOptions;
```

```text
Dynatrace.applyUserPrivacyOptions(UserPrivacyOptions.builder()
    .withDataCollectionLevel(DataCollectionLevel.USER_BEHAVIOR) // OFF, PERFORMANCE or USER_BEHAVIOR
    .withCrashReportingOptedIn(true) // true or false
    // .withScreenRecordOptedIn(true) — only if session replay is enabled
    .build()
);
```
