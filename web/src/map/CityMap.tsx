import { useEffect, useRef, useState } from "react";
import maplibregl, { type ExpressionSpecification, type Map, type GeoJSONSource } from "maplibre-gl";
import { Protocol } from "pmtiles";
import "maplibre-gl/dist/maplibre-gl.css";
import { coverageCollection, coveragePolygon } from "./coverage";
import { fieldFor, type Mode, type Place } from "../places";
import type { LayerId } from "../panels/LeftPanel";

/** Verified: HTTP 200, MapLibre style version 8. Paint is retuned in tuneBasemap. */
const STYLE_URL = "https://tiles.openfreemap.org/styles/dark";

const BOUNDS: maplibregl.LngLatBoundsLike = [
  [77.45010252514884, 12.824012497918808],
  [77.79405145629757, 13.153666147874784],
];

const STREET_LAYERS = ["streets-arterial-glow", "streets-local-glow", "streets-arterial", "streets-local"] as const;
const STREET_HIT_LAYERS = ["streets-arterial", "streets-local"];

function streetColor(field: string): ExpressionSpecification {
  return ["interpolate", ["linear"], ["get", field], 0, "#fff6e4", 10, "#ffc56a", 20, "#ff8a3c", 40, "#ff4b3a"];
}

function paintColor(map: Map, id: string, property: string, value: unknown) {
  if (map.getLayer(id)) {
    map.setPaintProperty(id, property, value as never);
  }
}

function tuneBasemap(map: Map) {
  paintColor(map, "background", "background-color", "#14161c");
  paintColor(map, "water", "fill-color", "#1a455c");
  paintColor(map, "waterway", "line-color", "#3d86a8");
  paintColor(map, "waterway", "line-width", ["interpolate", ["linear"], ["zoom"], 10, 0.6, 14, 1.6, 16, 2.8]);
  paintColor(map, "landuse_residential", "fill-color", "#1c2230");
  paintColor(map, "landuse_residential", "fill-opacity", 0.85);
  paintColor(map, "landuse_park", "fill-color", "#234233");
  paintColor(map, "landcover_wood", "fill-pattern", null);
  paintColor(map, "landcover_wood", "fill-color", "#1b382c");
  paintColor(map, "landcover_wood", "fill-opacity", 0.9);
  paintColor(map, "building", "fill-color", "#232833");
  paintColor(map, "building", "fill-outline-color", "#3c4558");

  paintColor(map, "highway_path", "line-color", "#465062");
  paintColor(map, "highway_minor", "line-color", "#596275");
  paintColor(map, "highway_major_casing", "line-color", "#2a3142");
  paintColor(map, "highway_major_inner", "line-color", "#9aa3b4");
  paintColor(map, "highway_major_subtle", "line-color", "#7f8898");
  paintColor(map, "highway_motorway_casing", "line-color", "#3d362c");
  paintColor(map, "highway_motorway_inner", "line-color", "#d9c7a4");
  paintColor(map, "highway_motorway_subtle", "line-color", "#a89878");

  const label = "#e6e9ef";
  const halo = "#14161c";
  for (const id of [
    "highway_name_other",
    "highway_name_motorway",
    "place_suburb",
    "place_village",
    "place_town",
    "place_city",
    "place_city_large",
    "place_other",
  ]) {
    paintColor(map, id, "text-color", label);
    paintColor(map, id, "text-halo-color", halo);
    paintColor(map, id, "text-halo-width", 1.2);
  }
  paintColor(map, "water_name", "text-color", "#b7d6e6");
  paintColor(map, "water_name", "text-halo-color", halo);
  for (const id of ["road_oneway", "road_oneway_opposite"]) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", "none");
    }
  }
}

const MINUTE_RAMP: [number, string][] = [
  [0, "#fff6e4"],
  [10, "#ffc56a"],
  [20, "#ff8a3c"],
  [40, "#ff4b3a"],
];

function channel(hex: string, index: number): number {
  return Number.parseInt(hex.slice(1 + index * 2, 3 + index * 2), 16);
}

function mixHex(from: string, to: string, t: number): string {
  const parts = [0, 1, 2].map((index) => Math.round(channel(from, index) + (channel(to, index) - channel(from, index)) * t));
  return `#${parts.map((part) => part.toString(16).padStart(2, "0")).join("")}`;
}

