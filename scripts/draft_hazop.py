#!/usr/bin/env python3
"""Draft a HAZOP worksheet from a P&ID using an LLM, then check it.

For every node the script asks the model for short deviation rows (guide word,
cause, consequence, safeguard), merges the answers and writes a CSV that
`validate_hazop.py` can check.

Requires OLLAMA_API_KEY in the environment. Use --dry-run to print prompts only.

Usage:
  draft_hazop.py --pid pid.csv -o hazop.csv [--rows 2] [--dry-run]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

API = "https://ollama.com/v1/chat/completions"
KINDS = {"sensor", "controller", "valve", "pump", "pipe", "other"}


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
            if tag:
                if kind not in KINDS:
                    raise ValueError(f"pid.csv line {line}: bad kind {kind!r}")
                nodes[tag] = kind
            src, dst = norm(row["src"]), norm(row["dst"])
            if src or dst:
                if not (src and dst):
                    raise ValueError(f"pid.csv line {line}: edge needs src and dst")
                edges.append((src, dst))
    return nodes, edges


def prompt_for(tag: str, kind: str, neighbours: list[tuple[str, str]], rows: int) -> str:
    nb = ", ".join(f"{t} ({k})" for t, k in neighbours) or "нет связей"
    return f"""Ты — инженер по безопасности процессов. Составь черновик строк HAZOP
для узла {tag} (тип: {kind}) в схеме P&ID. Связи узла: {nb}.

Дай ровно {rows} отклонения по разным гайдвордам (например: NO FLOW, HIGH PRESSURE,
LOW LEVEL, HIGH TEMPERATURE, LEAK). Для каждого заполни:
guide_word, cause, consequence, safeguard.

Требования: кратко, по делу, без вступлений; safeguard — конкретная мера
(сигнализация, блокировка, резерв, обход). Ответ — строго JSON-массив объектов
с ключами guide_word, cause, consequence, safeguard."""


def call_model(prompt: str, model: str, timeout: int = 120) -> str:
    key = os.environ.get("OLLAMA_API_KEY")
    if not key:
        raise RuntimeError("OLLAMA_API_KEY is not set")
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.2,
        "max_tokens": 2500,
        "format": "json",
    }).encode()
    req = urllib.request.Request(API, data=body, headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode())
    msg = data["choices"][0]["message"]
    return msg.get("content") or msg.get("reasoning") or ""


def parse_rows(text: str) -> list[dict[str, str]]:
    """Extract a JSON array from the model output; tolerate prose around it."""
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1 or end <= start:
        return []
    try:
        raw = json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return []
    out = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict):
            continue
        row = {k: norm(str(item.get(k, ""))) for k in
               ("guide_word", "cause", "consequence", "safeguard")}
        if row["guide_word"] and row["cause"] and row["consequence"] and row["safeguard"]:
            out.append(row)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pid", required=True, type=Path)
    ap.add_argument("-o", "--output", type=Path, default=Path("hazop.csv"))
    ap.add_argument("--model", default="glm-5.3-flash")
    ap.add_argument("--rows", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    try:
        nodes, edges = read_pid(args.pid)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    nb: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for s, d in edges:
        nb[s].append((d, nodes.get(d, "?")))
        nb[d].append((s, nodes.get(s, "?")))

    rows: list[dict[str, str]] = []
    for tag, kind in nodes.items():
        prompt = prompt_for(tag, kind, nb[tag], args.rows)
        if args.dry_run:
            print(f"===== {tag} =====\n{prompt}\n")
            continue
        try:
            raw = call_model(prompt, args.model)
        except Exception as exc:  # network, auth, timeout
            print(f"error: {tag}: {exc}", file=sys.stderr)
            return 3
        parsed = parse_rows(raw)
        if not parsed:
            # reasoning models sometimes spend the budget before the JSON; one retry
            raw = call_model(prompt + "\nВерни только JSON-массив, без пояснений.",
                             args.model)
            parsed = parse_rows(raw)
        for row in parsed:
            row = {"node": tag, **row}
            if row not in rows:
                rows.append(row)
        print(f"{tag}: {len(parsed)} rows")

    if args.dry_run:
        return 0
    if not rows:
        print("error: model returned no usable rows", file=sys.stderr)
        return 4

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["node", "guide_word", "cause",
                                                "consequence", "safeguard"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"wrote {args.output}: {len(rows)} rows for {len(nodes)} nodes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
