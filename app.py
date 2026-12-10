"""Where to look in Bengaluru: walk time across the city, and where the count is wrong."""

from __future__ import annotations

import base64
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.sparse import load_npz
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parent
WARDS_PATH = ROOT / "data" / "processed" / "ward_scores.geojson"
HEX_PATH = ROOT / "data" / "processed" / "hexes.geojson"
FACILITIES_PATH = ROOT / "data" / "processed" / "facilities.geojson"
CELLS_PATH = ROOT / "data" / "interim" / "cell_times_v2.geojson"
STREETS = ROOT / "data" / "processed" / "streets"
ROUTER_MATRIX = STREETS / "walk_matrix.npz"
ROUTER_NODES = STREETS / "walk_nodes.npz"

SERVICES = {
    "Hospitals": "hospital",
    "Schools": "school",
    "Parks": "park",
    "Metro": "metro",
    "Bus station": "bus_station",
}
MODES = {"Walk": "walk", "Drive": "drive"}
NOUN = {
    "hospital": "hospital",
    "school": "school",
    "park": "park",
    "metro": "metro station",
    "bus_station": "bus station",
}
PLURAL = {
    "hospital": "hospitals",
    "school": "schools",
    "park": "parks",
    "metro": "metro stations",
    "bus_station": "bus stations",
}
BANDS = ["Under 10 min", "10 to 20 min", "Over 20 min", "No street"]
BAND_COLOR = {
    "Under 10 min": "#8ECAE6",
    "10 to 20 min": "#FFD60A",
    "Over 20 min": "#FF6B35",
    "No street": "#2C3140",
}
PAPER = "#111318"
INK = "#f2f2f2"
BLUE = "#0072B2"
ORANGE = "#E69F00"
NEUTRAL = "#d0d0d0"
GAP_SCALE = [(0.0, BLUE), (0.5, NEUTRAL), (1.0, ORANGE)]
OVER_MINUTES = 15.0
SNAP_MAX_M = 500.0


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def clean_id(value) -> str | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    text = str(value).strip()
    if text.lower() in {"", "none", "nan", "<na>"}:
        return None
    if text.endswith(".0"):
        text = text[:-2]
    return text


def service_label(service: str) -> str:
    return {value: key for key, value in SERVICES.items()}.get(service, service)


def available_services(frame: pd.DataFrame) -> dict[str, str]:
    kept = {}
    for label, service in SERVICES.items():
        column = f"minutes_{service}_walk"
        if column in frame.columns and pd.to_numeric(frame[column], errors="coerce").notna().any():
            kept[label] = service
    return kept or {"Hospitals": "hospital"}


@st.cache_data
def load_tables():
    wards = gpd.read_file(WARDS_PATH)
    hexes = gpd.read_file(HEX_PATH)
    facilities = gpd.read_file(FACILITIES_PATH)
    cells = gpd.read_file(CELLS_PATH)
    for frame in (wards, hexes, cells):
        if frame.crs is None:
            frame.set_crs(4326, inplace=True)
    wards["ward_no"] = pd.to_numeric(wards["ward_no"], errors="coerce").astype("Int64")
    hexes["ward_no"] = pd.to_numeric(hexes["ward_no"], errors="coerce").astype("Int64")
    wards["is_eligible_for_hidden_gaps"] = wards["is_eligible_for_hidden_gaps"].map(_as_bool)
    facilities["osmid"] = facilities["osmid"].map(clean_id)
    facilities["service"] = facilities["service"].astype(str)
    if "ward_no" in facilities.columns:
        facilities["ward_no"] = pd.to_numeric(facilities["ward_no"], errors="coerce").astype("Int64")
    return wards, hexes, facilities, cells


def ring(geometry):
    geom = geometry
    if geom is None or geom.is_empty:
        return [], []
    if geom.geom_type == "MultiPolygon":
        geom = max(geom.geoms, key=lambda part: part.area)
    if geom.geom_type != "Polygon":
        return [], []
    coords = list(geom.exterior.coords)
    return [point[0] for point in coords], [point[1] for point in coords]


def outline(frame: gpd.GeoDataFrame):
    lons: list[float | None] = []
    lats: list[float | None] = []
    for geometry in frame.geometry:
        lon, lat = ring(geometry)
        if not lon:
            continue
        lons.extend(lon)
        lats.extend(lat)
        lons.append(None)
        lats.append(None)
    return lons, lats


def gap_limit(series: pd.Series) -> float:
    values = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    finite = values[np.isfinite(values)]
    if len(finite) == 0:
        return 1.0
    return float(max(np.max(np.abs(finite)), 1.0))


def weighted_mean(pop: np.ndarray, minutes: np.ndarray) -> float:
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    return float(np.average(minutes[ok], weights=pop[ok]))


def hospital_walk_finding(wards: pd.DataFrame) -> str:
    eligible = wards[wards["is_eligible_for_hidden_gaps"]].copy()
    gaps = pd.to_numeric(eligible["gap_hospital_walk"], errors="coerce")
    eligible = eligible.loc[gaps.notna()].copy()
    gaps = gaps.loc[eligible.index]
    if eligible.empty:
        return "Hospital walking scores are missing, so there is no finding to show."
    top = eligible.loc[gaps.idxmax()]
    wide = int((gaps > 30).sum())
    return (
        f"On foot, {wide} wards rank more than 30 places worse by time to the nearest hospital "
        f"than by hospitals per 10,000 people. The widest gap is {top['ward_name']}: "
        f"count rank {top['rank_count_hospital']:.0f}, time rank {top['rank_time_hospital_walk']:.0f}, "
        f"{top['mean_minutes_hospital_walk']:.0f} minutes, "
        f"{top['per10k_hospital']:.2f} hospitals per 10,000 people."
    )


