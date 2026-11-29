"""GOES solar proton research benchmark, not a local SAA or dose model.

The target is NOAA primary GOES >=10 MeV integral proton flux at GEO.
All predictions are research-only. No flight, orbit, or safe-mode commands.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import math
from statistics import median
from urllib.request import Request, urlopen

SOURCE = "https://services.swpc.noaa.gov/json/goes/primary/integral-protons-7-day.json"
CHANNEL = ">=10 MeV"
THRESHOLD = 10.0
HORIZONS = (60, 360)
MAX_BYTES = 8_000_000


def utc(s):
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class Observation:
    time: datetime
    satellite: int
    flux: float


def parse(raw):
    """Validate channel, timestamps and flux. Reject conflicting duplicates."""
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("expected NOAA JSON array")
    unique = {}
    for row in rows:
        if row.get("energy") != CHANNEL:
            continue
        try:
            t = utc(row["time_tag"])
            sat = int(row["satellite"])
            f = float(row["flux"])
        except (KeyError, ValueError, TypeError, OverflowError):
            continue
        if not math.isfinite(f) or f < 0 or sat <= 0:
            continue
        key = (t, sat)
        if key in unique and unique[key].flux != f:
            raise ValueError("conflicting duplicate observation")
        unique[key] = Observation(t, sat, f)
    return sorted(unique.values(), key=lambda o: (o.time, o.satellite))


def retrieve():
    req = Request(SOURCE, headers={"User-Agent": "SpaceTech-research/0.1"})
    with urlopen(req, timeout=30) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("feed exceeds maximum response size")
    retrieved = datetime.now(timezone.utc)
    return parse(raw), hashlib.sha256(raw).hexdigest(), retrieved


def forecast_at(obs, origin, horizon):
    """Use only observations at or before origin and the same satellite."""
    history = [o.flux for o in obs if o.satellite == origin.satellite
               and origin.time - timedelta(minutes=60) <= o.time <= origin.time]
    if len(history) < 6:
        return None
    return {
        "persistence": origin.flux,
        "trailing_median": median(history),
    }


def issue(obs, source_sha256, retrieved, issued, revision):
    """Issue forecasts only if source is fresh and target is in the future."""
    if issued < retrieved:
        raise ValueError("issue precedes retrieval")
    available = [o for o in obs if o.time <= retrieved]
    if not available:
        raise ValueError("no valid past observations")
    origin = available[-1]
    if issued - origin.time > timedelta(minutes=20):
        raise ValueError("stale GOES observation")
    if len({o.satellite for o in available if o.time == origin.time}) != 1:
        raise ValueError("ambiguous primary satellite at forecast origin")
    predictions = []
    for horizon in HORIZONS:
        target = origin.time + timedelta(minutes=horizon)
        if target <= issued:
            raise ValueError("forecast target must be strictly prospective")
        values = forecast_at(available, origin, horizon)
        if values is None:
            raise ValueError("insufficient same-satellite history")
        predictions.append({"lead_minutes_from_observation": horizon,
                            "target_utc": target.isoformat(), "flux_pfu": values})
    record = {
        "schema": 1, "target": "GOES_GEO_integral_proton_flux_ge_10MeV",
        "source": SOURCE, "source_sha256": source_sha256,
        "retrieved_utc": retrieved.isoformat(), "issued_utc": issued.isoformat(),
        "origin_utc": origin.time.isoformat(), "satellite": origin.satellite,
        "model_revision": revision, "research_only": True,
        "predictions": predictions,
    }
    return record


def digest(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True,
                          separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def score(record, obs, as_of):
    """Score exact timestamp and satellite only; never substitute nearby data."""
    if record["target"] != "GOES_GEO_integral_proton_flux_ge_10MeV":
        raise ValueError("wrong forecast target")
    if utc(record["retrieved_utc"]) > utc(record["issued_utc"]):
        raise ValueError("invalid retrieval/issue ordering")
    lookup = {(o.time, o.satellite): o.flux for o in obs if o.time <= as_of}
    results = []
    for p in record["predictions"]:
        target = utc(p["target_utc"])
        if target <= utc(record["issued_utc"]):
            raise ValueError("non-prospective target")
        actual = lookup.get((target, record["satellite"]))
        row = {"target_utc": p["target_utc"], "actual_pfu": actual}
        if target > as_of:
            row["status"] = "pending"
        elif actual is None:
            row["status"] = "missing_exact_same_satellite_truth"
        else:
            row["status"] = "scored"
            row["models"] = {}
            for name, prediction in p["flux_pfu"].items():
                if not math.isfinite(prediction) or prediction < 0:
                    raise ValueError("invalid forecast value")
                row["models"][name] = {
                    "absolute_error_pfu": abs(prediction - actual),
                    "absolute_log1p_error": abs(math.log1p(prediction) - math.log1p(actual)),
                    "threshold_squared_error": int((prediction >= THRESHOLD) != (actual >= THRESHOLD)),
                }
        results.append(row)
    return {"forecast_sha256": digest(record), "scored_at_utc": as_of.isoformat(),
            "research_only": True, "results": results}


def hindcast(obs, as_of):
    """Rolling-origin observation-time replay (not a true ingest-time backtest)."""
    past = [o for o in obs if o.time <= as_of]
    lookup = {(o.time, o.satellite): o.flux for o in past}
    summary = {}
    for horizon in HORIZONS:
        errors = {"persistence": [], "trailing_median": []}
        origins = 0
        for origin in past:
            truth = lookup.get((origin.time + timedelta(minutes=horizon), origin.satellite))
            if truth is None:
                continue
            values = forecast_at(past, origin, horizon)
            if values is None:
                continue
            origins += 1
            for name, prediction in values.items():
                errors[name].append((abs(prediction - truth),
                                     abs(math.log1p(prediction) - math.log1p(truth)),
                                     int((prediction >= THRESHOLD) != (truth >= THRESHOLD))))
        summary[str(horizon)] = {
            "origins": origins,
            "models": {name: {"mae_pfu": sum(x[0] for x in e) / len(e),
                              "mean_absolute_log1p_error": sum(x[1] for x in e) / len(e),
                              "threshold_error_rate": sum(x[2] for x in e) / len(e)}
                       for name, e in errors.items() if e},
        }
    return {"mode": "observation_time_replay_not_live_forecast",
            "research_only": True, "horizons": summary}
