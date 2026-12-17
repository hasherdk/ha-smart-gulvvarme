# Require an explicit decision to publish a stable release

Pull requests run automated checks and require review. Maintainers can request a local test build when a change warrants it, avoiding unused artifacts for routine tooling updates. Merging a change that affects the integration into main automatically publishes a pre-release for testers who opt in through Marketplace.

A successful merge to main does not establish that a change works with a real heating system. A maintainer chooses the stable version and explicitly starts publication after an opportunity to test the candidate in Home Assistant. We support only the latest stable release so that fixes do not require backports to multiple release lines.
