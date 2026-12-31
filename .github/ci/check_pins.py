"""Check that every remote `uses:` is pinned to a full commit SHA with a vX.Y.Z comment.

Callers run these pins with their release credential. References are found in
the composed YAML node tree, which keeps every key (no YAML 1.1 boolean folding
of keys such as `on` or `yes`) and the source line of each `uses:` value; the
version comment is required on that line. Docker references are refused.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOTS = [Path(".github/workflows"), Path("examples")]
PINNED = re.compile(r"^[A-Za-z0-9_.-]+/[^@\s]+@[0-9a-f]{40}$")
COMMENT = re.compile(r"#\s+v\d+\.\d+\.\d+\s*$")
# The caller skeletons' placeholders are the only allowed unpinned references.
PLACEHOLDERS = {
    (
        Path("examples/release.yml"),
        "mikejhill/workflows/.github/workflows/release-please.yml@<sha>",
    ),
    (
        Path("examples/release.yml"),
        "mikejhill/workflows/.github/workflows/require-ci.yml@<sha>",
    ),
    (
        Path("examples/security.yml"),
        "mikejhill/workflows/.github/workflows/security.yml@<sha>",
    ),
}


def uses_nodes(node):
    if isinstance(node, yaml.MappingNode):
        for key, value in node.value:
            if (
                isinstance(key, yaml.ScalarNode)
                and key.value == "uses"
                and isinstance(value, yaml.ScalarNode)
            ):
                yield value
            else:
                yield from uses_nodes(value)
    elif isinstance(node, yaml.SequenceNode):
        for item in node.value:
            yield from uses_nodes(item)


def main() -> int:
    errors = []
    files = sorted(
        p for root in ROOTS for p in root.rglob("*") if p.suffix in {".yml", ".yaml"}
    )
    for path in files:
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines()
        for node in uses_nodes(yaml.compose(text)):
            ref, line = node.value, node.start_mark.line + 1
            if ref.startswith("./") or (path, ref) in PLACEHOLDERS:
                continue
            if not PINNED.match(ref):
                errors.append(
                    f"::error file={path},line={line}::not pinned to owner/repo@<40-hex SHA>: {ref}"
                )
            elif node.end_mark.line != node.start_mark.line or not COMMENT.search(
                lines[node.end_mark.line]
            ):
                errors.append(
                    f"::error file={path},line={line}::missing '# vX.Y.Z' comment after the reference: {ref}"
                )
    print("\n".join(errors) or f"{len(files)} files: every remote reference is pinned")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
