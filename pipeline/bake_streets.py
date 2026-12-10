"""Bake one dark street drawing per walk, coloured by minutes to the nearest place.

The browser never sees the street graph. A compressed walk matrix is saved beside
the images so one click can trace a single path.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import osmnx as ox
from matplotlib.collections import LineCollection
from pyproj import Transformer
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix, save_npz

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
INTERIM = ROOT / "data" / "interim"
OUT = PROCESSED / "streets"
SERVICES = ("hospital", "school", "park", "metro", "bus_station")
VMAX = 40.0


def node_key(value) -> str:
    text = str(value)
    if text.endswith(".0"):
        text = text[:-2]
    return text


def log(message: str) -> None:
    print(message, flush=True)


def load_walk():
    path = RAW / "graph_walk.graphml"
    log(f"load {path.name}")
    graph = ox.load_graphml(path)
    crs = graph.graph.get("crs", "EPSG:32643")
    nodes = list(graph.nodes)
    xs = np.array([float(graph.nodes[node]["x"]) for node in nodes], dtype=float)
    ys = np.array([float(graph.nodes[node]["y"]) for node in nodes], dtype=float)
    transformer = Transformer.from_crs(crs, 4326, always_xy=True)
    lon, lat = transformer.transform(xs, ys)
    lon = np.asarray(lon, dtype=float)
    lat = np.asarray(lat, dtype=float)
    index = {node: position for position, node in enumerate(nodes)}
    rows = []
    cols = []
    values = []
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
    for (origin, destination), seconds in best.items():
        rows.append(origin)
        cols.append(destination)
        values.append(seconds)
    matrix = csr_matrix((values, (rows, cols)), shape=(len(nodes), len(nodes)))
    keys = np.array([node_key(node) for node in nodes])
    return {
        "matrix": matrix,
        "keys": keys,
        "lon": lon,
        "lat": lat,
        "x": xs,
        "y": ys,
        "edges": list(best.keys()),
    }


def save_router(pack) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    save_npz(OUT / "walk_matrix.npz", pack["matrix"])
    np.savez_compressed(
        OUT / "walk_nodes.npz",
        keys=pack["keys"],
        lon=pack["lon"],
        lat=pack["lat"],
        x=pack["x"],
        y=pack["y"],
    )
    log(f"router: {pack['matrix'].shape[0]:,} nodes, {pack['matrix'].nnz:,} edges")


def draw(pack, cells: tuple[np.ndarray, np.ndarray, np.ndarray], bounds, path: Path) -> None:
    west, south, east, north = bounds
    inside = (
        (pack["lon"] >= west)
        & (pack["lon"] <= east)
        & (pack["lat"] >= south)
        & (pack["lat"] <= north)
    )
    if not inside.any():
        raise RuntimeError("no walk nodes inside the ward bounds")
    segments = []
    mids = []
    for origin, destination in pack["edges"]:
        if not inside[origin] and not inside[destination]:
            continue
        segments.append(
            [
                (pack["lon"][origin], pack["lat"][origin]),
                (pack["lon"][destination], pack["lat"][destination]),
            ]
        )
        mids.append(
            (
                (pack["lon"][origin] + pack["lon"][destination]) / 2,
                (pack["lat"][origin] + pack["lat"][destination]) / 2,
            )
        )
    mids = np.asarray(mids, dtype=float)
    cell_lon, cell_lat, cell_values = cells
    _, cell_index = cKDTree(np.column_stack([cell_lon, cell_lat])).query(mids, k=1)
    colour = np.asarray(cell_values, dtype=float)[cell_index]
    log(f"draw {len(segments):,} street segments -> {path.name}")
    width = east - west
    height = north - south
    figure_w = 10
    figure_h = max(figure_w * height / width, 4)
    figure, axis = plt.subplots(figsize=(figure_w, figure_h), dpi=160)
    figure.patch.set_facecolor("#111318")
    axis.set_facecolor("#111318")
    collection = LineCollection(
        segments,
        cmap="cividis",
        linewidths=0.35,
        alpha=0.9,
        norm=plt.Normalize(vmin=0, vmax=VMAX),
    )
    collection.set_array(np.clip(colour, 0, VMAX))
    axis.add_collection(collection)
    axis.set_xlim(west, east)
    axis.set_ylim(south, north)
    axis.set_aspect("auto")
    axis.axis("off")
    figure.subplots_adjust(0, 0, 1, 1)
    figure.savefig(path, dpi=160, facecolor=figure.get_facecolor(), pad_inches=0)
    plt.close(figure)


def main() -> None:
    cells = gpd.read_file(INTERIM / "cell_times_v2.geojson")
    wards = gpd.read_file(PROCESSED / "ward_scores.geojson")
    bounds = wards.total_bounds  # west, south, east, north
    pad = 0.01
    bounds = (bounds[0] - pad, bounds[1] - pad, bounds[2] + pad, bounds[3] + pad)
    pack = load_walk()
    save_router(pack)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "bounds.json").write_text(
        json.dumps({"west": bounds[0], "south": bounds[1], "east": bounds[2], "north": bounds[3]}),
        encoding="utf-8",
    )
    present = [service for service in SERVICES if f"minutes_{service}_walk" in cells.columns]
    for service in present:
        target = OUT / f"{service}_walk.png"
        if target.exists() and target.stat().st_size > 0:
            log(f"skip existing {target.name}")
            continue
        values = cells[f"minutes_{service}_walk"].to_numpy(dtype=float)
        draw(pack, (cells.geometry.x.to_numpy(), cells.geometry.y.to_numpy(), values), bounds, target)
    log("street drawings written")


if __name__ == "__main__":
    main()
