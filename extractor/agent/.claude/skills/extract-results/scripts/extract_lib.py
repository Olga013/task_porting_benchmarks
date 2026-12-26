"""Build published rankings from CSV and TSV cells in the active run."""
import csv
import hashlib
import json
import os
from functools import cache
from pathlib import Path

output = Path(os.environ["OP_RUN_DIR"]).resolve() / "output"
REFERENCE_ORIGINS = ("reported", "derived")


def source_path(filename):
    path = (output / filename).resolve()
    if Path(filename).is_absolute() or not path.is_relative_to(output):
        raise SystemExit(f"Expected a relative path inside output/: {filename}")
    return path


@cache
def read_table(filename):
    path = source_path(filename)
    if path.suffix.lower() not in {".csv", ".tsv"}:
        raise SystemExit(f"Expected a CSV or TSV inside output/: {filename}")
    with path.open(encoding="utf-8-sig", newline="") as file:
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        return list(csv.DictReader(file, delimiter=delimiter))


@cache
def sha256(filename):
    return hashlib.sha256(source_path(filename).read_bytes()).hexdigest()


def add_result(rankings, filename, row_index, column_name, *, dataset_id, split,
               metric_id, maximize, method_id, origin, paramset_name=None,
               sd_column=None, n_seeds=None):
    """Cite a source cell and add its value to the matching ranking."""
    if origin not in REFERENCE_ORIGINS:
        raise ValueError(f"Invalid reference origin: {origin!r}. Expected {REFERENCE_ORIGINS}")
    rows = read_table(filename)
    if not 1 <= row_index <= len(rows):
        raise ValueError(f"{filename}: invalid source row {row_index}")
    raw = rows[row_index - 1][column_name]
    entry = {
        "method_id": method_id,
        "value": float(raw),
        "origin": origin,
        "provenance": {
            "file_path": str(filename), "sha256": sha256(filename), "target_text": raw,
            "table_locator": {"row_index": row_index, "column_name": column_name},
        },
    }
    if paramset_name is not None:
        entry["paramset_name"] = paramset_name
    if sd_column is not None:
        entry["provenance"]["table_locator"]["sd_column"] = sd_column
        entry["sd"] = float(rows[row_index - 1][sd_column])
    if n_seeds is not None:
        entry["n_seeds"] = int(n_seeds)

    key = (dataset_id, split, metric_id)
    group = rankings.setdefault(key, {
        "dataset_id": dataset_id, "split": split, "metric_id": metric_id,
        "maximize": maximize, "entries": [],
    })
    if group["maximize"] != maximize:
        raise ValueError(f"Conflicting metric directions for {key}")
    group["entries"].append(entry)


def write_results(rankings):
    data = {"schema_version": "op_port.reported_results.v1", "rankings": list(rankings.values())}
    path = source_path("reported_results.json")
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
