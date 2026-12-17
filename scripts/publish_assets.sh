#!/usr/bin/env bash
# Run after rendering succeeds. Only the generated branch receives commits.
set -euo pipefail
: "${TOKEN_OUTPUT:?Set TOKEN_OUTPUT to the rendered image directory}"
: "${TOKEN_PUBLISH:?Set TOKEN_PUBLISH to a fresh temporary worktree path}"

# Publishes every rendered SVG: the token grass job and the profile cards job share this.
compgen -G "$TOKEN_OUTPUT/*.svg" >/dev/null
git fetch origin token-assets
git worktree add --detach "$TOKEN_PUBLISH" origin/token-assets
trap 'git worktree remove --force "$TOKEN_PUBLISH"' EXIT
mkdir -p "$TOKEN_PUBLISH/assets"
cp "$TOKEN_OUTPUT"/*.svg "$TOKEN_PUBLISH/assets/"
git -C "$TOKEN_PUBLISH" add -- assets
if git -C "$TOKEN_PUBLISH" diff --cached --quiet; then
  echo "Images are already current."
  exit 0
fi
git -C "$TOKEN_PUBLISH" -c user.name='github-actions[bot]' \
  -c user.email='41898282+github-actions[bot]@users.noreply.github.com' \
  commit -m "chore: refresh ${PUBLISH_LABEL:-token activity}"
git -C "$TOKEN_PUBLISH" push origin HEAD:refs/heads/token-assets
