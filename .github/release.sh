#!/usr/bin/env bash
# Prepare a release commit in a disposable checkout. No remote writes.
set -euo pipefail

manifest=custom_components/smart_gulvvarme/manifest.json
stable='(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)'
latest=$(git tag --sort=v:refname | sed -En "/^${stable}$/p" | tail -1)
[[ -n "$latest" ]] || { echo "No stable release tag found. Fetch all tags before releasing." >&2; exit 1; }
git diff --exit-code HEAD
git checkout --detach HEAD
if [[ $# == 0 ]]; then
  target="${latest%.*}.$((${latest##*.} + 1))"
  last=$(git tag --sort=v:refname | grep -Ex "${target//./\\.}b[1-9][0-9]*" | tail -1 || true)
  notes_start_tag=${last:-$latest}
  number=${last##*b}
  version="${target}b$((${number:-0} + 1))"
else
  notes_start_tag=$latest
  candidate=$1
  version=$2
  [[ $candidate =~ ^${stable}b[1-9][0-9]*$ && $version =~ ^${stable}$ ]] ||
    { echo "Expected a beta tag and a stable version" >&2; exit 1; }
  [[ $(printf '%s\n' "$latest" "$version" | sort -V | head -1) == "$latest" && $latest != "$version" ]] ||
    { echo "Stable version must increase" >&2; exit 1; }
  ref="refs/tags/$candidate"
  git merge-base --is-ancestor "$ref^" HEAD
  # Require the same package and release process as the tested beta.
  source .github/package-paths.sh
  git diff --exit-code --name-only "$ref^" HEAD -- "${release_paths[@]}" ||
    { echo "Package or release process changed. Test a new beta before promotion." >&2; exit 1; }
  git diff --exit-code "$ref^" "$ref" -- . ":(exclude)$manifest"
  git show "$ref:$manifest" | jq -e --arg v "$candidate" '.version == $v'
  diff <(git show "$ref:$manifest" | jq -S 'del(.version)') <(jq -S 'del(.version)' "$manifest")
  git checkout --detach "$ref"
fi

sed -E "s/^(  \"version\": )\"[^\"]+\"/\1\"$version\"/" "$manifest" > "$manifest.tmp"
jq -e --arg v "$version" '.version == $v' "$manifest.tmp"
mv "$manifest.tmp" "$manifest"
git -c user.name=github-actions[bot] -c user.email=41898282+github-actions[bot]@users.noreply.github.com \
  commit -m "Release $version" -- "$manifest"
echo "version=$version" >> "$GITHUB_OUTPUT"
echo "notes_start_tag=$notes_start_tag" >> "$GITHUB_OUTPUT"
