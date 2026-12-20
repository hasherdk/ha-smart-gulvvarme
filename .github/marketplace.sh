#!/usr/bin/env bash
# Validate the repository-link package locally, before a catalog entry exists.
set -euo pipefail

test -s README.md
jq -e '. == {"name": "Smart Gulvvarme", "homeassistant": "2026.12.1"}' hacs.json
component=custom_components/smart_gulvvarme
test "$(git ls-files custom_components | cut -d/ -f2 | sort -u)" = smart_gulvvarme
jq -e '
  .domain == "smart_gulvvarme" and .name == "Smart Gulvvarme" and
  (.version | test("^[0-9]+\\.[0-9]+\\.[0-9]+(b[0-9]+|\\.dev[0-9]+)?$")) and
  (.codeowners | length > 0) and .documentation and .issue_tracker and .config_flow
' "$component/manifest.json"
for file in __init__.py client/__init__.py config_flow.py sensor.py brand/icon.png translations/{en,da}.json; do
  git ls-files --error-unmatch "$component/$file"
  test -s "$component/$file"
done
