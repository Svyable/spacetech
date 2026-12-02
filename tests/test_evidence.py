from datetime import datetime, timedelta, timezone
import copy
import pytest

from spacetech.evidence import summarize
from spacetech.radiation import Observation, digest, issue, score


def sample():
    t = datetime(2024, 5, 10, tzinfo=timezone.utc)
    obs = [Observation(t + timedelta(minutes=5*i), 18, float(i)) for i in range(100)]
    origin = obs[20].time
    record = issue(obs[:21], "a"*64, origin, origin+timedelta(minutes=1), "abc")
    payload = {"forecast": record, "sha256": digest(record)}
    now = obs[-1].time
    return payload, {"scores": [score(record, obs, now)]}, now


def test_duplicates_do_not_inflate_metrics():
    p, s, now = sample()
    report = summarize([p, p], [s, s], now)
    assert report["unique_forecasts"] == 1
    h = report["horizons"]["60"]
    assert h["scored"] == 1
    assert h["models"]["persistence"]["mae_pfu"] == 12
    assert h["observed_threshold_exceedances"] == 1
    assert h["scored_fraction_of_due"] == 1


def test_conflicting_truth_is_excluded():
    p, s, now = sample()
    revised = copy.deepcopy(s)
    revised["scores"][0]["results"][0]["actual_pfu"] += 1
    h = summarize([p], [s, revised], now)["horizons"]["60"]
    assert h["conflicting_truth"] == 1
    assert h["scored"] == 0
    assert h["models"] == {}


def test_missing_and_pending_are_not_zero_errors():
    p, s, now = sample()
    h = summarize([p], [], now)["horizons"]["60"]
    assert h["no_score"] == 1
    assert h["models"] == {}
    h = summarize([p], [], datetime.fromisoformat(p["forecast"]["issued_utc"]))["horizons"]["60"]
    assert h["pending"] == 1
    assert h["scored_fraction_of_due"] is None


def test_reject_tampered_digest_and_future_score():
    p, s, now = sample()
    bad = copy.deepcopy(p)
    bad["forecast"]["satellite"] = 19
    with pytest.raises(ValueError, match="digest"):
        summarize([bad], [], now)
    with pytest.raises(ValueError, match="future score"):
        summarize([p], [s], now - timedelta(minutes=1))


def test_recompute_errors_instead_of_trusting_saved_metric():
    p, s, now = sample()
    s["scores"][0]["results"][0]["models"]["persistence"]["absolute_error_pfu"] = 0
    assert summarize([p], [s], now)["horizons"]["60"]["models"]["persistence"]["mae_pfu"] == 12
