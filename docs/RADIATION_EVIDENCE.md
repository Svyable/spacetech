# Radiation evidence factory — phase 1

## What this measures

NOAA GOES >=10 MeV integral proton flux (pfu), observed at GEO. This is a
solar radiation environment indicator, NOT local trapped inner-belt flux,
absorbed dose, single-event upset probability, or a spacecraft safe-mode
decision. The baseline forecasts are deliberately simple and are not PINNs.

Sources:
- NOAA product definition: https://www.spaceweather.gov/products/goes-proton-flux
- Public feed: https://services.swpc.noaa.gov/json/goes/primary/integral-protons-7-day.json
- LEO particle archive candidate: https://www.ncei.noaa.gov/products/poes-metop-space-environment-monitor

## Run locally
Install with `pip install -e '.[dev]'`, run `pytest -q`, and then:
`python -m spacetech.radiation_cli --output evidence --revision "$(git rev-parse HEAD)"`.

The workflow schedules hourly attempts (not guaranteed on-time delivery).
Each successful run uploads a 90-day-retention GitHub Actions artifact with
a prospective prediction record, observation-time rolling replay and scores
of available recent prior artifacts. Scores can recur; deduplicate by
forecast SHA-256 + target UTC + model. Retain missing/pending status rather
than treating absence as a negative event. Artifact timestamps and digests
provide audit evidence, not immutable or independently notarized proof.
Source bytes are hashed but not redistributed; archive authorized raw
snapshots separately if exact reproduction is needed. Primary spacecraft
changes and revised source measurements can prevent exact scoring. No
test data are used for fitting model parameters.

## Next research gates

1. Confirm actual scheduled workflow execution, source schema, source
   publication latency and coverage; track skipped/failed runs.
2. Freeze a benchmark protocol before model tuning; use disjoint events
   and a prospective holdout. Retain independent evidence off GitHub.
3. Ingest LEO particle observations with energy/channel, pitch angle,
   instrument response, quality flags and ephemeris. Evaluate archived
   environmental flux estimates only against matched LEO observations.
4. Validate scientific assumptions and uncertainty with independent data
   before claiming SAA prediction skill. No safety-critical integration,
   autonomous spacecraft commands, TRL claims, or buyer commitments.

The existing geomagnetic workbench remains a separate track. Do not
interpret proton flux scores as magnetic navigation performance.
