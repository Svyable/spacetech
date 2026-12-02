# Prospective evidence audit

The hourly GEO proton research workflow now publishes coverage.json. It aggregates the current and up to 20 recent successfully downloaded run artifacts, verifies forecast SHA-256 digests, and recomputes errors from the recorded prediction and matched observation. Duplicate forecast/target records are counted once; conflicting actual values are excluded. Missing truth, due targets with no score, conflicts and pending targets are reported separately.

The report is not a complete ledger: schedule gaps, unavailable artifacts, source corrections, and retention limit its coverage. Score batches without a corresponding available forecast are counted and ignored. The report does not authenticate upstream NOAA data or independently prove the creation time of forecasts. Metrics pool model revisions, identify the revisions present, and report sample counts rather than asserting model superiority. They refer only to GOES geostationary solar proton flux, not local SAA radiation, dose, spacecraft fault risk or safe-mode control.

Run locally against extracted artifact directories:

    python -m spacetech.evidence --directory prior --directory evidence --output coverage.json

Inspect the latest successful GOES research evidence workflow artifact and its coverage.json; compare prospective scores separately from replay.json. Do not interpret an absence of observed exceedances as evidence of storm forecasting skill.
