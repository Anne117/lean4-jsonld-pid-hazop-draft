---
name: hazop-draft
description: "Draft HAZOP rows from P&ID with an LLM and check them."
version: 0.1.0
author: Anne (Anne117), Hermes Agent
license: MIT
platforms: [linux, macos]
metadata:
  hermes:
    editorial_name: HAZOP Draft
    editorial_description: Generate a first-pass HAZOP worksheet from a P&ID, then validate coverage and certify it in Lean 4.
    tags: [hazop, pid, llm, lean4, json-ld, safety]
    related_skills: [pid-hazop-proof, lean4-jsonld-pid]
    requires_tools: [terminal, read_file, write_file, patch]
    requires_toolsets: [terminal, files]
---

# HAZOP Draft Skill

Generate a first-pass HAZOP worksheet from a P&ID with an LLM, then check that every
node is covered and every row is complete. The output is a CSV for the HAZOP team to
edit, not a finished analysis.

The point is to remove the blank page: the team starts from a draft with causes,
consequences and safeguards, corrects it, and only then signs off.

## When to Use

- A HAZOP session is coming and the worksheet is empty.
- A plant has a P&ID but no deviation list, and a first pass is needed for review.
- Coverage must be checked before the expert meeting.
- Don't use for: final risk ranking, SIL/LOA assignment, or a substitute for the
  HAZOP team. The draft is input, not output.

## Prerequisites

- `OLLAMA_API_KEY` in the environment (the script calls the Ollama API).
- `python3` ≥ 3.9, stdlib only.
- Lean 4 via `elan` only for the certificate step.

## How to Run

```bash
export OLLAMA_API_KEY=...

python3 scripts/draft_hazop.py --pid examples/plant-a/pid.csv \
  -o out/hazop.csv --rows 2

python3 scripts/hazop_to_jsonld.py --pid examples/plant-a/pid.csv \
  --hazop out/hazop.csv -o out/plant.jsonld --pretty
python3 scripts/validate_hazop.py out/plant.jsonld
python3 scripts/gen_lean.py out/plant.jsonld -o lean/PlantData.lean

cd lean && lake build
```

`--dry-run` prints the prompts without calling the model.

## Procedure

1. **Prepare the P&ID CSV** (`tag,kind,src,dst`). Completion: parses, kinds known.
2. **Draft.** `draft_hazop.py` asks the model for `--rows` deviations per node, with
   guide word, cause, consequence and safeguard. Completion: CSV has rows for every
   node; the script reports row counts per tag.
3. **Merge and validate.** `hazop_to_jsonld.py` + `validate_hazop.py`. Completion:
   `covered N/N`, `violations 0`, exit 0.
4. **Generate Lean.** `gen_lean.py`. Completion: counts match the JSON-LD.
5. **Prove.** `cd lean && lake build`. Completion: `#eval check model` prints `true`.
6. **Human review.** The team edits wording, adds missed deviations and removes
   implausible ones; re-run steps 3–5 so the certificate matches the final sheet.

## Invariants

| Check | Meaning |
|---|---|
| `covered` | every P&ID node has at least one deviation |
| `complete` | every row has cause, consequence and safeguard |
| `noOrphans` | no row references an unknown node |
| `unique` | no duplicate `(node, guide_word, cause)` |

## Pitfalls

- **LLM output is a draft.** Causes may be generic or wrong; a process engineer must
  review every row. The checker proves structure, not engineering judgement.
- **Reasoning models can spend the token budget before the JSON.** The script uses
  `format: json`, a 2500-token cap and one retry; if a node still returns nothing,
  the CSV will miss it and validation will fail loudly.
- **Guide words are free text.** Normalise case upstream if the team uses a fixed list.
- **Never report "proved" without `lake build`.** CI proves the committed model; local
  runs without Lean stop after validation.

## Verification

- `draft_hazop.py --dry-run` prints one prompt per node and writes no CSV.
- `validate_hazop.py` exits 0 on `examples/plant-a` (8 rows, 4/4 coverage).
- `lake build` prints `true`; a tampered model fails with `decide proved ... is false`.
- `pytest tests/` passes.
