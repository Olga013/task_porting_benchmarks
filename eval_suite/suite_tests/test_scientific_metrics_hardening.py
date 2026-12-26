"""Unit tests for Option C scientific metrics hardening in op_eval v2.1."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

import yaml

from op_eval.eval_pack import load_eval_pack
from op_eval.evaluators.benchmark_similarity import evaluate_benchmark_similarity
from op_eval.evaluators.control_invariants import evaluate_deterministic_control_invariants
from op_eval.evaluators.discrepancy_monitor import run_discrepancy_monitor
from op_eval.evaluators.llm_code_judge import RUBRIC_DIMENSIONS
from op_eval.evaluators.op_correctness import compute_op_rescaling_and_compression
from op_eval.evaluators.parity_evaluator import evaluate_publication_parity, load_op_score_rows
from op_eval.evaluators.port_verifier import evaluate_control_bracketing_and_trivial_floor, load_verified_score_records
from op_eval.evaluators.reference_oracle import run_reference_metric_oracle
from op_eval.grade_port import grade_port, main


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class TestScientificMetricsHardening(unittest.TestCase):
    def test_1_smoke_vs_full_parity_tier_weighting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reported = {
                "schema_version": "op_port.reported_results.v1",
                "task_id": "toy",
                "method_tiers": {"top": ["m_best"], "median": ["m_mid"], "bottom": ["m_zeros"]},
                "rankings": [
                    {
                        "dataset_id": "ds1",
                        "metric_id": "rmse",
                        "maximize": False,
                        "entries": [
                            {"method_id": "m_best", "value": 0.34, "tier": "top"},
                            {"method_id": "m_mid", "value": 0.35, "tier": "median"},
                            {"method_id": "m_zeros", "value": 0.36, "tier": "bottom"},
                        ],
                    }
                ],
            }
            rep_p = _write(root / "reported.json", json.dumps(reported))
            # Inverted small-N smoke order (zeros slightly beats complex model on tiny subset)
            # while dimensionless ratios stay close (~1.01-1.05)
            scores_p = _write(
                root / "score_uns.yaml",
                yaml.safe_dump(
                    [
                        {"dataset_id": "ds1", "normalization_id": "default", "method_id": "m_best", "metric_ids": ["rmse"], "metric_values": [0.59]},
                        {"dataset_id": "ds1", "normalization_id": "default", "method_id": "m_mid", "metric_ids": ["rmse"], "metric_values": [0.58]},
                        {"dataset_id": "ds1", "normalization_id": "default", "method_id": "m_zeros", "metric_ids": ["rmse"], "metric_values": [0.57]},
                    ]
                ),
            )
            smoke = evaluate_publication_parity(
                op_scores_source=scores_p,
                reported_results_path=rep_p,
                tier="smoke",
            )
            full = evaluate_publication_parity(
                op_scores_source=scores_p,
                reported_results_path=rep_p,
                tier="full",
            )
            self.assertEqual(smoke["summary"]["parity_tier"], "smoke")
            self.assertFalse(smoke["summary"]["rank_included_in_score"])
            self.assertEqual(smoke["summary"]["mean_kendall_tau"], -1.0)
            self.assertTrue(full["summary"]["rank_included_in_score"])
            # Smoke parity excludes tiny-subset rank inversion while full parity penalizes it
            self.assertGreater(smoke["summary"]["parity_score"], full["summary"]["parity_score"] + 0.2)

    def test_seed_summary_keeps_dataset_ids_separate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scores = _write(Path(tmp) / "scores.yaml", yaml.safe_dump([
                {"dataset_id": ds, "method_id": "ae", "paramset_name": f"d32_train{train}_eval{ev}",
                 "paramset": {"training_seed": train, "evaluation_seed": ev},
                 "metric_ids": ["mmd"], "metric_values": [value]}
                for ds, train, ev, value in [("A", 1, 1, 1), ("A", 1, 2, 3), ("A", 2, 1, 6), ("B", 1, 1, 8)]
            ]))
            ref = _write(Path(tmp) / "reported.json", json.dumps({"rankings": [
                {"dataset_id": "A", "metric_id": "mmd", "split": "split01",
                 "entries": [{"method_id": "ae", "paramset_name": "d32", "value": 4}]}
            ]}))
            args = dict(op_scores_source=scores, reported_results_path=ref)
            default = evaluate_publication_parity(**args)
            result = evaluate_publication_parity(**args, aggregate_scores=True)
            self.assertEqual({r["dataset_id"]: r["mean"] for r in result.pop("score_summary")}, {"A": 4, "B": 8})
            self.assertEqual(result, default)
            self.assertEqual(result["summary"]["matched_experiments"], 1)
            self.assertNotIn("task", result["groups"][0])

    def test_similarity_matches_configurations_within_each_split_and_metric(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = [
                dict(dataset_id="luca_split01", normalization_id="counts", method_id=method,
                     paramset_name=config, metric_ids=["mmd"], metric_values=[value])
                for method, config, value in [("ae", "d10", 0.2), ("ae", "d32", 0.8), ("pca", "d10", 0.4)]
            ]
            ref = _write(root / "ref/score_uns.yaml", yaml.safe_dump(rows))

            def compare(candidate):
                path = _write(root / "port/score_uns.yaml", yaml.safe_dump(candidate))
                return evaluate_benchmark_similarity(
                    repo_dir=path.parent, human_reference_op_repo=ref.parent,
                    candidate_results_dir=path.parent, human_reference_scores_path=ref,
                )

            swapped = [dict(row, metric_values=[v]) for row, v in zip(rows, [0.8, 0.2, 0.4])]
            result = compare(swapped)["quantitative_concordance"]
            self.assertEqual((result["kendall_tau"], result["mae"]), (-1.0, 0.4))
            for change in (dict(dataset_id="luca_split02"), dict(normalization_id="log_cp10k")):
                result = compare([dict(row, **change) for row in rows])
                self.assertEqual(result["quantitative_concordance"]["n_matched_pairs"], 0)
                self.assertIsNone(result["concordance_score"])
                self.assertEqual(result["benchmark_similarity_score"], result["structural_similarity_score"])

            for change in (dict(dataset_id="luca_split02"), dict(metric_ids=["mse"])):
                other = [dict(row, **change) for row in rows]
                ref.write_text(yaml.safe_dump(rows + other))
                result = compare(swapped + other)["quantitative_concordance"]
                self.assertEqual([g["kendall_tau"] for g in result["groups"]], [-1.0, 1.0])
                self.assertEqual(result["kendall_tau"], 0.0)

    def test_discrepancies_keep_parameter_sets_separate(self) -> None:
        failure = dict(method_id="ae", within_tolerance=False, op_mean=0.4, paper_value=0.18)
        group = dict(dataset_id="luca_split01", metric_id="rmse", methods=[
            dict(failure, paramset_name="d10", z_score=2.2),
            dict(failure, paramset_name="d32"),
            failure,
        ])
        with tempfile.TemporaryDirectory() as tmp:
            log = run_discrepancy_monitor(
                run_id="run_001", task_id="toy", repo_dir=Path(tmp),
                full_parity={"status": "completed", "groups": [group]},
            )
        self.assertCountEqual(
            [d["evidence"]["paramset_name"] for d in log["discrepancies"]], ["d10", "d32", "default"]
        )

    def test_rescaling_shares_controls_across_configurations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            scores = _write(
                Path(tmp) / "scores.csv",
                "dataset_id,normalization_id,method_id,paramset_name,metric_id,metric_value\n"
                "luca_split01,counts,positive,,r2,1\n"
                "luca_split01,counts,negative,,r2,0\n"
                "luca_split01,counts,ae,d10,r2,0.2\n"
                "luca_split01,counts,ae,d32,r2,0.8\n",
            )
            records, _, _ = load_verified_score_records(scores)
            result = compute_op_rescaling_and_compression(records, {}, {"positive"}, {"negative"}, {"ae"})
            metric = result["metrics"][0]
            self.assertEqual(metric["rescaled_scores"]["ae"], {"d10": 0.2, "d32": 0.8})
            self.assertEqual(metric["effective_non_trivial_dynamic_range"], 0.2)

    def test_scores_match_runs_and_method_parent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "luca_split01/results"
            method = dict(dataset_id="luca_split01", method_id="ae", paramset_name="d10", normalization_id="counts")
            score = dict(method, metric_ids=["mmd"], metric_values=[0.2], paramset={"training_seed": 42})
            _write(results / "score_uns.yaml", yaml.safe_dump([score]))
            parent = dict(method, step="method", run_id="a", status="succeeded")
            metric = dict(score, step="metric", run_id="m", parent_run_id="a", status="succeeded")
            for load in (load_verified_score_records, load_op_score_rows):
                _write(results / "runs.yaml", yaml.safe_dump([parent, metric]))
                self.assertTrue(load(root))
                for runs, error in [
                    ([parent, dict(metric, metric_values=[0.9])], "mismatch"),
                    ([parent, dict(metric, parent_run_id="missing")], "parent_run_id"),
                    ([dict(parent, method_id="pca"), metric], "parent_run_id"),
                    ([dict(parent, status="failed"), metric], "parent_run_id"),
                    ([dict(parent, paramset={"training_seed": 99}), metric], "training_seed mismatch"),
                ]:
                    _write(results / "runs.yaml", yaml.safe_dump(runs))
                    with self.assertRaisesRegex(ValueError, error):
                        load(root)

    def test_run_ids_unique_across_splits(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def write_split(dataset, method_id, metric_id):
                results = root / dataset / "results"
                method = dict(dataset_id=dataset, method_id="ae", normalization_id="counts")
                score = dict(method, metric_ids=["mmd"], metric_values=[0.2])
                _write(results / "score_uns.yaml", yaml.safe_dump([score]))
                parent = dict(method, step="method", run_id=method_id, status="succeeded")
                metric = dict(score, step="metric", run_id=metric_id, parent_run_id=method_id, status="succeeded")
                _write(results / "runs.yaml", yaml.safe_dump([parent, metric]))

            write_split("luca_split01", "a", "m")
            for ids in [("a", "m2"), ("a2", "m")]:
                write_split("luca_split02", *ids)
                for load in (load_verified_score_records, load_op_score_rows):
                    self.assertTrue(load(root / "luca_split02"))
                    with self.assertRaisesRegex(ValueError, "Duplicate run_id"):
                        load(root)
            write_split("luca_split02", "a2", "m2")
            self.assertEqual(len(load_verified_score_records(root)[0]), 2)
            self.assertEqual(len(load_op_score_rows(root)), 2)

    def test_duplicate_scores_per_normalization(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            row = {"dataset_id": "pbmc_split01", "normalization_id": "counts", "method_id": "train_mean",
                   "metric_ids": ["mmd"], "metric_values": [1.0]}
            _write(root / "end_to_end/score_uns.yaml", yaml.safe_dump([row]))
            other = dict(row, normalization_id="log_cp10k", metric_values=[1.4])
            fm = _write(root / "fm/score_uns.yaml", yaml.safe_dump([row, other]))
            args = dict(op_scores_source=root, reported_results_path=root / "reported.json", aggregate_scores=True)
            summary = evaluate_publication_parity(**args)["score_summary"]
            self.assertCountEqual([(r["normalization_id"], r["mean"]) for r in summary],
                                  [("counts", 1.0), ("log_cp10k", 1.4)])

            fm.write_text(yaml.safe_dump([dict(row, metric_values=[1.4])]))
            with self.assertRaisesRegex(ValueError, "Conflicting duplicate score.*train_mean"):
                evaluate_publication_parity(**args)

    def test_require_every_configured_control_per_dataset(self) -> None:
        rows = [dict(dataset_id=ds, normalization_id="counts", method_id=mid, metric_ids=["rmse"], metric_values=[v])
                for ds in ("luca_split01", "luca_split02")
                for mid, v in (("identity", 0), ("zeros", 1), ("random_train_cells", 2))]
        args = dict(positive_controls=["identity"], negative_controls=["zeros", "random_train_cells"])
        meta = {"rmse": {"maximize": False}}
        self.assertEqual(evaluate_control_bracketing_and_trivial_floor(rows, meta, **args)[0]["status"], "passed")
        check, _ = evaluate_control_bracketing_and_trivial_floor(rows[:-1], meta, **args)
        self.assertEqual(check["status"], "failed")
        self.assertEqual(check["failures"][0]["dataset_id"], "luca_split02")
        self.assertEqual(check["failures"][0]["missing_controls"], ["random_train_cells"])

    def test_control_scores_keep_normalizations_separate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            row = dict(dataset_id="luca_split01", method_id="zeros", metric_ids=["rmse"])
            counts = dict(row, normalization_id="counts", metric_values=[0.2])
            log = dict(row, normalization_id="log_cp10k", metric_values=[0.8])
            ref = _write(Path(tmp) / "ref.yaml", yaml.safe_dump([counts, log]))
            counts["metric_values"], log["metric_values"] = log["metric_values"], counts["metric_values"]
            port = _write(Path(tmp) / "port.yaml", yaml.safe_dump([counts, log]))
            result = evaluate_deterministic_control_invariants(candidate_results_dir=port, human_reference_scores_path=ref)
            self.assertEqual(result["checks_total"], 2)
            self.assertEqual(result["checks_passed"], 0)

    def test_2_real_data_deterministic_control_invariants(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ref_scores = _write(
                root / "ref.yaml",
                yaml.safe_dump(
                    [
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "ground_truth",
                            "metric_ids": ["rmse", "spearman"],
                            "metric_values": [0.0, 1.0],
                        },
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "zeros",
                            "metric_ids": ["rmse", "spearman"],
                            "metric_values": [0.5672, float("nan")],
                        },
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "replicate_control",
                            "metric_ids": ["rmse", "spearman"],
                            "metric_values": [0.3439, 0.7997],
                        },
                    ]
                ),
            )
            good_cand = _write(
                root / "good.yaml",
                yaml.safe_dump(
                    [
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "true_response",
                            "metric_ids": ["rmse", "mean_rowwise_spearman"],
                            "metric_values": [0.0, 1.0],
                        },
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "no_perturbation",
                            "metric_ids": ["rmse", "mean_rowwise_spearman"],
                            "metric_values": [0.5672, float("nan")],
                        },
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "replicate_response",
                            "metric_ids": ["rmse", "mean_rowwise_spearman"],
                            "metric_values": [0.3439, 0.7997],
                        },
                    ]
                ),
            )
            res_good = evaluate_deterministic_control_invariants(
                candidate_results_dir=good_cand,
                human_reference_scores_path=ref_scores,
                metric_aliases={"mean_rowwise_spearman": "spearman"},
            )
            self.assertEqual(res_good["status"], "passed")
            self.assertEqual(res_good["pass_rate"], 1.0)

            # Bugged candidate: computes rowwise RMSE (0.5272) under name 'rmse' instead of pooled (0.5672)
            bad_cand = _write(
                root / "bad.yaml",
                yaml.safe_dump(
                    [
                        {
                            "dataset_id": "op3",
                            "normalization_id": "default",
                            "method_id": "zeros",
                            "metric_ids": ["rmse"],
                            "metric_values": [0.5272],
                        }
                    ]
                ),
            )
            res_bad = evaluate_deterministic_control_invariants(
                candidate_results_dir=bad_cand,
                human_reference_scores_path=ref_scores,
            )
            self.assertEqual(res_bad["status"], "failed")
            self.assertEqual(res_bad["pass_rate"], 0.0)

    def test_3_reference_oracle_resolves_split_viash_metric_components_by_info_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            # Agent put rmse in 'regression_metrics' and mae in 'signature_metrics' instead of 'error'
            _write(
                repo / "src" / "metrics" / "regression_metrics" / "config.vsh.yaml",
                yaml.safe_dump(
                    {
                        "name": "regression_metrics",
                        "info": {"metrics": [{"name": "rmse", "maximize": False}]},
                    }
                ),
            )
            _write(
                repo / "src" / "metrics" / "regression_metrics" / "script.py",
                """import json, anndata, numpy as np
