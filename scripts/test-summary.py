#!/usr/bin/env python3
"""Turns the pytest and coverage results into Markdown for a CI job summary.

    scripts/test-summary.py [junit xml] [coverage xml] >> "$GITHUB_STEP_SUMMARY"

Missing inputs are reported as such rather than failing, so it can run after
a broken build too.
"""

import collections
import os
import sys
import xml.etree.ElementTree as ET

junit = sys.argv[1] if len(sys.argv) > 1 else "reports/junit.xml"
coverage = sys.argv[2] if len(sys.argv) > 2 else "reports/coverage.xml"
title = os.environ.get("SUMMARY_TITLE", "Tests")

print(f"### {title}\n")
if not os.path.exists(junit):
    print(f"No results in `{junit}`, the tests did not run.\n")
else:
    root = ET.parse(junit).getroot()
    totals = collections.Counter()
    by_file = collections.defaultdict(collections.Counter)
    failures = []
    for case in root.iter("testcase"):
        # A module that fails to import has no class name, only its dotted path as the name
        module = (case.get("classname") or case.get("name") or "").split(".")
        name = module[1] if len(module) > 1 and module[0] == "tests" else ".".join(module)
        problem = case.find("failure")
        if problem is None:
            problem = case.find("error")
        state = "failed" if problem is not None else "skipped" if case.find("skipped") is not None else "passed"
        totals[state] += 1
        totals["time"] += float(case.get("time") or 0)
        by_file[name][state] += 1
        if problem is not None:
            message = (problem.get("message") or "").splitlines()[:1]
            test = case.get("name") if case.get("classname") else "import"
            failures.append(f"{name}::{test}: {message[0] if message else 'failed'}")
    count = totals["passed"] + totals["failed"] + totals["skipped"]
    mark = "❌" if totals["failed"] else "✅"
    print(f"{mark} {count} tests: {totals['passed']} passed, {totals['failed']} failed, "
          f"{totals['skipped']} skipped, {totals['time']:.1f}s\n")
    failing = [name for name, c in by_file.items() if c["failed"]]
    if failing:
        print("| File | Passed | Failed | Skipped |")
        print("| --- | ---: | ---: | ---: |")
        for name in sorted(failing):
            c = by_file[name]
            print(f"| {name} | {c['passed']} | {c['failed']} | {c['skipped']} |")
        print("\n**Failures**\n")
        for line in failures:
            print(f"- `{line}`")
        print()

print("### Coverage of webui/\n")
if not os.path.exists(coverage):
    print(f"No report at `{coverage}`, coverage did not run.\n")
else:
    root = ET.parse(coverage).getroot()
    print(f"{float(root.get('line-rate', 0)) * 100:.1f}% of lines (the floor is 80%)\n")
    files = []
    for cls in root.iter("class"):
        lines = cls.find("lines")
        n = len(lines) if lines is not None else 0
        if n >= 20:
            files.append((float(cls.get("line-rate", 0)), n, cls.get("filename")))
    if files:
        print("Least covered files (20 lines or more):\n")
        print("| File | Lines | Covered |")
        print("| --- | ---: | ---: |")
        for rate, n, name in sorted(files)[:10]:
            print(f"| {name} | {n} | {rate * 100:.0f}% |")
        print()
