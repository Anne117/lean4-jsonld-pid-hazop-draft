"""Tests for the HAZOP drafting pipeline (no network)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
PID = ROOT / "examples/plant-a/pid.csv"
HAZOP = ROOT / "examples/plant-a/hazop.csv"


def run(script, *args, check=True):
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, check=check)


def test_parse_rows_tolerates_prose():
    sys.path.insert(0, str(SCRIPTS))
    from draft_hazop import parse_rows
    text = 'Вот результат:\n[{"guide_word":"NO FLOW","cause":"pump stop",' \
           '"consequence":"no feed","safeguard":"standby"}]\nГотово.'
    rows = parse_rows(text)
    assert len(rows) == 1
    assert rows[0]["guide_word"] == "NO FLOW"


def test_parse_rows_drops_incomplete():
    sys.path.insert(0, str(SCRIPTS))
    from draft_hazop import parse_rows
    text = '[{"guide_word":"NO FLOW","cause":"x","consequence":"","safeguard":"y"}]'
    assert parse_rows(text) == []


def test_dry_run_prints_prompts(tmp_path):
    res = run("draft_hazop.py", "--pid", PID, "-o", tmp_path / "x.csv", "--dry-run")
    assert "P-101" in res.stdout
    assert "JSON" in res.stdout
    assert not (tmp_path / "x.csv").exists()


def test_example_coverage(tmp_path):
    assert HAZOP.exists(), "run draft_hazop.py to produce the example first"
    out = tmp_path / "plant.jsonld"
    run("hazop_to_jsonld.py", "--pid", PID, "--hazop", HAZOP, "-o", out)
    res = run("validate_hazop.py", out)
    assert "OK" in res.stdout


def test_gen_lean_counts(tmp_path):
    out = tmp_path / "plant.jsonld"
    run("hazop_to_jsonld.py", "--pid", PID, "--hazop", HAZOP, "-o", out)
    lean = tmp_path / "PlantData.lean"
    run("gen_lean.py", out, "-o", lean)
    text = lean.read_text(encoding="utf-8")
    assert "import HazopInvariants" in text
    assert "example : check model = true := by decide" in text