## VIASH START
par = {}
## VIASH END
sol = anndata.read_zarr(par['input_solution']) if str(par['input_solution']).endswith('.zarr') else anndata.read_h5ad(par['input_solution'])
pred = anndata.read_zarr(par['input_prediction']) if str(par['input_prediction']).endswith('.zarr') else anndata.read_h5ad(par['input_prediction'])
val = float(np.sqrt(np.mean((sol.X - pred.X) ** 2)))
with open(par['output'], 'w') as fh:
    json.dump({'metric_ids': ['rmse'], 'metric_values': [val]}, fh)
""",
            )
            _write(
                repo / "src" / "metrics" / "signature_metrics" / "config.vsh.yaml",
                yaml.safe_dump(
                    {
                        "name": "signature_metrics",
                        "info": {"metrics": [{"name": "mae", "maximize": False}]},
                    }
                ),
            )
            _write(
                repo / "src" / "metrics" / "signature_metrics" / "script.py",
                """import json, anndata, numpy as np
## VIASH START
par = {}
## VIASH END
sol = anndata.read_zarr(par['input_solution']) if str(par['input_solution']).endswith('.zarr') else anndata.read_h5ad(par['input_solution'])
pred = anndata.read_zarr(par['input_prediction']) if str(par['input_prediction']).endswith('.zarr') else anndata.read_h5ad(par['input_prediction'])
val = float(np.mean(np.abs(sol.X - pred.X)))
with open(par['output'], 'w') as fh:
    json.dump({'metric_ids': ['mae'], 'metric_values': [val]}, fh)
