# Align runtime dependencies with Home Assistant and delay routine updates

We follow Home Assistant Core's Python version and reuse its runtime dependencies wherever possible to reduce compatibility conflicts and the number of packages we need to trust.

For development and CI, we commit the uv lockfile and apply a seven-day minimum age to routine Python package updates. The delay gives maintainers time to detect compromised releases. For an urgent security fix, a reviewed pull request may relax the age limit for the affected package only. Document the reason, verify the locked version and remove the exception once the usual age limit is met.

Dependabot proposes routine updates weekly. Dependency changes require review and passing CI. We audit Python dependencies on pull requests and daily on the default branch, pin GitHub Actions to full commit SHAs except for the [two catalog validators](0007-catalog-validators.md) and grant workflows only the permissions they need.
