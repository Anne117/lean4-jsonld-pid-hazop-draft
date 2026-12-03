#!/usr/bin/env python3
"""Merge a P&ID CSV and a HAZOP worksheet into one JSON-LD model.

Usage:
  hazop_to_jsonld.py --pid pid.csv --hazop hazop.csv -o out/plant.jsonld
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

KINDS = {"sensor", "controller", "valve", "pump", "pipe", "other"}
TYPE_IRI = {
    "sensor": "pid:Instrument",
    "controller": "pid:Controller",
    "valve": "pid:Valve",
    "pump": "pid:Pump",
    "pipe": "pid:Pipe",
    "other": "pid:Equipment",
}
CONTEXT = {
    "@version": 1.1,
    "pid": "https://example.org/pid#",
    "hazop": "https://example.org/hazop#",
    "tag": "pid:tag",
    "kind": "pid:kind",
    "node": {"@id": "hazop:node", "@type": "@id"},
    "guideWord": "hazop:guideWord",
    "cause": "hazop:cause",
    "consequence": "hazop:consequence",
    "safeguard": "hazop:safeguard",
    "from": {"@id": "pid:from", "@type": "@id"},
    "to": {"@id": "pid:to", "@type": "@id"},
}


def norm(v: str) -> str:
    return " ".join((v or "").split())


def read_pid(path: Path) -> tuple[dict[str, str], list[tuple[str, str]]]:
    nodes: dict[str, str] = {}
    edges: list[tuple[str, str]] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        need = {"tag", "kind", "src", "dst"}
        missing = need - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"pid.csv missing columns: {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, 2):
            tag, kind = norm(row["tag"]), norm(row["kind"]).lower()
            src, dst = norm(row["src"]), norm(row["dst"])
            if tag:
                if kind not in KINDS:
                    raise ValueError(f"pid.csv line {line}: bad kind {kind!r}")
                nodes[tag] = kind
            if src or dst:
                if not (src and dst):
                    raise ValueError(f"pid.csv line {line}: edge needs src and dst")
                edges.append((src, dst))
    return nodes, edges


def read_hazop(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        need = {"node", "guide_word", "cause", "consequence", "safeguard"}
        missing = need - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"hazop.csv missing columns: {', '.join(sorted(missing))}")
        for line, row in enumerate(reader, 2):
            item = {k: norm(row.get(k, "")) for k in need}
            if not any(item.values()):
                continue
            if not item["node"]:
                raise ValueError(f"hazop.csv line {line}: empty node")
            item["line"] = line
            rows.append(item)
    return rows


def build(nodes: dict[str, str], edges: list[tuple[str, str]], devs: list[dict]) -> dict:
    graph: list[dict] = []
    for tag, kind in nodes.items():
        graph.append({
            "@id": f"urn:pid:node:{tag}",
            "@type": TYPE_IRI[kind],
            "tag": tag,
            "kind": kind,
        })
    for i, (src, dst) in enumerate(edges, 1):
        graph.append({
            "@id": f"urn:pid:edge:{i}",
            "@type": "pid:Connection",
            "from": {"@id": f"urn:pid:node:{src}"},
            "to": {"@id": f"urn:pid:node:{dst}"},
        })
    for i, d in enumerate(devs, 1):
        graph.append({
            "@id": f"urn:hazop:dev:{i}",
            "@type": "hazop:Deviation",
            "node": {"@id": f"urn:pid:node:{d['node']}"},
            "guideWord": d["guide_word"],
            "cause": d["cause"],
            "consequence": d["consequence"],
            "safeguard": d["safeguard"],
        })
    covered = {d["node"] for d in devs}
    return {
        "@context": CONTEXT,
        "@graph": graph,
        "meta": {
            "nodes": len(nodes),
            "edges": len(edges),
            "deviations": len(devs),
            "coverage": {
                "covered": len(covered & set(nodes)),
                "total": len(nodes),
            },
        },
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", required=True, type=Path)
    ap.add_argument("--hazop", required=True, type=Path)
    ap.add_argument("-o", "--output", type=Path, default=Path("plant.jsonld"))
    ap.add_argument("--pretty", action="store_true")
    args = ap.parse_args(argv)

    try:
        nodes, edges = read_pid(args.pid)
        devs = read_hazop(args.hazop)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    doc = build(nodes, edges, devs)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(doc, ensure_ascii=False, indent=2 if args.pretty else None),
        encoding="utf-8",
    )
    print(f"wrote {args.output}: {len(nodes)} nodes, {len(devs)} deviations, "
          f"coverage {doc['meta']['coverage']['covered']}/{len(nodes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
