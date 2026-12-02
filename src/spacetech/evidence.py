"""Audit and summarize recorded GOES research evidence, without issuing forecasts."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path

from .radiation import digest, utc


def summarize(forecasts, score_batches, as_of):
    """Deduplicate records, require matched truth and expose missing coverage.

    Conflicting observed values are excluded, not silently overwritten. Scores
    are recomputed from the original prediction and recorded observation.
    Evidence is limited to the supplied artifact window.
    """
    records = {}
    for payload in forecasts:
        record = payload["forecast"]
        key = payload["sha256"]
        if digest(record) != key:
            raise ValueError("forecast digest mismatch")
        if record["target"] != "GOES_GEO_integral_proton_flux_ge_10MeV":
            raise ValueError("unexpected target")
        if utc(record["retrieved_utc"]) > utc(record["issued_utc"]):
            raise ValueError("invalid retrieval ordering")
        if utc(record["issued_utc"]) > as_of:
            raise ValueError("future issue timestamp")
        records[key] = record

    truths = defaultdict(set)
    unknown = 0
    missing = set()
    for batch in score_batches:
        for scored in batch["scores"]:
            key = scored["forecast_sha256"]
            if key not in records:
                unknown += 1
                continue
            time_scored = utc(scored["scored_at_utc"])
            if time_scored > as_of:
                raise ValueError("future score timestamp")
            expected = {p["target_utc"] for p in records[key]["predictions"]}
            for row in scored["results"]:
                t = row["target_utc"]
                if t not in expected:
                    raise ValueError("unknown target in matched score")
                ident = (key, t)
                if row["status"] == "missing_exact_same_satellite_truth":
                    missing.add(ident)
                if row["status"] != "scored":
                    continue
                if utc(t) > time_scored:
                    raise ValueError("score precedes target")
                value = row["actual_pfu"]
                if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                    raise ValueError("invalid actual flux")
                truths[ident].add(float(value))

    groups = {}
    for key, record in sorted(records.items()):
        seen = set()
        for p in record["predictions"]:
            target = p["target_utc"]
            if target in seen:
                raise ValueError("duplicate target in forecast")
            seen.add(target)
            if utc(target) <= utc(record["issued_utc"]):
                raise ValueError("non-prospective target")
            horizon = p["lead_minutes_from_observation"]
            group = groups.setdefault(horizon, {
                "issued": 0, "pending": 0, "scored": 0,
                "missing_truth": 0, "no_score": 0, "conflicting_truth": 0,
                "observed_threshold_exceedances": 0, "revisions": set(),
                "errors": defaultdict(list),
            })
            group["issued"] += 1
            group["revisions"].add(record["model_revision"])
            ident = (key, target)
            if utc(target) > as_of:
                group["pending"] += 1
            elif len(truths[ident]) > 1:
                group["conflicting_truth"] += 1
            elif not truths[ident]:
                group["missing_truth" if ident in missing else "no_score"] += 1
            else:
                actual = next(iter(truths[ident]))
                group["scored"] += 1
                group["observed_threshold_exceedances"] += int(actual >= 10)
                for model, pred in p["flux_pfu"].items():
                    if not isinstance(pred, (int, float)) or not math.isfinite(pred) or pred < 0:
                        raise ValueError("invalid predicted flux")
                    group["errors"][model].append((
                        abs(pred - actual), abs(math.log1p(pred) - math.log1p(actual))
                    ))
    for g in groups.values():
        errors = g.pop("errors")
        g["model_revisions"] = sorted(g.pop("revisions"))
        eligible = g["issued"] - g["pending"]
        g["scored_fraction_of_due"] = g["scored"] / eligible if eligible else None
        g["models"] = {
            name: {"n": len(e), "mae_pfu": sum(x[0] for x in e) / len(e),
                   "mean_absolute_log1p_error": sum(x[1] for x in e) / len(e)}
            for name, e in sorted(errors.items())
        }
    return {
        "schema": 1, "mode": "prospective_artifact_window_research_only",
        "as_of_utc": as_of.isoformat(), "unique_forecasts": len(records),
        "score_records_without_available_forecast": unknown,
        "horizons": {str(h): g for h, g in sorted(groups.items())},
        "limitations": [
            "Limited artifact window; not a complete or immutable ledger.",
            "Source observation revisions can create conflicting truth.",
            "Metrics pool model revisions and may not be paired if model sets change.",
            "GEO solar proton flux only; not SAA, dose, or flight safety evidence.",
        ],
    }


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", action="append", type=Path, required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    forecasts, batches = [], []
    for root in args.directory:
        forecasts.extend(json.loads(p.read_text()) for p in sorted(root.rglob("forecast.json")))
        batches.extend(json.loads(p.read_text()) for p in sorted(root.rglob("scores.json")))
    result = summarize(forecasts, batches, datetime.now(timezone.utc))
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + chr(10))
    print(json.dumps(result, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
