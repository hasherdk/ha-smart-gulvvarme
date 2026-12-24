# Release channels

**Wait for the first stable release if you want stable updates only.**
When no stable release exists, Marketplace can fall back to the default
branch even when pre-releases are off. Early testers should choose an
explicit beta tag and check the installed version. A commit hash means
you are following a branch.

After the first stable release, leave **Pre-release** off for Smart
Gulvvarme to stay on stable. Turn it on for this integration to see new
betas. Switching it off does not undo an update. For a repository added
by link, connect GitHub for automatic update checks and allow up to
48 hours. See the [Marketplace release guide](https://contributors.home-assistant.io/marketplace/guides/releases/).

## Maintainer procedure

Protect main with required PR reviews and CI checks. The workflow assumes
only reviewed changes reach main. Keep release tags protected from edits.

Require Python, Hassfest, HACS, Dependency audit, CodeQL analysis and
Marketplace for merges, stable rehearsals and publication. HACS and
Hassfest run on pull requests, pushes to main, daily and on manual runs.
If either fails, fix the failure before proceeding.

* To validate without a release, select **Actions → CI → Run workflow**,
  leave both text fields blank and keep **Publish** unchecked.
* Pull requests run Marketplace layout checks and a local rehearsal with
  disposable tags. They have no publication job.
* A push to main publishes a beta after all six checks pass if it changes
  the integration, `hacs.json`, GitHub workflows or the release scripts
  listed in `.github/package-paths.sh`. This includes any change to the
  shared CI and release workflow. Markdown, reStructuredText and
  development dependency updates alone do not trigger a beta.
  Betas start at 0.1.0b1. After each stable release, the next beta targets
  the next patch until the maintainer selects the actual stable version.
* Install a specific beta, restart Home Assistant and record the tag, commit
  and results of the owner checks before promoting it.
* In **Actions → CI → Run workflow**, select main, enter the tested beta
  tag and a higher stable version in X.Y.Z form. Leave **Publish** unchecked
  to rehearse. Check the prepared commit. If the package or release process has
  changed on main since testing, promotion requires a new tested beta.
* To publish, repeat with **Publish** checked. The stable commit descends
  from the tested tag and changes only the manifest version. The workflow
  pushes the tag and creates a GitHub release. The main branch stays on
  its development version. If GitHub release creation fails after tagging,
  verify the tag and finish that release before starting another run.

## Local verification for 0.1.0

Using Core 2026.12.1 and 2026.12.2 in temporary configurations with simulated GitHub
responses, Marketplace registered hasherdk/ha-smart-gulvvarme as an integration.
With only 0.1.0b1 published, the default selection was main. After opt-in,
the beta was visible and installed by explicit tag. With a simulated stable
0.1.0 and newer 0.1.1b2 available, the stable channel offered 0.1.0.
After that update, Marketplace reported no pending update until opt-in.
A fresh Home Assistant instance loaded 0.1.1b2 after the beta update.

This exercised the Marketplace backend and Home Assistant loader. The live
link, browser flow and update delivery still need confirmation once GitHub
hosts the releases. CI checks the [repository-link layout](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).
Catalog submission and its additional checks are separate.
