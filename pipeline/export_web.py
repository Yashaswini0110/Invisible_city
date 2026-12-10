"""Write the static files the web map reads.

Scores are not recomputed. Street minutes are copied from the nearest
500 m cell, the same join bake_streets.py uses for the PNG drawings.
"""

from __future__ import annotations

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import geopandas as gpd
import numpy as np
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PROCESSED = ROOT / "data" / "processed"
WEB_DATA = ROOT / "web" / "public" / "data"
TMP = PROCESSED / "web_tmp"
GRAPHML = RAW / "graph_walk.graphml"
NODES = PROCESSED / "streets" / "walk_nodes.npz"
CELLS = INTERIM / "cell_times_v2.geojson"
NS = "{http://graphml.graphdrawing.org/xmlns}"

SERVICES = ("hospital", "school", "park", "metro", "bus_station")
MODES = ("walk", "drive")
FIELD = {
    ("hospital", "walk"): "hw",
    ("hospital", "drive"): "hd",
    ("school", "walk"): "sw",
    ("school", "drive"): "sd",
    ("park", "walk"): "pw",
    ("park", "drive"): "pd",
    ("metro", "walk"): "mw",
    ("metro", "drive"): "md",
    ("bus_station", "walk"): "bw",
    ("bus_station", "drive"): "bd",
}
ARTERIAL = {
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
}


def log(message: str) -> None:
    print(message, flush=True)


def highway_token(value: str) -> str:
    text = value.strip().strip("[]").replace("'", "").replace('"', "")
    return text.split(",")[0].strip()


def load_nodes():
    pack = np.load(NODES)
    keys = [str(key) for key in pack["keys"]]
    index = {key: position for position, key in enumerate(keys)}
    return index, pack["lon"].astype(float), pack["lat"].astype(float)


def load_cells():
    cells = gpd.read_file(CELLS)
    lon = cells.geometry.x.to_numpy(dtype=float)
    lat = cells.geometry.y.to_numpy(dtype=float)
    minutes = {}
    for service in SERVICES:
        for mode in MODES:
            column = f"minutes_{service}_{mode}"
            if column not in cells.columns:
                minutes[FIELD[(service, mode)]] = np.full(len(cells), np.nan)
                continue
            minutes[FIELD[(service, mode)]] = cells[column].to_numpy(dtype=float)
    return lon, lat, minutes


def read_edges(index: dict[str, int], lon: np.ndarray, lat: np.ndarray, bounds):
    west, south, east, north = bounds
    inside = (lon >= west) & (lon <= east) & (lat >= south) & (lat <= north)
    origins: list[int] = []
    destinations: list[int] = []
    arterial: list[bool] = []
    seen: set[tuple[int, int]] = set()
    scanned = 0
    for _event, elem in ET.iterparse(GRAPHML, events=("end",)):
        if elem.tag == f"{NS}node":
            elem.clear()
            continue
        if elem.tag != f"{NS}edge":
            continue
        scanned += 1
        source = index.get(elem.attrib.get("source", ""))
        target = index.get(elem.attrib.get("target", ""))
        if source is None or target is None or source == target:
            elem.clear()
            continue
        if not inside[source] and not inside[target]:
            elem.clear()
            continue
        pair = (source, target) if source < target else (target, source)
        if pair in seen:
            elem.clear()
            continue
        seen.add(pair)
        kind = ""
        for child in elem:
            if child.attrib.get("key") == "d6" and child.text:
                kind = highway_token(child.text)
                break
        origins.append(source)
        destinations.append(target)
        arterial.append(kind in ARTERIAL)
        elem.clear()
        if scanned % 200000 == 0:
            log(f"scanned {scanned:,} edges, kept {len(origins):,}")
    log(f"edges scanned {scanned:,}, drawn {len(origins):,}, arterial {sum(arterial):,}")
    return np.asarray(origins, dtype=np.int32), np.asarray(destinations, dtype=np.int32), np.asarray(arterial, dtype=bool)


