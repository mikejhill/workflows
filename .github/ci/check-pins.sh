#!/usr/bin/env bash
# Every action and remote workflow in this repository is pinned to a full commit
# SHA with its version as a comment, because callers inherit these pins.
set -euo pipefail
status=0
while IFS= read -r line; do
  file=${line%%:*}; rest=${line#*:}; lineno=${rest%%:*}; text=${rest#*:}
  ref=$(sed -E 's/^[[:space:]-]*uses:[[:space:]]*//' <<< "$text")
  case "$ref" in
    ./*|docker://*) continue ;;
  esac
  if ! [[ "$ref" =~ ^[^@[:space:]]+@[0-9a-f]{40}[[:space:]]+#[[:space:]]+v[0-9]+(\.[0-9]+)*$ ]]; then
    echo "::error file=$file,line=$lineno::not SHA-pinned with a version comment: $ref"
    status=1
  fi
done < <(grep -nE '^[[:space:]-]*uses:' -r .github/workflows --include='*.yml' -H)
exit $status
