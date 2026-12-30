Smart Gulvvarme is currently marketed exclusively in Denmark.
**[Læs vejledningen på dansk](README.md)**

# Smart Gulvvarme for Home Assistant

This integration shows each room's temperature, humidity, battery
level and valve duty cycle. You can also check whether the gateway is online.
With room control, you can change the target temperature, select a comfort level
and control the valve manually.

This is an unofficial integration. Smart Gulvvarme neither develops nor
maintains it. The project is independent of the company and uses its logo
with permission.

If you have questions, problems or suggestions about the Home Assistant
integration, please contact me via [GitHub Issues](https://github.com/hasherdk/ha-smart-gulvvarme/issues).
Smart Gulvvarme does not provide support for this integration.

<!-- ha-marketplace:exclude-start -->

## Install from Marketplace

You need Home Assistant 2026.12.1 or later.

[![Open Smart Gulvvarme in Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=hasherdk&repository=ha-smart-gulvvarme&category=integration)

1. Click the button and open your Home Assistant instance. Connect GitHub if prompted.
2. If Marketplace asks, confirm that you want to add **hasherdk/ha-smart-gulvvarme**.
3. Check the version, select **Install** and restart Home Assistant.

If the button doesn't work, open **Settings → Marketplace → Add from link**,
paste the address below and select **Add**. Continue from step 3.

```text
https://github.com/hasherdk/ha-smart-gulvvarme
```

<!-- ha-marketplace:exclude-end -->

## Add a building

1. [Create a Smart Gulvvarme API key](https://www.smart-gulvvarme.dk/min-konto/noegler).
   Name it **Home Assistant** and use it only for this integration.
   Choose **Kun læse** (read only) for monitoring or **Læse og ændre** (read and write) for room control.
2. In Home Assistant, open **Settings → Devices & services → Add integration**.
   Search for **Smart Gulvvarme** and paste the key. Keep your key and backups private.
3. **Enable room control** is checked by default on the API key form.
   Room control requires **Læse og ændre**. Uncheck the box if you chose **Kun læse**.
4. Choose a building. Home Assistant selects it automatically if the key can access only one.
   Repeat setup for each additional building.

Open a room to see its readings. They update every minute.

## Room control

You can turn room control on or off under **Configure** on the building entry.
Updates and key replacements preserve your choice.

Open the room thermostat to choose a target temperature and comfort level.
The comfort level determines how warm the floor stays once the room reaches
the target temperature.

| Room controls and sensors | Thermostat and comfort level |
| --- | --- |
| ![Stue – Room controls and sensors](docs/images/stue.jpg) | ![Stue – Thermostat and comfort level](docs/images/thermostat.jpg) |

### Manual override

Set **Manual duty cycle** to a whole percentage from 0 to 100 before turning
on **Manual override**. You can prepare the percentage during automatic
operation. Once the override is on, changes take effect immediately.

**An active override at 0% stops heating in the room.** The override has no
expiry. During automatic operation the valve can close even while heating
is enabled.

An unknown duty cycle means Smart Gulvvarme hasn't reported a selection.
If the switch itself shows *Unknown*, wait until it reports its state before
changing the percentage.

Turn **Manual override** off to resume automatic operation and keep the
selected percentage. You can also turn it off when the percentage is unknown.
Choosing **Heat** on the thermostat can clear the selection even during
automatic operation. In either case, heating can resume immediately.
Thermostat **Off** stops heating without requiring a selection.

[Troubleshooting, upgrades and beta testing](docs/usage.md)
