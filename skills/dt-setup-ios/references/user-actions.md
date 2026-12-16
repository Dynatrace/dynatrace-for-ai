# User actions (iOS)

A user action groups the web requests, navigations and errors that follow one user interaction into one event.

## Captured automatically

- Taps on elements with an action handler: UIKit controls handled through `UIApplication.sendEvent`, SwiftUI button actions and `onTapGesture`. Named like `touch on UIButton on ViewController`.
- App starts (cold, warm and hot).

Automatic detection is on by default. `Dynatrace.setAutomaticUserActionDetectionEnabled(false)` turns it off at runtime.

## Needs the manual API

Custom workflows the agent cannot detect, such as multi-step business processes, background tasks or flows across several views. Create the action with `Dynatrace.createUserAction` and call `complete()` when the workflow ends:

```text
let userAction = Dynatrace.createUserAction(configuration:
    DTXUserActionConfiguration(customName: "My Workflow")
)

// ... perform the workflow ...

userAction.complete()
```

## Automatic completion

By default, the action stays open until `complete()` is called. To close it once all in-flight web requests finish, use `withCompleteAutomatically(true)`. `complete()` still closes it earlier. `setCompleteAutomatically(enabled:)` changes this during the action's lifetime.

```text
let userAction = Dynatrace.createUserAction(configuration:
    DTXUserActionConfiguration(customName: "My Workflow")
        .withCompleteAutomatically(true)
)
```

## Event properties

`addEventProperty` attaches custom data to the action. Keys must start with `event_properties.`. Properties added after `complete()` are ignored.

```text
userAction.addEventProperty("event_properties.my_key", value: "my_value")
userAction.addEventProperty("event_properties.my_number", value: 42)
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
