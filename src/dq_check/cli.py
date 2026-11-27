"""dq-check CONFIG [--html rapport.html] [--json resultats.json]

Code de sortie : 0 si aucune règle de sévérité "error" n'échoue, 1 sinon,
2 si la configuration est invalide. Utilisable comme étape bloquante d'un pipeline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine import ConfigError, load_config, run_checks
from .report import summary, to_console, to_html, to_json


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dq-check", description="Contrôle qualité de fichiers CSV")
    p.add_argument("config", type=Path, help="fichier de règles TOML")
    p.add_argument("--html", type=Path, help="écrire un rapport HTML")
    p.add_argument("--json", type=Path, help="écrire les résultats en JSON")
    p.add_argument("--quiet", action="store_true", help="n'afficher que le résumé")
    args = p.parse_args(argv)

    try:
        cfg = load_config(args.config)
        results = run_checks(cfg, args.config.parent)
    except (ConfigError, FileNotFoundError) as exc:
        print(f"configuration invalide : {exc}", file=sys.stderr)
        return 2

    text = to_console(results)
    print(text.splitlines()[-1] if args.quiet else text)
    if args.html:
        args.html.write_text(to_html(results, cfg.get("title", "Rapport qualité des données")),
                             encoding="utf-8")
    if args.json:
        args.json.write_text(to_json(results), encoding="utf-8")
    return 1 if summary(results)["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
