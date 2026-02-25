# Hyperscaler Data Center Tracker v2.0

Interactive Streamlit dashboard tracking U.S. AI compute data center construction by Meta, Amazon (AWS), Microsoft, Google, Oracle/Stargate, xAI, CoreWeave, and Lambda.

## What's New in v2.0

- **Refocused on AI Compute**: Removed Apple (iCloud/storage focus), added CoreWeave and Lambda as pure-play AI/GPU compute providers
- **Expanded Dataset**: 66 projects across 26 states, 8 companies, ~$215B Phase 1 / ~$290B total estimated investment
- **Phase-Segmented Financials**: Phase 1 vs. total estimated investment tracked separately
- **Energy & Power Tab**: Power source mix, utility partners, dedicated power plant construction, filing status
- **Municipal & Approvals Tab**: Zoning status, tax incentive details, bond issuances, community opposition tracking
- **Data Quality**: Confidence scoring (high/medium/low), source URLs, last_updated, 90-day staleness alerts
- **Project Deep Dive Tab**: Searchable project lookup with full detail, stale project alerts
- **Enhanced Export**: Excel now includes Municipal Details and Energy & Power sheets

## Quick Start

```
pip install -r requirements.txt
python -m streamlit run app.py
```

Or double-click `run.bat` on Windows.

## Companies Tracked

| Company | Focus | Projects |
|---------|-------|----------|
| Meta | AI training clusters (Hyperion, Prometheus) | 16 |
| Google | AI/cloud hybrid | 14 |
| Amazon (AWS) | AI/cloud hybrid | 10 |
| Microsoft | AI/cloud hybrid | 8 |
| Oracle / Stargate | Stargate JV (SoftBank, OpenAI) | 7 |
| CoreWeave | Pure-play GPU cloud (NASDAQ: CRWV) | 6 |
| Lambda | Pure-play GPU cloud | 4 |
| xAI | Colossus AI supercomputer | 1 |

## Updating Data

Edit `data_centers_v2.csv` directly. Always update the `last_updated` field when modifying a row. The dashboard flags projects not updated in 90+ days.

## v2.0 Changes from v1.1

- Removed 6 Apple projects (iCloud/storage, not AI training infrastructure)
- Added 6 CoreWeave projects (Lancaster PA, Kenilworth NJ, Plano TX, Muskogee OK, Ellendale ND, Chester VA)
- Added 4 Lambda projects (Kansas City MO, San Francisco CA, Allen TX, Los Angeles CA)
- Updated company color palette: Apple gray → CoreWeave purple (#7B2FBE) + Lambda orange (#FF6B35)
- CSV filename changed to `data_centers_v2.csv` (backward compatible with `data_centers.csv`)
