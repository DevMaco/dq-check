"""Sorties : résumé terminal, JSON (pour un autre programme), HTML (pour un humain)."""

from __future__ import annotations

import html
import json
from dataclasses import asdict
from datetime import datetime

from .rules import CheckResult

MAX_EXAMPLES = 5


def summary(results: list[CheckResult]) -> dict:
    return {
        "checks": len(results),
        "passed": sum(r.passed for r in results),
        "errors": sum(not r.passed and r.severity == "error" for r in results),
        "warnings": sum(not r.passed and r.severity == "warning" for r in results),
        "failed_values": sum(len(r.failures) for r in results),
    }


def to_console(results: list[CheckResult]) -> str:
    lines = []
    for r in results:
        if r.passed:
            mark = "OK  "
        else:
            mark = "ERR " if r.severity == "error" else "WARN"
        detail = "" if r.passed else f"  {len(r.failures)} en échec ({r.failure_rate:.1%})"
        lines.append(f"[{mark}] {r.dataset}.{r.column} · {r.rule}{detail}")
        for f in r.failures[:3]:
            lines.append(f"         ligne {f.row} : {f.value!r} ({f.reason})")
    s = summary(results)
    lines.append(f"\n{s['checks']} contrôles · {s['passed']} réussis · "
                 f"{s['errors']} erreurs · {s['warnings']} avertissements")
    return "\n".join(lines)


def to_json(results: list[CheckResult]) -> str:
    return json.dumps({"summary": summary(results),
                       "results": [asdict(r) | {"passed": r.passed} for r in results]},
                      ensure_ascii=False, indent=2)


def to_html(results: list[CheckResult], title: str = "Rapport qualité des données") -> str:
    s = summary(results)
    rows = []
    for r in sorted(results, key=lambda r: (r.passed, r.severity != "error")):
        status = "ok" if r.passed else r.severity
        label = {"ok": "OK", "error": "Erreur", "warning": "Avertissement"}[status]
        examples = "".join(
            f"<li>ligne {f.row} · <code>{html.escape(f.value) or "(vide)"}</code> · {html.escape(f.reason)}</li>"
            for f in r.failures[:MAX_EXAMPLES])
        more = len(r.failures) - MAX_EXAMPLES
        if more > 0:
            examples += f"<li class='more'>… et {more} autres</li>"
        rows.append(
            f"<tr class='{status}'><td><span class='pill'>{label}</span></td>"
            f"<td>{html.escape(r.dataset)}</td><td><code>{html.escape(r.column)}</code></td>"
            f"<td>{html.escape(r.rule)}</td><td class='num'>{len(r.failures)} / {r.checked}</td>"
            f"<td><ul>{examples}</ul></td></tr>")
    return f"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>
  :root {{ --ok:#1a7f37; --err:#cf222e; --warn:#9a6700; --line:#d0d7de; --muted:#57606a; }}
  body {{ font: 15px/1.5 system-ui, sans-serif; margin: 2rem auto; max-width: 1100px; padding: 0 1rem; color:#1f2328; }}
  h1 {{ margin-bottom: .2rem; }} .muted {{ color: var(--muted); }}
  .cards {{ display:flex; gap:1rem; margin:1.5rem 0; flex-wrap:wrap; }}
  .card {{ border:1px solid var(--line); border-radius:8px; padding:.8rem 1.2rem; min-width:130px; }}
  .card b {{ display:block; font-size:1.8rem; font-variant-numeric: tabular-nums; }}
  table {{ border-collapse: collapse; width:100%; }}
  th, td {{ text-align:left; padding:.5rem; border-bottom:1px solid var(--line); vertical-align:top; }}
  td.num {{ font-variant-numeric: tabular-nums; white-space:nowrap; }}
  ul {{ margin:0; padding-left:1rem; }} li.more {{ color: var(--muted); list-style:none; }}
  .pill {{ font-size:.8rem; font-weight:600; padding:.1rem .5rem; border-radius:999px; color:#fff; }}
  tr.ok .pill {{ background: var(--ok); }} tr.error .pill {{ background: var(--err); }}
  tr.warning .pill {{ background: var(--warn); }}
</style></head><body>
<h1>{html.escape(title)}</h1>
<p class="muted">Généré le {datetime.now():%d/%m/%Y à %H:%M}</p>
<div class="cards">
  <div class="card">Contrôles<b>{s['checks']}</b></div>
  <div class="card">Réussis<b style="color:var(--ok)">{s['passed']}</b></div>
  <div class="card">Erreurs<b style="color:var(--err)">{s['errors']}</b></div>
  <div class="card">Avertissements<b style="color:var(--warn)">{s['warnings']}</b></div>
  <div class="card">Valeurs en échec<b>{s['failed_values']}</b></div>
</div>
<table><thead><tr><th>Statut</th><th>Fichier</th><th>Colonne</th><th>Règle</th>
<th>Échecs</th><th>Exemples</th></tr></thead><tbody>
{''.join(rows)}
</tbody></table></body></html>
"""
