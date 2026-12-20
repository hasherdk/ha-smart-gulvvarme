# Smart Gulvvarme for Home Assistant

Monitor your underfloor heating in English or Danish. Version 0.1.0 is
read-only. Starting with 0.2.0, you can also enable thermostats per building.
Version 0.3.0 adds manual controls to rooms with control enabled. New buildings
start in monitoring mode. Setup, polling and key
replacement use only HTTPS GET requests, even with a write-capable key.

## Install from Marketplace

1. In Home Assistant 2026.12.1 or later, open **Settings → Marketplace → Add from link**.
   Connect GitHub if prompted. Paste the following repository URL into **GitHub link**
   and select **Add**.

   ```text
   https://github.com/hasherdk/ha-smart-gulvvarme
   ```

2. Open **Smart Gulvvarme** and check the version before installing.
   **Before the first stable release, Marketplace may offer the default branch
   even with pre-releases off.** Wait for a stable tag if you want stable updates.
   For [0.1.0 verification](docs/verification.md), select the exact published beta
   tag. A branch name or commit hash in place of the tag is a reason to stop.
3. Select **Install** and restart Home Assistant. For later beta updates, open
   **Settings → Devices & services → Marketplace**, find this repository's device,
   enable its **Pre-release** entity and turn on the switch. Turning it off again
   keeps the installed version. See [Marketplace](https://www.home-assistant.io/integrations/marketplace/)
   and [release channels](RELEASE.md).

## Connect a building

1. Create a dedicated [API key](https://www.smart-gulvvarme.dk/api-docs/api-autentificering)
   under **Min konto** on the Smart Gulvvarme website or **Indstillinger → API-nøgler**
   in the app. Grant only `buildings:read` for the buildings you want to monitor.
2. Open **Settings → Devices & services → Add integration → Smart Gulvvarme**
   and enter the key. Home Assistant stores it in its configuration. Protect your
   backups and keep keys out of logs, screenshots and issues.
3. A single building is selected automatically. Otherwise choose a building and
   repeat setup for each additional one. Each building can be added once.

To rotate the key, choose **Reconfigure** on the building entry. If Home Assistant
asks you to reauthenticate, follow the repair prompt. Use a key that can read the
same building to keep your devices and history.

## Read the measurements

Each building updates every 60 seconds. Assign each room device to its own
Home Assistant area. New rooms appear automatically. An absent room remains
unavailable and can return with the same identity. Renaming a room preserves
its entity IDs and your custom names.

Room devices use the room name from Smart Gulvvarme. Home Assistant generates
new entity IDs using your language and [entity ID format](https://www.home-assistant.io/docs/configuration/customizing-entities/#changing-the-entity-id-format-for-new-entities).
For example, Office can have `sensor.office_temperature`. Assigning the device
to an area leaves existing IDs unchanged. A thermostat added later may include
the area, giving `climate.upstairs_office` or even `climate.office_office` if
the area is also called Office. Duplicate names can produce a suffix like `_2`.

Upgrading from 0.2.0 removes the Smart Gulvvarme prefix from default room
device names. Your entity IDs, custom names and areas stay in place. No action
is required. To change an ID, edit it in the entity's settings or regenerate
IDs from the device page. Check automations, scripts and dashboards for
references to the old IDs and update them as needed.

| Device | Enabled by default | Optional diagnostics |
| --- | --- | --- |
| Building | Gateway connectivity, last gateway contact | — |
| Room | Temperature (°C), humidity (%), battery (%), valve duty cycle (%) | Signal strength (dBm), last measurement time |

Open the room device, show disabled entities and enable either diagnostic in its
entity settings. Compare the last measurement with the last gateway contact to
spot a sensor that stopped reporting while the gateway stayed online.

Valve duty cycle shows the fraction of a control period that the valve is open.
For example, 50% means half the time. The period varies. A reading of 0% can
occur during automatic operation. It does not imply that heating is switched off.

## Enable room control

1. Use **Reconfigure** to supply a key with both `buildings:read` and
   `buildings:write` for the building. Replacing a key preserves the control setting.
2. On the building entry, choose **Configure → Enable room control** and save.
   Each room gets a thermostat showing current and target temperatures, humidity
   and heating activity. Turning the option off returns to monitoring and leaves
   existing room settings in effect.

Use a thermostat card or standard Home Assistant climate actions.

| Action | Effect |
| --- | --- |
| Set temperature | Choose 7–35 °C. Changing only the target leaves an off room off. |
| Off | Stop heating with a manual valve duty cycle of 0%. |
| Heat | Restore automatic operation and clear any manual override. **Heating can resume immediately.** |
| Set preset | Choose None, Low, Medium or High for floor comfort. None heats only when the room needs it. |

Smart Gulvvarme confirms changes and manages heating. Activity can take time
to change. Later edits in the app appear on refresh. Home Assistant never
tests permission by sending a command or retries a failed command automatically.

### Manual override (0.3.0)

Each controlled room also has a **Manual override** switch and a **Manual duty
cycle** number. Choose a whole percentage from 0 to 100. With the switch off,
this prepares a setting without interrupting automatic operation. With it on,
the change takes effect immediately. Turning the switch on uses the selected
percentage, which defaults to 0% if Smart Gulvvarme supplies no value.

| Manual override | Manual duty cycle | What to expect |
| --- | --- | --- |
| Off | Any | Automatic operation. The thermostat can show Heat and Idle even at 0% actual valve duty cycle. |
| On | 0% | Heating is off. Choosing Off on the thermostat also sets this combination. |
| On | Above 0% | Fixed duty cycle. Check the thermostat for reported activity and the valve duty cycle sensor for actual output. |

**Turning the switch off or choosing Heat restores automatic operation.
Heating can resume immediately.** Home Assistant sets no expiry. Disabling
room control or restarting Home Assistant leaves the vendor settings in effect.

#### Beta check for saved percentages

1. Choose a room in automatic operation where you can safely test a short
   override. Note the original settings and keep the vendor app available.
2. With **Manual override** off, choose a different, safe nonzero percentage.
   Wait for the next refresh (about a minute). Check that the switch stays
   off and the selected percentage remains unchanged.
3. Reload the building entry and check both controls again. Home Assistant
   relies on Smart Gulvvarme to retain the percentage. If it changes or
   resets, leave the switch off and report the before and after values.
4. If safe, turn the switch on and verify the percentage in the app. Turn
   the switch off again, check the selection after another refresh and
   reload, then restore the original settings. Confirm automatic operation
   in the app before leaving the room.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Change denied | Check `buildings:write` for the building. A read-only key can still monitor it. |
| Key rejected | Check for a revoked key or missing `buildings:read` permission. Replace the key as described above. |
| No buildings or missing building | Check which buildings the key can access in Smart Gulvvarme. |
| Gateway has never connected | Check gateway power and internet. Finish setup and wait for first contact. |
| Gateway disconnected | The cloud reports a silent gateway. Check last contact. Room values stay unavailable until communication resumes. |
| Gateway unavailable | Home Assistant could not verify gateway status. Check internet access and the vendor service. |
| Only room readings unavailable | The rooms request may have failed or the room may be absent. Check the app. Failed refreshes make affected entities unavailable immediately and polling retries automatically. |
| Unknown measurement | The vendor supplied no value. Check the sensor and its last measurement. Missing values are never converted to zero. |
