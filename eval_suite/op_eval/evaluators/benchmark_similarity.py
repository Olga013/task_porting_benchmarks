"""Axis 3 Evaluator: Structural & Quantitative Similarity to Human Reference OP Benchmark."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from scipy.stats import kendalltau, spearmanr

from op_eval.eval_pack import LoadedEvalPack
from op_eval.evaluators.parity_evaluator import group_score_means, load_op_score_rows


def _load_yaml_safe(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    union = a | b
    return round(len(a & b) / len(union), 4) if union else 1.0


def _build_canonical_alias_map(raw_aliases: dict[str, Any] | None) -> dict[str, str]:
    """Map alias keys and target alias values onto a single canonical token per equivalence group."""
    mapping: dict[str, str] = {}
    if not isinstance(raw_aliases, dict):
        return mapping
    for src, dst in raw_aliases.items():
        src_s = str(src).strip()
        if not src_s:
            continue
        if isinstance(dst, (list, tuple, set)):
            targets = [str(x).strip() for x in dst if str(x).strip()]
            if not targets:
                continue
            canon = targets[0]
            mapping[src_s] = canon
            for t in targets:
                mapping[t] = canon
        else:
            dst_s = str(dst).strip()
            if dst_s:
                mapping[src_s] = dst_s
                mapping.setdefault(dst_s, dst_s)
    return mapping


def _extract_repo_structure(
    repo_dir: Path,
    *,
    method_canon: dict[str, str],
    metric_canon: dict[str, str],
) -> dict[str, set[str]]:
    api_files = {
        p.name
        for p in sorted((repo_dir / "src" / "api").glob("*.yaml"))
        if p.is_file()
    } if (repo_dir / "src" / "api").is_dir() else set()

    control_methods: set[str] = set()
    if (repo_dir / "src" / "control_methods").is_dir():
        for cfg_p in sorted((repo_dir / "src" / "control_methods").glob("*/config.vsh.yaml")):
            name = cfg_p.parent.name
            control_methods.add(method_canon.get(name, name))

    methods: set[str] = set()
    if (repo_dir / "src" / "methods").is_dir():
        for cfg_p in sorted((repo_dir / "src" / "methods").glob("*/config.vsh.yaml")):
            name = cfg_p.parent.name
            methods.add(method_canon.get(name, name))

    metrics: set[str] = set()
    if (repo_dir / "src" / "metrics").is_dir():
        for cfg_p in sorted((repo_dir / "src" / "metrics").glob("*/config.vsh.yaml")):
            cfg = _load_yaml_safe(cfg_p)
            declared: list[str] = []
            if isinstance(cfg, dict):
                info = cfg.get("info") if isinstance(cfg.get("info"), dict) else {}
                for m in info.get("metrics") or []:
                    if isinstance(m, dict) and m.get("name"):
                        declared.append(str(m["name"]).strip())
            if not declared:
                declared = [cfg_p.parent.name]
            for m_name in declared:
                metrics.add(metric_canon.get(m_name, m_name))

    anndata_fields: set[str] = set()
    if (repo_dir / "src" / "api").is_dir():
        for f_yaml in sorted((repo_dir / "src" / "api").glob("file_*.yaml")):
            cfg = _load_yaml_safe(f_yaml)
            if not isinstance(cfg, dict):
                continue
            fmt = (cfg.get("info") or {}).get("format")
            if not isinstance(fmt, dict):
                continue
            for section in ("obs", "var", "layers", "obsm"):
                items = fmt.get(section)
                if not isinstance(items, list):
                    continue
                for item in items:
                    if isinstance(item, dict) and item.get("name"):
                        anndata_fields.add(f"{section}:{str(item['name']).strip()}")
                    elif isinstance(item, str) and item.strip():
                        anndata_fields.add(f"{section}:{item.strip()}")

    return {
        "api_files": api_files,
        "control_methods": control_methods,
        "methods": methods,
        "metrics": metrics,
        "anndata_fields": anndata_fields,
    }


def evaluate_benchmark_similarity(
    *,
    repo_dir: Path,
    human_reference_op_repo: Path | None,
    candidate_results_dir: Path | None = None,
    human_reference_scores_path: Path | None = None,
    eval_pack: LoadedEvalPack | None = None,
    completed: bool = True,
) -> dict[str, Any]:
    """Compute Axis 3 structural & quantitative similarity against a human reference OP repo."""
    if not completed or human_reference_op_repo is None or not Path(human_reference_op_repo).is_dir():
        return {
            "status": "skipped",
            "benchmark_similarity_score": None,
            "structural_similarity_score": None,
            "concordance_score": None,
            "structural_details": None,
            "quantitative_concordance": None,
        }

    cand_repo = Path(repo_dir).resolve()
    ref_repo = Path(human_reference_op_repo).resolve()
    if cand_repo == ref_repo:
        return {
            "status": "skipped_self_reference",
            "benchmark_similarity_score": None,
            "structural_similarity_score": None,
            "concordance_score": None,
            "structural_details": None,
            "quantitative_concordance": None,
            "human_reference_op_repo": str(ref_repo),
        }

    priv = eval_pack.raw.get("private_oracle", {}) if eval_pack is not None else {}
    ds_aliases = priv.get("dataset_id_aliases") or {}
    meth_aliases = priv.get("method_id_aliases") or {}
    met_aliases = priv.get("metric_id_aliases") or {}

    ds_canon = _build_canonical_alias_map(ds_aliases)
    meth_canon = _build_canonical_alias_map(meth_aliases)
    met_canon = _build_canonical_alias_map(met_aliases)

    cand_struct = _extract_repo_structure(cand_repo, method_canon=meth_canon, metric_canon=met_canon)
    ref_struct = _extract_repo_structure(ref_repo, method_canon=meth_canon, metric_canon=met_canon)

    j_api = _jaccard(cand_struct["api_files"], ref_struct["api_files"])
    j_ctrl = _jaccard(cand_struct["control_methods"], ref_struct["control_methods"])
    j_meth = _jaccard(cand_struct["methods"], ref_struct["methods"])
    j_met = _jaccard(cand_struct["metrics"], ref_struct["metrics"])
    j_schema = _jaccard(cand_struct["anndata_fields"], ref_struct["anndata_fields"])

    structural_score = round((j_api + j_ctrl + j_meth + j_met + j_schema) / 5.0, 4)
    structural_details = {
        "api_files_jaccard": j_api,
        "control_methods_jaccard": j_ctrl,
        "methods_jaccard": j_meth,
        "metrics_jaccard": j_met,
        "anndata_schema_jaccard": j_schema,
        "candidate_counts": {k: len(v) for k, v in cand_struct.items()},
        "reference_counts": {k: len(v) for k, v in ref_struct.items()},
    }

    concordance_score: float | None = None
    quant_details: dict[str, Any] = {
        "status": "skipped",
        "n_matched_pairs": 0,
        "kendall_tau": None,
        "spearman_rho": None,
        "mae": None,
    }

    if (
        human_reference_scores_path is not None
        and Path(human_reference_scores_path).is_file()
        and candidate_results_dir is not None
        and Path(candidate_results_dir).exists()
    ):
        try:
            aliases = dict(dataset_aliases=ds_canon, method_aliases=meth_aliases, metric_aliases=met_canon)
            candidate = group_score_means(load_op_score_rows(candidate_results_dir), **aliases)
            reference = group_score_means(load_op_score_rows(human_reference_scores_path), **aliases)
            groups = []
            absolute_errors = []
            for group in sorted(candidate.keys() & reference.keys()):
                shared = sorted(candidate[group].keys() & reference[group].keys())
                if not shared:
                    continue
                c_vals = np.array([candidate[group][key] for key in shared])
                r_vals = np.array([reference[group][key] for key in shared])
                differences = np.abs(c_vals - r_vals)
                absolute_errors.extend(differences)
                mae = float(np.mean(differences))
                tau_val: float | None = None
                rho_val: float | None = None
                if len(shared) >= 2:
                    if np.std(c_vals) > 1e-12 and np.std(r_vals) > 1e-12:
                        kt = kendalltau(c_vals, r_vals)
                        if math.isfinite(float(kt.statistic)):
                            tau_val = round(float(kt.statistic), 6)
                        sr = spearmanr(c_vals, r_vals)
                        if math.isfinite(float(sr.statistic)):
                            rho_val = round(float(sr.statistic), 6)
                    elif mae <= 1e-6:
                        tau_val = 1.0
                        rho_val = 1.0
                ds, norm, metric = group
                groups.append({
                    "dataset_id": ds, "normalization_id": norm, "metric_id": metric,
                    "n_matched_pairs": len(shared), "kendall_tau": tau_val, "spearman_rho": rho_val,
                    "mae": round(mae, 6),
                })

            n_pairs = len(absolute_errors)
            if any(g["n_matched_pairs"] >= 2 for g in groups):
                mae = float(np.mean(absolute_errors))
                taus = [g["kendall_tau"] for g in groups if g["kendall_tau"] is not None]
                rhos = [g["spearman_rho"] for g in groups if g["spearman_rho"] is not None]
                tau_val = round(float(np.mean(taus)), 6) if taus else None
                rho_val = round(float(np.mean(rhos)), 6) if rhos else None

                if tau_val is not None:
                    concordance_score = round(max(0.0, min(1.0, (tau_val + 1.0) / 2.0)), 4)
                elif mae <= 1e-6:
                    concordance_score = 1.0

                quant_details = {
                    "status": "completed",
                    "n_matched_pairs": n_pairs,
                    "kendall_tau": tau_val,
                    "spearman_rho": rho_val,
                    "mae": round(mae, 6),
                }
            elif n_pairs:
                mae = float(np.mean(absolute_errors))
                quant_details.update(status="insufficient_pairs", n_matched_pairs=n_pairs, mae=round(mae, 6))
            else:
                quant_details["status"] = "no_overlap"
            quant_details["groups"] = groups
        except Exception as exc:
            quant_details = {
                "status": "error",
                "error": str(exc),
                "n_matched_pairs": 0,
                "kendall_tau": None,
                "spearman_rho": None,
                "mae": None,
            }

    if concordance_score is not None:
        composite = round((structural_score + concordance_score) / 2.0, 4)
    else:
        composite = structural_score

    return {
        "status": "completed",
        "human_reference_op_repo": str(ref_repo),
        "benchmark_similarity_score": composite,
        "structural_similarity_score": structural_score,
        "concordance_score": concordance_score,
        "structural_details": structural_details,
        "quantitative_concordance": quant_details,
    }
