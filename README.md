# HAZOP Draft

Generate a first-pass HAZOP worksheet from a P&ID, validate coverage, and certify it in Lean 4.

```
P&ID CSV  →  LLM draft (CSV)  →  JSON-LD + coverage checks  →  Lean 4 proof
```

## Why

A HAZOP session starts with an empty worksheet and a drawing. Someone spends days
turning one into the other. This tool produces the first pass — guide word, cause,
consequence, safeguard for every node — and proves that no node was skipped and no
row is incomplete. The team edits a draft instead of starting from zero.

It certifies **structure**, not engineering judgement. Every row still needs a
process engineer's review.

## Quickstart

```bash
git clone https://github.com/Anne117/lean4-jsonld-pid-hazop-draft
cd lean4-jsonld-pid-hazop-draft
export OLLAMA_API_KEY=...

python3 scripts/draft_hazop.py --pid examples/plant-a/pid.csv \
  -o out/hazop.csv --rows 2

python3 scripts/hazop_to_jsonld.py --pid examples/plant-a/pid.csv \
  --hazop out/hazop.csv -o out/plant.jsonld --pretty
python3 scripts/validate_hazop.py out/plant.jsonld
python3 scripts/gen_lean.py out/plant.jsonld -o lean/PlantData.lean

export PATH="$HOME/.elan/bin:$PATH"
cd lean && lake build
```

No API key? `--dry-run` prints the prompts without calling the model.

## What the model is asked

For each node: type, neighbours, and `--rows` deviations across different guide
words, each with a concrete safeguard. Output is forced to JSON
(`format: json`), capped at 2500 tokens, with one retry if the array is missing.

Example row:

| node | guide_word | cause | consequence | safeguard |
|---|---|---|---|---|
| P-101 | NO FLOW | pump stopped | no feed to reactor | standby pump + low-flow alarm |

## Invariants

| Check | Python | Lean |
|---|---|---|
| every node covered | ✓ | ✓ |
| cause/consequence/safeguard non-empty | ✓ | ✓ |
| no orphan rows | ✓ | — |
| no duplicate row | ✓ | — |

## Tests

```bash
python3 -m pytest tests -q
```

Covers JSON extraction from prose, dropping incomplete rows, dry-run behaviour,
example coverage, and Lean code generation.

## Limitations

- Draft quality depends on the model and the P&ID context; causes can be generic.
- Reasoning models may need the retry path; watch the per-tag row counts.
- Structural certificate only: no risk ranking, no SIL/LOA, no HAZOP team replacement.
- `decide` over large plants needs `set_option maxRecDepth` (emitted by the generator).

## Кратко по-русски

Генерирует черновик HAZOP по схеме: LLM предлагает отклонения по узлам, затем проверяется покрытие и собирается Lean-сертификат.

## License

MIT © 2026 Anne (Anne117)
