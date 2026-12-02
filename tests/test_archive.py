import hashlib
import json
import pytest

netcdf = pytest.importorskip("netCDF4")
from spacetech.archive import inspect_netcdf, main, sha256_file


def fixture(tmp_path):
    path = tmp_path / "example.nc"
    with netcdf.Dataset(path, "w") as ds:
        ds.createDimension("sample", 3)
        v = ds.createVariable("example_measurement", "f4", ("sample",), fill_value=-999.)
        v.units = "arbitrary_fixture_units"
        v.ancillary_variables = "quality"
        q = ds.createVariable("quality", "i1", ("sample",))
        q.flag_values = [0, 1]
        q.flag_meanings = "good bad"
        v[:] = [1, 2, -999]
        q[:] = [0, 0, 1]
        g = ds.createGroup("metadata")
        g.createDimension("n", 1)
    return path


def test_metadata_and_hash(tmp_path):
    path = fixture(tmp_path)
    report = inspect_netcdf(path, "https://example.org/file.nc", "fixture",
                           "unreviewed", "fixture only")
    assert report["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report["groups"]["/"]["dimensions"] == {"sample": 3}
    v = report["groups"]["/"]["variables"]["example_measurement"]
    assert v["attributes"]["ancillary_variables"] == "quality"
    assert v["attributes"]["_FillValue"] == "-999.0"
    assert "values" not in v
    assert report["groups"]["/metadata"]["dimensions"] == {"n": 1}
    assert report["rights"]["assertion"] == "caller_supplied_not_independently_verified"


def test_reject_missing_metadata_or_non_https(tmp_path):
    path = fixture(tmp_path)
    with pytest.raises(ValueError, match="HTTPS"):
        inspect_netcdf(path, "file:///tmp/data.nc", "fixture", "unreviewed", "note")
    with pytest.raises(ValueError, match="identifier"):
        inspect_netcdf(path, "https://example.org", "", "unreviewed", "note")
    with pytest.raises(ValueError, match="rights status"):
        inspect_netcdf(path, "https://example.org", "fixture", "licensed", "note")


def test_cli_writes_report_without_mutating_archive(tmp_path):
    path = fixture(tmp_path)
    before = sha256_file(path)
    args = [str(path), "--source-url", "https://example.org/file.nc",
            "--dataset-id", "fixture", "--rights-reference", "fixture only",
            "--output"]
    out = tmp_path / "report.json"
    main(args + [str(out)])
    assert json.loads(out.read_text())["sha256"] == before
    with pytest.raises(SystemExit):
        main(args + [str(path)])
    assert sha256_file(path) == before
