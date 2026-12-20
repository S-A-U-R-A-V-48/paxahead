# Data and reproducibility

The included file `united.parquet` is an aggregated monthly analysis table. It contains 93,826 United route-months, 4,582 distinct directions before the eligibility screen and 116 observed calendar months. The table spans January 2015 to August 2026, excluding 2020 and 2021. The project contains no booking records or traveler identifiers.

## Source trail

- The [Bureau of Transportation Statistics T-100 tables](https://www.transtats.bts.gov/tables.asp?QO_VQ=EED&QO_anzr=Nv4) describe segment-level passengers and capacity. Use **Domestic Segment (U.S. Carriers)** if downloading manually.
- For this snapshot the annual files came from [Unison Consulting’s public AirportData mirror](https://github.com/Unison-Consulting-Inc/AirportData/tree/master/t100_seg) of the combined T-100 Segment table. The download command reads the annual `t100_seg_YYYY.parquet` files. The mirror can be revised. [Source manifest](united.sources.json) records original file names, SHA-256 digests, row counts and processing diagnostics. Do not use the airport-quarter files ending in `_aggregated`.
- Usage follows the [T-100 data dictionary](https://www.transtats.bts.gov/DL_SelectFields.aspx?QO_fu146_anzr=Nv4+Pn44vr45&gnoyr_VQ=FIM). The clock matters. [BTS release history](https://www.transtats.bts.gov/releaseinfo.asp) shows that completed operational figures arrive after the month ends.

## Processing

1. Read one annual file at a time for 2015–19 and 2022–26. The ten annual files held 4,890,185 raw rows including international records and other service types. Remove fully duplicated rows before aggregating aircraft. The 2026 cutoff is August.
2. Keep domestic U.S. carrier segments (`DATA_SOURCE=DU`) and scheduled passenger/cargo service (`CLASS=F`). Aggregate separately by operating carrier, origin, destination and month. Reverse directions are distinct.
3. Exclude groups with zero seats, no operated departures or passenger counts above supplied seats. These checks removed 3,655 carrier-direction-month groups across carriers. Scheduled departures can be zero. Their completion ratio stays missing.
4. Compute seat share, route concentration, competing carrier totals and airport capacity across all retained carriers. The Herfindahl–Hirschman index here is the sum of squared seat shares on a 0–1 scale. Other operating carriers can include regional partners. Treat these variables as proxies for competition.
5. Keep `UA` and calculate monthly load as total passengers divided by total seats. UA does not include every United Express operation. `from_market` and `to_market` are city-market identifiers. The network predictors use directional traffic at departure and arrival airports respectively.

## Alternative official CSV workflow

If you need the direct BTS source, download complete annual **domestic segment** CSV files from the data dictionary link above. Export all fields so distinct aircraft records remain distinguishable. Unzip and rename the files `t100_seg_2015.csv` through `t100_seg_2019.csv`, then `t100_seg_2022.csv` through `t100_seg_2026.csv`. Place one per year in `raw`, with no Parquet of the same year. Use real comma-delimited headers. The raw fixed-format Data Bank text is a different input format.

The loader accepts upper or lower case with underscores. Required fields include `YEAR`, `MONTH`, `UNIQUE_CARRIER`, `ORIGIN`, `DEST`, `CLASS`, `PASSENGERS`, `SEATS`, `DEPARTURES_PERFORMED`, `DEPARTURES_SCHEDULED`, `DISTANCE`, `AIRCRAFT_TYPE`, `ORIGIN_CITY_MARKET_ID` and `DEST_CITY_MARKET_ID`. If the CSV lacks `DATA_SOURCE`, it must already be the domestic US carrier table.

```bash
python -m route_lab.prepare --raw raw --out scratch/official.parquet
python -m route_lab.train --panel scratch/official.parquet --out scratch/official
```

The project uses a fixed historical cutoff. To extend it, change the final year and month in `route_lab/prepare.py`, the split dates in `route_lab/train.py` and the period labels in the dashboards. Download a new vintage into its own directory, rerun the comparisons and update snapshot-specific tests. Raw files and model binaries stay outside Git by default.
