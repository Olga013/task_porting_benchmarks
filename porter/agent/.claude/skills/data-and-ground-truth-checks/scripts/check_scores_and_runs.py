#!/usr/bin/env python3
"""Compare score_uns.yaml with successful metric runs in runs.yaml."""
import argparse
import os
from pathlib import Path

import yaml


def by_metric(rows):
    result = {}
    for row in rows:
        ids, values = row["metric_ids"], row["metric_values"]
        if not ids or len(ids) != len(values):
            raise SystemExit("FAIL: invalid metric IDs or values")
        for metric, value in zip(ids, values):
            key = (row["dataset_id"], row.get("normalization_id"), row["method_id"],
                   row.get("paramset_name"), metric)
            if key in result:
                raise SystemExit(f"FAIL: duplicate metric {key}")
            result[key] = (row, value)
    return result


def check(directory, seen_run_ids):
    scores = by_metric(yaml.safe_load((directory / "score_uns.yaml").read_text()) or [])
    if not scores:
        raise SystemExit("FAIL: no scores")
    if not (directory / "runs.yaml").exists():
        print("SKIP: no runs.yaml")
        return

    runs = yaml.safe_load((directory / "runs.yaml").read_text()) or []
    by_id = {r["run_id"]: r for r in runs}
    if not all(by_id) or len(by_id) != len(runs):
        raise SystemExit("FAIL: missing or duplicate run_id in runs.yaml")
    duplicates = seen_run_ids.intersection(by_id)
    if duplicates:
        raise SystemExit(f"FAIL: duplicate run_id {min(duplicates)} across results directories in {directory}")
    seen_run_ids.update(by_id)
    metrics = by_metric(r for r in runs if r["step"] == "metric" and r["status"] == "succeeded")
    if scores.keys() != metrics.keys():
        raise SystemExit(f"FAIL: unmatched metrics {scores.keys() ^ metrics.keys()}")
    for key, (score, value) in scores.items():
        run, expected = metrics[key]
        parent = by_id.get(run.get("parent_run_id"))
        if not parent or parent["step"] != "method" or parent.get("status") != "succeeded" or any(
            parent.get(k) != run.get(k) for k in ("dataset_id", "method_id", "paramset_name")
        ):
            raise SystemExit(f"FAIL: invalid parent_run_id for {run['run_id']}")
        parent_seed = (parent.get("paramset") or {}).get("training_seed")
        metric_seed = (run.get("paramset") or {}).get("training_seed")
        if parent_seed is not None and metric_seed is not None and parent_seed != metric_seed:
            raise SystemExit(f"FAIL: training_seed mismatch for {run['run_id']}: method {parent_seed}, metric {metric_seed}")
        if score.get("metric_run_id", run["run_id"]) != run["run_id"]:
            raise SystemExit(f"FAIL: metric_run_id mismatch for {key}")
        if value != expected or score.get("paramset") != run.get("paramset"):
            raise SystemExit(f"FAIL: score or parameter mismatch for {key}")
    print(f"PASS: {len(scores)} metric values agree")


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("results_dir", nargs="+")
seen_run_ids = set()
for directory in parser.parse_args().results_dir:
    check(Path(os.environ.get("OP_RUN_DIR", ".")) / directory, seen_run_ids)
