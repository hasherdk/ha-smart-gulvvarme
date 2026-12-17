# Treat heating off as a manual override at 0%

Smart Gulvvarme represents heating off as an active manual override at 0%, so the thermostat must show Off while the override switch shows On. When a user enables the override, the integration adopts the current valve duty cycle to avoid a sudden change in heat delivery. The integration sets no time limit, and disabling the override restores automatic operation even from 0%.
