# User actions

A user action groups the web requests, navigations, and errors caused by one user interaction into a single event. This file tells the user what the agent captures automatically and when they need the manual API. Do not add manual user action code to the project, even if the user asks for it: where the action starts and ends depends on the app. Explain the manual API and show the example below, and let the user place it.

## Captured automatically

Automatic user action detection is active by default. No code is needed for:

- **User interactions with an action handler.** A touch on an element with an Android View `OnClickListener` or a Jetpack Compose `clickable` modifier, followed within 100 ms by a web request or a view navigation, creates a user action. A touch alone, or a touch on an element without a handler, does not. The name follows the pattern `touch on <element type> on <Activity class>`, for example `touch on Button on com.example.MainActivity`.
- **App start.** A user action is created for each cold, warm, or hot start. It cannot be created through the API.

User interaction capturing must also be enabled in the Dynatrace UI: Experience Vitals > Overview > Mobile > select the frontend > Settings tab > Enablement and cost control > User Interactions. If the user chose to disable user interactions in the setup configuration, tell them that automatic user actions will not be captured. Element names can contain user-entered text such as button labels; the same masking rules as for user interactions apply.

An automatic user action ends 100 ms after the last web request or navigation, when the app goes to the background, when a new interaction or API user action interrupts it, or after 50 seconds at most.

To turn automatic detection off at runtime (this also stops the app start user action; manual user actions are not affected), use `Dynatrace.setAutomaticUserActionDetection(false)` in Kotlin or `Dynatrace.setAutomaticUserActionDetection(false);` in Java.

## Needs the manual API

Use `Dynatrace.createUserAction(UserActionConfiguration(name))` when the agent cannot detect the workflow on its own:

- A multi-step business process, such as a checkout, that spans several methods or screens.
- Background tasks or work that no click handler triggers.
- A user action that needs custom properties, such as order ID or cart value.

Rules to mention:

- Call `complete()` when the workflow ends. Alternatively, use `withCompleteAutomatically(true)` on the configuration to close the action once in-flight web requests finish. An API user action also closes after 50 seconds, and creating a new API user action interrupts the previous one.
- Manual user actions always have the type `api`. `createUserAction` always returns an action, and invalid usage, such as an empty name, is ignored silently.
- Property keys must start with `event_properties.`. Properties added after `complete()` are ignored.
- Each property must also be allowed in the Dynatrace UI: Experience Vitals > Overview > Mobile > select the frontend > Settings tab > Capture properties > Allowed API-reported properties, otherwise it is dropped. Enter the key without the `event_properties.` prefix.
- Property values must be `String`, `Int`, `Long`, `Double`, or `Boolean`. Keys can contain only letters, numbers, `_`, and `.`, and you can send up to 50 properties per event.

`UserActionConfiguration`, `UserAction`, and `createUserAction` require agent version 8.343 or later. After `complete()`, further calls on the user action have no effect and do not throw. Use the example that matches the language of the file being edited, and add only the imports not already present.

## Kotlin

```text
import com.dynatrace.android.agent.Dynatrace
import com.dynatrace.agent.api.UserActionConfiguration

val userAction = Dynatrace.createUserAction(
    UserActionConfiguration("Checkout Process")
    // .withCompleteAutomatically(true) closes the action when requests finish
)
userAction.addEventProperty("event_properties.cart_value", 149.99)

// ... perform the workflow ...

userAction.complete()
```

## Java

```text
import com.dynatrace.android.agent.Dynatrace;
import com.dynatrace.agent.api.UserAction;
import com.dynatrace.agent.api.UserActionConfiguration;

UserAction userAction = Dynatrace.createUserAction(
    new UserActionConfiguration("Checkout Process")
    // .withCompleteAutomatically(true) closes the action when requests finish
);
userAction.addEventProperty("event_properties.cart_value", 149.99);

// ... perform the workflow ...

userAction.complete();
```

## Check user actions

Only when the user asks how to check their user actions. Use it exactly: same headings, order and wording. Fill only the `<…>` parts.

```markdown
## Check your user actions

In a Notebook, run:

    fetch user.events
    | filter dt.rum.instrumentation.id == "<your application ID>"
    | filter characteristics.has_user_action

Only the ones your code reports through the API:

    | filter user_action.type == "api"

One specific action:

    | filter user_action.name == "<action name>"

More about DQL: https://docs.dynatrace.com/docs/platform/grail/dynatrace-query-language/dql-guide
```

## Documentation

For details beyond this file, point the user to [User action instrumentation](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/android/id-10-user-actions).
