#!/usr/bin/env python3
"""Validate HAZOP coverage of a merged P&ID/HAZOP JSON-LD model.

Exit codes: 0 = all invariants hold, 1 = violations, 2 = unreadable input.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def tag_of(iri: str) -> str:
    return iri.rsplit(":", 1)[-1]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("jsonld", type=Path)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    try:
        doc = json.loads(args.jsonld.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    graph = doc.get("@graph", [])
    nodes = [i for i in graph if i.get("@type", "").startswith("pid:")
             and i.get("@type") != "pid:Connection"]
    deviations = [i for i in graph if i.get("@type") == "hazop:Deviation"]

    node_tags = [n.get("tag") or tag_of(n.get("@id", "")) for n in nodes]
    problems: list[str] = []

    covered = {tag_of(d.get("node", {}).get("@id", "")) for d in deviations}
    for tag in node_tags:
        if tag not in covered:
            problems.append(f"uncovered node: {tag}")

    for tag in covered:
        if tag not in node_tags:
            problems.append(f"orphan deviation: node {tag} not in P&ID")

    seen: set[tuple[str, str, str]] = set()
    for d in deviations:
        tag = tag_of(d.get("node", {}).get("@id", ""))
        guide = d.get("guideWord", "")
        cause = d.get("cause", "")
        consequence = d.get("consequence", "")
        safeguard = d.get("safeguard", "")
        for field, value in (("cause", cause), ("consequence", consequence),
                             ("safeguard", safeguard)):
            if not value.strip():
                problems.append(f"incomplete deviation: {tag} / {guide or '?'} has empty {field}")
        key = (tag, guide, cause)
        if key in seen:
            problems.append(f"duplicate deviation: {tag} / {guide} / {cause}")
        seen.add(key)

    report = {
        "nodes": len(nodes),
        "deviations": len(deviations),
        "covered": len(covered & set(node_tags)),
        "violations": problems,
        "ok": not problems,
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"nodes: {report['nodes']}  deviations: {report['deviations']}  "
              f"covered: {report['covered']}/{report['nodes']}")
        if problems:
            for p in problems:
                print(f"  FAIL {p}")
        else:
            print("  OK coverage and completeness hold")
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
