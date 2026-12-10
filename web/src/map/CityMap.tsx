import { useEffect, useRef, useState } from "react";
import maplibregl, { type ExpressionSpecification, type Map, type GeoJSONSource } from "maplibre-gl";
import { Protocol } from "pmtiles";
import "maplibre-gl/dist/maplibre-gl.css";
import { fieldFor, type Mode, type Place } from "../places";
import type { LayerId } from "../panels/LeftPanel";

/** Verified: HTTP 200, MapLibre style version 8, background rgb(12, 12, 12). */
const STYLE_URL = "https://tiles.openfreemap.org/styles/dark";

const BOUNDS: maplibregl.LngLatBoundsLike = [
  [77.45010252514884, 12.824012497918808],
  [77.79405145629757, 13.153666147874784],
];

function streetColor(field: string): ExpressionSpecification {
  return ["interpolate", ["linear"], ["get", field], 0, "#fef0d9", 10, "#fdcc8a", 20, "#fc8d59", 40, "#d7301f"];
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

function paintStreets(map: Map, field: string) {
  const color = streetColor(field);
  const filter: ExpressionSpecification = ["has", field];
  for (const id of ["streets-arterial", "streets-local"]) {
    if (!map.getLayer(id)) {
      continue;
    }
    map.setPaintProperty(id, "line-color", color);
    map.setFilter(id, filter);
  }
}

function setStreetVisibility(map: Map, visible: boolean) {
  const value = visible ? "visible" : "none";
  for (const id of ["streets-arterial", "streets-local"]) {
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

function addStreets(map: Map, field: string) {
  map.addSource("streets", {
    type: "vector",
    url: "pmtiles:///data/streets.pmtiles",
  });
  const before = map.getStyle().layers?.find((layer) => layer.type === "symbol")?.id;
  map.addLayer(
    {
      id: "streets-local",
      type: "line",
      source: "streets",
      "source-layer": "local",
      minzoom: 13,
      filter: ["has", field],
      paint: {
        "line-color": streetColor(field),
        "line-width": ["interpolate", ["linear"], ["zoom"], 13, 1, 15, 1.8],
      },
      layout: { "line-cap": "round", "line-join": "round" },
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
        "line-color": streetColor(field),
        "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.7, 12, 1.6, 14, 2.4],
      },
      layout: { "line-cap": "round", "line-join": "round" },
    },
    before,
  );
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
  if (!map.getLayer("spot-route-casing")) {
    map.addLayer({
      id: "spot-route-casing",
      type: "line",
      source: "spot-route",
      paint: {
        "line-color": "#111318",
        "line-width": 5,
        "line-opacity": 0.85,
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
        "line-color": "#f4f1ea",
        "line-width": 2.5,
        "line-opacity": 0.98,
      },
      layout: { "line-cap": "round", "line-join": "round" },
    });
  }
  if (!map.getLayer("spot-dest-point")) {
    map.addLayer({
      id: "spot-dest-point",
      type: "circle",
      source: "spot-dest",
      paint: {
        "circle-radius": 5,
        "circle-color": "#f4f1ea",
        "circle-stroke-width": 1.5,
        "circle-stroke-color": "#111318",
      },
    });
  }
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
          "fill-opacity": 0.78,
          "fill-outline-color": "rgba(12,12,12,0.35)",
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
  ensureHexes(map, hexes, field);
  ensureWardFill(map, wards, gapField, gapLimit);
  paintStreets(map, field);
  setStreetVisibility(map, layer === "streets");
  if (map.getLayer("hex-fill")) {
    map.setLayoutProperty("hex-fill", "visibility", layer === "area" ? "visible" : "none");
    map.setPaintProperty("hex-fill", "fill-color", streetColor(field));
    map.setFilter("hex-fill", ["has", field]);
  }
  if (map.getLayer("ward-gap-fill")) {
    map.setLayoutProperty("ward-gap-fill", "visibility", layer === "ward_gap" ? "visible" : "none");
    map.setPaintProperty("ward-gap-fill", "fill-color", gapColor(gapField, gapLimit));
    map.setFilter("ward-gap-fill", ["has", gapField]);
  }
}

type RouteProps = {
  coordinates: [number, number][];
  destination: [number, number] | null;
} | null;

export type FlyTo = {
  key: number;
  bounds: [[number, number], [number, number]];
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
      addStreets(map, fieldRef.current);
      ensureOutline(map);
      ensureRoute(map);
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

    map.on("mousemove", (event) => {
      const label = tip.current;
      if (!label || !map.isStyleLoaded()) {
        return;
      }
      if (layerRef.current === "streets" && map.getLayer("streets-arterial")) {
        const features = map.queryRenderedFeatures(event.point, {
          layers: ["streets-arterial", "streets-local"],
        });
        const minutes = Number(features[0]?.properties?.[fieldRef.current]);
        if (!Number.isFinite(minutes)) {
          label.style.display = "none";
          map.getCanvas().style.cursor = "";
          return;
        }
        label.textContent = `${Math.round(minutes)} min`;
        label.style.display = "block";
        label.style.left = `${event.point.x + 14}px`;
        label.style.top = `${event.point.y + 14}px`;
        map.getCanvas().style.cursor = "pointer";
        return;
      }
      if (layerRef.current === "area" && map.getLayer("hex-fill")) {
        const features = map.queryRenderedFeatures(event.point, { layers: ["hex-fill"] });
        const minutes = Number(features[0]?.properties?.[fieldRef.current]);
        if (!Number.isFinite(minutes)) {
          label.style.display = "none";
          map.getCanvas().style.cursor = "";
          return;
        }
        label.textContent = `${Math.round(minutes)} min`;
        label.style.display = "block";
        label.style.left = `${event.point.x + 14}px`;
        label.style.top = `${event.point.y + 14}px`;
        map.getCanvas().style.cursor = "pointer";
        return;
      }
      if (layerRef.current === "ward_gap" && map.getLayer("ward-gap-fill")) {
        const features = map.queryRenderedFeatures(event.point, { layers: ["ward-gap-fill"] });
        const props = features[0]?.properties;
        if (!props) {
          label.style.display = "none";
          map.getCanvas().style.cursor = "";
          return;
        }
        const gapField = `gap_${placeRef.current.id}_${modeRef.current}`;
        const gap = Number(props[gapField]);
        const name = String(props.ward_name ?? "Ward");
        if (!Number.isFinite(gap)) {
          label.style.display = "none";
          map.getCanvas().style.cursor = "";
          return;
        }
        label.textContent = `${name}: gap ${Math.round(gap)}`;
        label.style.display = "block";
        label.style.left = `${event.point.x + 14}px`;
        label.style.top = `${event.point.y + 14}px`;
        map.getCanvas().style.cursor = "pointer";
        return;
      }
      label.style.display = "none";
      map.getCanvas().style.cursor = "";
    });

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
      padding: { top: 48, bottom: 180, left: 360, right: 48 },
      duration: 900,
      bearing: 0,
      pitch: 0,
      maxZoom: 13.5,
    });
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
  if (!line || !dest) {
    return;
  }
  if (!route || route.coordinates.length < 2) {
    line.setData({ type: "FeatureCollection", features: [] });
    dest.setData({ type: "FeatureCollection", features: [] });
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
}