function minutesToColor(minutes: number): string {
  if (minutes <= MINUTE_RAMP[0][0]) {
    return MINUTE_RAMP[0][1];
  }
  for (let index = 1; index < MINUTE_RAMP.length; index += 1) {
    const [stop, color] = MINUTE_RAMP[index];
    const [previousStop, previousColor] = MINUTE_RAMP[index - 1];
    if (minutes <= stop) {
      return mixHex(previousColor, color, (minutes - previousStop) / (stop - previousStop));
    }
  }
  return MINUTE_RAMP[MINUTE_RAMP.length - 1][1];
}

function ringContains(ring: GeoJSON.Position[], lon: number, lat: number): boolean {
  let inside = false;
  for (let index = 0, previous = ring.length - 1; index < ring.length; previous = index, index += 1) {
    const x1 = ring[index][0];
    const y1 = ring[index][1];
    const x2 = ring[previous][0];
    const y2 = ring[previous][1];
    const crosses = y1 > lat !== y2 > lat && lon < ((x2 - x1) * (lat - y1)) / (y2 - y1) + x1;
    if (crosses) {
      inside = !inside;
    }
  }
  return inside;
}

function geometryContains(geometry: GeoJSON.Geometry, lon: number, lat: number): boolean {
  if (geometry.type === "Polygon") {
    const [outer, ...holes] = geometry.coordinates;
    return ringContains(outer, lon, lat) && !holes.some((hole) => ringContains(hole, lon, lat));
  }
  if (geometry.type === "MultiPolygon") {
    return geometry.coordinates.some((polygon) =>
      geometryContains({ type: "Polygon", coordinates: polygon }, lon, lat),
    );
  }
  return false;
}

function featureAt(
  collection: GeoJSON.FeatureCollection | null,
  lon: number,
  lat: number,
): GeoJSON.Feature | null {
  if (!collection) {
    return null;
  }
  for (const feature of collection.features) {
    if (feature.geometry && geometryContains(feature.geometry, lon, lat)) {
      return feature;
    }
  }
  return null;
}

const EMPTY_HOVER: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };

function ensureHover(map: Map) {
  if (!map.getSource("hover-area")) {
    map.addSource("hover-area", { type: "geojson", data: EMPTY_HOVER });
  }
  const before = map.getLayer("spot-route-casing")
    ? "spot-route-casing"
    : map.getLayer("ward-outline-line")
      ? "ward-outline-line"
      : undefined;
  if (!map.getLayer("hover-area-fill")) {
    map.addLayer(
      {
        id: "hover-area-fill",
        type: "fill",
        source: "hover-area",
        paint: {
          "fill-color": ["coalesce", ["get", "color"], "#fff6e4"],
          "fill-opacity": ["coalesce", ["get", "opacity"], 0.36],
        },
      },
      before,
    );
  }
  if (!map.getLayer("hover-area-line")) {
    map.addLayer(
      {
        id: "hover-area-line",
        type: "line",
        source: "hover-area",
        paint: {
          "line-color": "#f7f4ee",
          "line-width": 2.25,
          "line-opacity": 0.95,
        },
      },
      before,
    );
  }
}

function paintHover(map: Map, feature: GeoJSON.Feature | null, color: string, opacity: number) {
  const source = map.getSource("hover-area") as GeoJSONSource | undefined;
  if (!source) {
    return;
  }
  if (!feature?.geometry) {
    source.setData(EMPTY_HOVER);
    return;
  }
  source.setData({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { color, opacity },
        geometry: feature.geometry,
      },
    ],
  });
}

function gapColor(field: string, limit: number): ExpressionSpecification {
  return [
    "interpolate",
    ["linear"],
    ["get", field],
    -limit,
    "#0072B2",
    0,
    "#d0d0d0",
    limit,
    "#E69F00",
  ];
}

let streetBoundary: GeoJSON.Polygon | null = null;

function streetFilter(field: string): ExpressionSpecification {
  const has: ExpressionSpecification = ["has", field];
  if (!streetBoundary) {
    return has;
  }
  return ["all", has, ["within", streetBoundary]];
}

function paintStreets(map: Map, field: string) {
  const color = streetColor(field);
  const filter = streetFilter(field);
  for (const id of STREET_LAYERS) {
    if (!map.getLayer(id)) {
      continue;
    }
    map.setPaintProperty(id, "line-color", color);
    map.setFilter(id, filter);
  }
}

function setStreetVisibility(map: Map, visible: boolean) {
  const value = visible ? "visible" : "none";
  for (const id of STREET_LAYERS) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", value);
    }
  }
}

