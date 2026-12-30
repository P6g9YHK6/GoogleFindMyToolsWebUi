#!/usr/bin/env python3
"""Reads a diff on stdin and prints every dependency whose major version goes
up, one per line. Dependabot's pull requests are merged without a look only
when this prints nothing.

    gh pr diff 51 | scripts/major-bumps.py
"""

import re
import sys

VERSION = r"v?(\d+)(?:\.\d+)*"
# The ways a version is written in the files Dependabot edits
PATTERNS = [
    re.compile(r"uses:\s*(?P<name>[\w./-]+)@[0-9a-f]{40}\s*#\s*" + VERSION),  # a pinned action
    re.compile(r"uses:\s*(?P<name>[\w./-]+)@" + VERSION),
    re.compile(r"^\s*FROM\s+(?P<name>[\w./-]+):" + VERSION),
    re.compile(r'^\s*"(?P<name>[\w@./-]+)":\s*"[~^>=]*' + VERSION),  # package.json
    re.compile(r"^(?P<name>[\w.-]+)(?:\[[\w,-]+\])?\s*(?:==|>=|~=)\s*" + VERSION),  # requirements
]
# Generated from the files above, with indirect dependencies nobody chose
SKIPPED = ("requirements.lock", "package-lock.json")


def major_bumps(diff: str) -> list[str]:
    before: dict[tuple[str, str], int] = {}
    after: dict[tuple[str, str], int] = {}
    path = ""
    for line in diff.splitlines():
        if line.startswith(("--- ", "+++ ")):
            path = line[4:].split("/", 1)[-1]
            continue
        if not line.startswith(("-", "+")) or path.endswith(SKIPPED):
            continue
        for pattern in PATTERNS:
            if m := pattern.search(line[1:]):
                (before if line[0] == "-" else after)[path, m["name"]] = int(m[2])
                break
    # A version that can't be compared is for a person to look at too
    return sorted({
        f"{name} {before.get((path, name), '?')} -> {new}"
        for (path, name), new in after.items() if new != before.get((path, name))
    })


if __name__ == "__main__":
    print("\n".join(major_bumps(sys.stdin.read())), end="")
