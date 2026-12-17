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
Require Python, Hassfest, Dependency audit and CodeQL analysis to pass
against an up-to-date branch. Require resolved conversations and disable
force pushes, branch deletion, bypasses and automatic merges. A solo
maintainer reviews the final diff and records their decision on the PR
before merging manually. Set required approvals to zero so the author
can merge after this review. For external contributions the maintainer
reviews the code before running untrusted workflows or merging.

Check changes to workflow permissions, action SHAs, image digests and
lockfile sources against upstream releases. Dependabot proposes weekly
updates. Keep the seven-day age limit in uv and Dependabot. For an urgent
security fix, document the advisory, exact version, reason and removal
date in the PR. Add only the affected package under
[`tool.uv.exclude-newer-package`](https://docs.astral.sh/uv/reference/settings/#exclude-newer-package)
with a UTC cutoff just after the fixed release. Run
`uv lock --upgrade-package PACKAGE==VERSION`, inspect the locked version
and hashes, run CI and record explicit review. Remove the exception and
regenerate the lock when the release reaches seven days.

## Temporary audit exceptions for review

Home Assistant 2026.12.1 requires orjson 3.13.0 in the development lock.
On 17 December 2026 no fixed release was available and GitHub listed
severity as unknown. CI prints all findings. Each exception ends when
a fix is reported or at 00:00 UTC on 24 December 2026, whichever comes
first. Review each before merging. Remove the flags and upgrade Core
as soon as a compatible fix is available.

The integration does not bundle orjson. Tests use synthetic responses.
Home Assistant itself uses orjson, so exposure in a live instance
remains possible. These exceptions cover the development audit only.

| Advisory | Impact and applicability |
| --- | --- |
| [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) | Crafted JSON keys can substitute another field during decoding. Test inputs have controlled keys. |
| [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404) | Encoding strings followed by numbers can corrupt the heap. Tests use controlled values and no live vendor payloads. |
| [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) | Decoding a released memory view can read freed memory. The integration does not pass released views to the decoder. |
| [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406) | Encoding nested arrays can overflow the heap. Test fixtures control array contents and nesting. |
