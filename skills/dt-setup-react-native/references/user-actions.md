# User actions (React Native)

A user action groups the web requests, navigations and errors caused by one user interaction into a single event. This file tells the user what is captured automatically and when they need the manual API. Do not add manual user action code to the project, even if the user asks for it: where the action starts and ends depends on the app. Explain the manual API and show the example below, and let the user place it.

## Captured automatically

Automatic user action detection is on by default. No code is needed for:

- **User interactions with an action handler.** A touch on an element with an `onPress` or `onLongPress` handler, followed within 100 ms by a web request or a view navigation, creates a user action. A touch alone does not. The name combines the interaction type, the element and the view, where the view is the `@react-navigation` route or a custom view name. The element name is its text, else its `accessibilityLabel`, else the component name; `dtActionName` overrides it. Element text can contain user-entered data, such as a customer name in a dynamic button label: tell the user to set `dtActionName` on such elements and to check the masking rules for user interactions.
- **App start.** A user action is created for each app start. It cannot be created through the API.

Touch capture needs `react: { userInteraction: true }` in `dynatrace.config.js` (the default). Also tell the user to check that User Interactions is turned on in Experience Vitals > Overview > Mobile > select the frontend > Settings tab > Enablement and cost control. If the user turned user interactions off in the setup configuration, tell them that touches will not be captured.

An automatic user action ends 100 ms after the last web request or navigation, when the app goes to the background, when a new interaction or API user action interrupts it, or after 50 seconds at most. These are the general mobile rules from [Mobile RUM concepts](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/mobile-rum-concepts).

`Dynatrace.setAutomaticUserActionDetection(false)` turns automatic user actions off at runtime, including the app start action. Manual user actions are not affected. `react: { userInteraction: false }` turns off touch capture only.

## Needs the manual API

Use `Dynatrace.createUserAction(new UserActionConfiguration(name))` when the workflow cannot be detected automatically:

- A multi-step business process, such as a checkout, that spans several screens.
- Background tasks or work that no press handler triggers.
- A user action that needs custom properties, such as a cart value.

Rules to mention:

- Call `complete()` when the workflow ends. Alternatively, pass `true` as the second argument of `UserActionConfiguration` to close the action once in-flight web requests finish.
- Manual user actions have the type `api`. A new one interrupts the previous user action. `createUserAction` always returns an action, and invalid usage, such as an empty name, is ignored silently.
- Property keys must start with `event_properties.`. Properties added after `complete()` are ignored.
- Each property must also be allowed in Experience Vitals > Overview > Mobile > select the frontend > Settings tab > Capture properties > Allowed API-reported properties, otherwise it is dropped. Enter the key without the `event_properties.` prefix.
- Values are strings, numbers or booleans. Keys can contain only letters, numbers, `_` and `.`, and an event can have up to 50 properties.

`createUserAction` needs `@dynatrace/react-native-plugin` 2.343.1 or newer.

Do not use `enterAutoAction`, `enterManualAction` or `leaveAction`: they belong to the RUM Classic API.

## Example

```ts
import { Dynatrace, UserActionConfiguration } from '@dynatrace/react-native-plugin';

const userAction = Dynatrace.createUserAction(
  new UserActionConfiguration('Checkout Process'),
);
userAction.addEventProperty('event_properties.cart_value', 149.99);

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

For details beyond this file, point the user to [User actions for React Native](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/react-native/id-10-user-actions).
