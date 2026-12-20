# Follow the official HACS and Hassfest validation branches

We use `hacs/action@main` and `home-assistant/actions/hassfest@master` to check the integration against [current Marketplace requirements](https://contributors.home-assistant.io/marketplace/reference/validation/). Both actions run container images with mutable tags. Pinning the action commits alone would still allow the executed code to change. Pinning the images directly would require us to track upstream changes separately and could leave us testing outdated rules.

We trust these two upstream projects to update their validators without prior review in this repository. This exception to [ADR 0005](0005-dependency-updates.md) applies only to those two actions. Run each in a separate job with at most read-only repository access, no persisted checkout credentials, no release secrets and no access to a live heating system. Disable HACS pull request comments.

Both checks must pass before merging or publishing a release. An upstream change can block publication until we address the failure. Keep the local Marketplace check because it also rehearses our release process and verifies the files we ship.
