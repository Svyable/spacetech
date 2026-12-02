# Independent archive intake: phase 1

The current GOES research evidence covers geostationary solar proton flux.
It cannot substitute for measurements made by other instruments in other
orbital environments.

## Source registry

- NOAA NCEI POES/MetOp SEM: https://www.ncei.noaa.gov/products/poes-metop-space-environment-monitor
- Dataset citation/metadata: https://www.ncei.noaa.gov/access/metadata/landing-page/bin/iso?id=gov.noaa.ngdc.sem%3Apoes_sem_g00188
- NASA SPDF/CDAWeb: https://spdf.gsfc.nasa.gov/

NCEI documents processed Level 1b NetCDF files and instrument response
documentation, as well as archive correction notices. NOAA's remaining POES
SEM-2 collection ended 2025-06-16 at 18:00 UTC. The notice states MetOp-B
and MetOp-C would continue: https://www.ncei.noaa.gov/node/7851 .
Confirm current mission coverage rather than assuming continued availability.

## Local read-only inspection

Install with:

    python -m pip install -e '.[archive,dev]'

Inspect a locally acquired archive file with:

    python -m spacetech.archive ./archive.nc --source-url 'https://example.org/archive.nc' --dataset-id 'replace-with-provider-id' --rights-status unreviewed --rights-reference 'replace-with-provider-terms-url' --output inventory.json

The example URLs/IDs are placeholders, not a real dataset. This tool reads
NetCDF metadata only, hashes the actual file, inventories nested groups,
dimensions, units, fill values, packing metadata and flags when present,
and records the operator's rights assertion. It does not verify that assertion.
It does not download, convert, redistribute or interpret measurement arrays.

## Acceptance gates before scientific analysis

- Record actual source file URL, immutable hash, release/version and provider citation.
- Review the specific product's response functions, units, flags, calibration and
  relevant errata. Missing metadata must not be treated as valid observations.
- Keep distinct instrument channels and processing versions separate.
- Record corrections and exclusions, and independently reproduce a small
  historical analysis against provider documentation.
- Obtain separate permission or documented reuse rights where necessary.

No local archive from NOAA/NASA has been inspected in this implementation.
CI uses a small synthetic NetCDF file to test the inventory tool. No
scientific validation, radiation-risk model or safety control is delivered.
