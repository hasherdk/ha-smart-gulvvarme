# Preserve unknown manual duty cycles

A missing or null manual duty cycle is unknown. The previous fallback of 0% could stop heating when a user enabled manual override, as the [Marketplace review](https://github.com/hacs/default/pull/16863#pullrequestreview-6538608117) identified. A confirmed or explicitly selected 0% remains valid.

Keep the thermostat mode, override state and manual duty cycle independent. Never derive a selection from automatic valve activity, thermostat mode or a rounded display value. Home Assistant keeps no separate saved selection.

## Control behaviour

- Require a known manual duty cycle before enabling override. If absent, ask the user to select one and send no request.
- Accept whole percentages from 0 to 100. Include the confirmed override state when changing the percentage. If that state is unknown, reject the change without writing.
- When toggling override, send the exact confirmed manual power with the requested enabled state. To disable with unknown power, send only `enabled: false`.
- Use the vendor's thermostat operations for Off and Heat. Off can stop heating without a prior selection. Heat can clear the selection even when the room is already automatic.

The [owner's API tests](../manual-override-verification.md) showed why the switch and thermostat use different requests. Explicitly including the percentage preserved it when disabling override. Both Heat and disabling without a percentage cleared it. Percentage-only writes failed in both modes.
