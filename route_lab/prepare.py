"""Turn the annual T-100 records into one row per United direction and month."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np
import pandas as pd

from . import PANEL, ROOT

MIRROR = "https://raw.githubusercontent.com/Unison-Consulting-Inc/AirportData/master/t100_seg"
YEARS = [*range(2015, 2020), *range(2022, 2027)]
FLIGHT = ["month", "origin", "dest"]
TOTALS = ["passengers", "seats", "departures_performed", "departures_scheduled"]
REQUIRED = ["year", *FLIGHT, "unique_carrier", "class", *TOTALS, "distance",
            "aircraft_type", "origin_city_market_id", "dest_city_market_id"]


def get_year(folder, year, download):
    """Accept either the mirror's Parquet or a full domestic TranStats export."""
    path = folder / f"t100_seg_{year}.parquet"
    csv = folder / f"t100_seg_{year}.csv"
    if path.exists() and csv.exists():
        raise ValueError(f"Keep only one source for {year} in {folder}")
    if csv.exists():
        return csv
    if not path.exists():
        if not download:
            raise FileNotFoundError(f"Missing {path}. Pass --download or add the annual file.")
        print(f"Fetching {year} from the public AirportData mirror ...", flush=True)
        partial = path.with_suffix(".part")
        urlretrieve(f"{MIRROR}/{path.name}", partial)
        with partial.open("rb") as stream:
            if stream.read(4) != b"PAR1":
                raise ValueError(f"Download for {year} is not a Parquet file.")
        partial.replace(path)
    return path


def summarize(raw, year, domestic_csv=False, last_month=12):
    raw.columns = raw.columns.str.lower().str.strip()
    missing = set(REQUIRED) - set(raw.columns)
    if missing:
        raise ValueError(f"{year} is missing {sorted(missing)}. Check the T-100 segment fields.")
    if not raw.year.eq(year).all() or not raw.month.between(1, 12).all():
        raise ValueError(f"Unexpected year or month in the {year} file")
    count = len(raw)
    # Deduplicate before dropping aircraft fields. Two distinct aircraft can carry equal traffic.
    frame = raw.drop_duplicates()
    duplicates = count - len(frame)
    if "data_source" in frame:
        frame = frame[frame.data_source.eq("DU")]
    elif not domestic_csv:
        raise ValueError("Combined Parquet needs DATA_SOURCE to identify domestic US service.")
    frame = frame[frame["class"].eq("F") & frame.month.le(last_month)].copy()
    if frame[TOTALS].isna().any().any() or frame[TOTALS].lt(0).any().any():
        raise ValueError(f"Missing or negative traffic counts in {year}")
    frame["month"] = pd.to_datetime(dict(year=year, month=frame.month, day=1))
    legs = frame.groupby(["unique_carrier", *FLIGHT], as_index=False).agg(
        **{column: (column, "sum") for column in TOTALS},
        distance=("distance", "mean"), aircraft=("aircraft_type", "nunique"),
        from_market=("origin_city_market_id", "first"), to_market=("dest_city_market_id", "first")
    )
    # Exclude zero-capacity operations and conflicting passenger totals at the monthly level.
    bad = (legs.seats <= 0) | (legs.passengers > legs.seats) | (legs.departures_performed <= 0)
    stats = dict(year=year, raw_rows=count, duplicates=duplicates, bad_groups=int(bad.sum()))
    legs = legs[~bad].copy()
    legs.rename(columns={"departures_performed": "flights", "departures_scheduled": "scheduled"},
                inplace=True)
    # Compute route competition BEFORE selecting UA. Otherwise every route looks like a monopoly.
    route = legs.groupby(FLIGHT)
    legs["rival_count"] = route.seats.transform("size") - 1
    for name in ("passengers", "seats", "flights"):
        legs[f"other_{name}"] = route[name].transform("sum") - legs[name]
    legs["seat_share"] = legs.seats / route.seats.transform("sum")
    legs["hhi"] = legs.seat_share.pow(2).groupby([legs[k] for k in FLIGHT]).transform("sum")
    for airport, market in [("origin", "from_market"), ("dest", "to_market")]:
        station = legs.groupby(["month", airport])
        legs[f"{airport}_seats"] = station.seats.transform("sum")
        legs[f"{airport}_carriers"] = station.unique_carrier.transform("nunique")
        city = legs.groupby(["month", market]).seats.transform("sum")
        legs[f"{airport}_metro_share"] = legs[f"{airport}_seats"] / city
    ua = legs[legs.unique_carrier.eq("UA")].drop(columns="unique_carrier").copy()
    if ua.month.nunique() != last_month:
        raise ValueError(f"Expected {last_month} United months for {year}, found {ua.month.nunique()}")
    ua["route"] = ua.origin + "-" + ua.dest
    ua["load"] = ua.passengers / ua.seats
    for col in ua.select_dtypes(include=np.number):
        if col not in ("load", "distance", "hhi", "seat_share", "origin_metro_share", "dest_metro_share"):
            ua[col] = ua[col].astype("int64")
    return ua, {**stats, "ua_rows": len(ua), "months": last_month}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=ROOT / "raw")
    parser.add_argument("--download", action="store_true", help="Fetch missing annual files")
    parser.add_argument("--out", type=Path, default=PANEL)
    args = parser.parse_args()
    args.raw.mkdir(exist_ok=True, parents=True)
    frames, manifest = [], []
    for year in YEARS:
        path = get_year(args.raw, year, args.download)
        csv = path.suffix == ".csv"
        raw = pd.read_csv(path, low_memory=False) if csv else pd.read_parquet(path)
        ua, stats = summarize(raw, year, domestic_csv=csv, last_month=8 if year == 2026 else 12)
        del raw
        frames.append(ua)
        manifest.append(dict(file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(), **stats))
        print(f"{year}  {len(ua):,} United route-months", flush=True)
    panel = pd.concat(frames).sort_values(["route", "month"]).reset_index(drop=True)
    if panel.duplicated(FLIGHT).any():
        raise ValueError("Overlapping source years")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    panel.to_parquet(args.out, compression="zstd", index=False)
    args.out.with_suffix(".sources.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote {len(panel):,} rows to {args.out}")


if __name__ == "__main__":
    main()