let protocolReady = false;

function ensureProtocol() {
  if (protocolReady) {
    return;
  }
  maplibregl.addProtocol("pmtiles", new Protocol().tile);
  protocolReady = true;
}

function aboveRoads(map: Map): string | undefined {
  const layers = map.getStyle().layers ?? [];
  const roadIndex = layers.findIndex((layer) => layer.id === "highway_motorway_subtle");
  const symbol = layers.slice(Math.max(roadIndex, 0) + 1).find((layer) => layer.type === "symbol");
  return symbol?.id;
}

function addStreets(map: Map, field: string) {
  map.addSource("streets", {
    type: "vector",
    url: "pmtiles:///data/streets.pmtiles",
  });
  const before = aboveRoads(map);
  const color = streetColor(field);
  const layout = { "line-cap": "round" as const, "line-join": "round" as const };
  map.addLayer(
    {
      id: "streets-local-glow",
      type: "line",
      source: "streets",
      "source-layer": "local",
      minzoom: 12.4,
      filter: ["has", field],
      paint: {
        "line-color": color,
        "line-width": ["interpolate", ["linear"], ["zoom"], 12.4, 1.4, 14, 3.4, 16, 6],
        "line-opacity": 0.28,
        "line-blur": 1.1,
      },
      layout,
    },
    before,
  );
  map.addLayer(
    {
      id: "streets-arterial-glow",
      type: "line",
      source: "streets",
      "source-layer": "arterial",
      minzoom: 9,
      filter: ["has", field],
      paint: {
        "line-color": color,
        "line-width": ["interpolate", ["linear"], ["zoom"], 10, 2.2, 12, 3.8, 14, 6.2, 16, 8.5],
        "line-opacity": 0.32,
        "line-blur": 1.15,
      },
      layout,
    },
    before,
  );
  map.addLayer(
    {
      id: "streets-local",
      type: "line",
      source: "streets",
      "source-layer": "local",
      minzoom: 12.4,
      filter: ["has", field],
      paint: {
        "line-color": color,
        "line-width": ["interpolate", ["linear"], ["zoom"], 12.4, 0.7, 14, 1.9, 16, 3.3],
        "line-opacity": 0.96,
      },
      layout,
    },
    before,
  );
  map.addLayer(
    {
      id: "streets-arterial",
      type: "line",
      source: "streets",
      "source-layer": "arterial",
      minzoom: 9,
      filter: ["has", field],
      paint: {
        "line-color": color,
        "line-width": ["interpolate", ["linear"], ["zoom"], 10, 1.15, 12, 1.9, 14, 3.2, 16, 4.6],
        "line-opacity": 0.96,
      },
      layout,
    },
    before,
  );
}

const FLASH_BRIGHT_MS = 2000;
const FLASH_FADE_MS = 700;

