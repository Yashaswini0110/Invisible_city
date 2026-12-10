"""Street paths for drive clicks.

The driving graph is not in this checkout, so each line is the shortest
path on the stored walk network from the cell's walk node to the nearest
drive facility. The minutes shown on the map stay the precomputed drive times.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from pyproj import Transformer
from scipy.sparse import load_npz
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
WEB_DATA = ROOT / "web" / "public" / "data"
SERVICES = ("hospital", "school", "park", "metro", "bus_station")
SNAP_METRES = 500.0
BATCH = 40


def log(message: str) -> None:
    print(message, flush=True)


def clean_id(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in {"none", "nan", "null"}:
        return None
    if text.endswith(".0"):
        text = text[:-2]
    return text


def encode_polyline(lon: np.ndarray, lat: np.ndarray) -> str:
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


def main() -> None:
    matrix = load_npz(PROCESSED / "streets" / "walk_matrix.npz").tocsr()
    nodes = np.load(PROCESSED / "streets" / "walk_nodes.npz")
    keys = [str(key) for key in nodes["keys"]]
    lookup = {key: index for index, key in enumerate(keys)}
    lon = nodes["lon"].astype(float)
    lat = nodes["lat"].astype(float)
    tree = cKDTree(np.column_stack([nodes["x"].astype(float), nodes["y"].astype(float)]))
    log(f"nodes {len(keys):,}  edges {matrix.nnz:,}")

    transformer = Transformer.from_crs(4326, 32643, always_xy=True)
    facilities = json.loads((WEB_DATA / "facilities.json").read_text(encoding="utf-8"))
    facility_index: dict[tuple[str, str], int] = {}
    for row in facilities:
        osmid = clean_id(row.get("id"))
        service = row.get("service")
        if not osmid or service not in SERVICES:
            continue
        x, y = transformer.transform(float(row["lon"]), float(row["lat"]))
        distance, index = tree.query([x, y], k=1)
        if not np.isfinite(distance) or float(distance) > SNAP_METRES:
            continue
        facility_index[(str(service), osmid)] = int(index)
    log(f"snapped facilities {len(facility_index):,}")

    cells = json.loads((INTERIM / "cell_times_v2.geojson").read_text(encoding="utf-8"))
    groups: dict[str, dict[str, list[tuple[str, int]]]] = {service: {} for service in SERVICES}
    for feature in cells["features"]:
        props = feature["properties"]
        cell_id = str(props["cell_id"])
        origin_key = clean_id(props.get("walk_node"))
        if not origin_key:
            continue
        origin = lookup.get(origin_key)
        if origin is None:
            continue
        for service in SERVICES:
            nearest = clean_id(props.get(f"nearest_{service}_drive"))
            if not nearest:
                continue
            dest = facility_index.get((service, nearest))
            if dest is None:
                continue
            groups[service].setdefault(nearest, []).append((cell_id, origin))

    payload: dict[str, dict[str, str]] = {service: {} for service in SERVICES}
    for service in SERVICES:
        facility_ids = list(groups[service].keys())
        cell_count = sum(len(v) for v in groups[service].values())
        log(f"drive routes {service}: {len(facility_ids):,} facilities, {cell_count:,} cells")
        stored = 0
        for start in range(0, len(facility_ids), BATCH):
            batch = facility_ids[start : start + BATCH]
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
                for cell_id, origin in groups[service][facility_id]:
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
            log(
                f"  {service} batch {start // BATCH + 1}/{(len(facility_ids) + BATCH - 1) // BATCH}, stored {stored:,}"
            )
        log(f"drive routes {service}: wrote {stored:,} paths")

    WEB_DATA.mkdir(parents=True, exist_ok=True)
    path = WEB_DATA / "drive_routes.json"
    path.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    log(f"wrote drive_routes.json ({path.stat().st_size / 1_048_576:.2f} MB)")


if __name__ == "__main__":
    main()
