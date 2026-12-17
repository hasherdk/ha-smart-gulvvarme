# Local development

## Run Home Assistant

Install Docker with Compose v2. From the repository root run

```sh
docker compose up -d
docker compose logs -f homeassistant
```

Open http://127.0.0.1:8124 and create a local test account. The instance
uses Home Assistant Core 2026.12.2, a private configuration volume and
a read-only mount of the checkout's custom components. Set HA_PORT if
8124 is busy. The warning about an untested custom integration is expected.
Discovery and automated tests require no vendor credentials or hardware.

Run `docker compose restart homeassistant` after code changes. Run
`docker compose down` to stop and retain configuration. Adding
`--volumes` deletes the local test instance's data, including its account.

## Check the integration

Install uv and run from the repository root

```sh
uv sync --locked
uv run --locked pytest
uv run --locked pytest --cov=custom_components/smart_gulvvarme --cov-report=term-missing
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
```

uv uses Python 3.14.10. The tests load Home Assistant in a temporary
directory, discover this checkout and exercise entry setup and unload.
The integration uses libraries supplied by Core.

The initial test lock uses Core 2026.12.1. The 2026.12.2 package clears
the seven-day minimum age on 17 December 2026 at 20:51 UTC. Update the
dev dependency and run `uv lock` after that time, then review the diff
and run the checks above. See ADR 0005 for dependency policy.
