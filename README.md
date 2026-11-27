# dq-check — contrôle qualité de fichiers CSV

![CI](https://github.com/DevMaco/dq-check/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.11%20|%203.12%20|%203.13-3776AB?logo=python&logoColor=white)
![Dépendances](https://img.shields.io/badge/dépendances-0-brightgreen)
![Licence](https://img.shields.io/badge/licence-MIT-blue)

Outil en ligne de commande qui vérifie des fichiers CSV à partir de règles écrites
dans un fichier TOML, produit un rapport HTML et renvoie un code de sortie
utilisable pour **bloquer un pipeline** quand les données sont mauvaises.

L'idée : les contrôles qualité ne devraient pas être recodés dans chaque script.
On les décrit une fois, au même endroit, et un non-développeur peut les relire.

![Rapport HTML généré](docs/rapport.png)

## Exemple

```toml
[datasets.commandes]
path = "commandes.csv"
delimiter = ";"
unique_together = [["commande_id", "client_id"]]

[datasets.commandes.columns.client_id]
not_null = true
references = "clients.client_id"   # intégrité référentielle entre deux fichiers

[datasets.commandes.columns.montant]
type = "float"                     # accepte 129,90 comme 129.90
min = 0
max = 5000

[datasets.clients.columns.email]
type = "email"
severity = "warning"               # signalé, mais ne bloque pas
```

```text
$ dq-check examples/regles.toml --html rapport.html
[ERR ] commandes.client_id · references  1 en échec (10.0%)
         ligne 6 : '9999' (absent de clients.client_id)
[ERR ] commandes.montant · max  1 en échec (10.0%)
         ligne 7 : '12500,00' (> 5000)
[WARN] clients.email · type  1 en échec (8.3%)
         ligne 4 : 'dubois.example.com' (n'est pas de type email)
...
22 contrôles · 9 réussis · 11 erreurs · 2 avertissements
$ echo $?
1
```

## Règles disponibles

| Niveau | Règle | Rôle |
|---|---|---|
| Colonne | `not_null` | valeur obligatoire |
| | `unique` | pas de doublon (toutes les occurrences sont listées) |
| | `type` | `int`, `float` (virgule ou point), `date` (AAAA-MM-JJ), `email` |
| | `min`, `max` | bornes numériques |
| | `allowed` | liste de valeurs autorisées |
| | `pattern` | expression régulière sur la valeur entière |
| | `max_length` | longueur maximale |
| | `not_future` | date pas dans le futur |
| | `references` | la valeur existe dans la colonne d'un autre fichier (clé étrangère) |
| | `severity` | `error` (par défaut, bloquant) ou `warning` |
| Fichier | `min_rows` | nombre minimal de lignes (fichier tronqué) |
| | `unique_together` | unicité d'une combinaison de colonnes |

Une colonne configurée mais absente du fichier est une erreur, et une règle mal
orthographiée dans la configuration est refusée (code 2) plutôt qu'ignorée.

## Installation et usage

```bash
pip install git+https://github.com/DevMaco/dq-check
dq-check regles.toml --html rapport.html --json resultats.json
```

| Code de sortie | Signification |
|---|---|
| `0` | aucune erreur (les avertissements sont permis) |
| `1` | au moins une règle de sévérité `error` en échec |
| `2` | configuration invalide ou fichier introuvable |

Dans un pipeline :

```bash
dq-check regles.toml --quiet && python charger_en_base.py
```

## Développement

```bash
pip install -e ".[dev]"
pytest -q          # 15 tests
ruff check .
```

La CI teste Python 3.11, 3.12 et 3.13 et publie le rapport de l'exemple en artefact.

## Choix techniques

- **Aucune dépendance** : `csv`, `tomllib` et `html` de la bibliothèque standard.
  L'outil s'installe partout, y compris sur un serveur sans accès à PyPI.
- **Chaque règle est une fonction pure** `(valeurs, argument) -> échecs` : en ajouter une
  revient à écrire une fonction et l'enregistrer dans `RULES`.
- **Les valeurs vides ne sont signalées que par `not_null`** : une cellule vide n'est
  pas aussi « hors liste » et « mauvais type », ce qui évite de compter trois fois la même erreur.
- **BOM UTF-8 toléré** : les CSV exportés depuis Excel commencent souvent par un BOM
  qui casse le nom de la première colonne.
