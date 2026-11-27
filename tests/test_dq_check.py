import json
from pathlib import Path

import pytest

from dq_check import rules
from dq_check.cli import main
from dq_check.engine import ConfigError, load_config, run_checks

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def vals(*values: str) -> list[tuple[int, str]]:
    return [(i + 2, v) for i, v in enumerate(values)]


# --- règles unitaires ------------------------------------------------------------

def test_not_null():
    assert [f.row for f in rules.not_null(vals("a", "", "  "), True)] == [3, 4]


def test_unique_reports_every_occurrence():
    assert [f.row for f in rules.unique(vals("1", "2", "1"), True)] == [2, 4]


@pytest.mark.parametrize("kind,good,bad", [
    ("int", "42", "4.2"),
    ("float", "3,14", "abc"),
    ("date", "2024-02-29", "2023-02-29"),
    ("email", "a.b@example.fr", "a.b@example"),
])
def test_types(kind, good, bad):
    assert [f.value for f in rules.type_(vals(good, bad), kind)] == [bad]


def test_bounds_accept_french_decimals():
    assert [f.value for f in rules.min_(vals("-0,5", "0", "1,5"), 0)] == ["-0,5"]
    assert [f.value for f in rules.max_(vals("99,99", "100,01"), 100)] == ["100,01"]


def test_empty_values_are_left_to_not_null():
    # une valeur vide n'est pas "hors liste" : c'est la règle not_null qui la signale
    assert rules.allowed(vals(""), ["a"]) == []
    assert rules.type_(vals(""), "int") == []


def test_pattern_must_match_whole_value():
    assert [f.value for f in rules.pattern(vals("75011", "750110", "7501"), r"\d{5}")] == ["750110", "7501"]


# --- configuration ------------------------------------------------------------------

def write(tmp: Path, name: str, text: str) -> Path:
    p = tmp / name
    p.write_text(text, encoding="utf-8")
    return p


def test_unknown_rule_is_a_config_error(tmp_path):
    cfg = write(tmp_path, "c.toml", '[datasets.a]\npath = "a.csv"\n[datasets.a.columns.x]\nnot_nul = true\n')
    with pytest.raises(ConfigError, match="not_nul"):
        load_config(cfg)


def test_missing_column_is_reported(tmp_path):
    write(tmp_path, "a.csv", "id\n1\n")
    cfg = write(tmp_path, "c.toml", '[datasets.a]\npath = "a.csv"\n[datasets.a.columns.nom]\nnot_null = true\n')
    [res] = run_checks(load_config(cfg), tmp_path)
    assert res.rule == "column_exists" and not res.passed


def test_bom_from_excel_is_ignored(tmp_path):
    (tmp_path / "a.csv").write_bytes(b"\xef\xbb\xbfid\n1\n")
    cfg = write(tmp_path, "c.toml", '[datasets.a]\npath = "a.csv"\n[datasets.a.columns.id]\nnot_null = true\n')
    [res] = run_checks(load_config(cfg), tmp_path)
    assert res.rule == "not_null" and res.passed


# --- exemple complet et CLI -------------------------------------------------------

def test_example_finds_every_planted_issue():
    results = run_checks(load_config(EXAMPLES / "regles.toml"), EXAMPLES)
    failed = {(r.dataset, r.column, r.rule) for r in results if not r.passed}
    assert ("commandes", "client_id", "references") in failed     # client 9999 inconnu
    assert ("commandes", "montant", "max") in failed               # 12 500 €
    assert ("clients", "date_inscription", "not_future") in failed  # 2031
    assert ("clients", "segment", "allowed") in failed             # "vip"


def test_cli_exit_codes_and_outputs(tmp_path, capsys):
    html, js = tmp_path / "r.html", tmp_path / "r.json"
    assert main([str(EXAMPLES / "regles.toml"), "--html", str(html), "--json", str(js), "--quiet"]) == 1
    data = json.loads(js.read_text(encoding="utf-8"))
    assert data["summary"]["errors"] == 11 and data["summary"]["warnings"] == 2
    assert "<table>" in html.read_text(encoding="utf-8")

    write(tmp_path, "ok.csv", "id\n1\n2\n")
    cfg = write(tmp_path, "ok.toml", '[datasets.a]\npath = "ok.csv"\n[datasets.a.columns.id]\nunique = true\n')
    assert main([str(cfg), "--quiet"]) == 0
    assert main([str(tmp_path / "absent.toml")]) == 2


def test_warnings_alone_do_not_fail(tmp_path):
    write(tmp_path, "a.csv", "email\npas-un-email\n")
    cfg = write(tmp_path, "c.toml", '[datasets.a]\npath = "a.csv"\n'
                '[datasets.a.columns.email]\ntype = "email"\nseverity = "warning"\n')
    assert main([str(cfg), "--quiet"]) == 0
