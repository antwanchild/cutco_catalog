#!/usr/bin/env bash
set -euo pipefail

COMMIT_MSG=${RELEASE_COMMIT_MSG:-$(git log -1 --pretty=%s)}
# GitHub's default squash subject may append the pull request number.
COMMIT_MSG=$(printf '%s\n' "$COMMIT_MSG" | sed -E 's/ \(#[0-9]+\)$//')
HEAD_TAG=$(git tag --points-at HEAD --list 'v[0-9]*' --sort=-version:refname | sed -n '1p')

if [ -n "$HEAD_TAG" ]; then
  echo "Head already has release tag ${HEAD_TAG}; skipping tag creation."
  {
    echo "new_tag=${HEAD_TAG}"
    echo "version=${HEAD_TAG#v}"
    echo "rerun=true"
  } >> "$GITHUB_OUTPUT"

  {
    echo "## Release Tag"
    echo ""
    echo "- Commit message: ${COMMIT_MSG}"
    echo "- Existing tag on HEAD: ${HEAD_TAG}"
    echo "- Computed tag: ${HEAD_TAG}"
    echo "- Rerun: yes"
  } >> "$GITHUB_STEP_SUMMARY"

  exit 0
fi

# The release PR is reviewed and already contains the exact archive. CI must
# never write to master, and never tag a stale or unprepared release.
NEW_TAG=$(python3 -m scripts.prepare_release verify --base HEAD^ --title "$COMMIT_MSG")
VERSION=${NEW_TAG#v}
echo "Next release: ${NEW_TAG}"
if [ "${1:-}" = "--check" ]; then
  echo "Curated notes verified for ${NEW_TAG}; no refs changed."
  exit 0
fi

git config user.name "github-actions[bot]"
git config user.email "github-actions[bot]@users.noreply.github.com"

if git rev-parse -q --verify "refs/tags/${NEW_TAG}" >/dev/null; then
  TAG_COMMIT=$(git rev-list -n 1 "$NEW_TAG")
  if [ "$TAG_COMMIT" != "$(git rev-parse HEAD)" ]; then
    echo "Tag ${NEW_TAG} already exists on ${TAG_COMMIT}, refusing to retag a different commit." >&2
    exit 1
  fi
  echo "Tag ${NEW_TAG} already exists on this commit; skipping tag creation."
  RERUN=true
else
  git tag "$NEW_TAG"
  git push origin "refs/tags/${NEW_TAG}"
  RERUN=false
fi

{
  echo "new_tag=${NEW_TAG}"
  echo "version=${VERSION}"
  echo "rerun=${RERUN}"
} >> "$GITHUB_OUTPUT"

{
  echo "## Release Tag"
  echo ""
  echo "- Commit message: ${COMMIT_MSG}"
  echo "- Computed tag: ${NEW_TAG}"
  echo "- Rerun: $( [ "$RERUN" = "true" ] && echo yes || echo no )"
} >> "$GITHUB_STEP_SUMMARY"
