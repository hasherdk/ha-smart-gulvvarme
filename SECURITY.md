# Security policy

We support the latest stable release only. Before the first stable release,
please report problems with the latest pre-release.

## Report privately

[Report a vulnerability](https://github.com/hasherdk/ha-smart-gulvvarme/security/advisories/new)
through GitHub. Include affected integration and Home Assistant versions,
impact and steps to reproduce with synthetic data. Keep details out of
public issues and pull requests while we investigate.

Use a read-only API key for monitoring. Store it only in Home Assistant's
configuration entry. Remove credentials, headers, building and room IDs,
names and location data from logs, screenshots and diagnostics before
sharing. Use fabricated fixtures. Never put live keys in tests or CI.
Revoke exposed credentials immediately in Smart Gulvvarme and replace
them in Home Assistant.

## Review and merge

Use a pull request for every change to main, including dependency updates.
Require Python, Hassfest, HACS, Dependency audit, Marketplace and CodeQL analysis
to pass against an up-to-date branch. Require resolved conversations and disable
force pushes, branch deletion, bypasses and automatic merges. A solo
maintainer reviews the final diff and records their decision on the PR
before merging manually. Set required approvals to zero so the author
can merge after this review. For external contributions the maintainer
reviews the code before running untrusted workflows or merging.

Pin actions to full commit SHAs except for `hacs/action@main` and
`home-assistant/actions/hassfest@master`. These follow current catalog rules
under [ADR 0007](docs/adr/0007-catalog-validators.md). Keep them in separate
read-only jobs without persisted checkout credentials, release secrets or
live keys. Keep HACS comments disabled and run all checks.

Check changes to workflow permissions, action SHAs, image digests and
lockfile sources against upstream releases. Dependabot proposes weekly
updates. The seven-day age limit in uv and Dependabot applies only to
Python packages. For an urgent security fix, document the advisory, exact version, reason and removal
date in the PR. Add only the affected package under
[`tool.uv.exclude-newer-package`](https://docs.astral.sh/uv/reference/settings/#exclude-newer-package)
with a UTC cutoff just after the fixed release. Run
`uv lock --upgrade-package PACKAGE==VERSION`, inspect the locked version
and hashes, run CI and record explicit review. Remove the exception and
regenerate the lock when the release reaches seven days.

## Temporary Pillow audit exception

Home Assistant 2026.12.2 pins Pillow 13.0.0 in our development environment.
[GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)
describes a crash when ImageMath performs integer division or modulo on
crafted image data. Smart Gulvvarme does not process images or use ImageMath.

CI uses `--ignore-until-fixed` for this advisory alone. Once the advisory
lists a fixed version, the audit will flag any affected version still locked.
Update Home Assistant to a release that pins a fixed Pillow, refresh the
lockfile and remove the flag. Reassess this exception before adding image
processing. This exception leaves installed Home Assistant systems unchanged.

## Development lock review on 17 December 2026

The previous lock exposed four unfixed orjson 3.13.0 advisories
([4403](https://osv.dev/vulnerability/PYSEC-2026-4403),
[4404](https://osv.dev/vulnerability/PYSEC-2026-4404),
[4405](https://osv.dev/vulnerability/PYSEC-2026-4405) and
[4406](https://osv.dev/vulnerability/PYSEC-2026-4406)).
Only homeassistant 2026.12.2 needs an early update. Its cutoff is
2026-12-10 20:51 UTC. Remove `exclude-newer-package` and run `uv lock`
on 17 December 2026 at 20:51 UTC, seven days after publication.

[Core 2026.12.2](https://github.com/home-assistant/core/blob/2026.12.2/pyproject.toml)
pins meteorjson 3.13.0 and meteorjson-orjson 0.1.0 to redirect imports.
Core and webrtc-models still declare orjson. We exclude that distribution
from the uv environment to keep its vulnerable binary out of development
and CI. Metadata checks such as `uv pip check` can therefore report
missing orjson. CI verifies the redirect and audits the full lock.

Revisit the exclusion on each Core upgrade and before the fork's maintenance
ends on 31 May 2027. Remove it and the redirect check when upstream no
longer needs this workaround. This lock does not change installed Home
Assistant systems.
