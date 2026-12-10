import { useEffect, useMemo, useState } from "react";
import { featureBounds, hiddenGaps, topCellInWard } from "./lib/gaps";
import {
  indexFacilities,
  indexWards,
  nearestCell,
  type Cell,
  type Facility,
  type WardProps,
} from "./lib/lookup";
import { routeCaption, routeForSpot, type RoutesFile } from "./lib/route";
import { CityMap, type FlyTo } from "./map/CityMap";
import { Findings } from "./panels/Findings";
import { dismissIntro, introIsOpen, IntroCard } from "./panels/IntroCard";
import { LeftPanel, type LayerId, type ViewId } from "./panels/LeftPanel";
import { SpotCard, type SpotSelection } from "./panels/SpotCard";
import { PLACES, type Mode, type Place, type Summary } from "./places";

function viewFromHash(): ViewId {
  return window.location.hash.replace(/^#/, "") === "findings" ? "findings" : "map";
}

function gapLimitFor(wards: Map<number, WardProps>, place: Place, mode: Mode): number {
  const key = `gap_${place.id}_${mode}`;
  let max = 1;
  for (const ward of wards.values()) {
    const value = Number(ward[key]);
    if (Number.isFinite(value)) {
      max = Math.max(max, Math.abs(value));
    }
  }
  return max;
}

export function App() {
  const [view, setView] = useState<ViewId>(viewFromHash);
  const [place, setPlace] = useState<Place>(PLACES[0]);
  const [mode, setMode] = useState<Mode>("walk");
  const [layer, setLayer] = useState<LayerId>("streets");
  const [summary, setSummary] = useState<Summary | null>(null);
  const [introOpen, setIntroOpen] = useState(introIsOpen);
  const [cells, setCells] = useState<Cell[]>([]);
  const [wardsGeo, setWardsGeo] = useState<GeoJSON.FeatureCollection | null>(null);
  const [hexesGeo, setHexesGeo] = useState<GeoJSON.FeatureCollection | null>(null);
  const [wardIndex, setWardIndex] = useState<Map<number, WardProps>>(new Map());
  const [facilities, setFacilities] = useState<Map<string, Facility>>(new Map());
  const [routes, setRoutes] = useState<RoutesFile>({});
  const [selection, setSelection] = useState<SpotSelection | null>(null);
  const [gapsOpen, setGapsOpen] = useState(false);
  const [flyTo, setFlyTo] = useState<FlyTo | null>(null);

  const selectedWard = useMemo(() => {
    if (!selection || selection.kind !== "cell") {
      return null;
    }
    return selection.cell.w ?? null;
  }, [selection]);

  const gaps = useMemo(() => hiddenGaps(wardIndex, place, mode), [wardIndex, place, mode]);
  const gapLimit = useMemo(() => gapLimitFor(wardIndex, place, mode), [wardIndex, place, mode]);

  const route = useMemo(() => {
    if (!selection || selection.kind !== "cell") {
      return null;
    }
    return routeForSpot(selection.cell, place, mode, routes, facilities);
  }, [selection, place, mode, routes, facilities]);

  const caption = useMemo(() => routeCaption(mode, route), [mode, route]);

  useEffect(() => {
    const onHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const setViewAndHash = (next: ViewId) => {
    setView(next);
    const hash = `#${next}`;
    if (window.location.hash !== hash) {
      window.location.hash = hash;
    }
  };

  useEffect(() => {
    let cancelled = false;
    fetch("/data/summary.json")
      .then((response) => response.json())
      .then((data: Summary) => {
        if (!cancelled) {
          setSummary(data);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setSummary(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetch("/data/cells.json").then((response) => response.json()),
      fetch("/data/wards.geojson").then((response) => response.json()),
      fetch("/data/facilities.json").then((response) => response.json()),
      fetch("/data/routes.json")
        .then((response) => (response.ok ? response.json() : {}))
        .catch(() => ({})),
      fetch("/data/hexes.geojson")
        .then((response) => (response.ok ? response.json() : null))
        .catch(() => null),
    ])
      .then(
        ([cellList, wardCollection, facilityList, routeFile, hexCollection]: [
          Cell[],
          GeoJSON.FeatureCollection,
          Facility[],
          RoutesFile,
          GeoJSON.FeatureCollection | null,
        ]) => {
          if (cancelled) {
            return;
          }
          setCells(cellList);
          setWardsGeo(wardCollection);
          setWardIndex(indexWards(wardCollection.features));
          setFacilities(indexFacilities(facilityList));
          setRoutes(routeFile ?? {});
          setHexesGeo(hexCollection);
        },
      )
      .catch(() => {
        if (!cancelled) {
          setCells([]);
          setWardsGeo(null);
          setWardIndex(new Map());
          setFacilities(new Map());
          setRoutes({});
          setHexesGeo(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selection) {
      return;
    }
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSelection(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selection]);

  const openWard = (wardNo: number, shouldFly: boolean) => {
    const cell = topCellInWard(cells, wardNo);
    const ward = wardIndex.get(wardNo) ?? null;
    if (!cell) {
      return;
    }
    setSelection({ kind: "cell", cell, ward });
    if (shouldFly && wardsGeo) {
      const feature = wardsGeo.features.find((item) => Number(item.properties?.ward_no) === wardNo);
      if (feature) {
        const bounds = featureBounds(feature);
        if (bounds) {
          setFlyTo({ key: Date.now(), bounds });
        }
      }
    }
  };

  const handleMapClick = (lon: number, lat: number) => {
    if (!cells.length) {
      return;
    }
    const hit = nearestCell(cells, lon, lat);
    if (!hit || hit.cell.w == null) {
      setSelection({ kind: "outside" });
      return;
    }
    const ward = wardIndex.get(hit.cell.w) ?? null;
    setSelection({ kind: "cell", cell: hit.cell, ward });
  };

  return (
    <div className="app-shell">
      {view === "map" ? (
        <CityMap
          place={place}
          mode={mode}
          layer={layer}
          wards={wardsGeo}
          hexes={hexesGeo}
          selectedWard={selectedWard}
          route={route}
          flyTo={flyTo}
          gapLimit={gapLimit}
          onMapClick={handleMapClick}
          onWardClick={(wardNo) => openWard(wardNo, true)}
        />
      ) : (
        <Findings />
      )}
      <LeftPanel
        view={view}
        place={place}
        mode={mode}
        layer={layer}
        summary={summary}
        gaps={gaps}
        gapsOpen={gapsOpen}
        onView={setViewAndHash}
        onPlace={setPlace}
        onMode={setMode}
        onLayer={setLayer}
        onGapsToggle={() => setGapsOpen((value) => !value)}
        onGapPick={(wardNo) => {
          setViewAndHash("map");
          openWard(wardNo, true);
        }}
        onHelp={() => setIntroOpen(true)}
      />
      {view === "map" && selection ? (
        <SpotCard
          selection={selection}
          place={place}
          mode={mode}
          cells={cells}
          facilities={facilities}
          caption={caption}
          onClose={() => setSelection(null)}
        />
      ) : null}
      {introOpen ? (
        <IntroCard
          onDismiss={() => {
            dismissIntro();
            setIntroOpen(false);
          }}
        />
      ) : null}
    </div>
  );
}