function ensureWardFlash(map: Map) {
  if (!map.getSource("ward-flash")) {
    map.addSource("ward-flash", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
  }
  if (!map.getLayer("ward-flash-casing")) {
    map.addLayer({
      id: "ward-flash-casing",
      type: "line",
      source: "ward-flash",
      paint: {
        "line-color": "#ffe7a3",
        "line-width": 10,
        "line-opacity": 0,
        "line-blur": 1.6,
      },
    });
  }
  if (!map.getLayer("ward-flash-line")) {
    map.addLayer({
      id: "ward-flash-line",
      type: "line",
      source: "ward-flash",
      paint: {
        "line-color": "#fffef8",
        "line-width": 3.6,
        "line-opacity": 0,
      },
    });
  }
}

function setFlashOpacity(map: Map, opacity: number) {
  if (map.getLayer("ward-flash-casing")) {
    map.setPaintProperty("ward-flash-casing", "line-opacity", opacity * 0.9);
  }
  if (map.getLayer("ward-flash-line")) {
    map.setPaintProperty("ward-flash-line", "line-opacity", opacity);
  }
}

function clearWardFlash(map: Map) {
  const source = map.getSource("ward-flash") as GeoJSONSource | undefined;
  source?.setData({ type: "FeatureCollection", features: [] });
  setFlashOpacity(map, 0);
}

function ensureOutline(map: Map) {
  if (map.getSource("ward-outline")) {
    return;
  }
  map.addSource("ward-outline", {
    type: "geojson",
    data: { type: "FeatureCollection", features: [] },
  });
  map.addLayer({
    id: "ward-outline-line",
    type: "line",
    source: "ward-outline",
    paint: {
      "line-color": "#ffffff",
      "line-width": 1.5,
      "line-opacity": 0.9,
    },
  });
}

function markerImage(width: number, height: number, draw: (ctx: CanvasRenderingContext2D) => void): ImageData {
  const ratio = 2;
  const canvas = document.createElement("canvas");
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  if (!ctx) {
    throw new Error("marker canvas unavailable");
  }
  ctx.scale(ratio, ratio);
  ctx.lineJoin = "round";
  ctx.lineCap = "round";
  draw(ctx);
  return ctx.getImageData(0, 0, canvas.width, canvas.height);
}

function ensureMarkerImages(map: Map) {
  if (!map.hasImage("spot-person")) {
    const person = markerImage(28, 36, (ctx) => {
      ctx.lineWidth = 2.2;
      ctx.strokeStyle = "#0e141c";
      ctx.fillStyle = "#fff6e4";
      ctx.beginPath();
      ctx.arc(14, 7.5, 5.2, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(7.5, 16.5);
      ctx.quadraticCurveTo(14, 13.2, 20.5, 16.5);
      ctx.lineTo(19.2, 26);
      ctx.lineTo(16.4, 34);
      ctx.lineTo(14, 27.5);
      ctx.lineTo(11.6, 34);
      ctx.lineTo(8.8, 26);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
    });
    map.addImage("spot-person", person, { pixelRatio: 2 });
  }
  if (!map.hasImage("spot-pin")) {
    const pin = markerImage(30, 40, (ctx) => {
      ctx.lineWidth = 2.2;
      ctx.strokeStyle = "#0e141c";
      ctx.fillStyle = "#9be7ff";
      ctx.beginPath();
      ctx.moveTo(15, 37.5);
      ctx.bezierCurveTo(14, 28, 4, 23.5, 4, 13.5);
      ctx.arc(15, 13.5, 11, Math.PI, 0);
      ctx.bezierCurveTo(26, 23.5, 16, 28, 15, 37.5);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(15, 13.5, 4.2, 0, Math.PI * 2);
      ctx.fillStyle = "#0e141c";
      ctx.fill();
    });
    map.addImage("spot-pin", pin, { pixelRatio: 2 });
  }
}

function ensureMarkerLayer(map: Map, id: string, source: string, image: string) {
  const existing = map.getLayer(id);
  if (existing && existing.type !== "symbol") {
    map.removeLayer(id);
  }
  if (map.getLayer(id)) {
    return;
  }
  map.addLayer({
    id,
    type: "symbol",
    source,
    layout: {
      "icon-image": image,
      "icon-anchor": "bottom",
      "icon-allow-overlap": true,
      "icon-ignore-placement": true,
    },
  });
}

function ensureRoute(map: Map) {
  if (!map.getSource("spot-route")) {
    map.addSource("spot-route", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
  }
  if (!map.getSource("spot-dest")) {
    map.addSource("spot-dest", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
  }
  if (!map.getSource("spot-start")) {
    map.addSource("spot-start", {
      type: "geojson",
      data: { type: "FeatureCollection", features: [] },
    });
  }
  if (!map.getLayer("spot-route-casing")) {
    map.addLayer({
      id: "spot-route-casing",
      type: "line",
      source: "spot-route",
      paint: {
        "line-color": "#0e141c",
        "line-width": 7,
        "line-opacity": 0.9,
      },
      layout: { "line-cap": "round", "line-join": "round" },
    });
  }
  if (!map.getLayer("spot-route-line")) {
    map.addLayer({
      id: "spot-route-line",
      type: "line",
      source: "spot-route",
      paint: {
        "line-color": "#9be7ff",
        "line-width": 3.2,
        "line-opacity": 0.98,
      },
      layout: { "line-cap": "round", "line-join": "round" },
    });
  }
  ensureMarkerImages(map);
  ensureMarkerLayer(map, "spot-dest-point", "spot-dest", "spot-pin");
  ensureMarkerLayer(map, "spot-start-point", "spot-start", "spot-person");
}

function ensureHexes(map: Map, hexes: GeoJSON.FeatureCollection | null, field: string) {
  if (!map.getSource("hexes")) {
    map.addSource("hexes", {
      type: "geojson",
      data: hexes ?? { type: "FeatureCollection", features: [] },
    });
  } else if (hexes) {
    (map.getSource("hexes") as GeoJSONSource).setData(hexes);
  }
  const before = map.getLayer("ward-outline-line")
    ? "ward-outline-line"
    : map.getStyle().layers?.find((layer) => layer.type === "symbol")?.id;
  if (!map.getLayer("hex-fill")) {
    map.addLayer(
      {
        id: "hex-fill",
        type: "fill",
        source: "hexes",
        layout: { visibility: "none" },
        paint: {
          "fill-color": streetColor(field),
          "fill-opacity": 0.72,
          "fill-outline-color": "rgba(20,22,28,0.55)",
        },
        filter: ["has", field],
      },
      before,
    );
  } else {
    map.setPaintProperty("hex-fill", "fill-color", streetColor(field));
    map.setFilter("hex-fill", ["has", field]);
  }
}

function ensureWardFill(map: Map, wards: GeoJSON.FeatureCollection | null, gapField: string, limit: number) {
  if (!map.getSource("wards-fill")) {
    map.addSource("wards-fill", {
      type: "geojson",
      data: wards ?? { type: "FeatureCollection", features: [] },
    });
  } else if (wards) {
    (map.getSource("wards-fill") as GeoJSONSource).setData(wards);
  }
  const before = map.getLayer("ward-outline-line")
    ? "ward-outline-line"
    : map.getStyle().layers?.find((layer) => layer.type === "symbol")?.id;
  if (!map.getLayer("ward-gap-fill")) {
    map.addLayer(
      {
        id: "ward-gap-fill",
        type: "fill",
        source: "wards-fill",
        layout: { visibility: "none" },
        paint: {
          "fill-color": gapColor(gapField, limit),
          "fill-opacity": 0.72,
          "fill-outline-color": "rgba(12,12,12,0.4)",
        },
        filter: ["has", gapField],
      },
      before,
    );
  } else {
    map.setPaintProperty("ward-gap-fill", "fill-color", gapColor(gapField, limit));
    map.setFilter("ward-gap-fill", ["has", gapField]);
  }
}

function ensureWardMinutes(map: Map, field: string) {
  if (!map.getSource("wards-fill")) {
    return;
  }
  const before = map.getLayer("ward-outline-line")
    ? "ward-outline-line"
    : map.getStyle().layers?.find((layer) => layer.type === "symbol")?.id;
  if (!map.getLayer("ward-minutes-fill")) {
    map.addLayer(
      {
        id: "ward-minutes-fill",
        type: "fill",
        source: "wards-fill",
        layout: { visibility: "none" },
        paint: {
          "fill-color": streetColor(field),
          "fill-opacity": 0.78,
          "fill-outline-color": "rgba(20,22,28,0.7)",
        },
        filter: ["has", field],
      },
      before,
    );
  }
}

function ensureCoverage(map: Map, wards: GeoJSON.FeatureCollection | null) {
  if (!map.getSource("coverage")) {
    map.addSource("coverage", { type: "geojson", data: coverageCollection(wards) });
  } else {
    (map.getSource("coverage") as GeoJSONSource).setData(coverageCollection(wards));
  }
  if (map.getLayer("coverage-mask")) {
    map.setLayoutProperty("coverage-mask", "visibility", "none");
  }
  const underLabels = aboveRoads(map);
  if (!map.getLayer("coverage-boundary-casing")) {
    map.addLayer(
      {
        id: "coverage-boundary-casing",
        type: "line",
        source: "coverage",
        filter: ["==", ["get", "kind"], "boundary"],
        paint: { "line-color": "#0c0e12", "line-width": 6, "line-opacity": 0.95 },
        layout: { "line-join": "round", "line-cap": "round" },
      },
      underLabels,
    );
  }
  if (!map.getLayer("coverage-boundary")) {
    map.addLayer(
      {
        id: "coverage-boundary",
        type: "line",
        source: "coverage",
        filter: ["==", ["get", "kind"], "boundary"],
        paint: { "line-color": "#f4efe6", "line-width": 2.25, "line-opacity": 0.96 },
        layout: { "line-join": "round", "line-cap": "round" },
      },
      underLabels,
    );
  }
  if (underLabels && map.getLayer("coverage-boundary")) {
    map.moveLayer("coverage-boundary", underLabels);
  }
  if (map.getLayer("coverage-boundary-casing") && map.getLayer("coverage-boundary")) {
    map.moveLayer("coverage-boundary-casing", "coverage-boundary");
  }
}

function applyLayer(
  map: Map,
  layer: LayerId,
  place: Place,
  mode: Mode,
  hexes: GeoJSON.FeatureCollection | null,
  wards: GeoJSON.FeatureCollection | null,
  gapLimit: number,
) {
  const field = fieldFor(place, mode);
  const gapField = `gap_${place.id}_${mode}`;
  streetBoundary = coveragePolygon(wards);
  ensureHexes(map, hexes, field);
  ensureWardFill(map, wards, gapField, gapLimit);
  paintStreets(map, field);
  setStreetVisibility(map, layer === "streets");
  if (map.getLayer("hex-fill")) {
    map.setLayoutProperty("hex-fill", "visibility", "none");
  }
  const averageField = `mean_minutes_${place.id}_${mode}`;
  ensureWardMinutes(map, averageField);
  if (map.getLayer("ward-minutes-fill")) {
    map.setLayoutProperty("ward-minutes-fill", "visibility", layer === "area" ? "visible" : "none");
    map.setPaintProperty("ward-minutes-fill", "fill-color", streetColor(averageField));
    map.setFilter("ward-minutes-fill", ["has", averageField]);
  }
  if (map.getLayer("ward-gap-fill")) {
    map.setLayoutProperty("ward-gap-fill", "visibility", layer === "ward_gap" ? "visible" : "none");
    map.setPaintProperty("ward-gap-fill", "fill-color", gapColor(gapField, gapLimit));
    map.setFilter("ward-gap-fill", ["has", gapField]);
  }
  ensureCoverage(map, wards);
}

type RouteProps = {
  coordinates: [number, number][];
  destination: [number, number] | null;
} | null;

export type FlyTo = {
  key: number;
  bounds: [[number, number], [number, number]];
  wardNo: number;
};

type Props = {
  place: Place;
  mode: Mode;
  layer: LayerId;
  wards: GeoJSON.FeatureCollection | null;
  hexes: GeoJSON.FeatureCollection | null;
  selectedWard: number | null;
  route: RouteProps;
  flyTo: FlyTo | null;
  gapLimit: number;
  onMapClick: (lon: number, lat: number) => void;
  onWardClick: (wardNo: number) => void;
};

export function CityMap({
  place,
  mode,
  layer,
  wards,
  hexes,
  selectedWard,
  route,
  flyTo,
  gapLimit,
  onMapClick,
  onWardClick,
}: Props) {
  const container = useRef<HTMLDivElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const fieldRef = useRef(fieldFor(place, mode));
  const layerRef = useRef(layer);
  const mapRef = useRef<Map | null>(null);
  const onClickRef = useRef(onMapClick);
  const onWardClickRef = useRef(onWardClick);
  const wardsRef = useRef(wards);
  const hexesRef = useRef(hexes);
  const selectedRef = useRef(selectedWard);
  const routeRef = useRef(route);
  const gapLimitRef = useRef(gapLimit);
  const placeRef = useRef(place);
  const modeRef = useRef(mode);
  const [failed, setFailed] = useState(false);
  fieldRef.current = fieldFor(place, mode);
  layerRef.current = layer;
  onClickRef.current = onMapClick;
  onWardClickRef.current = onWardClick;
  wardsRef.current = wards;
  hexesRef.current = hexes;
  selectedRef.current = selectedWard;
  routeRef.current = route;
  gapLimitRef.current = gapLimit;
  placeRef.current = place;
  modeRef.current = mode;

  useEffect(() => {
    const element = container.current;
    if (!element) {
      return;
    }

    let styleLoaded = false;
    ensureProtocol();
    const map = new maplibregl.Map({
      container: element,
      style: STYLE_URL,
      bounds: BOUNDS,
      fitBoundsOptions: { padding: 48, duration: 0 },
      bearing: 0,
      pitch: 0,
      maxPitch: 0,
      attributionControl: false,
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
    });

    mapRef.current = map;
    map.addControl(new maplibregl.AttributionControl({ compact: false }), "bottom-right");
    map.touchZoomRotate.disableRotation();
    map.keyboard.disableRotation();

    const timer = window.setTimeout(() => {
      if (!styleLoaded) {
        setFailed(true);
      }
    }, 12000);

    const placeCamera = () => {
      map.resize();
      map.fitBounds(BOUNDS, { padding: 48, duration: 0, bearing: 0, pitch: 0 });
    };

    map.on("load", () => {
      styleLoaded = true;
      window.clearTimeout(timer);
      setFailed(false);
      tuneBasemap(map);
      addStreets(map, fieldRef.current);
      ensureOutline(map);
      ensureRoute(map);
      ensureHover(map);
      applyLayer(
        map,
        layerRef.current,
        placeRef.current,
        modeRef.current,
        hexesRef.current,
        wardsRef.current,
        gapLimitRef.current,
      );
      placeCamera();
      paintOutline(map, wardsRef.current, selectedRef.current);
      paintRoute(map, routeRef.current);
    });

    let hoverKey = "";

    const clearHover = () => {
      hoverKey = "";
      const label = tip.current;
      if (label) {
        label.style.display = "none";
      }
      map.getCanvas().style.cursor = "";
      if (map.getSource("hover-area")) {
        paintHover(map, null, "", 0);
      }
    };

    const placeTip = (event: maplibregl.MapMouseEvent, text: string) => {
      const label = tip.current;
      if (!label) {
        return;
      }
      label.textContent = text;
      label.style.display = "block";
      label.style.left = `${event.point.x + 14}px`;
      label.style.top = `${event.point.y + 14}px`;
      map.getCanvas().style.cursor = "pointer";
    };

    const showHover = (
      event: maplibregl.MapMouseEvent,
      feature: GeoJSON.Feature,
      key: string,
      text: string,
      color: string,
      opacity: number,
    ) => {
      if (hoverKey !== key) {
        hoverKey = key;
        ensureHover(map);
        paintHover(map, feature, color, opacity);
      }
      placeTip(event, text);
    };

    map.on("mousemove", (event) => {
      if (!map.isStyleLoaded()) {
        return;
      }
      const { lng, lat } = event.lngLat;
      const field = fieldRef.current;

      const ward = featureAt(wardsRef.current, lng, lat);
      const wardName = String(ward?.properties?.ward_name ?? "").trim();
      if (layerRef.current === "ward_gap") {
        const gapField = `gap_${placeRef.current.id}_${modeRef.current}`;
        const gap = Number(ward?.properties?.[gapField]);
        if (!ward || !wardName || !Number.isFinite(gap)) {
          clearHover();
          return;
        }
        showHover(event, ward, `gap:${ward.properties?.ward_no}`, `${wardName}: gap ${Math.round(gap)}`, "#f7f4ee", 0.16);
        return;
      }

      const averageKey = `mean_minutes_${placeRef.current.id}_${modeRef.current}`;
      const average = Number(ward?.properties?.[averageKey]);
      if (ward && wardName && Number.isFinite(average)) {
        showHover(
          event,
          ward,
          `ward:${ward.properties?.ward_no}:${placeRef.current.id}:${modeRef.current}`,
          `${wardName} · ${Math.round(average)} min average`,
          minutesToColor(average),
          layerRef.current === "area" ? 0.14 : 0.4,
        );
        return;
      }

      if (hoverKey) {
        hoverKey = "";
        paintHover(map, null, "", 0);
      }
      if (layerRef.current === "streets" && map.getLayer("streets-arterial")) {
        const features = map.queryRenderedFeatures(event.point, { layers: STREET_HIT_LAYERS });
        const streetMinutes = Number(features[0]?.properties?.[field]);
        if (Number.isFinite(streetMinutes)) {
          placeTip(event, `${Math.round(streetMinutes)} min`);
          return;
        }
      }
      const label = tip.current;
      if (label) {
        label.style.display = "none";
      }
      map.getCanvas().style.cursor = "";
    });

    map.on("mouseout", clearHover);

    map.on("click", (event) => {
      if (layerRef.current === "ward_gap" && map.getLayer("ward-gap-fill")) {
        const features = map.queryRenderedFeatures(event.point, { layers: ["ward-gap-fill"] });
        const wardNo = Number(features[0]?.properties?.ward_no);
        if (Number.isFinite(wardNo)) {
          onWardClickRef.current(wardNo);
          return;
        }
      }
      onClickRef.current(event.lngLat.lng, event.lngLat.lat);
    });

    return () => {
      window.clearTimeout(timer);
      mapRef.current = null;
      map.remove();
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map?.isStyleLoaded()) {
      return;
    }
    applyLayer(map, layer, place, mode, hexes, wards, gapLimit);
    const hover = map.getSource("hover-area") as GeoJSONSource | undefined;
    hover?.setData(EMPTY_HOVER);
  }, [place, mode, layer, hexes, wards, gapLimit]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map?.isStyleLoaded()) {
      return;
    }
    ensureOutline(map);
    paintOutline(map, wards, selectedWard);
  }, [wards, selectedWard]);

  useEffect(() => {
    routeRef.current = route;
    const map = mapRef.current;
    if (!map) {
      return;
    }

    const sync = () => {
      if (!map.isStyleLoaded()) {
        return;
      }
      ensureRoute(map);
      paintRoute(map, routeRef.current);
    };

    sync();
    map.once("idle", sync);
  }, [route]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !flyTo) {
      return;
    }
    map.fitBounds(flyTo.bounds, {
      padding: { top: 48, bottom: 56, left: 380, right: 360 },
      duration: 900,
      bearing: 0,
      pitch: 0,
      maxZoom: 13.5,
    });
  }, [flyTo]);

  useEffect(() => {
    const map = mapRef.current;
    const collection = wardsRef.current;
    if (!map || !flyTo || !collection) {
      return;
    }
    const feature = collection.features.find((item) => Number(item.properties?.ward_no) === flyTo.wardNo);
    if (!feature) {
      return;
    }

    let frame = 0;
    let stopped = false;
    const started = performance.now();

    const step = (now: number) => {
      const current = mapRef.current;
      if (stopped || !current) {
        return;
      }
      const elapsed = now - started;
      const opacity =
        elapsed < 160
          ? elapsed / 160
          : elapsed < FLASH_BRIGHT_MS
            ? 1
            : Math.max(0, 1 - (elapsed - FLASH_BRIGHT_MS) / FLASH_FADE_MS);
      setFlashOpacity(current, opacity);
      if (elapsed < FLASH_BRIGHT_MS + FLASH_FADE_MS) {
        frame = requestAnimationFrame(step);
      } else {
        clearWardFlash(current);
      }
    };

    const begin = () => {
      const current = mapRef.current;
      if (stopped || !current) {
        return;
      }
      try {
        ensureWardFlash(current);
        if (current.getLayer("ward-flash-casing")) {
          current.moveLayer("ward-flash-casing");
        }
        if (current.getLayer("ward-flash-line")) {
          current.moveLayer("ward-flash-line");
        }
        (current.getSource("ward-flash") as GeoJSONSource).setData({
          type: "FeatureCollection",
          features: [feature],
        });
        frame = requestAnimationFrame(step);
      } catch {
        current.once("idle", begin);
      }
    };

    begin();

    return () => {
      stopped = true;
      cancelAnimationFrame(frame);
      try {
        map.off("idle", begin);
        if (map.getSource("ward-flash")) {
          clearWardFlash(map);
        }
      } catch {
        // The map is already removed, or its style has not loaded.
      }
    };
  }, [flyTo]);

  return (
    <div className="map-root" ref={container}>
      <div className="street-tip" ref={tip} />
      {failed ? <p className="map-fallback">Basemap did not load.</p> : null}
    </div>
  );
}

