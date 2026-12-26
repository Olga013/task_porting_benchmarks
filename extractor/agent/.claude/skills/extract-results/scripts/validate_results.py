"""Check for duplicates and verify each value and experiment against its source cell."""
import json
import math

from extract_lib import REFERENCE_ORIGINS, output, read_table, sha256

results = json.loads((output / "reported_results.json").read_text())
seen = set()
for group in results["rankings"]:
    if not isinstance(group.get("maximize"), bool):
        raise SystemExit(f"{group['metric_id']}: maximize must be true or false")
    for entry in group["entries"]:
        key = (group["dataset_id"], group["split"], group["metric_id"],
               entry["method_id"], entry.get("paramset_name") or "default")
        if entry.get("origin") not in REFERENCE_ORIGINS:
            raise SystemExit(f"{key}: expected origin in {REFERENCE_ORIGINS}")
        if key in seen:
            raise SystemExit(f"Duplicate result: {key}")
        seen.add(key)

        source = entry["provenance"]
        cell = source["table_locator"]
        rows = read_table(source["file_path"])
        if source.get("sha256") != sha256(source["file_path"]):
            raise SystemExit(f"{key}: missing or incorrect source SHA-256")
        index = cell["row_index"]
        if not 1 <= index <= len(rows):
            raise SystemExit(f"{key}: invalid source row {index}")
        row = rows[index - 1]
        labels = {
            "split": group["split"],
            "dataset_id": group["dataset_id"],
            "method_id": entry["method_id"],
            "metric_id": group["metric_id"],
            "paramset_name": entry.get("paramset_name"),
        }
        for field, expected in labels.items():
            column = field if field in row else field.removesuffix("_id")
            if column not in row:
                # Wide tables may use the metric, split or configuration as a header.
                if expected and expected in row and cell["column_name"] != expected:
                    raise SystemExit(f"{key}: expected source column {expected!r}, got {cell['column_name']!r}")
                continue
            actual = (row[column] or "").strip()
            if field == "dataset_id" and expected == f"{actual}_{group['split']}":
                continue
            if field == "paramset_name" and not expected and actual in ("", "default"):
                continue
            if actual != str(expected):
                raise SystemExit(f"{key}: source row {index} identifies {field} {actual!r}")
        raw = row[cell["column_name"]]
        value = entry["value"]
        if type(value) not in (int, float) or not math.isfinite(value):
            raise SystemExit(f"{key}: expected a finite number")
        if raw != source["target_text"] or float(raw) != value:
            raise SystemExit(f"{key}: reported {value}, quoted {source['target_text']}, source {raw}")
        if "sd" in entry or "sd_column" in cell:
            sd_column = cell.get("sd_column")
            if not sd_column or sd_column not in row or sd_column == cell["column_name"]:
                raise SystemExit(f"{key}: missing or invalid SD source column")
            sd = entry.get("sd")
            if type(sd) not in (int, float) or not math.isfinite(sd) or sd < 0:
                raise SystemExit(f"{key}: expected a finite, non-negative SD")
            if float(row[sd_column]) != sd:
                raise SystemExit(f"{key}: SD mismatch")

if not seen:
    raise SystemExit("No results to verify")
print(f"Verified {len(seen)} results")
