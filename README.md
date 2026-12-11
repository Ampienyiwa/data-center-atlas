# U.S. Data Center Atlas

A three-page static site (no build step): operating data centers, local moratoria/bans/zoning rules by county, and a distance-and-timing analysis of local backlash.

- `index.html` loads D3 and topojson-client from cdnjs and reads the JSON files next to it.
- `scripts/` holds the data prep and analysis (`prep.py`, `analyze.py`, `cent.mjs`) that produce `facilities.json`, `policies.json` and `backlash2.json` from the two source CSVs.

## Data sources
- FracTracker Alliance, *Data Centers Identified by FracTracker Alliance*. Data provided by FracTracker Alliance (2026). Accessed via https://www.fractracker.org/data-centers/ (non-commercial use with credit; see the sheet's README tab for terms).
- Bridges, Lauren, Grace Gould, Catarina Coelho Herrera, Isabella Scoresone, and Jack Hauger. 2026. *The Data Center Policy Database*. https://doi.org/10.17613/PVSTG-4A775
- County and state boundaries: us-atlas (U.S. Census). Place locations: GeoNames via the geonamescache package (CC BY 4.0).

## Hosting on GitHub Pages
Settings → Pages → Deploy from a branch → `main` / (root).
