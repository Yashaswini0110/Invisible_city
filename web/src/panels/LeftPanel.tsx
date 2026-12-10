import type { GapRow } from "../lib/gaps";
import { PLACES, cityFigure, type Mode, type Place, type Summary } from "../places";
import { AreaSearch, type AreaOption } from "./AreaSearch";
import { GapsPanel } from "./GapsPanel";

export type LayerId = "streets" | "area" | "ward_gap";
export type ViewId = "map" | "findings";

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
  areas: AreaOption[];
  onView: (view: ViewId) => void;
  onPlace: (place: Place) => void;
  onMode: (mode: Mode) => void;
  onLayer: (layer: LayerId) => void;
  onGapsToggle: () => void;
  onGapPick: (wardNo: number) => void;
  onAreaPick: (wardNo: number) => void;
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
  areas,
  onView,
  onPlace,
  onMode,
  onLayer,
  onGapsToggle,
  onGapPick,
  onAreaPick,
  onHelp,
}: Props) {
  const figure = summary ? cityFigure(summary, place, mode) : null;

  return (
    <aside className="panel">
      <div className="panel-top">
        <p className="kicker">Invisible City</p>
        <button type="button" className="help" aria-label="Show the introduction" onClick={onHelp}>
          ?
        </button>
      </div>
      <h1>Where to look in Bengaluru</h1>
      <AreaSearch areas={areas} onPick={onAreaPick} />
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
      {view === "map" ? (
        <>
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
          {figure ? (
            <div className="figure">
              <p className="figure-value">{figure.value}</p>
              <p className="figure-caption">{figure.caption}</p>
              {figure.detail ? <p className="figure-detail">{figure.detail}</p> : null}
            </div>
          ) : null}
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
          <p className="legend-note">
            {layer === "ward_gap"
              ? "Orange means the count makes the ward look better served than the trip."
              : layer === "area"
                ? "Each ward is one shape, coloured by its average trip. Hover outlines the ward under the cursor."
                : "Hover lights the whole ward under the cursor, using that ward's average trip."}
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
        <p className="opening">
          The lists show where a drive saves the most time, and where a walk comes closest. The charts use the same
          scores.
        </p>
      )}
    </aside>
  );
}
