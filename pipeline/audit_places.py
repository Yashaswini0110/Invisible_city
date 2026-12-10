"""Print hospital, metro, and bus-station counts from local files. No routing."""

from __future__ import annotations

import json
import random
import re
from pathlib import Path

import geopandas as gpd
import pandas as pd
from pyrosm import OSM

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PBF = RAW / "southern-zone.osm.pbf"
HOSPITAL_CACHE = RAW / "osmnx_cache" / "938d42680e864ec80e87203a0d4d9be68b7cb78b.json"

BAD_HEALTHCARE = {
    "clinic",
    "doctor",
    "doctors",
    "nursing_home",
    "laboratory",
    "pharmacy",
    "dentist",
}
NAME_DROP = re.compile(
    r"\b(clinic|nursing home|nursinghome|polyclinic|dental|diagnostic|laboratory|diagnostics)\b",
    re.IGNORECASE,
)


def log(message: str) -> None:
    print(message, flush=True)


def clean(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    if isinstance(value, list):
        value = value[0] if value else ""
    return str(value).strip()


def hospital_rows() -> pd.DataFrame:
    with HOSPITAL_CACHE.open(encoding="utf-8") as handle:
        elements = json.load(handle)["elements"]
    rows = []
    for element in elements:
        tags = element.get("tags") or {}
        if tags.get("amenity") != "hospital":
            continue
        rows.append(
            {
                "osmid": str(element["id"]),
                "name": clean(tags.get("name")),
                "healthcare": clean(tags.get("healthcare")),
                "emergency": clean(tags.get("emergency")),
                "beds": clean(tags.get("beds")),
            }
        )
    return pd.DataFrame(rows)


def keep_hospital(row) -> bool:
    if not row["name"]:
        return False
    if str(row["healthcare"]) in BAD_HEALTHCARE:
        return False
    named_drop = bool(NAME_DROP.search(str(row["name"])))
    spared = str(row["emergency"]) == "yes" or bool(row["beds"])
    if named_drop and not spared:
        return False
    return True


def print_hospitals() -> None:
    raw = hospital_rows()
    saved = gpd.read_file(RAW / "facilities.geojson")
    saved = saved[saved["service"] == "hospital"][["osmid", "name", "geometry"]].copy()
    saved["osmid"] = saved["osmid"].astype(str)
    merged = saved.merge(raw.drop(columns=["name"]), on="osmid", how="left")
    log(f"raw amenity=hospital elements in the Overpass cache: {len(raw)}")
    log(f"saved hospitals after the 30 m dedup: {len(saved)}")
    log(f"saved hospitals matched to a cache tag: {int(merged['healthcare'].notna().sum())}")
    named = merged["name"].fillna("").astype(str).str.strip().ne("")
    log(f"with a name: {int(named.sum())}")
    log(f"healthcare=hospital: {int((merged['healthcare'] == 'hospital').sum())}")
    log(f"healthcare missing: {int(merged['healthcare'].fillna('').eq('').sum())}")
    log("healthcare values:")
    log(merged["healthcare"].fillna("(missing)").replace("", "(missing)").value_counts().head(15).to_string())
    merged["keep"] = merged.apply(lambda row: bool(row["healthcare"] == row["healthcare"]) and keep_hospital(row), axis=1)
    unmatched = merged["healthcare"].isna()
    merged.loc[unmatched, "keep"] = False
    log(f"kept by the stricter filter: {int(merged['keep'].sum())}")
    log(f"dropped by the stricter filter: {int((~merged['keep']).sum())}")
    log("--- 20 random saved hospitals ---")
    sample = merged.sample(20, random_state=10)
    for _, row in sample.iterrows():
        log(
            f"{row['osmid']} | {row['name'] or '(no name)'} | "
            f"healthcare={row['healthcare'] or '(missing)'} | keep={bool(row['keep'])}"
        )


def print_frame(label: str, frame: gpd.GeoDataFrame) -> None:
    if frame is None or frame.empty:
        log(f"{label}: 0")
        return
    names = frame["name"].map(clean) if "name" in frame.columns else pd.Series([""] * len(frame))
    named = int(names.ne("").sum())
    log(f"{label}: {len(frame)} features, {named} with a name ({named / len(frame):.0%})")
    examples = [name for name in names.tolist() if name]
    random.Random(10).shuffle(examples)
    for name in examples[:8]:
        log(f"  {name}")


def print_transit(bounds) -> None:
    west, south, east, north = bounds
    log("reading metro stations and bus stations from the Geofabrik extract")
    extract = OSM(str(PBF), bounding_box=[west, south, east, north], engine="out_of_core", workers=1)
    stations = extract.get_data_by_custom_criteria(
        custom_filter={"railway": ["station", "halt", "subway"], "station": ["subway"], "amenity": ["bus_station"]},
        tags_as_columns=["name", "railway", "station", "network", "operator", "public_transport", "amenity"],
        keep_other_tags=False,
    )
    if stations is None or stations.empty:
        log("no station rows returned")
        return
    railway = stations["railway"].map(clean) if "railway" in stations.columns else pd.Series([""] * len(stations))
    station = stations["station"].map(clean) if "station" in stations.columns else pd.Series([""] * len(stations))
    amenity = stations["amenity"].map(clean) if "amenity" in stations.columns else pd.Series([""] * len(stations))
    network = stations["network"].map(clean) if "network" in stations.columns else pd.Series([""] * len(stations))
    operator = stations["operator"].map(clean) if "operator" in stations.columns else pd.Series([""] * len(stations))
    metro_mask = railway.str.lower().eq("station") & (
        station.str.lower().eq("subway")
        | network.str.contains("metro|namma", case=False, na=False)
        | operator.str.contains("bmrcl|namma", case=False, na=False)
    )
    print_frame("metro stations (railway=station and subway or Namma Metro)", stations[metro_mask].copy())
    print_frame("amenity=bus_station", stations[amenity.str.lower().eq("bus_station")].copy())
    if "railway" in stations.columns:
        log("railway values among returned rows:")
        log(stations["railway"].map(clean).replace("", "(missing)").value_counts().head(10).to_string())


def main() -> None:
    print_hospitals()
    wards = gpd.read_file(RAW / "wards.geojson")
    print_transit(tuple(wards.total_bounds))


if __name__ == "__main__":
    main()
