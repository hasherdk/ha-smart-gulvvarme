#!/usr/bin/env bash
# Keep beta detection, promotion and publication in sync.
release_paths=(
  custom_components hacs.json
  .github/workflows .github/release.sh .github/package-paths.sh .github/marketplace.sh
  ':(exclude)**/*.md' ':(exclude)**/*.rst'
)
