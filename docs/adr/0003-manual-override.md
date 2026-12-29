# Treat heating off as a manual override at 0%

> [ADR 0008](0008-manual-duty-cycle.md) supersedes this decision. The behaviour below describes the earlier implementation.

Smart Gulvvarme represents heating off as an active manual override at 0%, so the thermostat shows Off while the override switch shows On. The integration sets no time limit. Disabling the override returns the room to automatic operation, so heating can resume even from 0%.

Users can prepare a manual duty cycle in whole percentages from 0 to 100 while the room runs automatically. Changing the percentage preserves the override switch state. Switching the override on uses the selected percentage, defaulting to 0% when absent. Actual valve activity can change independently and never supplies the selection.

The integration sends both fields of `manual_power` together using the latest confirmed room state. We assume Smart Gulvvarme retains the percentage while the override is disabled. Verify this during beta testing. Home Assistant keeps no separate saved selection.
