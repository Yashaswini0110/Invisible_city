import {
  distanceLabel,
  facilityById,
  kmBetween,
  minutesFor,
  nearestId,
  spotRows,
  wardMean,
  worseThanShare,
  type Cell,
  type Facility,
  type WardProps,
} from "../lib/lookup";
import { fieldFor, type Mode, type Place } from "../places";

export type SpotSelection =
  | { kind: "outside" }
  | {
      kind: "cell";
      cell: Cell;
      ward: WardProps | null;
    };

type Props = {
  selection: SpotSelection;
  place: Place;
  mode: Mode;
  cells: Cell[];
  facilities: Map<string, Facility>;
  caption: string | null;
  onClose: () => void;
};

function formatMinutes(value: number | null): string {
  if (value === null || !Number.isFinite(value)) {
    return "—";
  }
  return `${Math.round(value)} min`;
}

export function SpotCard({ selection, place, mode, cells, facilities, caption, onClose }: Props) {
  if (selection.kind === "outside") {
    return (
      <aside className="spot" role="dialog" aria-label="Outside the measured area">
        <button type="button" className="spot-close" aria-label="Close" onClick={onClose}>
          ×
        </button>
        <p className="spot-outside">Outside the measured area.</p>
      </aside>
    );
  }

  const { cell, ward } = selection;
  const minutes = minutesFor(cell, place, mode);
  const share =
    minutes === null ? null : worseThanShare(cells, fieldFor(place, mode) as keyof Cell, minutes);
  const average = wardMean(ward, place, mode);
  const facility = facilityById(facilities, nearestId(cell, place, mode), place.id);
  const how = mode === "drive" ? "by car" : "on foot";
  const rows = spotRows(cell, mode);
  const away =
    facility == null
      ? null
      : distanceLabel(kmBetween(cell.lon, cell.lat, facility.lon, facility.lat) * 1000);

  return (
    <aside className="spot" role="dialog" aria-label="This spot">
      <button type="button" className="spot-close" aria-label="Close" onClick={onClose}>
        ×
      </button>
      <p className="spot-ward">{ward?.ward_name ?? "This spot"}</p>
      <p className="spot-minutes">{minutes === null ? "No route" : `${Math.round(minutes)} min`}</p>
      <p className="spot-how">
        {how}, to a {place.noun}
      </p>
      {share !== null ? (
        <p className="spot-line">Worse than {Math.round(share * 100)}% of Bengaluru&apos;s population.</p>
      ) : null}
      {average !== null ? <p className="spot-line">Ward average, {Math.round(average)} min.</p> : null}
      <ul className="spot-rows">
        {rows.map(({ place: rowPlace, minutes: rowMinutes }) => (
          <li key={rowPlace.id} className={rowPlace.id === place.id ? "on" : undefined}>
            <span>{rowPlace.label}</span>
            <span>{formatMinutes(rowMinutes)}</span>
          </li>
        ))}
      </ul>
      {facility ? (
        <p className="spot-place">
          Nearest {place.noun}: {facility.name?.trim() || "Unnamed"}
          {away ? `, ${away}` : ""}.
        </p>
      ) : null}
      {caption ? <p className="spot-caption">{caption}</p> : null}
    </aside>
  );
}
