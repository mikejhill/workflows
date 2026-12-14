"""Check that every remote `uses:` is pinned to a full commit SHA with a vX.Y.Z comment.

Callers run these pins with their release credential. References are read with a
YAML parser, so flow mappings and quoted keys are covered; the version comment is
then required on the line that holds the reference. Docker references are refused.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOTS = [Path(".github/workflows"), Path("examples")]
PINNED = re.compile(r"^[A-Za-z0-9_.-]+/[^@\s]+@[0-9a-f]{40}$")
# The caller skeleton's placeholder is the only allowed unpinned reference.
PLACEHOLDER = (
    Path("examples/release.yml"),
    "mikejhill/workflows/.github/workflows/release-please.yml@<sha>",
)


def references(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "uses" and isinstance(value, str):
                yield value
            else:
                yield from references(value)
    elif isinstance(node, list):
        for item in node:
            yield from references(item)


def main() -> int:
    errors = []
    files = sorted(
        p for root in ROOTS for p in root.rglob("*") if p.suffix in {".yml", ".yaml"}
    )
    for path in files:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for ref in references(yaml.safe_load(text)):
            if ref.startswith("./") or (path, ref) == PLACEHOLDER:
                continue
            comment = re.compile(
                re.escape(ref) + r"""["']?\s*[}\]]?\s*,?\s*#\s+v\d+\.\d+\.\d+\s*$"""
            )
            where = [i for i, line in enumerate(lines, 1) if ref in line]
            line = where[0] if where else 1
            if not PINNED.match(ref):
                errors.append(
                    f"::error file={path},line={line}::not pinned to owner/repo@<40-hex SHA>: {ref}"
                )
            elif bad := [i for i in where if not comment.search(lines[i - 1])] or (
                [] if where else [1]
            ):
                line = bad[0]
                errors.append(
                    f"::error file={path},line={line}::missing '# vX.Y.Z' comment on the reference: {ref}"
                )
    errors = list(dict.fromkeys(errors))
    print("\n".join(errors) or f"{len(files)} files: every remote reference is pinned")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
