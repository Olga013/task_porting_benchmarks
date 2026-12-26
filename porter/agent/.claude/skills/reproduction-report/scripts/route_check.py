"""Route / regression check: scores of one OpenProblems benchmark run vs a baseline run (or several).

Use when the orchestration changed (e.g. per-dataset driver -> one run_benchmark over all datasets,
new resource labels, resumed run) but components and data did not: scores should be identical,
except for stochastic components without a fixed seed.

usage: python -I route_check.py --run <publish dir> --baseline <publish dir> [--baseline ...] --out route_check.csv
Reads <dir>/results/score_uns.yaml. Each dataset, normalization, method, paramset, metric and seed pair has
status equal / equal (both null) / differs / null on one side / missing in run / missing in baseline.
"""
import argparse
import math
import os

import pandas as pd
import yaml


def load(runs):
  out = {}
  for run in runs:
    for e in yaml.safe_load(open(os.path.join(run, "results", "score_uns.yaml"))) or []:
      params = e.get("paramset") or {}
      training_seed = params.get("training_seed")
      evaluation_seed = params.get("evaluation_seed")
      seeds = tuple("" if s is None else str(s) for s in (training_seed, evaluation_seed))
      for mid, v in zip(e["metric_ids"], e["metric_values"], strict=True):
        key = (e["dataset_id"], e.get("normalization_id") or "default", e["method_id"],
               e.get("paramset_name") or "default", mid, *seeds)
        if key in out and out[key] != v:
          raise ValueError(f"Conflicting duplicate score for {key}: {out[key]} vs {v}")
        out[key] = v
  return out


def status(a, b):
  if a is None and b is None:
    return "equal (both null)"
  if a is None or b is None:
    return "null on one side"
  return "equal" if math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12) else "differs"


def main():
  os.chdir(os.environ.get("OP_RUN_DIR", "."))
  ap = argparse.ArgumentParser()
  ap.add_argument("--run", required=True)
  ap.add_argument("--baseline", action="append", required=True)
  ap.add_argument("--out", required=True)
  a = ap.parse_args()
  new, old = load([a.run]), load(a.baseline)
  rows = []
  for key in sorted(set(new) | set(old)):
    if key in new and key in old:
      s = status(old[key], new[key])
    else:
      s = "missing in run" if key in old else "missing in baseline"
    rows.append(dict(zip(["dataset_id", "normalization_id", "method_id", "paramset", "metric_id",
                          "training_seed", "evaluation_seed"], key),
                     baseline=old.get(key), run=new.get(key), status=s))
  df = pd.DataFrame(rows)
  df.to_csv(a.out, index=False)
  print(df["status"].value_counts().to_string())


if __name__ == "__main__":
  main()
