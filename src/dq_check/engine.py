"""Lecture de la configuration et exécution des contrôles."""

from __future__ import annotations

import csv
import tomllib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .rules import RULES, CheckResult, Failure

COLUMN_OPTIONS = {"severity", "references"}


class ConfigError(ValueError):
    pass


@dataclass
class Dataset:
    name: str
    header: list[str]
    rows: list[dict[str, str]]

    def column(self, col: str) -> list[tuple[int, str]]:
        return [(i + 2, r.get(col) or "") for i, r in enumerate(self.rows)]


def load_config(path: Path) -> dict:
    with open(path, "rb") as f:
        cfg = tomllib.load(f)
    if not cfg.get("datasets"):
        raise ConfigError("aucune section [datasets.*] dans la configuration")
    for ds_name, ds in cfg["datasets"].items():
        if "path" not in ds:
            raise ConfigError(f"datasets.{ds_name} : 'path' obligatoire")
        for col, opts in ds.get("columns", {}).items():
            unknown = set(opts) - set(RULES) - COLUMN_OPTIONS
            if unknown:
                raise ConfigError(f"datasets.{ds_name}.columns.{col} : règles inconnues {sorted(unknown)}")
            if opts.get("severity", "error") not in ("error", "warning"):
                raise ConfigError(f"datasets.{ds_name}.columns.{col} : severity = error ou warning")
    return cfg


def read_csv(path: Path, delimiter: str) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, encoding="utf-8-sig", newline="") as f:  # -sig : tolère le BOM des exports Excel
        reader = csv.DictReader(f, delimiter=delimiter)
        rows = list(reader)
        return list(reader.fieldnames or []), rows


def run_checks(cfg: dict, base_dir: Path) -> list[CheckResult]:
    datasets: dict[str, Dataset] = {}
    for name, ds in cfg["datasets"].items():
        header, rows = read_csv(base_dir / ds["path"], ds.get("delimiter", ","))
        datasets[name] = Dataset(name, header, rows)

    results: list[CheckResult] = []
    for name, ds_cfg in cfg["datasets"].items():
        ds = datasets[name]
        n = len(ds.rows)

        if "min_rows" in ds_cfg:
            fails = [] if n >= ds_cfg["min_rows"] else [
                Failure(0, str(n), f"{n} lignes, minimum attendu {ds_cfg['min_rows']}")]
            results.append(CheckResult(name, "*", "min_rows", "error", 1, fails))

        for cols in ds_cfg.get("unique_together", []):
            seen: Counter = Counter(tuple(r.get(c, "") for c in cols) for r in ds.rows)
            fails = [Failure(i + 2, " | ".join(k), f"combinaison présente {seen[k]} fois")
                     for i, r in enumerate(ds.rows)
                     if seen[k := tuple(r.get(c, "") for c in cols)] > 1]
            results.append(CheckResult(name, "+".join(cols), "unique_together", "error", n, fails))

        for col, opts in ds_cfg.get("columns", {}).items():
            severity = opts.get("severity", "error")
            if col not in ds.header:
                results.append(CheckResult(name, col, "column_exists", "error", 1,
                                           [Failure(1, "", "colonne absente du fichier")]))
                continue
            values = ds.column(col)
            for rule, arg in opts.items():
                if rule in COLUMN_OPTIONS or arg is False:
                    continue
                results.append(CheckResult(name, col, rule, severity, n, RULES[rule](values, arg)))

            if "references" in opts:
                ref_ds, _, ref_col = opts["references"].partition(".")
                if ref_ds not in datasets or ref_col not in datasets[ref_ds].header:
                    raise ConfigError(f"{name}.{col} : référence introuvable {opts['references']}")
                keys = {v for _, v in datasets[ref_ds].column(ref_col)}
                fails = [Failure(i, v, f"absent de {opts['references']}")
                         for i, v in values if v.strip() and v not in keys]
                results.append(CheckResult(name, col, "references", severity, n, fails))
    return results
