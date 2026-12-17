# Treat Smart Gulvvarme as the source of truth for room settings

A user may change a setting in the vendor app after a Home Assistant automation has updated it. The integration displays the latest value confirmed by Smart Gulvvarme and sends changes only when a user or automation requests them. After a connection loss, it fetches current settings without replaying commands that may be out of date.
