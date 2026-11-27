"""Règles de qualité. Chaque règle reçoit une colonne et renvoie les lignes en échec."""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")


@dataclass
class Failure:
    row: int          # numéro de ligne dans le fichier (1 = en-tête)
    value: str
    reason: str


@dataclass
class CheckResult:
    dataset: str
    column: str
    rule: str
    severity: str     # "error" bloque (code de sortie 1), "warning" signale seulement
    checked: int
    failures: list[Failure] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.failures

    @property
    def failure_rate(self) -> float:
        return len(self.failures) / self.checked if self.checked else 0.0


Values = list[tuple[int, str]]  # (numéro de ligne, valeur brute)
RuleFn = Callable[[Values, object], list[Failure]]


def _non_empty(values: Values) -> Values:
    return [(i, v) for i, v in values if v.strip() != ""]


def not_null(values: Values, _: object) -> list[Failure]:
    return [Failure(i, v, "valeur vide") for i, v in values if v.strip() == ""]


def unique(values: Values, _: object) -> list[Failure]:
    counts = Counter(v for _, v in _non_empty(values))
    return [Failure(i, v, f"présente {counts[v]} fois") for i, v in _non_empty(values) if counts[v] > 1]


def _parse(kind: str, v: str):
    if kind == "int":
        return int(v)
    if kind == "float":
        return float(v.replace(",", "."))
    if kind == "date":
        return datetime.strptime(v, "%Y-%m-%d").date()
    if kind == "email":
        if not EMAIL_RE.match(v):
            raise ValueError
        return v
    raise ValueError(f"type inconnu : {kind}")


def type_(values: Values, kind: object) -> list[Failure]:
    out = []
    for i, v in _non_empty(values):
        try:
            _parse(str(kind), v.strip())
        except ValueError:
            out.append(Failure(i, v, f"n'est pas de type {kind}"))
    return out


def _numeric(v: str) -> float | None:
    try:
        return float(v.replace(",", "."))
    except ValueError:
        return None


def min_(values: Values, bound: object) -> list[Failure]:
    return [Failure(i, v, f"< {bound}") for i, v in _non_empty(values)
            if (x := _numeric(v)) is not None and x < float(bound)]


def max_(values: Values, bound: object) -> list[Failure]:
    return [Failure(i, v, f"> {bound}") for i, v in _non_empty(values)
            if (x := _numeric(v)) is not None and x > float(bound)]


def allowed(values: Values, choices: object) -> list[Failure]:
    ok = set(choices)  # type: ignore[arg-type]
    return [Failure(i, v, "valeur hors liste") for i, v in _non_empty(values) if v not in ok]


def pattern(values: Values, regex: object) -> list[Failure]:
    rx = re.compile(str(regex))
    return [Failure(i, v, f"ne respecte pas {regex}") for i, v in _non_empty(values) if not rx.fullmatch(v)]


def max_length(values: Values, n: object) -> list[Failure]:
    return [Failure(i, v, f"plus de {n} caractères") for i, v in _non_empty(values) if len(v) > int(n)]


def not_future(values: Values, _: object) -> list[Failure]:
    today = datetime.now().date()
    out = []
    for i, v in _non_empty(values):
        try:
            if _parse("date", v.strip()) > today:
                out.append(Failure(i, v, "date dans le futur"))
        except ValueError:
            pass  # le format est vérifié par la règle type
    return out


RULES: dict[str, RuleFn] = {
    "not_null": not_null,
    "unique": unique,
    "type": type_,
    "min": min_,
    "max": max_,
    "allowed": allowed,
    "pattern": pattern,
    "max_length": max_length,
    "not_future": not_future,
}
