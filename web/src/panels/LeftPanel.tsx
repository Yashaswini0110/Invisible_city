import { GapsPanel } from "./GapsPanel";
import type { GapRow } from "../lib/gaps";
import { PLACES, openingLine, type Mode, type Place, type Summary } from "../places";

export type LayerId = "streets" | "area" | "ward_gap";
export type ViewId = "map" | "findings";

const MINUTE_STOPS = [
  { color: "#fef0d9", label: "Under 10 minutes" },
  { color: "#fdcc8a", label: "10 to 20 minutes" },
  { color: "#d7301f", label: "Over 20 minutes" },
];

const GAP_STOPS = [
  { color: "#0072B2", label: "Walk kinder than the count" },
  { color: "#d0d0d0", label: "About the same" },
  { color: "#E69F00", label: "Count kinder than the walk" },
];

const LAYERS: { id: LayerId; label: string }[] = [
  { id: "streets", label: "Streets" },
  { id: "area", label: "Area" },
  { id: "ward_gap", label: "Ward gap" },
];

type Props = {
  view: ViewId;
  place: Place;
  mode: Mode;
  layer: LayerId;
  summary: Summary | null;
  gaps: GapRow[];
  gapsOpen: boolean;
  onView: (view: ViewId) => void;
  onPlace: (place: Place) => void;
  onMode: (mode: Mode) => void;
  onLayer: (layer: LayerId) => void;
  onGapsToggle: () => void;
  onGapPick: (wardNo: number) => void;
  onHelp: () => void;
};

export function LeftPanel({
  view,
  place,
  mode,
  layer,
  summary,
  gaps,
  gapsOpen,
  onView,
  onPlace,
  onMode,
  onLayer,
  onGapsToggle,
  onGapPick,
  onHelp,
}: Props) {
  const gapLegend = layer === "ward_gap";

  return (
    <aside className="panel">
      <div className="panel-top">
        <p className="kicker">Invisible City</p>
        <button type="button" className="help" aria-label="Show the introduction" onClick={onHelp}>
          ?
        </button>
      </div>
      <h1>Where to look in Bengaluru</h1>
      <div className="tabs" role="tablist" aria-label="View">
        <button
          type="button"
          role="tab"
          className={view === "map" ? "tab on" : "tab"}
          aria-selected={view === "map"}
          onClick={() => onView("map")}
        >
          Map
        </button>
        <button
          type="button"
          role="tab"
          className={view === "findings" ? "tab on" : "tab"}
          aria-selected={view === "findings"}
          onClick={() => onView("findings")}
        >
          Findings
        </button>
      </div>
      {view === "map" ? (
        <>
          <div className="chips" role="group" aria-label="Look near a">
            {PLACES.map((item) => (
              <button
                key={item.id}
                type="button"
                className={item.id === place.id ? "chip on" : "chip"}
                aria-pressed={item.id === place.id}
                onClick={() => onPlace(item)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <div className="modes" role="group" aria-label="How you travel">
            <button
              type="button"
              className={mode === "walk" ? "mode on" : "mode"}
              aria-pressed={mode === "walk"}
              onClick={() => onMode("walk")}
            >
              Walk
            </button>
            <button
              type="button"
              className={mode === "drive" ? "mode on" : "mode"}
              aria-pressed={mode === "drive"}
              onClick={() => onMode("drive")}
            >
              Drive
            </button>
          </div>
          {summary ? <p className="opening">{openingLine(summary, place, mode)}</p> : null}
          <div className="layers" role="group" aria-label="Map layer">
            {LAYERS.map((item) => (
              <button
                key={item.id}
                type="button"
                className={item.id === layer ? "layer on" : "layer"}
                aria-pressed={item.id === layer}
                onClick={() => onLayer(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
          <ul className="legend">
            {(gapLegend ? GAP_STOPS : MINUTE_STOPS).map((stop) => (
              <li key={stop.label}>
                <span className="swatch" style={{ background: stop.color }} />
                {stop.label}
              </li>
            ))}
          </ul>
          <p className="legend-note">
            {gapLegend
              ? "Orange means the count makes the ward look better served than the trip."
              : "Street colours come from the nearest 500 m population cell, so they change in blocks."}
          </p>
          <GapsPanel
            place={place}
            rows={gaps}
            open={gapsOpen}
            onToggle={onGapsToggle}
            onPick={onGapPick}
          />
        </>
      ) : (
        <p className="opening">Five charts from the same scores. Scroll inside this page, then return to the map.</p>
      )}
    </aside>
  );
}