function paintOutline(map: Map, wards: GeoJSON.FeatureCollection | null, selectedWard: number | null) {
  const source = map.getSource("ward-outline") as GeoJSONSource | undefined;
  if (!source) {
    return;
  }
  if (!wards || selectedWard == null) {
    source.setData({ type: "FeatureCollection", features: [] });
    return;
  }
  const match = wards.features.filter((feature) => Number(feature.properties?.ward_no) === selectedWard);
  source.setData({ type: "FeatureCollection", features: match });
}

function paintRoute(map: Map, route: RouteProps) {
  const line = map.getSource("spot-route") as GeoJSONSource | undefined;
  const dest = map.getSource("spot-dest") as GeoJSONSource | undefined;
  const start = map.getSource("spot-start") as GeoJSONSource | undefined;
  if (!line || !dest || !start) {
    return;
  }
  if (!route || route.coordinates.length < 2) {
    line.setData({ type: "FeatureCollection", features: [] });
    dest.setData({ type: "FeatureCollection", features: [] });
    start.setData({ type: "FeatureCollection", features: [] });
    return;
  }
  line.setData({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: {},
        geometry: { type: "LineString", coordinates: route.coordinates },
      },
    ],
  });
  dest.setData({
    type: "FeatureCollection",
    features: route.destination
      ? [
          {
            type: "Feature",
            properties: {},
            geometry: { type: "Point", coordinates: route.destination },
          },
        ]
      : [],
  });
  start.setData({
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: {},
        geometry: { type: "Point", coordinates: route.coordinates[0] },
      },
    ],
  });
}