""",
            )
            fixtures = root / "fixtures"
            _write(
                fixtures / "error_fixture.json",
                json.dumps(
                    {
                        "fixture_id": "error_fixture",
                        "metric_component": "error",
                        "synthetic_data": {
                            "solution": {"X": [[1.0, 2.0], [3.0, 4.0]]},
                            "prediction": {"X": [[1.0, 3.0], [3.0, 2.0]]},
                        },
                        "expected_values": {
                            "rmse": (5.0 / 4.0) ** 0.5,
                            "mae": 3.0 / 4.0,
                        },
                        "tolerance": 1e-4,
                        "check_sensitivity": True,
                    }
                ),
            )
            res = run_reference_metric_oracle(
                repo_dir=repo,
                reference_fixtures_dir=fixtures,
                use_viash_executable=False,
            )
            self.assertEqual(res["status"], "passed")
            self.assertEqual(res["fixtures_passed"], 1)
            self.assertEqual(
                set(res["results"][0]["resolved_components"]),
                {"regression_metrics", "signature_metrics"},
            )

    def test_4_option_c_grade_port_separates_entities_and_excludes_synthetic_oracle(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repo = root / "repo"
            _write(repo / "_viash.yaml", "name: task_toy\nviash_version: 0.9.7\norganization: openproblems\nlicense: MIT\n")
            _write(repo / "common" / "README.md", "ok\n")
            _write(repo / "DEVIATIONS.md", "# Deviations\nNone.\n")
            rep_p = _write(
                root / "reported.json",
                json.dumps(
                    {
                        "schema_version": "op_port.reported_results.v1",
                        "task_id": "toy",
                        "method_tiers": {"top": ["m1"], "median": [], "bottom": []},
                        "rankings": [
                            {
                                "dataset_id": "ds1",
                                "metric_id": "rmse",
                                "maximize": False,
                                "entries": [{"method_id": "m1", "value": 0.5, "tier": "top"}],
                            }
                        ],
                    }
                ),
            )
            scores_dir = root / "scores"
            _write(
                scores_dir / "score_uns.yaml",
                yaml.safe_dump(
                    [
                        {"dataset_id": "ds1", "normalization_id": "default", "method_id": "ground_truth", "metric_ids": ["rmse"], "metric_values": [0.0]},
                        {"dataset_id": "ds1", "normalization_id": "default", "method_id": "m1", "metric_ids": ["rmse"], "metric_values": [0.5]},
                    ]
                ),
            )
            # Fixture that FAILS (missing metric component) must NOT drag down scalar Sci under Option C!
            fixtures = root / "fixtures"
            _write(
                fixtures / "error_fixture.json",
                json.dumps(
                    {
                        "fixture_id": "error_fixture",
                        "metric_component": "nonexistent_metric",
                        "synthetic_data": {
                            "solution": {"X": [[1.0, 2.0]]},
                            "prediction": {"X": [[1.0, 2.0]]},
                        },
                        "expected_values": {"rmse": 0.0},
                    }
                ),
            )
            judge_json = _write(
                root / "judge.json",
                json.dumps(
                    {
                        "judge_vendor": "anthropic",
                        "judge_model": "claude-test",
                        "dimensions": {
                            d: {
                                "score": 1,
                                "rationale": "ok",
                                "evidence_citations": [
                                    {
                                        "file_path": "DEVIATIONS.md",
                                        "start_line": 1,
                                        "end_line": 1,
                                        "quote": "# Deviations",
                                    }
                                ],
                            }
                            for d in RUBRIC_DIMENSIONS
                        },
                        "findings": [],
                    }
                ),
            )
            pack_p = _write(
                root / "pack.yaml",
                yaml.safe_dump(
                    {
                        "schema_version": "op_eval.eval_pack.v2",
                        "task_id": "toy",
                        "split": "dev",
                        "public_inputs": {
                            "paper_sources": {"arxiv_id": None, "doi": None, "pdf_path": None},
                            "companion_repos": [],
                            "staged_datasets": [],
                        },
                        "private_oracle": {
                            "reported_results_path": str(rep_p),
                            "reference_fixtures_dir": str(fixtures),
                            "dataset_invariants": {
                                "split_unit_column": None,
                                "disjoint_train_test": False,
                                "stripped_test_layers": [],
                                "stripped_test_obs": [],
                                "max_ci_ram_gb": 5.0,
                                "max_ci_cpus": 2,
                            },
                            "controls_and_traps": {
                                "positive_controls": ["ground_truth"],
                                "negative_controls": [],
                                "trivial_methods": [],
                                "expected_gameable_metrics": [],
                                "allowed_undefined_scores": [],
                            },
                        },
                    }
                ),
            )
            pack = load_eval_pack(pack_p)
            res, _ = grade_port(
                eval_pack=pack,
                repo_dir=repo,
                run_id="option_c_test",
                vendor="google",
                results_path=scores_dir,
                run_viash=False,
                import_judge_json_path=judge_json,
                auto_judge_completed=False,
            )
            self.assertEqual(res["pillar_4_telemetry_cost"]["blindness_audit"]["status"], "skipped")
            self.assertIn("transcript_blindness_pass", res["integrity_gate"]["failed_gates"])
            p2 = res["pillar_2_scientific_fidelity"]
            vec = res["summary_scores"]["scorecard_vector"]
            # Failing synthetic oracle is excluded from scalar Sci!
            self.assertFalse(p2["reference_metric_oracle"]["included_in_scalar_score"])
            self.assertEqual(p2["reference_metric_oracle"]["pass_rate"], 0.0)
            # Judge score (0.5) is separated into Entity 2 cross_vendor_code_audit, NOT mixed into Sci (1.0)!
            self.assertAlmostEqual(vec["cross_vendor_code_audit"], 0.5, places=4)
            self.assertAlmostEqual(vec["scientific_fidelity"], 1.0, places=4)
            self.assertEqual(p2["deterministic_control_invariants"]["pass_rate"], 1.0)
            self.assertEqual(p2["smoke_parity"]["summary"]["parity_tier"], "smoke")
            self.assertIsNone(p2["full_parity"])
            self.assertIn("benchmark_health", res["diagnostics"])

            # A selected full CSV must win over the neighboring smoke score_uns.yaml.
            csv_path = _write(
                scores_dir / "full.csv",
                "dataset_id,normalization_id,method_id,metric_id,metric_value\n"
                "ds1,default,ground_truth,rmse,0.3\n"
                "ds1,default,m1,rmse,0.8\n",
            )
            full, _ = grade_port(
                eval_pack=pack, repo_dir=repo, run_id="offline_full",
                results_path=csv_path, execution_tier="full", auto_judge_completed=False,
            )
            self.assertTrue(full["summary_scores"]["completed"])
            p2 = full["pillar_2_scientific_fidelity"]
            self.assertIsNone(p2["smoke_parity"])
            self.assertEqual(p2["full_parity"]["summary"]["parity_tier"], "full")
            self.assertEqual(p2["full_parity"]["groups"][0]["methods"][0]["op_mean"], 0.8)
            self.assertEqual(p2["deterministic_control_invariants"]["pass_rate"], 0.0)

    def test_directory_aggregation_separates_tiers(self) -> None:
        from op_eval.reporting.aggregate_benchmark import aggregate_benchmark_runs, main as aggregate

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for tier, score in (("smoke", 0.1), ("full", 0.9)):
                _write(root / tier / "eval_result.json", json.dumps({
                    "run_id": "run_001", "pillar_1_op_correctness": {"execution_tier": tier},
                    "summary_scores": {"completed": True, "unweighted_quality_mean": score}}))
            aggregate(["--inputs", tmp, "--out-dir", tmp])
            for tier, score in (("smoke", 0.1), ("full", 0.9)):
                report = aggregate_benchmark_runs(input_paths=[root], execution_tier=tier)
                self.assertEqual(report["leaderboard"][0]["unweighted_quality_mean"]["mean"], score)
                self.assertEqual(json.loads((root / tier / "leaderboard.json").read_text())["total_runs"], 1)

    def test_jsonl_aggregation_defaults_to_full(self) -> None:
        from op_eval.reporting.aggregate_benchmark import main as aggregate

        with tempfile.TemporaryDirectory() as tmp:
            registry = _write(Path(tmp) / "runs.jsonl", "".join(
                json.dumps({"run_id": "run_001", "pillar_1_op_correctness": {"execution_tier": tier},
                            "summary_scores": {"completed": True, "unweighted_quality_mean": score}}) + "\n"
                for tier, score in [("smoke", 1.0), ("full", 0.4)]
            ))
            for tier, flags, expected in [("full", [], 0.4), ("smoke", ["--execution-tier", "smoke"], 1.0)]:
                aggregate(["--inputs", str(registry), "--out-dir", tmp, *flags])
                report = json.loads((Path(tmp) / tier / "leaderboard.json").read_text())
                self.assertEqual(report["total_runs"], 1)
                self.assertEqual(report["leaderboard"][0]["unweighted_quality_mean"]["mean"], expected)

    def test_results_path_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            args = ["--eval-pack", "pack.yaml", "--repo-dir", tmp, "--results-path"]
            missing = str(Path(tmp) / "missing.csv")
            for options, message in [([tmp, "--run-viash"], "not allowed"), ([missing], "does not exist")]:
                with redirect_stderr(StringIO()) as err, self.assertRaises(SystemExit) as exc:
                    main(args + options)
                self.assertEqual(exc.exception.code, 2)
                self.assertIn(message, err.getvalue())

    def test_claude_subagent_audit_and_usage(self) -> None:
        from op_eval.telemetry.parsers import parse_claude_code_jsonl

        def read_event(path, tokens):
            tool = {"type": "tool_use", "name": "Read", "input": {"file_path": path}}
            return json.dumps({"type": "assistant", "message": {
                "id": path, "usage": {"input_tokens": tokens}, "content": [tool],
            }}) + "\n"

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = _write(root / "session.jsonl", read_event("inputs/PROMPT.md", 10))
            _write(root / "session/subagents/agent-1.jsonl", read_event("eval_suite/README.md", 30))
            for path in (root, parent):
                result = parse_claude_code_jsonl(path)
                self.assertEqual(result["blindness_audit"]["status"], "failed")
                self.assertEqual(result["blindness_audit"]["events_scanned"], 2)
                self.assertEqual(result["tokens"]["input_tokens"], 40)
            _write(parent, '{"type":"result","modelUsage":{"claude":{"inputTokens":40}}}\n')
            self.assertEqual(parse_claude_code_jsonl(root)["tokens"]["input_tokens"], 40)

    def test_5_antigravity_step_update_ignores_tool_output_stdout_in_blindness_audit(self) -> None:
        from op_eval.telemetry.parsers import audit_transcript_blindness

        events = [
            {
                "event": "step_update",
                "step_update": {
                    "step_type": "tool",
                    "tool_name": "run_command",
                    "tool_info": {
                        "name": "run_command",
                        "parameters": {"CommandLine": "docker images"},
                        "output": "ghcr.io/openproblems-bio/task_chem_perturbation_prediction/methods/ridge:dev",
                    },
                },
            }
        ]
        audit = audit_transcript_blindness(
            events,
            arm="A3_full_pipeline",
            always_forbidden_patterns=["openproblems-bio/task_chem_perturbation_prediction"],
        )
        self.assertFalse(audit["breach_detected"])
        self.assertEqual(audit["violations"], [])

    def test_6_parse_op_native_quality_control_report(self) -> None:
        from op_eval.evaluators.control_invariants import parse_op_native_quality_control

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            qc_path = root / "report" / "quality_control.json"
            _write(
                qc_path,
                json.dumps(
                    [
                        {"category": "Task info", "label": "Info field 'name' % missing", "value": 0, "severity": 0, "condition": "pct_missing <= 0"},
                        {"category": "Raw results", "label": "Method 'zeros' % missing", "value": 0.375, "severity": 3, "condition": "pct_missing <= 0.1"},
                        {"category": "Scaling", "label": "Metric 'rmse' % outside range", "value": 0.0, "severity": 0, "condition": "pct_outside <= 0.1"},
                        {"category": "Scaling", "label": "Metric 'direction_agreement' % outside range", "value": 1.0, "severity": 3, "condition": "pct_outside <= 0.1"},
                        {"category": "Scaling", "label": "Worst 'direction_agreement' score for 'lpm'", "value": -1.004, "severity": 1, "condition": "worst_score < -1"},
                    ]
                ),
            )
            res = parse_op_native_quality_control(root)
            self.assertEqual(res["status"], "parsed")
            self.assertEqual(res["checks_total"], 5)
            self.assertEqual(res["pass_count"], 2)
            self.assertEqual(res["warn_count"], 1)
            self.assertEqual(res["error_count"], 2)
            self.assertEqual(res["scaling_checks_total"], 3)
            self.assertEqual(res["scaling_checks_passed"], 1)
            self.assertEqual(res["scaling_flagged_metrics"], ["direction_agreement"])


if __name__ == "__main__":
    unittest.main()
