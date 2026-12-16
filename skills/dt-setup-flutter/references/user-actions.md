# User actions

A user action groups the web requests, navigations, and errors that result from one user interaction into a single event. This file tells the user what the Dynatrace Flutter plugin captures automatically and when they need the manual API.

Never add manual user action code on your own initiative: where the action starts and ends depends on the app. If the user explicitly asks for it and says where (for example "add it to CheckoutScreen"), add it there: start the action in the handler that begins the workflow, call `complete()` in both the success and the error path, and name the property keys they need to allow (see below). If they ask without saying where, explain the manual API, show the example below, and ask where the workflow starts and ends.

## Captured automatically

Automatic user action detection is on by default. No code is needed for:

- **Taps followed by a request or navigation.** Every tap produces a user interaction event. A user action is created only when the tap is followed within 100 ms by a web request or a view navigation, for example in an `onPressed` callback. Interactive widgets such as `ElevatedButton`, `TextButton`, `IconButton`, `InkWell`, `ListTile` and `FloatingActionButton` are recognized as controls when they have a tap handler.
- **App start.** A user action is created for each cold, warm, or hot start. It cannot be created through the API.

Names follow the pattern `touch on <element> on <screen>`, for example `touch on Checkout on Home`:

- Screen: the route name from the app's route table (tracked by the `DynatraceNavigationObserver` added in Phase 3); for unnamed routes, the page widget's class name.
- Element: the text of the tapped element; for non-text elements, a `Semantics` label or `Tooltip` message; otherwise the widget's class name.

To give a widget a stable name, for example in builds compiled with `--obfuscate`, where class names are unreadable, wrap it in `UserInteractionWidget(customName: 'LoginButton', child: ...)`.

Element names can expose personal data, for example a button label that contains a customer name. Tell the user that identifying such widgets is their responsibility, and that `UserInteractionWidget(masked: true, child: ...)` replaces the widget name with `***` in captured interactions. See [Mask user interactions](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/additional-configuration/user-interactions/mask-user-interactions#flutter).

User interactions must also be enabled for the app in the Dynatrace UI (Experience Vitals → [Your App] → Settings → Enablement and Cost Control), or no automatic user actions are captured.

To turn automatic detection off at runtime, call `Dynatrace().setAutomaticUserActionDetection(false);`. This also stops the app start user action. Manual user actions are not affected.

## Needs the manual API

Use `Dynatrace().createUserAction(UserActionConfiguration('<name>'))` for workflows the plugin cannot detect on its own:

- A multi-step business process, such as a checkout, that spans several methods or screens.
- Background tasks, or work that no tap triggers.
- A user action that needs custom properties, such as an order ID or a cart value.

Rules to mention:

- Call `complete()` when the workflow ends, in the success and the error path. Alternatively, pass `completeAutomatically: true` to `UserActionConfiguration` to close the action once all in-flight web requests finish; `complete()` still closes it earlier, and `setCompleteAutomatically(bool)` changes this during the action's lifetime.
- `createUserAction` always returns a user action; invalid usage, such as an empty name, is ignored silently.
- `addEventProperty` keys must start with `event_properties.`. Properties added after `complete()` are ignored.
- Each property key must also be allowed in Dynatrace, or the property is dropped during ingest: Experience Vitals → Overview → Mobile → select the frontend → Settings → Capture properties → Allowed API-reported properties → New property. Enter the key without the `event_properties.` prefix; for the example below, allow `cart_value` and `order_id`. See [Allow API-reported properties](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/additional-configuration/event-and-session-properties#allow-api-reported).

## Flutter example

Start the action in the tap handler, so its start time matches the tap, and complete it in both paths:

```dart
import 'package:dynatrace_flutter_plugin/dynatrace_flutter_plugin.dart';

Future<void> _onCheckoutButtonTapped() async {
  final userAction = Dynatrace().createUserAction(
    UserActionConfiguration('Checkout Process'),
  );
  userAction.addEventProperty('event_properties.cart_value', 149.99);

  try {
    final result = await PaymentRepository().processPayment(cart);
    userAction.addEventProperty('event_properties.order_id', result.orderId);
  } finally {
    userAction.complete();
  }
}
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

For details beyond this file, give the user this link, not a local file path: [User action instrumentation](https://docs.dynatrace.com/docs/observe/digital-experience/rum/mobile-frontends/flutter/id-10-user-actions).
