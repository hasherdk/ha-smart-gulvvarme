# Manual override API observations

The owner tested the [vendor API](https://api.smart-gulvvarme.dk/v1/openapi.yaml)
directly on one installation. The room list and individual reads agreed.
Seven rooms reported `heat`, override disabled and explicit `null` manual power.
Two reported `off`, override enabled and zero manual power.

In one automatic room, sending `manual_power` with `enabled: false` and
`power: 0.15` prepared a 15% selection. Sending `hvac_mode: heat` afterwards
cleared it. Each comparison below then started from a confirmed active 15%
override in that room. All three returned `heat` with override disabled.

| PATCH body | Reported manual power on PATCH and both subsequent reads |
| --- | --- |
| `{"manual_power":{"enabled":false,"power":0.15}}` | 0.15 |
| `{"manual_power":{"enabled":false}}` | null |
| `{"hvac_mode":"heat"}` | null |

## Percentage-only writes and thermostat transitions

| Starting state | PATCH body | PATCH result | Subsequent GET |
| --- | --- | --- | --- |
| Automatic, no selection | `{"manual_power":{"power":0.2}}` | HTTP 400 | heat, false, null |
| Active override at 15% | `{"manual_power":{"power":0.2}}` | HTTP 400 | heat, true, 0.15 |
| Automatic, no selection | `{"hvac_mode":"off"}` | off, true, 0 | off, true, 0 |
| Off | `{"hvac_mode":"heat"}` | heat, false, null | heat, false, null |

Values are HVAC mode, override enabled and manual power. Both rejected
requests left the observed settings unchanged. The final read confirmed
the original automatic state with no selection.

The reads covered seconds. Long-term retention and disabling an active
override with unknown power remain unverified. These checks exercised
the API directly and did not test Home Assistant.

## Questions for the vendor

- Should the schema mark `enabled` as required for manual updates?
- Is clearing the selection intentional when a client omits `power` while
  disabling override or explicitly requests Heat? Could both operations
  retain the selection, and could the API document these semantics?
