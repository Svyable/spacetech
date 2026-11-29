import json
from datetime import datetime, timedelta, timezone
import pytest
from spacetech.radiation import Observation, digest, forecast_at, hindcast, issue, parse, score


def series():
    start = datetime(2024, 5, 10, tzinfo=timezone.utc)
    return [Observation(start + timedelta(minutes=i * 5), 18, float(i))
            for i in range(100)]


def test_parse_filters_and_conflicting_duplicate():
    row = {"time_tag": "2024-05-10T00:00:00Z", "satellite": 18,
           "energy": ">=10 MeV", "flux": 2.5}
    assert len(parse(json.dumps([row, row, dict(row, energy=">=50 MeV"),
                                 dict(row, flux=-1)]))) == 1
    with pytest.raises(ValueError, match="conflicting"):
        parse(json.dumps([row, dict(row, flux=3)]))


def test_future_data_never_changes_forecast():
    obs = series()
    origin = obs[20]
    assert forecast_at(obs, origin, 60) == forecast_at(obs[:21], origin, 60)


def test_issue_and_exact_timestamp_scoring():
    obs = series()
    origin = obs[20].time
    recorded = issue(obs[:21], "a" * 64, origin, origin + timedelta(minutes=1), "abc")
    assert digest(recorded) == digest(json.loads(json.dumps(recorded)))
    result = score(recorded, obs, obs[-1].time)
    assert result["results"][0]["status"] == "scored"
    assert result["results"][0]["actual_pfu"] == 32
    wrong_sat = [Observation(o.time, 19, o.flux) for o in obs]
    assert score(recorded, wrong_sat, obs[-1].time)["results"][0]["status"] == "missing_exact_same_satellite_truth"
    assert score(recorded, obs, origin)["results"][0]["status"] == "pending"


def test_stale_feed_fails_closed():
    obs = series()
    with pytest.raises(ValueError, match="stale"):
        issue(obs, "a" * 64, obs[-1].time + timedelta(minutes=30),
              obs[-1].time + timedelta(minutes=31), "abc")


def test_replay_uses_matched_truth():
    obs = series()
    r = hindcast(obs, obs[-1].time)
    assert r["mode"] == "observation_time_replay_not_live_forecast"
    assert r["horizons"]["60"]["origins"] == 83
    assert r["horizons"]["60"]["models"]["persistence"]["mae_pfu"] == 12
