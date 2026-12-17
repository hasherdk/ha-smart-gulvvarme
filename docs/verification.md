# Owner verification for 0.1.0

**Pending. Stable publication is blocked.** Simulated tests cannot confirm a
live Marketplace install, real gateway and room readings or the app's comfort
labels. The maintainer must supply a reviewed, passing beta tag and its full
commit SHA from [GitHub releases](https://github.com/hasherdk/ha-smart-gulvvarme/releases).
Use the same candidate throughout. If it changes, repeat the checks.

1. Follow the [installation and setup guide](../README.md) with a new key limited
   to `buildings:read`. Confirm the installed version after restart. Stop if the
   requested tag is missing or the installed version differs.
2. Check that the selected building and room list match the app. Confirm that
   there is one device per room and only sensors. Compare connectivity and
   last gateway contact. Leave the gateway online and all settings alone.
3. Enable both optional diagnostics for one room. After at least two one-minute
   updates, compare temperature, humidity, battery, valve duty cycle, signal
   strength and measurement time with the app wherever shown. Match units,
   time zones and sample times. If values differ, repeat after another refresh.
   Mark fields the app hides as unverified. Record persistent differences.
4. Compare existing comfort levels as described below. Leave unobserved levels
   pending. Do not change settings to exercise a level.
5. Record an anonymized report using the template below for the maintainer's
   review in [#14](https://github.com/hasherdk/ha-smart-gulvvarme/issues/14).
   Remove names, IDs, exact times, locations, keys, screenshots and raw responses.
   Revoke any temporary key after testing. Reconfigure first if monitoring will
   continue with a different key.

## Compare comfort levels privately

0.1.0 has no comfort entity. Compare the app's label for each room to the
[API](https://api.smart-gulvvarme.dk/v1/openapi.yaml) field `preset_mode`.
The proposed mapping is `none` → None (heat only on demand), `low` → Low,
`medium` → Medium and `high` → High. Missing or null means unverified.

On a trusted computer, save this snippet as `compare.py` and run
`python3 compare.py` in a private terminal. Enter the key only at the hidden
prompt. The script makes two GET requests directly to the vendor, does not
follow redirects and shows names locally so you can match rooms. Keep that
output private. Run again for each building.

```python
import getpass
import http.client
import json
import warnings
from urllib.parse import quote

warnings.simplefilter("error", getpass.GetPassWarning)
key = getpass.getpass("Read-only key (hidden): ")


def read(path):
    connection = http.client.HTTPSConnection("api.smart-gulvvarme.dk", timeout=15)
    try:
        connection.request("GET", "/v1/buildings" + path, headers={"x-api-key": key})
        response = connection.getresponse()
        if response.status != 200:
            raise SystemExit(f"Stopped with HTTP {response.status}")
        return json.load(response)
    finally:
        connection.close()


try:
    buildings = read("")
    for index, building in enumerate(buildings, 1):
        print(index, repr(building.get("name")))
    choice = int(input("Building number: "))
    if not 1 <= choice <= len(buildings):
        raise SystemExit("Invalid building number")
    building_id = quote(buildings[choice - 1]["id"], safe="")
    for room in read(f"/{building_id}/rooms"):
        print(repr(room.get("name")), repr(room.get("preset_mode") or "unverified"))
except Exception:
    raise SystemExit("Check your selection, connection and read-only access.") from None
```

## Owner report

- Beta tag, full commit SHA, installed version and Home Assistant version — pending
- Marketplace install, restart, read-only setup and device inventory — pending
- Gateway state and last contact comparison — pending
- Room A, B, … — record app and Home Assistant values side by side for each
  measurement, sample age difference and result after refresh
- App comfort label and API value per anonymized room — pending
- Unverified fields, discrepancies, repeat results and release blockers — pending
- Maintainer decision — pending

Resolve discrepancies or document their impact before the maintainer decides
whether to [publish manually](../RELEASE.md). Verify outstanding comfort mappings
before enabling controls.