def write_lines(path: Path, origin, destination, lon, lat, fields: dict[str, np.ndarray]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as handle:
        for index in range(len(origin)):
            props = []
            for name, values in fields.items():
                value = values[index]
                if not np.isfinite(value):
                    continue
                props.append(f'"{name}":{int(round(float(value)))}')
            if not props:
                continue
            a = int(origin[index])
            b = int(destination[index])
            line = (
                '{"type":"Feature","geometry":{"type":"LineString","coordinates":['
                f"[{lon[a]:.5f},{lat[a]:.5f}],[{lon[b]:.5f},{lat[b]:.5f}]]"
                '},"properties":{' + ",".join(props) + "}}\n"
            )
            handle.write(line)
            count += 1
    log(f"wrote {count:,} features -> {path.name} ({path.stat().st_size / 1_048_576:.1f} MB)")
    return count


def share_over(frame, column: str) -> float:
    minutes = frame[column].to_numpy(dtype=float)
    pop = frame["pop"].to_numpy(dtype=float)
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    return float(pop[ok & (minutes > 15)].sum() / pop[ok].sum())


def write_summary() -> None:
    import pandas as pd

    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")
    hexes = gpd.read_file(PROCESSED / "hexes.geojson")
    eligible = wards["is_eligible_for_hidden_gaps"].map(
        lambda value: value if isinstance(value, bool) else str(value).strip().lower() in {"true", "1", "yes"}
    )
    summary = {}
    for service in SERVICES:
        walk_far = share_over(hexes, f"minutes_{service}_walk")
        drive_far = share_over(hexes, f"minutes_{service}_drive")
        modes = {}
        for mode in MODES:
            gap_col = f"gap_{service}_{mode}"
            frame = wards.loc[eligible].copy()
            frame[gap_col] = pd.to_numeric(frame[gap_col], errors="coerce")
            frame = frame.loc[frame[gap_col] > 0].sort_values(gap_col, ascending=False)
            top = None
            if not frame.empty:
                row = frame.iloc[0]
                top = {
                    "ward": str(row["ward_name"]),
                    "minutes": float(row[f"mean_minutes_{service}_{mode}"]),
                    "count": int(row[f"n_{service}"]),
                }
            modes[mode] = top
        summary[service] = {"walkFar": walk_far, "driveFar": drive_far, "top": modes}
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    (WEB_DATA / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    log("wrote summary.json")


def write_meta(bounds) -> None:
    west, south, east, north = bounds
    payload = {
        "west": west,
        "south": south,
        "east": east,
        "north": north,
        "colors": ["#fef0d9", "#fdcc8a", "#fc8d59", "#d7301f"],
        "minutes": [0, 10, 20, 40],
    }
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    (WEB_DATA / "meta.json").write_text(json.dumps(payload), encoding="utf-8")
    log("wrote meta.json")


def _finite_or_none(value):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not np.isfinite(number):
        return None
    return number


def _clean_id(value) -> str | None:
    if value is None:
        return None
    try:
        if isinstance(value, float) and np.isnan(value):
            return None
    except TypeError:
        pass
    text = str(value).strip()
    if text.lower() in {"", "none", "nan", "<na>"}:
        return None
    if text.endswith(".0"):
        text = text[:-2]
    return text


def write_cells() -> None:
    import pandas as pd

    cells = gpd.read_file(CELLS)
    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")[["ward_no", "geometry"]]
    joined = gpd.sjoin(cells, wards, how="left", predicate="intersects")
    if "ward_no_right" in joined.columns:
        joined["ward_no"] = joined["ward_no_right"]
    joined = joined.drop_duplicates("cell_id")
    rows = []
    for _, row in joined.iterrows():
        item: dict = {
            "id": str(row["cell_id"]),
            "lon": round(float(row.geometry.x), 5),
            "lat": round(float(row.geometry.y), 5),
            "pop": int(round(float(row["pop"]))),
        }
        if pd.notna(row.get("ward_no")):
            item["w"] = int(row["ward_no"])
        for service in SERVICES:
            for mode in MODES:
                key = FIELD[(service, mode)]
                minutes = _finite_or_none(row.get(f"minutes_{service}_{mode}"))
                if minutes is not None:
                    item[key] = int(round(minutes))
                nearest = _clean_id(row.get(f"nearest_{service}_{mode}"))
                if nearest:
                    item[f"n{key}"] = nearest
        rows.append(item)
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "cells.json"
    path.write_text(json.dumps(rows, separators=(",", ":")), encoding="utf-8")
    log(f"wrote cells.json ({len(rows):,} cells, {path.stat().st_size / 1_048_576:.2f} MB)")


def write_wards() -> None:
    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")
    simplified = wards.to_crs(32643)
    simplified["geometry"] = simplified.geometry.simplify(15, preserve_topology=True)
    simplified = simplified.to_crs(4326)
    keep = ["ward_no", "ward_name", "pop", "is_eligible_for_hidden_gaps", "geometry"]
    for service in SERVICES:
        keep.append(f"n_{service}")
        keep.append(f"per10k_{service}")
        for mode in MODES:
            keep.append(f"mean_minutes_{service}_{mode}")
            keep.append(f"gap_{service}_{mode}")
    frame = simplified[[column for column in keep if column in simplified.columns]].copy()
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "wards.geojson"
    frame.to_file(path, driver="GeoJSON")
    log(f"wrote wards.geojson ({len(frame)} wards, {path.stat().st_size / 1_048_576:.2f} MB)")


def write_facilities() -> None:
    facilities = gpd.read_file(PROCESSED / "facilities.geojson")
    rows = []
    for _, row in facilities.iterrows():
        osmid = _clean_id(row.get("osmid"))
        if osmid is None:
            continue
        ward = row.get("ward_no")
        try:
            ward_no = int(ward) if ward is not None and np.isfinite(float(ward)) else None
        except (TypeError, ValueError):
            ward_no = None
        name = row.get("name")
        rows.append(
            {
                "id": osmid,
                "service": str(row.get("service")),
                "name": str(name).strip() if isinstance(name, str) and name.strip() else None,
                "lon": round(float(row.geometry.x), 5),
                "lat": round(float(row.geometry.y), 5),
                "ward": ward_no,
            }
        )
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "facilities.json"
    path.write_text(json.dumps(rows, separators=(",", ":")), encoding="utf-8")
    log(f"wrote facilities.json ({len(rows):,} places, {path.stat().st_size / 1_048_576:.2f} MB)")


def write_click_data() -> None:
    write_cells()
    write_wards()
    write_facilities()


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def write_hexes() -> None:
    hexes = gpd.read_file(PROCESSED / "hexes.geojson")
    features = []
    for _, row in hexes.iterrows():
        props: dict = {"id": str(row["hex_id"]), "pop": int(round(float(row["pop"])))}
        if row.get("ward_no") is not None and np.isfinite(float(row["ward_no"])):
            props["w"] = int(row["ward_no"])
        for service in SERVICES:
            for mode in MODES:
                key = FIELD[(service, mode)]
                minutes = _finite_or_none(row.get(f"minutes_{service}_{mode}"))
                if minutes is not None:
                    props[key] = int(round(minutes))
        features.append(
            {
                "type": "Feature",
                "properties": props,
                "geometry": json.loads(gpd.GeoSeries([row.geometry]).to_json())["features"][0]["geometry"],
            }
        )
    payload = {"type": "FeatureCollection", "features": features}
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "hexes.geojson"
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    log(f"wrote hexes.geojson ({len(features)} hexes, {path.stat().st_size / 1_048_576:.2f} MB)")


def _weighted_mean(pop: np.ndarray, minutes: np.ndarray) -> float:
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    return float(np.average(minutes[ok], weights=pop[ok]))


def _share_drive_near_walk_far(frame, service: str) -> float:
    walk = frame[f"minutes_{service}_walk"].to_numpy(dtype=float)
    drive = frame[f"minutes_{service}_drive"].to_numpy(dtype=float)
    pop = frame["pop"].to_numpy(dtype=float)
    ok = np.isfinite(walk) & np.isfinite(drive) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    mask = ok & (drive <= 15) & (walk > 15)
    return float(pop[mask].sum() / pop[ok].sum())


def write_insights() -> None:
    import pandas as pd

    cells = gpd.read_file(CELLS)
    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")
    labels = {
        "hospital": "Hospitals",
        "school": "Schools",
        "park": "Parks",
        "metro": "Metro",
        "bus_station": "Bus stations",
    }

    access = []
    mode_gap = []
    for service, label in labels.items():
        access.append({"place": label, "share": share_over(cells, f"minutes_{service}_walk")})
        mode_gap.append({"place": label, "share": _share_drive_near_walk_far(cells, service)})

    eligible = wards["is_eligible_for_hidden_gaps"].map(_as_bool)
    gaps_frame = wards.loc[eligible].copy()
    gaps_frame["gap_hospital_walk"] = pd.to_numeric(gaps_frame["gap_hospital_walk"], errors="coerce")
    gaps_frame = gaps_frame.loc[gaps_frame["gap_hospital_walk"] > 0].sort_values(
        "gap_hospital_walk", ascending=False
    ).head(10)

    pop = cells["pop"].to_numpy(dtype=float)
    centre_x = float(np.average(cells.geometry.x, weights=pop))
    centre_y = float(np.average(cells.geometry.y, weights=pop))
    points = wards.geometry.representative_point()
    distance = np.hypot(points.x - centre_x, points.y - centre_y)
    rings = wards[["ward_no", "ward_name", "pop", "n_hospital"]].copy()
    rings["distance_deg"] = distance.to_numpy()
    rings["ring"] = pd.qcut(
        rings["distance_deg"].rank(method="first"),
        4,
        labels=["Core", "Inner", "Outer", "Edge"],
    )

    gaps = []
    for _, row in gaps_frame.iterrows():
        ring_row = rings.loc[rings["ward_no"] == row["ward_no"]]
        gaps.append(
            {
                "ward": str(row["ward_name"]),
                "minutes": float(row["mean_minutes_hospital_walk"]),
                "pop": float(row["pop"]),
                "n_hospital": int(row["n_hospital"]),
                "gap": float(row["gap_hospital_walk"]),
                "distance_deg": float(ring_row["distance_deg"].iloc[0]) if not ring_row.empty else None,
            }
        )

    joined = cells.copy()
    joined["geometry"] = joined.geometry.representative_point()
    located = gpd.sjoin(joined, wards[["ward_no", "geometry"]], how="left", predicate="within")
    if "cell_id" in located.columns:
        located = located.drop_duplicates("cell_id")
    located = located.merge(rings[["ward_no", "ring"]], on="ward_no", how="left")
    core_rows = []
    for ring_name, group in located.groupby("ring", observed=True):
        group_pop = group["pop"].to_numpy(dtype=float)
        for service, label in labels.items():
            minutes = group[f"minutes_{service}_walk"].to_numpy(dtype=float)
            core_rows.append(
                {
                    "ring": str(ring_name),
                    "place": label,
                    "minutes": _weighted_mean(group_pop, minutes),
                }
            )

    far_frame = wards.copy()
    total = 0
    for service in SERVICES:
        column = f"mean_minutes_{service}_walk"
        flag = pd.to_numeric(far_frame[column], errors="coerce") > 15
        far_frame[f"far_{service}"] = flag.fillna(False)
        total = total + flag.fillna(False).astype(int)
    far_frame["far_count"] = total
    far_listed = far_frame.sort_values(["far_count", "pop"], ascending=[False, False]).head(10)
    far = [
        {
            "ward": str(row["ward_name"]),
            "far_count": int(row["far_count"]),
            "pop": float(row["pop"]),
        }
        for _, row in far_listed.iterrows()
    ]
    several = int((far_frame["far_count"] >= 3).sum())

    city_span = float(rings["distance_deg"].max() - rings["distance_deg"].min())
    top_span = float(gaps_frame.merge(rings[["ward_no", "distance_deg"]], on="ward_no")["distance_deg"].max()
                     - gaps_frame.merge(rings[["ward_no", "distance_deg"]], on="ward_no")["distance_deg"].min()) if len(gaps_frame) else 0.0
    payload = {
        "access": access,
        "gaps": gaps,
        "gapMeta": {
            "citySpan": city_span,
            "topSpan": top_span,
            "cityHospitalMedian": float(pd.to_numeric(wards["n_hospital"], errors="coerce").median()),
            "topHospitalMedian": float(pd.to_numeric(gaps_frame["n_hospital"], errors="coerce").median()) if len(gaps_frame) else None,
            "topMinutesMedian": float(pd.to_numeric(gaps_frame["mean_minutes_hospital_walk"], errors="coerce").median()) if len(gaps_frame) else None,
        },
        "core": core_rows,
        "modeGap": mode_gap,
        "far": far,
        "farSeveral": several,
    }
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "insights.json"
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    log(f"wrote insights.json ({path.stat().st_size / 1024:.1f} KB)")


def write_network() -> None:
    import pandas as pd

    cells = gpd.read_file(CELLS)
    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")
    facilities = gpd.read_file(PROCESSED / "facilities.geojson")
    hospitals = facilities[facilities["service"] == "hospital"].copy()
    hospitals["osmid"] = hospitals["osmid"].map(_clean_id)
    osmid_to_ward = {
        row.osmid: int(row.ward_no)
        for row in hospitals.itertuples(index=False)
        if row.osmid and pd.notna(row.ward_no)
    }
    points = wards.geometry.representative_point()
    ward_rows = []
    positions: dict[int, tuple[float, float]] = {}
    for number, point, row in zip(wards["ward_no"], points, wards.itertuples(index=False)):
        ward_no = int(number)
        positions[ward_no] = (float(point.x), float(point.y))
        gap = _finite_or_none(getattr(row, "gap_hospital_walk", None))
        ward_rows.append(
            {
                "id": ward_no,
                "name": str(row.ward_name),
                "lon": round(float(point.x), 5),
                "lat": round(float(point.y), 5),
                "pop": float(row.pop),
                "gap": gap,
            }
        )

    joined = cells.copy()
    joined["geometry"] = joined.geometry.representative_point()
    located = gpd.sjoin(joined, wards[["ward_no", "geometry"]], how="left", predicate="within")
    if "cell_id" in located.columns:
        located = located.drop_duplicates("cell_id")

    links = []
    inside = 0
    column = "nearest_hospital_walk"
    if column in located.columns:
        for ward_no, group in located.groupby("ward_no"):
            if pd.isna(ward_no):
                continue
            tally: dict[str, float] = {}
            ids = group[column].map(_clean_id)
            pop = pd.to_numeric(group["pop"], errors="coerce").fillna(0)
            for osmid, weight in zip(ids, pop):
                if not osmid or weight <= 0:
                    continue
                tally[osmid] = tally.get(osmid, 0.0) + float(weight)
            if not tally:
                continue
            chosen = max(tally, key=tally.get)
            dest = osmid_to_ward.get(chosen)
            origin = int(ward_no)
            if dest is None:
                continue
            if dest == origin:
                inside += 1
                continue
            if origin in positions and dest in positions:
                links.append([origin, dest])

    gaps = [row["gap"] for row in ward_rows if row["gap"] is not None]
    limit = float(max(max(abs(value) for value in gaps), 1.0)) if gaps else 1.0
    payload = {"inside": inside, "gapLimit": limit, "wards": ward_rows, "links": links}
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "network.json"
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    log(f"wrote network.json ({path.stat().st_size / 1024:.1f} KB, {len(links)} links, {inside} inside)")


def encode_polyline(lon: np.ndarray, lat: np.ndarray) -> str:
    """Google-encoded polyline; coordinates are lat, lon."""
    chunks: list[str] = []
    prev_lat = 0
    prev_lon = 0
    for y, x in zip(lat, lon):
        ilat = int(round(float(y) * 1e5))
        ilon = int(round(float(x) * 1e5))
        for value in (ilat - prev_lat, ilon - prev_lon):
            value = ~(value << 1) if value < 0 else value << 1
            while value >= 0x20:
                chunks.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            chunks.append(chr(value + 63))
        prev_lat = ilat
        prev_lon = ilon
    return "".join(chunks)


def write_routes() -> None:
    from scipy.sparse import load_npz
    from scipy.sparse.csgraph import dijkstra

    path = WEB_DATA / "routes.json"
    if path.exists() and path.stat().st_size > 1000:
        log(f"skip routes.json ({path.stat().st_size / 1_048_576:.2f} MB already on disk)")
        return

    matrix = load_npz(PROCESSED / "streets" / "walk_matrix.npz").tocsr()
    nodes = np.load(NODES)
    keys = [str(key) for key in nodes["keys"]]
    lookup = {key: index for index, key in enumerate(keys)}
    lon = nodes["lon"].astype(float)
    lat = nodes["lat"].astype(float)
    tree = cKDTree(np.column_stack([nodes["x"].astype(float), nodes["y"].astype(float)]))

    from pyproj import Transformer

    transformer = Transformer.from_crs(4326, 32643, always_xy=True)
    cells = gpd.read_file(CELLS)
    facilities = gpd.read_file(PROCESSED / "facilities.geojson")
    facilities["osmid"] = facilities["osmid"].map(_clean_id)
    facility_index: dict[tuple[str, str], int] = {}
    for _, row in facilities.iterrows():
        osmid = row["osmid"]
        if not osmid:
            continue
        x, y = transformer.transform(float(row.geometry.x), float(row.geometry.y))
        distance, index = tree.query([x, y], k=1)
        if not np.isfinite(distance) or float(distance) > 500:
            continue
        facility_index[(str(row["service"]), osmid)] = int(index)

    payload: dict[str, dict[str, str]] = {service: {} for service in SERVICES}
    batch_size = 40
    for service in SERVICES:
        column = f"nearest_{service}_walk"
        groups: dict[str, list[tuple[str, int]]] = {}
        for _, row in cells.iterrows():
            nearest = _clean_id(row.get(column))
            walk_node = _clean_id(row.get("walk_node"))
            cell_id = str(row["cell_id"])
            if not nearest or not walk_node:
                continue
            origin = lookup.get(walk_node)
            dest = facility_index.get((service, nearest))
            if origin is None or dest is None:
                continue
            groups.setdefault(nearest, []).append((cell_id, origin))

        facility_ids = list(groups.keys())
        log(f"routes {service}: {len(facility_ids):,} facilities, {sum(len(v) for v in groups.values()):,} cells")
        stored = 0
        for start in range(0, len(facility_ids), batch_size):
            batch = facility_ids[start : start + batch_size]
            indices = np.asarray(
                [facility_index[(service, facility_id)] for facility_id in batch],
                dtype=np.int32,
            )
            _distance, predecessors = dijkstra(
                matrix,
                directed=True,
                indices=indices,
                return_predecessors=True,
            )
            if predecessors.ndim == 1:
                predecessors = predecessors.reshape(1, -1)
            for batch_i, facility_id in enumerate(batch):
                dest = int(indices[batch_i])
                preds = predecessors[batch_i]
                for cell_id, origin in groups[facility_id]:
                    if origin == dest:
                        continue
                    cursor = int(origin)
                    chain = [cursor]
                    ok = False
                    for _ in range(matrix.shape[0] + 1):
                        previous = int(preds[cursor])
                        if previous < 0:
                            break
                        chain.append(previous)
                        cursor = previous
                        if cursor == dest:
                            ok = True
                            break
                    if not ok or len(chain) < 2:
                        continue
                    payload[service][cell_id] = encode_polyline(lon[chain], lat[chain])
                    stored += 1
            log(f"  {service} batch {start // batch_size + 1}/{(len(facility_ids) + batch_size - 1) // batch_size}, stored {stored:,}")
        log(f"routes {service}: wrote {stored:,} paths")

    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    log(f"wrote routes.json ({path.stat().st_size / 1_048_576:.2f} MB)")


def main() -> None:
    bounds_path = PROCESSED / "streets" / "bounds.json"
    bounds_json = json.loads(bounds_path.read_text(encoding="utf-8"))
    bounds = (bounds_json["west"], bounds_json["south"], bounds_json["east"], bounds_json["north"])
    index, lon, lat = load_nodes()
    log(f"nodes {len(index):,}")
    cell_lon, cell_lat, cell_minutes = load_cells()
    tree = cKDTree(np.column_stack([cell_lon, cell_lat]))
    origin, destination, arterial = read_edges(index, lon, lat, bounds)
    mids = np.column_stack([(lon[origin] + lon[destination]) / 2, (lat[origin] + lat[destination]) / 2])
    _distance, cell_index = tree.query(mids, k=1)
    fields = {name: values[cell_index] for name, values in cell_minutes.items()}
    TMP.mkdir(parents=True, exist_ok=True)
    write_lines(TMP / "arterial.geojsonl", origin[arterial], destination[arterial], lon, lat, {name: values[arterial] for name, values in fields.items()})
    local = ~arterial
    write_lines(TMP / "local.geojsonl", origin[local], destination[local], lon, lat, {name: values[local] for name, values in fields.items()})
    write_meta(bounds)
    write_summary()
    write_click_data()
    write_hexes()
    write_insights()
    write_network()


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "summary":
        write_summary()
    elif command == "click":
        write_click_data()
    elif command == "routes":
        write_routes()
    elif command == "hexes":
        write_hexes()
    elif command == "insights":
        write_insights()
    elif command == "network":
        write_network()
    elif command == "findings":
        write_hexes()
        write_insights()
        write_network()
    else:
        main()
