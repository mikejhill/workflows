#!/usr/bin/env bash
# Every action and remote workflow in this repository is pinned to a full commit
# SHA with its exact version as a comment, because callers inherit these pins.
# Docker references are not allowed.
set -euo pipefail
status=0
while IFS= read -r line; do
  file=${line%%:*}; rest=${line#*:}; lineno=${rest%%:*}; text=${rest#*:}
  ref=$(sed -E 's/^[[:space:]-]*uses:[[:space:]]*//' <<< "$text")
  case "$ref" in
    ./*) continue ;;
  esac
  if ! [[ "$ref" =~ ^[A-Za-z0-9_.-]+/[^@[:space:]]+@[0-9a-f]{40}[[:space:]]+#[[:space:]]+v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "::error file=$file,line=$lineno::not pinned as owner/repo@<40-hex SHA> # vX.Y.Z: $ref"
    status=1
  fi
done < <(grep -nHE '^[[:space:]-]*uses:' -r .github/workflows examples --include='*.yml' --include='*.yaml' \
  | grep -vE 'uses:[[:space:]]+mikejhill/workflows/\.github/workflows/[^@]+@<sha>')
exit $status
