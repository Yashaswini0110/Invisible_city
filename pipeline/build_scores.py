"""Build cached ward accessibility scores for Invisible City.

Downloads are free and saved as soon as they succeed. A later run skips any
step whose file is already on disk. The dashboard is a separate program and
is not started here.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

import geopandas as gpd
import numpy as np
import osmnx as ox
import pandas as pd
import rasterio
from osmnx.features import features_from_polygon
from osmnx.io import load_graphml, save_graphml
from osmnx.projection import project_graph
from pyrosm import OSM
from rasterio.windows import from_bounds
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree
from shapely.geometry import MultiPolygon, Point, Polygon

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"

WARDS_URL = (
    "https://raw.githubusercontent.com/datameet/Municipal_Spatial_Data/"
    "master/Bangalore/BBMP_oldWards.geojson"
)
WORLDPOP_URL = (
    "https://worldpop-public-data.soton.ac.uk/GIS/Population/"
    "Global_2015_2030/R2024B/2020/IND/v1/100m/unconstrained/"
    "ind_pop_2020_UC_100m_R2024B_v1.tif"
)
PBF_URL = "https://download.geofabrik.de/asia/india/southern-zone-latest.osm.pbf"
SPEED_PATTERN = re.compile(r"^([0-9][\.,0-9]*?)(?:[ ]?(?:km/h|kmh|kph|mph|knots))?$")

UTM = "EPSG:32643"
WALK_KMH = 4.5
SNAP_MAX_M = 500
CELL_M = 500
LAKE_MIN_M2 = 20_000
EDGE_BUFFER_M = 1_000
DEDUP_M = 30
OVER_MINUTES = 15
SERVICES = ("hospital", "school", "park", "metro", "bus_station")
SERVICE_TAGS = {
    "hospital": {"amenity": "hospital"},
    "school": {"amenity": "school"},
    "park": {"leisure": "park"},
}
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
HOSPITAL_CACHE = RAW / "osmnx_cache" / "938d42680e864ec80e87203a0d4d9be68b7cb78b.json"
SAME_NAME_M = 150
NAME_FILLER = {
    "hospital",
    "hospitals",
    "the",
    "and",
    "pvt",
    "ltd",
    "private",
    "limited",
    "of",
    "sri",
    "shri",
    "sree",
    "dr",
    "new",
    "st",
    "centre",
    "center",
}
FILTERED_FACILITIES = RAW / "facilities_filtered.geojson"
HEX_RES = 8
MODES = ("walk", "drive")

WARD_NO_CANDIDATES = ("KGISWardNo", "WARD_NO", "ward_no", "Ward_No", "wardno", "WARDNO")
WARD_NAME_CANDIDATES = ("KGISWardName", "WARD_NAME", "ward_name", "Ward_Name", "wardname")


def log(message: str) -> None:
    print(message, flush=True)


def ensure_dirs() -> None:
    for folder in (RAW, INTERIM, PROCESSED):
        folder.mkdir(parents=True, exist_ok=True)


def file_ready(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


def write_geojson(gdf: gpd.GeoDataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()
    out = gdf.to_crs(4326)
    out.to_file(tmp, driver="GeoJSON")
    tmp.replace(path)


def stream_download(url: str, path: Path, label: str) -> None:
    if file_ready(path):
        log(f"skip existing {path.relative_to(ROOT)}")
        return
    log(f"download {label}: {url}")
    tmp = path.with_suffix(path.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()
    request = urllib.request.Request(url, headers={"User-Agent": "invisible-city"})
    seen = 0
    next_report = 100 * 1024 * 1024
    with urllib.request.urlopen(request, timeout=120) as response, tmp.open("wb") as handle:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)
            seen += len(chunk)
            if seen >= next_report:
                log(f"  {label} {seen / (1024 * 1024):.0f} MB")
                next_report += 100 * 1024 * 1024
    if tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Download was empty: {url}")
    tmp.replace(path)
    log(f"saved {path.relative_to(ROOT)} ({path.stat().st_size / (1024 * 1024):.0f} MB)")


def download_bytes(url: str, path: Path) -> None:
    if file_ready(path):
        log(f"skip existing {path.relative_to(ROOT)}")
        return
    log(f"download {url}")
    tmp = path.with_suffix(path.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()
    request = urllib.request.Request(url, headers={"User-Agent": "invisible-city"})
    with urllib.request.urlopen(request, timeout=180) as response:
        tmp.write_bytes(response.read())
    if tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Download was empty: {url}")
    tmp.replace(path)
    log(f"saved {path.relative_to(ROOT)}")


def first_column(gdf: gpd.GeoDataFrame, candidates: tuple[str, ...], label: str) -> str:
    for name in candidates:
        if name in gdf.columns:
            return name
    raise KeyError(f"No {label} column in {list(gdf.columns)}")


def load_wards() -> gpd.GeoDataFrame:
    path = RAW / "wards.geojson"
    download_bytes(WARDS_URL, path)
    wards = gpd.read_file(path)
    if wards.crs is None:
        wards = wards.set_crs(4326)
    no_col = first_column(wards, WARD_NO_CANDIDATES, "ward number")
    name_col = first_column(wards, WARD_NAME_CANDIDATES, "ward name")
    wards = wards.rename(columns={no_col: "ward_no", name_col: "ward_name"})
    wards["ward_no"] = pd.to_numeric(wards["ward_no"], errors="raise").astype(int)
    wards["ward_name"] = wards["ward_name"].astype(str)
    wards = wards[["ward_no", "ward_name", "geometry"]].drop_duplicates("ward_no")
    wards = wards.sort_values("ward_no").reset_index(drop=True)
    if len(wards) != 198:
        raise RuntimeError(f"Expected 198 BBMP wards, found {len(wards)}")
    return wards


def study_polygon(wards: gpd.GeoDataFrame):
    projected = wards.to_crs(UTM)
    projected["geometry"] = projected.geometry.make_valid()
    merged = projected.union_all() if hasattr(projected, "union_all") else projected.unary_union
    buffered = gpd.GeoSeries([merged], crs=UTM).buffer(EDGE_BUFFER_M).iloc[0]
    buffered = buffered.buffer(0)
    series = gpd.GeoSeries([buffered], crs=UTM).to_crs(4326)
    polygon = series.iloc[0]
    if not polygon.is_valid:
        polygon = polygon.buffer(0)
    if not isinstance(polygon, (Polygon, MultiPolygon)):
        raise TypeError(f"Study area became {polygon.geom_type}")
    return polygon


def clip_worldpop(bounds: tuple[float, float, float, float]) -> Path:
    path = RAW / "worldpop_bbmp.tif"
    if file_ready(path):
        with rasterio.open(path) as src:
            if src.width > 1 and src.height > 1:
                log(f"skip existing {path.relative_to(ROOT)}")
                return path
        log("cached raster is unreadable; downloading again")
        path.unlink(missing_ok=True)

    national = RAW / "worldpop_india_100m.tif.partial"
    if national.exists():
        national.unlink()
    log("download WorldPop India 100 m, then keep only the Bengaluru window")
    request = urllib.request.Request(WORLDPOP_URL, headers={"User-Agent": "invisible-city"})
    seen = 0
    next_report = 100 * 1024 * 1024
    with urllib.request.urlopen(request, timeout=120) as response, national.open("wb") as handle:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            handle.write(chunk)
            seen += len(chunk)
            if seen >= next_report:
                log(f"  WorldPop download {seen / (1024 * 1024):.0f} MB")
                next_report += 100 * 1024 * 1024
    if national.stat().st_size == 0:
        national.unlink(missing_ok=True)
        raise RuntimeError("WorldPop download was empty")

    minx, miny, maxx, maxy = bounds
    clip_tmp = path.with_suffix(".tif.partial")
    if clip_tmp.exists():
        clip_tmp.unlink()
    with rasterio.open(national) as src:
        window = from_bounds(minx, miny, maxx, maxy, transform=src.transform)
        window = window.round_offsets(op="floor").round_lengths(op="ceil")
        data = src.read(1, window=window)
        profile = src.profile.copy()
        profile.update(
            driver="GTiff",
            height=int(data.shape[0]),
            width=int(data.shape[1]),
            transform=src.window_transform(window),
            compress="deflate",
        )
        with rasterio.open(clip_tmp, "w", **profile) as dst:
            dst.write(data, 1)
    national.unlink(missing_ok=True)
    if clip_tmp.stat().st_size == 0 or data.size == 0:
        clip_tmp.unlink(missing_ok=True)
        raise RuntimeError("WorldPop clip was empty")
    clip_tmp.replace(path)
    log(f"saved {path.relative_to(ROOT)} ({data.shape[1]} x {data.shape[0]} pixels)")
    return path


def configure_osm() -> None:
    ox.settings.use_cache = True
    ox.settings.cache_folder = RAW / "osmnx_cache"
    ox.settings.requests_timeout = 300
    ox.settings.log_console = False
    Path(ox.settings.cache_folder).mkdir(parents=True, exist_ok=True)


def clean_name(value) -> str | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    if isinstance(value, list):
        value = value[0] if value else None
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = str(value).strip()
    return text or None


def to_point(geom):
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type == "GeometryCollection":
        polygons = [part for part in geom.geoms if part.geom_type in ("Polygon", "MultiPolygon")]
        geom = max(polygons, key=lambda part: part.area) if polygons else max(geom.geoms, key=lambda part: part.length)
    return geom.representative_point()


def dedup_points(gdf: gpd.GeoDataFrame, meters: float) -> gpd.GeoDataFrame:
    if len(gdf) < 2:
        return gdf
    projected = gdf.to_crs(UTM)
    coords = np.column_stack([projected.geometry.x, projected.geometry.y])
    tree = cKDTree(coords)
    used = np.zeros(len(projected), dtype=bool)
    keep = []
    for index in range(len(projected)):
        if used[index]:
            continue
        neighbours = tree.query_ball_point(coords[index], meters)
        used[neighbours] = True
        keep.append(index)
    return gdf.iloc[keep].copy()


def load_features(polygon, tags: dict, label: str) -> gpd.GeoDataFrame:
    log(f"download OSM {label}")
    try:
        gdf = features_from_polygon(polygon, tags)
    except Exception as exc:
        message = str(exc).lower()
        if "no matching" in message or "empty" in message or "found no" in message:
            log(f"no OSM features for {label}")
            return gpd.GeoDataFrame(columns=["osmid", "name", "geometry"], geometry="geometry", crs=4326)
        raise
    if gdf is None or gdf.empty:
        return gpd.GeoDataFrame(columns=["osmid", "name", "geometry"], geometry="geometry", crs=4326)
    gdf = gdf.reset_index()
    if "id" in gdf.columns:
        osmid = gdf["id"]
    elif "osmid" in gdf.columns:
        osmid = gdf["osmid"]
    else:
        osmid = pd.Series(range(len(gdf)), index=gdf.index)
    name = gdf["name"].map(clean_name) if "name" in gdf.columns else pd.Series([None] * len(gdf))
    out = gpd.GeoDataFrame({"osmid": osmid.astype(str), "name": name}, geometry=gdf.geometry, crs=gdf.crs or 4326)
    out = out[out.geometry.notna() & ~out.geometry.is_empty].copy()
    out["geometry"] = out.geometry.apply(to_point)
    out = out[out.geometry.notna()].to_crs(4326)
    return out.reset_index(drop=True)


def keep_hospital(name: str, healthcare: str, emergency: str, beds: str) -> bool:
    if not name:
        return False
    if healthcare in BAD_HEALTHCARE:
        return False
    if NAME_DROP.search(name) and emergency != "yes" and not beds:
        return False
    return True


def hospital_tag_table() -> pd.DataFrame:
    import json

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
                "healthcare": clean_name(tags.get("healthcare")) or "",
                "emergency": clean_name(tags.get("emergency")) or "",
                "beds": clean_name(tags.get("beds")) or "",
            }
        )
    return pd.DataFrame(rows)


def name_words(name: str) -> frozenset[str]:
    words = re.findall(r"[a-z]+", name.lower())
    return frozenset(word for word in words if word not in NAME_FILLER and len(word) >= 3)


def merge_named_duplicates(points: gpd.GeoDataFrame, meters: float) -> gpd.GeoDataFrame:
    """One hospital is often mapped twice, as a node and as a building, tens of metres apart."""
    if len(points) < 2:
        return points
    points = points.reset_index(drop=True)
    projected = points.to_crs(UTM)
    coords = np.column_stack([projected.geometry.x, projected.geometry.y])
    words = [name_words(clean_name(name) or "") for name in points["name"]]
    parent = list(range(len(points)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for first, second in cKDTree(coords).query_pairs(meters):
        a, b = words[first], words[second]
        if a and b and (a <= b or b <= a):
            parent[root(second)] = root(first)
    keep = sorted({root(index) for index in range(len(points))})
    return points.iloc[keep].copy()


def filtered_hospitals(existing: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    hospitals = existing[existing["service"] == "hospital"][["osmid", "name", "geometry"]].copy()
    hospitals["osmid"] = hospitals["osmid"].astype(str)
    tags = hospital_tag_table()
    merged = hospitals.merge(tags, on="osmid", how="left")
    keep = []
    for row in merged.itertuples(index=False):
        name = clean_name(row.name) or ""
        healthcare = "" if pd.isna(row.healthcare) else str(row.healthcare)
        emergency = "" if pd.isna(row.emergency) else str(row.emergency)
        beds = "" if pd.isna(row.beds) else str(row.beds)
        keep.append(keep_hospital(name, healthcare, emergency, beds))
    kept = gpd.GeoDataFrame(merged.loc[keep, ["osmid", "name", "geometry"]].copy(), geometry="geometry", crs=hospitals.crs)
    tagged = len(kept)
    kept = merge_named_duplicates(kept, SAME_NAME_M)
    kept["service"] = "hospital"
    log(
        f"hospitals: {len(hospitals)} before the filter, {tagged} after tags and names, "
        f"{len(kept)} after merging same-name points within {SAME_NAME_M} m"
    )
    return kept


def _tag_text(frame: gpd.GeoDataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series([""] * len(frame), index=frame.index)
    return frame[column].map(lambda value: clean_name(value) or "")


def transit_places(bounds) -> list[gpd.GeoDataFrame]:
    west, south, east, north = bounds
    log("read metro stations and bus stations from the local extract")
    extract = OSM(str(RAW / "southern-zone.osm.pbf"), bounding_box=[west, south, east, north], engine="out_of_core", workers=1)
    stations = extract.get_data_by_custom_criteria(
        custom_filter={"railway": ["station"], "amenity": ["bus_station"]},
        tags_as_columns=["name", "railway", "station", "network", "operator", "amenity"],
        keep_other_tags=False,
    )
    frames = []
    if stations is None or stations.empty:
        log("no metro stations or bus stations in the extract")
        return frames
    stations = stations[stations.geometry.notna() & ~stations.geometry.is_empty].copy()
    stations["geometry"] = stations.geometry.apply(to_point)
    stations = stations[stations.geometry.notna()].copy()
    railway = _tag_text(stations, "railway")
    station = _tag_text(stations, "station")
    network = _tag_text(stations, "network")
    operator = _tag_text(stations, "operator")
    amenity = _tag_text(stations, "amenity")
    metro_mask = railway.str.lower().eq("station") & (
        station.str.lower().eq("subway")
        | network.str.contains("metro|namma", case=False, na=False)
        | operator.str.contains("bmrcl|namma", case=False, na=False)
    )
    bus_mask = amenity.str.lower().eq("bus_station")
    for service, mask, limit in (("metro", metro_mask, (20, 200)), ("bus_station", bus_mask, (20, 200))):
        chosen = stations.loc[mask].copy()
        if chosen.empty:
            log(f"{service}: none found, leaving it off the switch")
            continue
        before = len(chosen)
        chosen = dedup_points(chosen, 80)
        names = chosen["name"].map(lambda value: clean_name(value) or "") if "name" in chosen.columns else pd.Series([""] * len(chosen))
        chosen = chosen.assign(service=service, name=names, osmid=chosen.get("id", pd.Series(range(len(chosen)))).astype(str))
        log(f"{service}: {before} features, {len(chosen)} after 80 m dedup, {int(names.ne('').sum())} named")
        if not (limit[0] <= len(chosen) <= limit[1]):
            log(f"{service}: count {len(chosen)} is outside {limit[0]}-{limit[1]}, leaving it off the switch")
            continue
        frames.append(chosen[["service", "osmid", "name", "geometry"]])
    return frames


def load_facilities(polygon) -> gpd.GeoDataFrame:
    path = FILTERED_FACILITIES
    if file_ready(path):
        facilities = gpd.read_file(path)
        if facilities.crs is None:
            facilities = facilities.set_crs(4326)
        present = set(facilities["service"].astype(str))
        if {"hospital", "school", "park"} <= present:
            log(f"skip existing {path.relative_to(ROOT)}")
            return facilities
        log("filtered facilities are missing a core service; building them again")
    existing_path = RAW / "facilities.geojson"
    if not file_ready(existing_path):
        raise RuntimeError("Missing data/raw/facilities.geojson. The original download has to be present.")
    existing = gpd.read_file(existing_path)
    if existing.crs is None:
        existing = existing.set_crs(4326)
    frames = [filtered_hospitals(existing)]
    for service in ("school", "park"):
        frame = existing.loc[existing["service"] == service, ["osmid", "name", "geometry"]].copy()
        frame["service"] = service
        frame["osmid"] = frame["osmid"].astype(str)
        frames.append(frame)
        log(f"{service}: {len(frame)} kept from the cached download")
    frames.extend(transit_places(tuple(existing.total_bounds)))
    facilities = pd.concat(frames, ignore_index=True)
    facilities = gpd.GeoDataFrame(facilities, geometry="geometry", crs=4326)
    write_geojson(facilities[["service", "osmid", "name", "geometry"]], path)
    return gpd.read_file(path)


def load_water(polygon) -> gpd.GeoDataFrame:
    path = RAW / "water.geojson"
    empty = gpd.GeoDataFrame(columns=["geometry"], geometry="geometry", crs=4326)
    if file_ready(path):
        log(f"skip existing {path.relative_to(ROOT)}")
        water = gpd.read_file(path)
        if water.crs is None:
            water = water.set_crs(4326)
        return water
    log("download OSM water polygons")
    try:
        raw = features_from_polygon(polygon, {"natural": "water", "water": "lake"})
    except Exception as exc:
        message = str(exc).lower()
        if "no matching" in message or "empty" in message or "found no" in message:
            write_geojson(empty, path)
            return empty
        raise
    if raw is None or raw.empty:
        write_geojson(empty, path)
        return empty
    raw = raw.reset_index()
    raw = raw[raw.geometry.notna() & ~raw.geometry.is_empty].copy()
    raw = raw[raw.geometry.geom_type.isin(["Polygon", "MultiPolygon"])].copy()
    if raw.empty:
        write_geojson(empty, path)
        return empty
    projected = gpd.GeoDataFrame(raw, geometry="geometry", crs=raw.crs or 4326).to_crs(UTM)
    projected = projected[projected.geometry.area >= LAKE_MIN_M2]
    water = projected[["geometry"]].to_crs(4326)
    write_geojson(water if not water.empty else empty, path)
    log(f"large water polygons: {len(water)}")
    return gpd.read_file(path) if file_ready(path) else empty


def population_cells(wards: gpd.GeoDataFrame, raster_path: Path, water: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    path = INTERIM / "pop_cells_500m.geojson"
    if file_ready(path):
        log(f"skip existing {path.relative_to(ROOT)}")
        cells = gpd.read_file(path)
        if cells.crs is None:
            cells = cells.set_crs(4326)
        return cells

    log(f"aggregate WorldPop pixels to {CELL_M} m cells")
    with rasterio.open(raster_path) as src:
        values = src.read(1).astype("float64")
        transform = src.transform
        nodata = src.nodata
    valid = np.isfinite(values) & (values >= 1)
    if nodata is not None and np.isfinite(nodata):
        valid &= values != float(nodata)
    rows, cols = np.where(valid)
    if len(rows) == 0:
        raise RuntimeError("WorldPop clip has no positive population cells")
    xs, ys = rasterio.transform.xy(transform, rows, cols, offset="center")
    pixels = gpd.GeoDataFrame(
        {"pop": values[rows, cols]},
        geometry=gpd.points_from_xy(xs, ys),
        crs=4326,
    ).to_crs(UTM)
    pixels["bx"] = np.floor(pixels.geometry.x / CELL_M) * CELL_M
    pixels["by"] = np.floor(pixels.geometry.y / CELL_M) * CELL_M
    grouped = pixels.groupby(["bx", "by"], as_index=False)["pop"].sum()
    grouped = grouped[grouped["pop"] >= 1].copy()
    grouped["cell_id"] = grouped["bx"].round().astype(int).astype(str) + "_" + grouped["by"].round().astype(int).astype(str)
    cells = gpd.GeoDataFrame(
        grouped,
        geometry=gpd.points_from_xy(grouped["bx"] + CELL_M / 2, grouped["by"] + CELL_M / 2),
        crs=UTM,
    )
    wards_utm = wards.to_crs(UTM)
    inside = gpd.sjoin(cells, wards_utm[["ward_no", "geometry"]], how="inner", predicate="intersects")
    inside = inside.drop_duplicates("cell_id")
    cells = inside[["cell_id", "pop", "geometry"]].copy()
    if not water.empty:
        water_utm = water.to_crs(UTM)
        on_lake = gpd.sjoin(cells, water_utm[["geometry"]], how="inner", predicate="within")
        lake_ids = set(on_lake["cell_id"])
        before = len(cells)
        cells = cells[~cells["cell_id"].isin(lake_ids)].copy()
        log(f"dropped {before - len(cells)} cells whose centre is in a large water polygon")
    cells = cells.reset_index(drop=True)
    write_geojson(cells[["cell_id", "pop", "geometry"]], path)
    log(f"population cells: {len(cells)}")
    return gpd.read_file(path)


def slim_graph(graph) -> None:
    for _, _, data in graph.edges(data=True):
        highway = data.get("highway")
        if isinstance(highway, (list, tuple)):
            highway = highway[0] if highway else "unclassified"
        kept = {
            "length": float(data["length"]),
            "highway": "unclassified" if highway is None else str(highway),
            "speed_kph": float(data["speed_kph"]),
            "travel_time": float(data["travel_time"]),
        }
        data.clear()
        data.update(kept)


def coerce_graph_numbers(graph) -> None:
    for _, data in graph.nodes(data=True):
        data["x"] = float(data["x"])
        data["y"] = float(data["y"])
    for _, _, data in graph.edges(data=True):
        if "length" in data and data["length"] is not None:
            data["length"] = float(data["length"])
        if "travel_time" in data and data["travel_time"] is not None:
            data["travel_time"] = float(data["travel_time"])


def add_walk_times(graph):
    metres_per_second = WALK_KMH * 1000 / 3600
    for _, _, data in graph.edges(data=True):
        data["length"] = float(data["length"])
        data["speed_kph"] = WALK_KMH
        data["travel_time"] = data["length"] / metres_per_second
    return graph


def clean_maxspeed(value) -> float | None:
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        parsed = [speed for item in value if (speed := clean_maxspeed(item)) is not None]
        return float(np.mean(parsed)) if parsed else None
    if isinstance(value, float) and not np.isfinite(value):
        return None
    text = str(value).strip()
    if not text or text.lower() in {"nan", "none", "signals"}:
        return None
    numbers = []
    for part in text.split("|"):
        match = SPEED_PATTERN.match(part.strip())
        if match is None:
            return None
        number = float(match.group(1).replace(",", "."))
        if "mph" in text.lower():
            number *= 1.60934
        numbers.append(number)
    return float(np.mean(numbers)) if numbers else None


def add_drive_times(graph):
    """Free-flow seconds from the OSM maxspeed tag, or the mean of that road class."""
    tagged: dict[tuple, float] = {}
    by_class: dict[str, list[float]] = {}
    for origin, destination, key, data in graph.edges(keys=True, data=True):
        highway = data.get("highway") or "unclassified"
        if isinstance(highway, (list, tuple)):
            highway = highway[0]
        highway = str(highway)
        data["highway"] = highway
        speed = clean_maxspeed(data.get("maxspeed"))
        if speed is not None and speed > 0:
            tagged[(origin, destination, key)] = speed
            by_class.setdefault(highway, []).append(speed)
    class_mean = {name: float(np.mean(speeds)) for name, speeds in by_class.items()}
    overall = float(np.mean(list(class_mean.values()))) if class_mean else 30.0
    for origin, destination, key, data in graph.edges(keys=True, data=True):
        speed = tagged.get((origin, destination, key), class_mean.get(data["highway"], overall))
        data["speed_kph"] = float(speed)
        data["travel_time"] = (float(data["length"]) / 1000.0) / (float(speed) / 3600.0)
        data.pop("maxspeed", None)
    return graph


def slim_nodes(graph) -> None:
    for _, data in graph.nodes(data=True):
        x = float(data["x"])
        y = float(data["y"])
        data.clear()
        data["x"] = x
        data["y"] = y


def load_graph(polygon, mode: str):
    path = RAW / f"graph_{mode}.graphml"
    if file_ready(path):
        log(f"skip existing {path.relative_to(ROOT)}")
        graph = load_graphml(path)
        coerce_graph_numbers(graph)
        return graph
    pbf = RAW / "southern-zone.osm.pbf"
    stream_download(PBF_URL, pbf, "Geofabrik southern India")
    west, south, east, north = polygon.bounds
    kind = "walking" if mode == "walk" else "driving"
    log(f"build the {kind} graph from the Geofabrik extract")
    extract = OSM(
        str(pbf),
        bounding_box=[west, south, east, north],
        engine="out_of_core",
        workers=1,
    )
    graph = extract.get_graph(
        network_type=kind,
        graph_type="networkx",
        retain_all=False,
        osmnx_compatible=True,
        simplify=True,
    )
    if graph is None or graph.number_of_edges() == 0:
        raise RuntimeError(f"The Geofabrik extract returned no {kind} streets for this box")
    graph.graph["crs"] = "EPSG:4326"
    graph = add_walk_times(graph) if mode == "walk" else add_drive_times(graph)
    slim_graph(graph)
    slim_nodes(graph)
    graph.graph["simplified"] = False
    graph = project_graph(graph, to_crs=UTM)
    coerce_graph_numbers(graph)
    tmp = path.with_suffix(".graphml.partial")
    if tmp.exists():
        tmp.unlink()
    save_graphml(graph, filepath=tmp)
    tmp.replace(path)
    log(f"saved {path.relative_to(ROOT)} ({graph.number_of_nodes():,} nodes, {graph.number_of_edges():,} edges)")
    return graph


def node_index(graph):
    ids = []
    xs = []
    ys = []
    for node, data in graph.nodes(data=True):
        ids.append(node)
        xs.append(float(data["x"]))
        ys.append(float(data["y"]))
    return np.asarray(ids), np.column_stack([xs, ys])


def snap_points(xs: np.ndarray, ys: np.ndarray, node_ids: np.ndarray, node_xy: np.ndarray):
    tree = cKDTree(node_xy)
    distance, index = tree.query(np.column_stack([xs, ys]), k=1)
    snapped = distance <= SNAP_MAX_M
    nearest = node_ids[index]
    return nearest, distance, snapped


def node_key(value) -> str:
    text = str(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text


def nearest_minutes(graph, source_ids: set) -> tuple[dict, dict]:
    """Minutes from each node to the nearest source, and that source node.

    Callers that need cell-to-facility time on a one-way network pass the
    reversed graph. A path that starts at a facility on that reversed graph
    is a path that ends at the facility on the original graph.
    """
    nodes = list(graph.nodes)
    index = {node: position for position, node in enumerate(nodes)}
    by_key = {node_key(node): node for node in nodes}
    best: dict[tuple[int, int], float] = {}
    for origin, destination, data in graph.edges(data=True):
        seconds = data.get("travel_time")
        if seconds is None:
            continue
        seconds = float(seconds)
        if not np.isfinite(seconds) or seconds < 0:
            continue
        key = (index[origin], index[destination])
        current = best.get(key)
        if current is None or seconds < current:
            best[key] = seconds
    size = len(nodes)
    rows = []
    cols = []
    values = []
    for (origin, destination), seconds in best.items():
        rows.append(origin)
        cols.append(destination)
        values.append(seconds)
    super_index = size
    attached = 0
    for source in source_ids:
        node = by_key.get(node_key(source))
        if node is None:
            continue
        rows.append(super_index)
        cols.append(index[node])
        values.append(0.0)
        attached += 1
    minutes = {node_key(node): np.inf for node in nodes}
    sources = {node_key(node): None for node in nodes}
    if attached == 0:
        return minutes, sources
    matrix = coo_matrix((values, (rows, cols)), shape=(size + 1, size + 1)).tocsr()
    distance, predecessors = dijkstra(
        matrix, directed=True, indices=super_index, return_predecessors=True
    )
    for node in nodes:
        position = index[node]
        seconds = float(distance[position])
        key = node_key(node)
        minutes[key] = seconds / 60.0 if np.isfinite(seconds) else np.inf
        if not np.isfinite(seconds):
            continue
        cursor = position
        for _ in range(size + 2):
            previous = int(predecessors[cursor])
            if previous < 0:
                break
            if previous == super_index:
                sources[key] = node_key(nodes[cursor])
                break
            cursor = previous
    return minutes, sources


def xy_of(gdf: gpd.GeoDataFrame) -> tuple[np.ndarray, np.ndarray]:
    projected = gdf.to_crs(UTM)
    return projected.geometry.x.to_numpy(), projected.geometry.y.to_numpy()


def build_cell_times(cells: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame, graphs: dict) -> gpd.GeoDataFrame:
    path = INTERIM / "cell_times_v2.geojson"
    needed = [f"minutes_{service}_{mode}" for service in SERVICES for mode in MODES]
    if file_ready(path):
        times = gpd.read_file(path)
        if times.crs is None:
            times = times.set_crs(4326)
        if all(column in times.columns for column in needed):
            log(f"skip existing {path.relative_to(ROOT)}")
            return times
        log("cached cell times are missing a service; building them again")

    result = cells[["cell_id", "pop", "geometry"]].copy()
    present = set(facilities["service"].astype(str))
    for mode, graph in graphs.items():
        node_ids, node_xy = node_index(graph)
        cell_x, cell_y = xy_of(cells)
        nearest, distance, snapped = snap_points(cell_x, cell_y, node_ids, node_xy)
        result[f"{mode}_node"] = [node_key(node) for node in nearest]
        result[f"{mode}_snap_m"] = distance
        result[f"{mode}_snapped"] = snapped
        fac_x, fac_y = xy_of(facilities)
        fac_node, _, fac_snapped = snap_points(fac_x, fac_y, node_ids, node_xy)
        search_graph = graph.reverse(copy=True) if mode == "drive" else graph
        if mode == "drive":
            log("drive search uses the reversed graph so times run from the cell to the facility")
        for service in SERVICES:
            if service not in present:
                result[f"minutes_{service}_{mode}"] = np.nan
                result[f"nearest_{service}_{mode}"] = None
                log(f"Dijkstra {service} {mode}: no facilities, skipped")
                continue
            mask = (facilities["service"].to_numpy() == service) & fac_snapped
            node_to_osmid = {}
            for node, osmid, ok in zip(fac_node, facilities["osmid"].astype(str), mask):
                if ok:
                    node_to_osmid.setdefault(node_key(node), osmid)
            sources = set(fac_node[mask].tolist())
            log(f"Dijkstra {service} {mode}: {len(sources)} snapped facilities, {graph.number_of_nodes():,} nodes")
            lookup, source_of = nearest_minutes(search_graph, sources)
            minutes = np.full(len(result), np.nan)
            nearest_id = np.array([None] * len(result), dtype=object)
            for position, (node, ok) in enumerate(zip(nearest, snapped)):
                if not ok:
                    continue
                value = lookup.get(node_key(node), np.inf)
                if np.isfinite(value):
                    minutes[position] = value
                    nearest_id[position] = node_to_osmid.get(source_of.get(node_key(node)))
            result[f"minutes_{service}_{mode}"] = minutes
            result[f"nearest_{service}_{mode}"] = nearest_id
            log(
                f"  finite times {np.isfinite(minutes).mean():.1%}, "
                f"median {np.nanmedian(minutes):.1f} min"
            )
    write_geojson(result, path)
    return gpd.read_file(path)


def weighted_mean(pop: np.ndarray, minutes: np.ndarray) -> float:
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return np.nan
    return float(np.average(minutes[ok], weights=pop[ok]))


def share_over(pop: np.ndarray, minutes: np.ndarray, limit: float) -> float:
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return np.nan
    return float(pop[ok & (minutes > limit)].sum() / pop[ok].sum())


def unroutable_share(pop: np.ndarray, minutes: np.ndarray) -> float:
    total = pop[np.isfinite(pop) & (pop > 0)].sum()
    if total <= 0:
        return np.nan
    missing = ~np.isfinite(minutes)
    return float(pop[missing & np.isfinite(pop) & (pop > 0)].sum() / total)


def score_wards(wards: gpd.GeoDataFrame, cells: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame) -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    joined = gpd.sjoin(
        cells,
        wards[["ward_no", "geometry"]],
        how="inner",
        predicate="intersects",
    ).drop_duplicates("cell_id")
    facility_join = gpd.sjoin(
        facilities,
        wards[["ward_no", "geometry"]],
        how="left",
        predicate="within",
    )
    if "ward_no_right" in facility_join.columns:
        facility_join["ward_no"] = facility_join["ward_no_right"]
    facility_join = facility_join.drop_duplicates(["service", "osmid"])
    counted = facility_join.dropna(subset=["ward_no"]).copy()
    counted["ward_no"] = counted["ward_no"].astype(int)
    counts = counted.groupby(["ward_no", "service"]).size().unstack(fill_value=0)
    for service in SERVICES:
        if service not in counts.columns:
            counts[service] = 0
    if len(counts):
        counts.index = counts.index.astype(int)

    rows = []
    joined["ward_no"] = joined["ward_no"].astype(int)
    for ward_no, ward_cells in joined.groupby("ward_no"):
        ward_no = int(ward_no)
        pop = ward_cells["pop"].to_numpy(dtype=float)
        row = {"ward_no": ward_no, "pop": float(np.nansum(pop))}
        for service in SERVICES:
            row[f"n_{service}"] = int(counts.loc[ward_no, service]) if ward_no in counts.index else 0
            row[f"per10k_{service}"] = (
                row[f"n_{service}"] / (row["pop"] / 10000) if row["pop"] > 0 else np.nan
            )
            for mode in MODES:
                minutes = pd.to_numeric(ward_cells[f"minutes_{service}_{mode}"], errors="coerce").to_numpy(dtype=float)
                row[f"mean_minutes_{service}_{mode}"] = weighted_mean(pop, minutes)
                row[f"pct_over_15_{service}_{mode}"] = share_over(pop, minutes, OVER_MINUTES)
                row[f"unroutable_share_{service}_{mode}"] = unroutable_share(pop, minutes)
        rows.append(row)
    scores = pd.DataFrame(rows)
    missing = set(wards["ward_no"]) - set(scores["ward_no"])
    for ward_no in missing:
        empty = {"ward_no": int(ward_no), "pop": 0.0}
        for service in SERVICES:
            empty[f"n_{service}"] = 0
            empty[f"per10k_{service}"] = np.nan
            for mode in MODES:
                empty[f"mean_minutes_{service}_{mode}"] = np.nan
                empty[f"pct_over_15_{service}_{mode}"] = np.nan
                empty[f"unroutable_share_{service}_{mode}"] = np.nan
        scores = pd.concat([scores, pd.DataFrame([empty])], ignore_index=True)

    cutoff = float(scores["pop"].quantile(0.05))
    scores["is_eligible_for_hidden_gaps"] = scores["pop"] > cutoff
    for service in SERVICES:
        scores[f"rank_count_{service}"] = scores[f"per10k_{service}"].rank(ascending=False, method="average")
        for mode in MODES:
            scores[f"rank_time_{service}_{mode}"] = scores[f"mean_minutes_{service}_{mode}"].rank(
                ascending=True, method="average"
            )
            scores[f"gap_{service}_{mode}"] = (
                scores[f"rank_time_{service}_{mode}"] - scores[f"rank_count_{service}"]
            )

    scored = wards.merge(scores, on="ward_no", how="left")
    facility_out = facilities.merge(
        facility_join[["osmid", "service", "ward_no"]],
        on=["osmid", "service"],
        how="left",
    )
    facility_out["ward_no"] = facility_out["ward_no"].astype("Int64")
    log(
        f"hidden-gap eligibility: {int((~scored['is_eligible_for_hidden_gaps']).sum())} wards "
        f"at or under the 5th population percentile ({cutoff:.0f} people)"
    )
    return scored, facility_out


def snap_rate(cells: gpd.GeoDataFrame, mode: str) -> float:
    if f"{mode}_snapped" not in cells.columns:
        return float("nan")
    values = cells[f"{mode}_snapped"]
    if values.dtype == object:
        values = values.map(lambda item: str(item).lower() == "true")
    return float(np.mean(values.astype(bool)))


def print_qa(wards: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame, cells: gpd.GeoDataFrame) -> None:
    inside = facilities["ward_no"].notna() if "ward_no" in facilities.columns else pd.Series(False, index=facilities.index)
    lines = [
        "",
        "QA",
        f"wards: {len(wards)}",
        f"population cells: {len(cells)}",
        f"snap rate walk: {snap_rate(cells, 'walk'):.1%}",
        f"snap rate drive: {snap_rate(cells, 'drive'):.1%}",
    ]
    for service in SERVICES:
        service_rows = facilities["service"] == service
        lines.append(
            f"{service}: {int(service_rows.sum())} in the search area, "
            f"{int((service_rows & inside).sum())} with a point inside a ward"
        )
        for mode in MODES:
            column = f"minutes_{service}_{mode}"
            cell_minutes = pd.to_numeric(cells[column], errors="coerce")
            ward_minutes = pd.to_numeric(wards[f"mean_minutes_{service}_{mode}"], errors="coerce")
            lines.append(
                f"  {mode} median cell {cell_minutes.median():.1f} min, "
                f"median ward {ward_minutes.median():.1f} min, "
                f"finite cells {cell_minutes.notna().mean():.1%}"
            )
    hospital_walk = pd.to_numeric(cells["minutes_hospital_walk"], errors="coerce").median()
    if not np.isfinite(hospital_walk) or hospital_walk < 2 or hospital_walk > 90:
        lines.append(
            f"WARNING: median cell walk to a hospital is {hospital_walk:.1f} min. "
            "Expected between 2 and 90. Do not build the dashboard on this output."
        )
    text = "\n".join(lines)
    log(text)
    (PROCESSED / "qa.txt").write_text(text.strip() + "\n", encoding="utf-8")


def build_hexes(cells: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    import h3

    path = PROCESSED / "hexes.geojson"
    frame = cells.copy()
    frame["hex_id"] = [
        h3.latlng_to_cell(lat, lon, HEX_RES)
        for lat, lon in zip(frame.geometry.y, frame.geometry.x)
    ]
    rows = []
    minute_columns = [f"minutes_{service}_{mode}" for service in SERVICES for mode in MODES]
    nearest_columns = [f"nearest_{service}_{mode}" for service in SERVICES for mode in MODES]
    for hex_id, group in frame.groupby("hex_id"):
        population = group["pop"].to_numpy(dtype=float)
        origin = group.loc[group["pop"].idxmax()]
        row = {
            "hex_id": hex_id,
            "pop": float(np.nansum(population)),
            "origin_walk_node": str(origin.get("walk_node", "") or ""),
            "origin_lon": float(origin.geometry.x),
            "origin_lat": float(origin.geometry.y),
        }
        for column in minute_columns:
            if column not in group.columns:
                row[column] = np.nan
                continue
            values = pd.to_numeric(group[column], errors="coerce").to_numpy(dtype=float)
            row[column] = weighted_mean(population, values)
        for column in nearest_columns:
            row[column] = None if column not in group.columns else origin.get(column)
        boundary = h3.cell_to_boundary(hex_id)
        ring = [(lon, lat) for lat, lon in boundary]
        ring.append(ring[0])
        row["geometry"] = Polygon(ring)
        rows.append(row)
    hexes = gpd.GeoDataFrame(rows, geometry="geometry", crs=4326)
    points = hexes.copy()
    points["geometry"] = points.representative_point()
    joined = gpd.sjoin(
        points,
        wards[["ward_no", "ward_name", "geometry"]],
        how="left",
        predicate="within",
    )
    joined = joined.drop_duplicates("hex_id")
    hexes = hexes.drop(columns=[column for column in ("ward_no", "ward_name") if column in hexes.columns])
    hexes = hexes.merge(joined[["hex_id", "ward_no", "ward_name"]], on="hex_id", how="left")
    write_geojson(hexes, path)
    log(f"hexes: {len(hexes)} about-1 km hexes from {len(cells)} cells")
    return hexes


def print_hidden_gaps(wards: gpd.GeoDataFrame) -> None:
    eligible = wards[wards["is_eligible_for_hidden_gaps"].map(lambda value: str(value).lower() in {"true", "1", "yes"})]
    if eligible.empty:
        eligible = wards
    gaps = pd.to_numeric(eligible["gap_hospital_walk"], errors="coerce")
    top = eligible.assign(_gap=gaps).sort_values("_gap", ascending=False).head(10)
    log("top 10 hospital-walk hidden gaps")
    for _, row in top.iterrows():
        log(
            f"  {row['ward_name']}: pop {row['pop']:.0f}, "
            f"hospitals {int(row['n_hospital'])}, "
            f"walk {row['mean_minutes_hospital_walk']:.1f} min, "
            f"gap {row['_gap']:.0f}"
        )


def main() -> None:
    ensure_dirs()
    configure_osm()
    log("Invisible City score build")
    log(f"Walk speed {WALK_KMH} km/h. Drive speed is OSM free-flow. Cells are {CELL_M} m. Snap limit {SNAP_MAX_M} m.")
    wards = load_wards()
    log(f"wards loaded: {len(wards)}")
    polygon = study_polygon(wards)
    bounds = polygon.bounds
    pad = 0.02
    raster_path = clip_worldpop((bounds[0] - pad, bounds[1] - pad, bounds[2] + pad, bounds[3] + pad))
    water = load_water(polygon)
    facilities = load_facilities(polygon)
    cells = population_cells(wards, raster_path, water)
    graphs = {mode: load_graph(polygon, mode) for mode in MODES}
    cells = build_cell_times(cells, facilities, graphs)
    scored, facility_out = score_wards(wards, cells, facilities)
    write_geojson(scored, PROCESSED / "ward_scores.geojson")
    write_geojson(
        facility_out[["service", "osmid", "name", "ward_no", "geometry"]],
        PROCESSED / "facilities.geojson",
    )
    written = gpd.read_file(PROCESSED / "ward_scores.geojson")
    if written.crs is None or written.crs.to_epsg() != 4326:
        raise RuntimeError(f"ward scores CRS is {written.crs}, expected EPSG:4326")
    print_qa(written, facility_out, cells)
    print_hidden_gaps(written)
    build_hexes(cells, wards)
    log("wrote ward scores, facilities, and hexes")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"FAILED: {exc}")
        raise