def hidden_gaps(wards: pd.DataFrame, service: str, mode: str) -> pd.DataFrame:
    gap_col = f"gap_{service}_{mode}"
    frame = wards[wards["is_eligible_for_hidden_gaps"]].copy()
    frame[gap_col] = pd.to_numeric(frame[gap_col], errors="coerce")
    frame = frame[frame[gap_col] > 0].sort_values(gap_col, ascending=False)
    return frame.head(10)


def worse_than(frame: pd.DataFrame, column: str, value: float) -> float:
    minutes = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
    pop = pd.to_numeric(frame["pop"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any() or not np.isfinite(value):
        return float("nan")
    return float(pop[ok & (minutes < value)].sum() / pop[ok].sum())


def share_over(frame: pd.DataFrame, column: str, limit: float = OVER_MINUTES) -> float:
    minutes = pd.to_numeric(frame[column], errors="coerce").to_numpy(dtype=float)
    pop = pd.to_numeric(frame["pop"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(minutes) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    return float(pop[ok & (minutes > limit)].sum() / pop[ok].sum())


def share_drive_near_walk_far(frame: pd.DataFrame, service: str) -> float:
    walk = pd.to_numeric(frame[f"minutes_{service}_walk"], errors="coerce").to_numpy(dtype=float)
    drive = pd.to_numeric(frame[f"minutes_{service}_drive"], errors="coerce").to_numpy(dtype=float)
    pop = pd.to_numeric(frame["pop"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(walk) & np.isfinite(drive) & np.isfinite(pop) & (pop > 0)
    if not ok.any():
        return float("nan")
    mask = ok & (drive <= OVER_MINUTES) & (walk > OVER_MINUTES)
    return float(pop[mask].sum() / pop[ok].sum())


def dark_layout(figure: go.Figure, height: int) -> go.Figure:
    figure.update_layout(
        paper_bgcolor=PAPER,
        plot_bgcolor=PAPER,
        font={"color": INK},
        height=height,
        margin={"l": 8, "r": 8, "t": 36, "b": 8},
    )
    return figure


def hex_payload(hexes: gpd.GeoDataFrame) -> dict:
    frame = hexes[["hex_id", "geometry"]].copy()
    return json.loads(frame.to_json())


def minute_band(value) -> str:
    if value is None or not np.isfinite(value):
        return "No street"
    if value <= 10:
        return "Under 10 min"
    if value <= 20:
        return "10 to 20 min"
    return "Over 20 min"


def build_hex_map(hexes, wards, service, mode, selected_hex, compare_ward, route, streets):
    minute_col = f"minutes_{service}_{mode}"
    painted = hexes.copy()
    minutes = pd.to_numeric(painted[minute_col], errors="coerce")
    painted["band"] = [minute_band(value) for value in minutes]
    painted["band"] = pd.Categorical(painted["band"], categories=BANDS, ordered=True)
    noun = NOUN.get(service, service)
    how = "Drive" if mode == "drive" else "Walk"
    figure = px.choropleth(
        painted,
        geojson=hex_payload(painted),
        locations="hex_id",
        featureidkey="properties.hex_id",
        color="band",
        color_discrete_map=BAND_COLOR,
        category_orders={"band": BANDS},
        hover_name="ward_name",
        hover_data={minute_col: ":.0f", "pop": ":.0f", "hex_id": False, "band": False},
        labels={minute_col: "Minutes", "pop": "People", "band": ""},
    )
    figure.update_traces(marker_line_width=0.3, marker_line_color="#1a1e27", showlegend=True)
    if streets is not None and len(streets[0]) > 0:
        figure.add_trace(
            go.Scattergeo(
                lon=streets[0],
                lat=streets[1],
                mode="lines",
                line={"width": 0.6, "color": "#9AA4B2"},
                hoverinfo="skip",
                showlegend=False,
                name="Streets",
            )
        )
    chosen = painted.loc[painted["hex_id"] == selected_hex]
    if not chosen.empty and pd.notna(chosen.iloc[0]["ward_no"]):
        ward_no = int(chosen.iloc[0]["ward_no"])
        lon, lat = outline(painted.loc[painted["ward_no"] == ward_no])
        figure.add_trace(
            go.Scattergeo(
                lon=lon, lat=lat, mode="lines",
                line={"width": 2.2, "color": "#ffffff"},
                hoverinfo="skip", showlegend=False, name="Ward",
            )
        )
        ward = wards.loc[wards["ward_no"] == ward_no]
        if not ward.empty:
            spot = ward.iloc[0].geometry.representative_point()
            figure.add_trace(
                go.Scattergeo(
                    lon=[spot.x], lat=[spot.y], mode="text",
                    text=[ward.iloc[0]["ward_name"]],
                    textfont={"color": "#ffffff", "size": 13},
                    hoverinfo="skip", showlegend=False, name="Label",
                )
            )
    if compare_ward is not None:
        other = wards.loc[wards["ward_no"] == int(compare_ward)]
        if not other.empty:
            lon, lat = ring(other.iloc[0].geometry)
            figure.add_trace(
                go.Scattergeo(
                    lon=lon, lat=lat, mode="lines",
                    line={"width": 2.2, "color": "#56B4E9"},
                    hoverinfo="skip", showlegend=False, name="Compare",
                )
            )
    if route is not None:
        figure.add_trace(
            go.Scattergeo(
                lon=list(route[0]), lat=list(route[1]), mode="lines",
                line={"width": 4, "color": "#ffffff"},
                hoverinfo="skip", showlegend=False, name="Route",
            )
        )
    figure.update_geos(fitbounds="locations", visible=False, bgcolor=PAPER, showframe=False, projection_type="mercator")
    figure.update_layout(
        paper_bgcolor=PAPER,
        margin={"l": 0, "r": 0, "t": 36, "b": 0},
        height=620,
        showlegend=True,
        legend={"orientation": "h", "y": 1.02, "x": 0, "font": {"color": INK}, "bgcolor": "rgba(0,0,0,0)"},
        title={"text": f"{how} to a {noun}", "x": 0, "font": {"color": INK, "size": 16}},
        font={"color": INK},
    )
    return figure


def image_uri(path: Path) -> str:
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{encoded}"


def build_street_map(wards, service, selected_ward, route):
    bounds = json.loads((STREETS / "bounds.json").read_text(encoding="utf-8"))
    west, south, east, north = bounds["west"], bounds["south"], bounds["east"], bounds["north"]
    figure = go.Figure()
    figure.add_layout_image(
        source=image_uri(STREETS / f"{service}_walk.png"),
        xref="x",
        yref="y",
        x=west,
        y=south,
        sizex=east - west,
        sizey=north - south,
        xanchor="left",
        yanchor="bottom",
        sizing="stretch",
        layer="below",
    )
    ward_numbers = []
    for _, ward in wards.iterrows():
        lon, lat = ring(ward.geometry)
        if not lon:
            continue
        number = int(ward["ward_no"])
        ward_numbers.append(number)
        selected = selected_ward is not None and number == int(selected_ward)
        figure.add_trace(
            go.Scatter(
                x=lon,
                y=lat,
                mode="lines",
                fill="toself",
                fillcolor="rgba(0,0,0,0)",
                line={"width": 2.2 if selected else 0.6, "color": "#FDE725" if selected else "#9aa0a6"},
                hovertext=ward["ward_name"],
                hoverinfo="text",
                customdata=[number] * len(lon),
                showlegend=False,
                name=str(number),
            )
        )
    if route is not None:
        figure.add_trace(
            go.Scatter(
                x=list(route[0]),
                y=list(route[1]),
                mode="lines",
                line={"width": 3, "color": "#FDE725"},
                hoverinfo="skip",
                showlegend=False,
                name="route",
            )
        )
    figure.update_xaxes(range=[west, east], visible=False)
    figure.update_yaxes(range=[south, north], visible=False)
    dark_layout(figure, 680)
    figure.update_layout(margin={"l": 0, "r": 0, "t": 0, "b": 0})
    return figure, ward_numbers


def build_scatter(wards, service, mode, selected_ward):
    gap_col = f"gap_{service}_{mode}"
    per_col = f"per10k_{service}"
    time_col = f"mean_minutes_{service}_{mode}"
    label = service_label(service)
    mode_label = "walk" if mode == "walk" else "drive"
    limit = gap_limit(wards[gap_col])
    figure = px.scatter(
        wards,
        x=per_col,
        y=time_col,
        color=gap_col,
        color_continuous_scale=GAP_SCALE,
        range_color=(-limit, limit),
        hover_name="ward_name",
        labels={
            per_col: f"{label} per 10,000 people",
            time_col: f"Population-weighted mean {mode_label} time (minutes)",
            gap_col: "Gap",
        },
    )
    chosen = wards.loc[wards["ward_no"] == selected_ward]
    if not chosen.empty:
        figure.add_trace(
            go.Scatter(
                x=chosen[per_col],
                y=chosen[time_col],
                mode="markers",
                marker={"size": 14, "color": INK, "symbol": "circle-open", "line": {"width": 2}},
                name=str(chosen.iloc[0]["ward_name"]),
                hoverinfo="skip",
            )
        )
    dark_layout(figure, 460)
    figure.update_layout(title="Upper right: many facilities, long trips", coloraxis_showscale=False)
    figure.update_xaxes(gridcolor="#2a2e38", zeroline=False)
    figure.update_yaxes(gridcolor="#2a2e38", zeroline=False)
    return figure


def selection_points(event):
    if event is None:
        return []
    selection = event.get("selection") if isinstance(event, dict) else getattr(event, "selection", None)
    if selection is None:
        return []
    if isinstance(selection, dict):
        return selection.get("points") or []
    return getattr(selection, "points", None) or []


def point_custom(point):
    custom = point.get("customdata")
    if isinstance(custom, (list, tuple)):
        return custom[0] if custom else None
    return custom


@st.cache_resource
def load_router():
    if not ROUTER_MATRIX.exists() or not ROUTER_NODES.exists():
        return None
    matrix = load_npz(ROUTER_MATRIX)
    nodes = np.load(ROUTER_NODES)
    keys = [clean_id(key) for key in nodes["keys"]]
    lookup = {key: index for index, key in enumerate(keys) if key}
    tree = cKDTree(np.column_stack([nodes["x"], nodes["y"]]))
    return {
        "matrix": matrix,
        "lookup": lookup,
        "lon": nodes["lon"],
        "lat": nodes["lat"],
        "tree": tree,
    }


def project_point(lon: float, lat: float) -> tuple[float, float]:
    from pyproj import Transformer

    transformer = Transformer.from_crs(4326, 32643, always_xy=True)
    x, y = transformer.transform(lon, lat)
    return float(x), float(y)


def snap_facility(router, lon: float, lat: float):
    if router is None:
        return None
    x, y = project_point(lon, lat)
    distance, index = router["tree"].query([x, y], k=1)
    if not np.isfinite(distance) or float(distance) > SNAP_MAX_M:
        return None
    return int(index)


def street_path(origin_key: str | None, dest_index: int | None):
    router = load_router()
    if router is None or not origin_key or dest_index is None:
        return None
    origin = router["lookup"].get(origin_key)
    if origin is None:
        return None
    distance, predecessors = dijkstra(
        router["matrix"],
        directed=True,
        indices=int(origin),
        return_predecessors=True,
    )
    if not np.isfinite(distance[dest_index]):
        return None
    cursor = int(dest_index)
    chain = [cursor]
    for _ in range(len(predecessors) + 1):
        if cursor == origin:
            break
        previous = int(predecessors[cursor])
        if previous < 0:
            return None
        chain.append(previous)
        cursor = previous
    if chain[-1] != origin:
        return None
    chain.reverse()
    return router["lon"][chain], router["lat"][chain]


def route_for(hex_row, facilities: gpd.GeoDataFrame, service: str, mode: str):
    key = (str(hex_row["hex_id"]), service, mode)
    cache = st.session_state.setdefault("route_cache", {})
    if key in cache:
        return cache[key]
    dest = facilities[
        (facilities["service"] == service)
        & (facilities["osmid"] == clean_id(hex_row.get(f"nearest_{service}_{mode}")))
    ]
    if dest.empty:
        cache[key] = (None, True)
        return cache[key]
    place = dest.iloc[0]
    end = (float(place.geometry.x), float(place.geometry.y))
    start = (float(hex_row["origin_lon"]), float(hex_row["origin_lat"]))
    straight = ([start[0], end[0]], [start[1], end[1]])
    if mode != "walk":
        cache[key] = (straight, True)
        return cache[key]
    dest_index = snap_facility(load_router(), end[0], end[1])
    path = street_path(clean_id(hex_row.get("origin_walk_node")), dest_index)
    cache[key] = (straight, True) if path is None else (path, False)
    return cache[key]


def queue_ward(name: str) -> None:
    st.session_state["pending_ward"] = name


def apply_pending(hexes: gpd.GeoDataFrame) -> None:
    if "pending_ward" in st.session_state:
        name = st.session_state.pop("pending_ward")
        st.session_state["ward_picker"] = name
        subset = hexes[hexes["ward_name"] == name]
        if not subset.empty:
            st.session_state["hex_id"] = subset.loc[subset["pop"].idxmax(), "hex_id"]
    if "pending_hex" in st.session_state:
        hex_id = st.session_state.pop("pending_hex")
        match = hexes.loc[hexes["hex_id"] == hex_id]
        if not match.empty:
            st.session_state["hex_id"] = hex_id
            ward_name = match.iloc[0]["ward_name"]
            if isinstance(ward_name, str) and ward_name:
                st.session_state["ward_picker"] = ward_name


def read_hex_click(event, hexes: gpd.GeoDataFrame) -> None:
    points = selection_points(event)
    if not points:
        return
    hex_id = points[0].get("location")
    if hex_id is None or hex_id not in set(hexes["hex_id"]):
        return
    if hex_id != st.session_state.get("hex_id"):
        st.session_state["pending_hex"] = hex_id
        st.rerun()


def read_ward_click(event, ward_numbers: list[int]) -> None:
    points = selection_points(event)
    if not points:
        return
    point = points[0]
    number = point_custom(point)
    if number is None and "curve_number" in point:
        curve = int(point["curve_number"])
        if 0 <= curve < len(ward_numbers):
            number = ward_numbers[curve]
    if number is None:
        return
    try:
        number = int(number)
    except (TypeError, ValueError):
        return
    if number != st.session_state.get("picked_ward_no"):
        match_name = st.session_state.get("ward_no_to_name", {}).get(number)
        if match_name:
            queue_ward(match_name)
            st.rerun()


def km_between(lon1, lat1, lon2, lat2) -> float:
    mid = np.radians((lat1 + lat2) / 2)
    dx = (lon2 - lon1) * 111.32 * np.cos(mid)
    dy = (lat2 - lat1) * 110.57
    return float(np.hypot(dx, dy))


def counted(count: int, service: str) -> str:
    word = PLURAL[service] if count != 1 else NOUN[service]
    return f"{count} {word}"


def opening_line(wards: pd.DataFrame, hexes: pd.DataFrame, service: str, mode: str) -> str:
    noun = NOUN[service]
    walk_far = share_over(hexes, f"minutes_{service}_walk")
    if mode == "drive":
        drive_far = share_over(hexes, f"minutes_{service}_drive")
        close = 1 - drive_far if np.isfinite(drive_far) else float("nan")
        return (
            f"By car, {close:.0%} of people are within 15 minutes of a {noun}. "
            f"On foot, {walk_far:.0%} are beyond 15 minutes."
        )
    gaps = hidden_gaps(wards, service, mode)
    far_text = f"{walk_far:.0%} of the city is more than 15 minutes from a {noun}."
    if gaps.empty:
        return far_text
    top = gaps.iloc[0]
    minutes = float(top[f"mean_minutes_{service}_{mode}"])
    count = int(top[f"n_{service}"])
    name = top["ward_name"]
    if count == 0:
        return f"In {name} the nearest {noun} is {minutes:.0f} minutes away. {far_text}"
    return f"{name} has {counted(count, service)}, and the walk is still {minutes:.0f} minutes. {far_text}"


@st.cache_data
def ward_street_segments(ward_no: int):
    import shapely

    router = load_router()
    if router is None:
        return [], []
    wards = gpd.read_file(WARDS_PATH)
    wards["ward_no"] = pd.to_numeric(wards["ward_no"], errors="coerce")
    match = wards.loc[wards["ward_no"] == int(ward_no)]
    if match.empty:
        return [], []
    polygon = match.iloc[0].geometry
    lon = np.asarray(router["lon"], dtype=float)
    lat = np.asarray(router["lat"], dtype=float)
    minx, miny, maxx, maxy = polygon.bounds
    boxed = np.flatnonzero((lon >= minx) & (lon <= maxx) & (lat >= miny) & (lat <= maxy))
    if len(boxed) == 0:
        return [], []
    inside_box = shapely.contains_xy(polygon, lon[boxed], lat[boxed])
    inside_idx = boxed[np.asarray(inside_box, dtype=bool)]
    flag = np.zeros(len(lon), dtype=bool)
    flag[inside_idx] = True
    coo = router["matrix"].tocoo()
    keep = flag[coo.row] & flag[coo.col]
    rows = coo.row[keep]
    cols = coo.col[keep]
    if len(rows) > 3500:
        step = max(len(rows) // 3500, 1)
        rows = rows[::step]
        cols = cols[::step]
    xs: list[float | None] = []
    ys: list[float | None] = []
    for origin, dest in zip(rows, cols):
        xs.extend((float(lon[origin]), float(lon[dest]), None))
        ys.extend((float(lat[origin]), float(lat[dest]), None))
    return xs, ys


def place_fact(hex_row, facilities: gpd.GeoDataFrame, service: str, mode: str) -> str:
    osmid = clean_id(hex_row.get(f"nearest_{service}_{mode}"))
    dest = facilities[(facilities["service"] == service) & (facilities["osmid"] == osmid)]
    if dest.empty:
        return ""
    place = dest.iloc[0]
    name = place["name"] if isinstance(place["name"], str) and place["name"].strip() else "Unnamed"
    distance = km_between(float(hex_row["origin_lon"]), float(hex_row["origin_lat"]), place.geometry.x, place.geometry.y)
    away = "under 1 km" if distance < 1 else f"{distance:.0f} km"
    return f"Nearest {NOUN[service]}: {name}, {away}."


def spot_minutes(row, service: str, mode: str) -> str:
    value = pd.to_numeric(pd.Series([row.get(f"minutes_{service}_{mode}")]), errors="coerce").iloc[0]
    if pd.isna(value):
        return "—"
    return f"{value:.0f} min"


def profile_block(hex_row, wards, hexes, facilities, service, mode, compare_name, fell_back: bool) -> None:
    minute_col = f"minutes_{service}_{mode}"
    ward_no = hex_row["ward_no"]
    ward = wards.loc[wards["ward_no"] == ward_no]
    ward_name = hex_row["ward_name"] if isinstance(hex_row["ward_name"], str) else "This spot"
    current = pd.to_numeric(pd.Series([hex_row.get(minute_col)]), errors="coerce").iloc[0]
    headline = "No route" if pd.isna(current) else f"{current:.0f} min"
    how = "by car" if mode == "drive" else "on foot"
    st.subheader(ward_name)
    st.markdown(f"### {headline}")
    st.caption(f"to a {NOUN[service]}, {how}")
    share = worse_than(hexes, minute_col, float(current) if pd.notna(current) else np.nan)
    if np.isfinite(share):
        st.write(f"A longer trip than for {share:.0%} of the city.")
    fact = place_fact(hex_row, facilities, service, mode)
    if fact:
        st.write(fact)
    compare = wards.loc[wards["ward_name"] == compare_name] if compare_name else wards.iloc[0:0]
    header = st.columns([1.3, 1, 1]) if not compare.empty else st.columns([1.4, 1])
    header[0].caption("Place")
    header[1].caption("This spot")
    if not compare.empty:
        header[2].caption(compare_name)
    for label, key in SERVICES.items():
        if f"minutes_{key}_{mode}" not in hexes.columns:
            continue
        row = st.columns([1.3, 1, 1]) if not compare.empty else st.columns([1.4, 1])
        title = f"**{label}**" if key == service else label
        row[0].write(title)
        row[1].write(spot_minutes(hex_row, key, mode))
        if not compare.empty:
            value = compare.iloc[0].get(f"mean_minutes_{key}_{mode}")
            row[2].write("—" if pd.isna(value) else f"{float(value):.0f} min")
    if not ward.empty:
        row = ward.iloc[0]
        gap = pd.to_numeric(pd.Series([row.get(f"gap_{service}_{mode}")]), errors="coerce").iloc[0]
        count = int(row[f"n_{service}"])
        if pd.notna(gap) and gap > 20 and count > 0:
            st.caption(
                f"{counted(count, service)} in the ward. The count makes it look better served than the trip does."
            )
    if fell_back and mode == "walk":
        st.caption("The white line is straight. The street path did not load. The minutes are unchanged.")
    elif mode == "walk":
        st.caption("The white line is the walk.")
    else:
        st.caption("The white line is straight. The minutes are the drive.")


def distance_rings(wards: gpd.GeoDataFrame, cells: gpd.GeoDataFrame) -> pd.DataFrame:
    pop = cells["pop"].to_numpy(dtype=float)
    centre_x = float(np.average(cells.geometry.x, weights=pop))
    centre_y = float(np.average(cells.geometry.y, weights=pop))
    points = wards.geometry.representative_point()
    distance = np.hypot(points.x - centre_x, points.y - centre_y)
    frame = wards[["ward_no", "ward_name", "pop"]].copy()
    frame["distance_deg"] = distance.to_numpy()
    frame["ring"] = pd.qcut(
        frame["distance_deg"].rank(method="first"),
        4,
        labels=["Core", "Inner", "Outer", "Edge"],
    )
    return frame


def cells_with_wards(cells: gpd.GeoDataFrame, wards: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    points = cells.copy()
    points["geometry"] = points.geometry.representative_point()
    joined = gpd.sjoin(
        points,
        wards[["ward_no", "geometry"]],
        how="left",
        predicate="within",
    )
    if "cell_id" in joined.columns:
        joined = joined.drop_duplicates("cell_id")
    return joined


def insight_access(cells: pd.DataFrame, services: dict[str, str]):
    rows = []
    for label, service in services.items():
        column = f"minutes_{service}_walk"
        if column not in cells.columns:
            continue
        rows.append({"Place": label, "Share": share_over(cells, column)})
    frame = pd.DataFrame(rows)
    figure = px.bar(frame, x="Place", y="Share", color_discrete_sequence=["#FDE725"])
    figure.update_yaxes(tickformat=".0%", title="Share of sampled people", gridcolor="#2a2e38")
    figure.update_xaxes(title="")
    dark_layout(figure, 380)
    figure.update_layout(title="More than 15 minutes on foot")
    named = [f"{row.Place.lower()} {row.Share:.0%}" for row in frame.itertuples()]
    reading = (
        "Share of the sampled population more than 15 minutes' walk from the nearest place: "
        + ", ".join(named)
        + "."
    )
    limit = (
        "This uses the 500 m WorldPop sample, so everyone in a cell shares one walk, "
        "and OpenStreetMap can miss a place that is actually there."
    )
    return figure, reading, limit


def insight_gaps(wards: pd.DataFrame, rings: pd.DataFrame):
    top = hidden_gaps(wards, "hospital", "walk").merge(
        rings[["ward_no", "distance_deg", "ring"]], on="ward_no", how="left"
    )
    figure = px.bar(
        top.sort_values("gap_hospital_walk", ascending=True),
        x="mean_minutes_hospital_walk",
        y="ward_name",
        orientation="h",
        hover_data={"pop": ":.0f", "n_hospital": ":.0f", "gap_hospital_walk": ":.0f"},
        labels={
            "mean_minutes_hospital_walk": "Walk to a hospital (minutes)",
            "ward_name": "",
            "pop": "People",
            "n_hospital": "Hospitals",
            "gap_hospital_walk": "Gap",
        },
        color_discrete_sequence=["#E69F00"],
    )
    dark_layout(figure, 460)
    figure.update_layout(title="Widest hospital-walk gaps")
    figure.update_xaxes(gridcolor="#2a2e38")
    city_span = float(rings["distance_deg"].max() - rings["distance_deg"].min())
    top_span = float(top["distance_deg"].max() - top["distance_deg"].min()) if len(top) else 0
    city_count = float(pd.to_numeric(wards["n_hospital"], errors="coerce").median())
    top_count = float(pd.to_numeric(top["n_hospital"], errors="coerce").median()) if len(top) else float("nan")
    top_minutes = float(pd.to_numeric(top["mean_minutes_hospital_walk"], errors="coerce").median()) if len(top) else float("nan")
    if city_span > 0 and top_span > 0.5 * city_span:
        where = "These ten wards do not cluster in one part of the city."
    else:
        where = "These ten wards sit in a similar band of distance from the population centre."
    reading = (
        f"{where} Their median hospital count is {top_count:.0f}, against {city_count:.0f} for all wards, "
        f"and their median walk is {top_minutes:.0f} minutes."
    )
    limit = (
        "A Hidden Gap is a rank gap, so a ward can appear here with hospitals inside it "
        "when the people still face a long walk. Wards in the bottom 5% by population are left off the list."
    )
    return figure, reading, limit


def insight_core(cells: gpd.GeoDataFrame, wards: gpd.GeoDataFrame, rings: pd.DataFrame, services: dict[str, str]):
    located = cells_with_wards(cells, wards).merge(rings[["ward_no", "ring"]], on="ward_no", how="left")
    rows = []
    for ring_name, group in located.groupby("ring", observed=True):
        pop = group["pop"].to_numpy(dtype=float)
        for label, service in services.items():
            column = f"minutes_{service}_walk"
            if column not in group.columns:
                continue
            minutes = pd.to_numeric(group[column], errors="coerce").to_numpy(dtype=float)
            rows.append({"Ring": str(ring_name), "Place": label, "Minutes": weighted_mean(pop, minutes)})
    frame = pd.DataFrame(rows)
    figure = px.bar(frame, x="Ring", y="Minutes", color="Place", barmode="group")
    figure.update_yaxes(title="Walk (minutes)", gridcolor="#2a2e38")
    figure.update_xaxes(title="")
    dark_layout(figure, 420)
    figure.update_layout(title="Walk time from the centre outward", legend_title="")
    figure.update_xaxes(categoryorder="array", categoryarray=["Core", "Inner", "Outer", "Edge"])
    breaks = []
    for label, group in frame.groupby("Place"):
        ordered = group.set_index("Ring")["Minutes"]
        if "Edge" in ordered.index and ordered["Edge"] < ordered.max():
            worst = ordered.idxmax()
            breaks.append(f"{label.lower()} is longest in the {worst.lower()} ring, not at the edge")
    if breaks:
        reading = "The edge is not the slow walk for every place. " + "; ".join(breaks) + "."
    else:
        reading = "For every place on the switch, the edge ring has the longest walk."
    limit = (
        "The rings are quartiles of distance from the population-weighted centre of the cells, "
        "not an official core. The times are free-flow, with no traffic."
    )
    return figure, reading, limit


def insight_mode_gap(cells: pd.DataFrame, services: dict[str, str]):
    rows = []
    for label, service in services.items():
        if f"minutes_{service}_drive" not in cells.columns:
            continue
        rows.append({"Place": label, "Share": share_drive_near_walk_far(cells, service)})
    frame = pd.DataFrame(rows)
    figure = px.bar(frame, x="Place", y="Share", color_discrete_sequence=["#56B4E9"])
    figure.update_yaxes(tickformat=".0%", title="Share of sampled people", gridcolor="#2a2e38")
    figure.update_xaxes(title="")
    dark_layout(figure, 380)
    figure.update_layout(title="Inside 15 minutes by car, beyond 15 on foot")
    hospital = frame.loc[frame["Place"] == "Hospitals", "Share"]
    hospital_share = float(hospital.iloc[0]) if not hospital.empty else float("nan")
    reading = (
        f"A 15-minute drive covers much more ground than a 15-minute walk. "
        f"For hospitals, {hospital_share:.0%} of sampled people are inside 15 minutes by car "
        f"and beyond 15 minutes on foot."
    )
    limit = "Drive time is free-flow speed from OpenStreetMap, with no traffic and no wait."
    return figure, reading, limit


def far_count(wards: pd.DataFrame, services: dict[str, str]) -> pd.DataFrame:
    frame = wards.copy()
    total = 0
    for service in services.values():
        column = f"mean_minutes_{service}_walk"
        if column not in frame.columns:
            continue
        flag = pd.to_numeric(frame[column], errors="coerce") > OVER_MINUTES
        frame[f"far_{service}"] = flag.fillna(False)
        total = total + flag.fillna(False).astype(int)
    frame["far_count"] = total
    return frame


def insight_far(wards: gpd.GeoDataFrame, services: dict[str, str]):
    frame = far_count(wards, services)
    payload = json.loads(frame[["ward_no", "geometry"]].assign(ward_no=frame["ward_no"].astype(str)).to_json())
    figure = px.choropleth(
        frame.assign(ward_key=frame["ward_no"].astype(str)),
        geojson=payload,
        locations="ward_key",
        featureidkey="properties.ward_no",
        color="far_count",
        color_continuous_scale="cividis",
        hover_name="ward_name",
        hover_data={"far_count": True, "ward_key": False},
        labels={"far_count": "Walks beyond 15 min"},
    )
    figure.update_traces(marker_line_width=0.3, marker_line_color="#2c3140")
    figure.update_geos(fitbounds="locations", visible=False, bgcolor=PAPER, showframe=False, projection_type="mercator")
    figure.update_layout(
        paper_bgcolor=PAPER,
        margin={"l": 0, "r": 0, "t": 36, "b": 0},
        height=520,
        title="How many of these walks are beyond 15 minutes",
        font={"color": INK},
        coloraxis_colorbar={"title": "Count", "tickfont": {"color": INK}, "title_font": {"color": INK}},
    )
    several = int((frame["far_count"] >= 3).sum())
    reading = (
        f"{several} wards have three or more of these walks beyond 15 minutes. "
        "That count says how many things are far. The gap says where the facility count is kinder than the walk."
    )
    limit = "A ward mean can hide a short walk in one corner and a long walk in another. This map uses the ward mean."
    listed = frame.sort_values(["far_count", "pop"], ascending=[False, False]).head(8)
    return figure, reading, limit, listed


def show_insight(figure, reading: str, limit: str) -> None:
    st.plotly_chart(figure, width="stretch")
    st.markdown(reading)
    st.caption(limit)


def ward_network(wards: gpd.GeoDataFrame, cells: gpd.GeoDataFrame, facilities: gpd.GeoDataFrame):
    located = cells_with_wards(cells, wards)
    hospitals = facilities[facilities["service"] == "hospital"].copy()
    osmid_to_ward = {
        clean_id(row.osmid): row.ward_no
        for row in hospitals.itertuples(index=False)
        if clean_id(row.osmid) and pd.notna(row.ward_no)
    }
    points = wards.geometry.representative_point()
    positions = {int(number): (float(point.x), float(point.y)) for number, point in zip(wards["ward_no"], points)}
    links = []
    inside = 0
    column = "nearest_hospital_walk"
    if column not in located.columns:
        return go.Figure(), "The nearest hospital was not stored, so the network has no links.", inside
    for ward_no, group in located.groupby("ward_no"):
        if pd.isna(ward_no):
            continue
        tally: dict[str, float] = {}
        ids = group[column].map(clean_id)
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
        if dest is None or pd.isna(dest):
            continue
        dest = int(dest)
        if dest == origin:
            inside += 1
            continue
        if origin in positions and dest in positions:
            links.append((origin, dest))
    figure = go.Figure()
    for origin, dest in links:
        x0, y0 = positions[origin]
        x1, y1 = positions[dest]
        figure.add_trace(
            go.Scatter(
                x=[x0, x1],
                y=[y0, y1],
                mode="lines",
                line={"width": 0.7, "color": "#5c6570"},
                hoverinfo="skip",
                showlegend=False,
            )
        )
    gap = pd.to_numeric(wards["gap_hospital_walk"], errors="coerce")
    limit = gap_limit(gap)
    figure.add_trace(
        go.Scatter(
            x=points.x,
            y=points.y,
            mode="markers",
            marker={
                "size": np.sqrt(pd.to_numeric(wards["pop"], errors="coerce").fillna(0) / 80),
                "color": gap,
                "colorscale": [[0, BLUE], [0.5, NEUTRAL], [1, ORANGE]],
                "cmin": -limit,
                "cmid": 0,
                "cmax": limit,
                "colorbar": {"title": "Gap", "tickfont": {"color": INK}, "title_font": {"color": INK}},
                "line": {"width": 0},
            },
            text=wards["ward_name"],
            hovertemplate="%{text}<extra></extra>",
            showlegend=False,
        )
    )
    dark_layout(figure, 680)
    figure.update_layout(
        title="Each ward points at the ward that holds its nearest hospital",
        margin={"l": 0, "r": 0, "t": 40, "b": 0},
    )
    figure.update_xaxes(visible=False)
    figure.update_yaxes(visible=False, scaleanchor="x")
    reading = (
        f"{inside} wards keep their nearest hospital inside the ward. "
        "The lines are the other wards, drawn to the ward that holds the hospital their residents are closest to. "
        "Dot size is population. Orange means the hospital count is kinder than the walk."
    )
    return figure, reading


def main() -> None:
    st.set_page_config(page_title="Where to look in Bengaluru", layout="wide")
    missing = [path.name for path in (WARDS_PATH, HEX_PATH, FACILITIES_PATH, CELLS_PATH) if not path.exists()]
    if missing:
        st.error("Missing " + ", ".join(missing) + ". Run pipeline/build_scores.py first.")
        return
    wards, hexes, facilities, cells = load_tables()
    services = available_services(hexes)
    names = wards.sort_values("ward_name")
    name_to_no = {row.ward_name: int(row.ward_no) for row in names.itertuples(index=False)}
    st.session_state["ward_no_to_name"] = {number: name for name, number in name_to_no.items()}
    if "ward_picker" not in st.session_state:
        gaps = hidden_gaps(wards, "hospital", "walk")
        st.session_state["ward_picker"] = gaps.iloc[0]["ward_name"] if not gaps.empty else names.iloc[0]["ward_name"]
    if "hex_id" not in st.session_state:
        seed = hexes[hexes["ward_name"] == st.session_state["ward_picker"]]
        if seed.empty:
            seed = hexes
        st.session_state["hex_id"] = seed.loc[seed["pop"].idxmax(), "hex_id"]
    apply_pending(hexes)

    st.title("Where to look in Bengaluru")
    controls = st.columns([3.2, 0.8, 1.1])
    service_name = controls[0].pills("Look near a", list(services), default="Hospitals", selection_mode="single")
    if service_name not in services:
        service_name = "Hospitals"
    by_car = controls[1].toggle("By car", value=False)
    show_streets = controls[2].checkbox("Streets in this ward", value=False)
    service = services[service_name]
    mode = "drive" if by_car else "walk"
    st.markdown(f"**{opening_line(wards, hexes, service, mode)}**")

    picked = st.session_state["ward_picker"]
    selected = hexes.loc[hexes["hex_id"] == st.session_state.get("hex_id")]
    hex_row = selected.iloc[0] if not selected.empty else hexes.loc[hexes["pop"].idxmax()]
    if isinstance(hex_row["ward_name"], str) and picked != hex_row["ward_name"]:
        subset = hexes[hexes["ward_name"] == picked]
        if not subset.empty:
            hex_row = subset.loc[subset["pop"].idxmax()]
            st.session_state["hex_id"] = hex_row["hex_id"]
    ward_no = int(hex_row["ward_no"]) if pd.notna(hex_row["ward_no"]) else None
    st.session_state["picked_ward_no"] = ward_no
    route, fell_back = route_for(hex_row, facilities, service, mode)
    streets = None
    if show_streets and ward_no is not None and mode == "walk":
        streets = ward_street_segments(ward_no)

    map_col, side_col = st.columns([3, 1.2], gap="large")
    with side_col:
        compare_name = st.selectbox("Compare with", ["—", *name_to_no.keys()], key="compare_picker")
        if compare_name == "—":
            compare_name = ""
        profile_block(hex_row, wards, hexes, facilities, service, mode, compare_name, fell_back)
        find = st.selectbox("Find a ward", list(name_to_no), key="ward_picker")
        if isinstance(hex_row["ward_name"], str) and find != hex_row["ward_name"]:
            queue_ward(find)
            st.rerun()
        st.caption("The count looks better than the trip")
        gaps = hidden_gaps(wards, service, mode).head(5)
        for _, row in gaps.iterrows():
            minutes = row[f"mean_minutes_{service}_{mode}"]
            st.button(
                f"{row['ward_name']} · {minutes:.0f} min · {counted(int(row[f'n_{service}']), service)}",
                key=f"gap-{service}-{mode}-{int(row['ward_no'])}",
                width="stretch",
                on_click=queue_ward,
                args=(row["ward_name"],),
            )
    compare_no = name_to_no.get(compare_name) if compare_name else None
    with map_col:
        figure = build_hex_map(
            hexes, wards, service, mode, hex_row["hex_id"], compare_no, route, streets
        )
        event = st.plotly_chart(
            figure,
            width="stretch",
            on_select="rerun",
            selection_mode="points",
            key=f"hexes-{service}-{mode}-{int(show_streets)}",
        )
        read_hex_click(event, hexes)
        st.caption("Light blue is under 10 minutes. Yellow is 10 to 20. Orange is over 20. Hover for the exact minute.")

    left, right = st.columns(2)
    access_fig, access_text, _access_limit = insight_access(cells, services)
    mode_fig, mode_text, _mode_limit = insight_mode_gap(cells, services)
    with left:
        st.plotly_chart(access_fig, width="stretch")
        st.markdown(access_text)
    with right:
        st.plotly_chart(mode_fig, width="stretch")
        st.markdown(mode_text)

    with st.expander("How this was measured"):
        st.write(hospital_walk_finding(wards))
        st.caption(
            "About 1 km hexes, aggregated from the 500 m sample. Walk speed is 4.5 km/h. "
            "Drive is free-flow, with no traffic. Hospitals leave out clinics. "
            "A bus station is a terminal, not every stop. No listings."
        )
    if st.button("More charts"):
        st.session_state["show_more"] = True
    if st.session_state.get("show_more"):
        rings = distance_rings(wards, cells)
        for figure, reading, limit in (
            insight_gaps(wards, rings),
            insight_core(cells, wards, rings, services),
        ):
            show_insight(figure, reading, limit)
        figure, reading, limit, listed = insight_far(wards, services)
        show_insight(figure, reading, limit)
        for _, row in listed.head(5).iterrows():
            names_far = [service_label(key) for key in services.values() if bool(row.get(f"far_{key}", False))]
            st.write(f"{row['ward_name']}: {int(row['far_count'])} beyond 15 minutes ({', '.join(names_far)})")
        figure, reading = ward_network(wards, cells, facilities)
        st.plotly_chart(figure, width="stretch")
        st.markdown(reading)


if __name__ == "__main__":
    main()
