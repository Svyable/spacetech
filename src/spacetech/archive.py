"""Read-only, local scientific archive inventory. No operational model."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def text_value(value):
    """Bounded, JSON-compatible metadata representation."""
    if hasattr(value, "tolist"):
        value = value.tolist()
    return str(value)[:4096]


def inspect_netcdf(path, source_url, dataset_id, rights_status, rights_reference):
    """Inventory dimensions and metadata, not data arrays or derived flux."""
    from netCDF4 import Dataset

    path = Path(path)
    if urlsplit(source_url).scheme != "https" or not urlsplit(source_url).hostname:
        raise ValueError("source must be an HTTPS URL")
    if not dataset_id.strip() or not rights_reference.strip():
        raise ValueError("dataset identifier and rights reference required")
    if rights_status not in {"unreviewed", "research_only", "reviewed_for_intended_use"}:
        raise ValueError("unrecognized rights status")
    initial = sha256_file(path)
    size = path.stat().st_size
    attrs = ("units", "long_name", "standard_name", "calendar", "_FillValue",
             "missing_value", "valid_min", "valid_max", "valid_range",
             "scale_factor", "add_offset", "flag_values", "flag_masks",
             "flag_meanings", "ancillary_variables", "coordinates")
    groups = {}

    def inspect(group):
        variables = {}
        for name, variable in sorted(group.variables.items()):
            variables[name] = {
                "dimensions": list(variable.dimensions),
                "shape": list(variable.shape),
                "dtype": str(variable.dtype),
                "attributes": {key: text_value(variable.getncattr(key))
                               for key in attrs if key in variable.ncattrs()},
            }
        groups[group.path] = {
            "dimensions": {name: len(dim) for name, dim in sorted(group.dimensions.items())},
            "variables": variables,
            "attribute_names": sorted(group.ncattrs()),
        }
        for child in group.groups.values():
            inspect(child)

    with Dataset(path, "r") as data:
        data_model = data.data_model
        inspect(data)
    if sha256_file(path) != initial or path.stat().st_size != size:
        raise ValueError("archive changed during inspection")
    return {
        "schema": 1,
        "kind": "netcdf_metadata_inventory_not_scientific_validation",
        "dataset_id": dataset_id,
        "source_url": source_url,
        "local_name": path.name,
        "sha256": initial,
        "bytes": size,
        "data_model": data_model,
        "rights": {"status": rights_status, "reference": rights_reference,
                   "assertion": "caller_supplied_not_independently_verified"},
        "groups": groups,
        "limitations": [
            "No measurement values read or interpreted.",
            "Metadata presence does not establish usable quality flags or valid calibration.",
            "No inference of flux, dose, spacecraft risk, or commercial reuse permission.",
        ],
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--source-url", required=True)
    p.add_argument("--dataset-id", required=True)
    p.add_argument("--rights-status", choices=("unreviewed", "research_only",
                   "reviewed_for_intended_use"), default="unreviewed")
    p.add_argument("--rights-reference", required=True)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args(argv)
    if args.archive.resolve() == args.output.resolve():
        p.error("output cannot overwrite the source archive")
    report = inspect_netcdf(args.archive, args.source_url, args.dataset_id,
                            args.rights_status, args.rights_reference)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True,
                           allow_nan=False) + chr(10))


if __name__ == "__main__":
    main()
