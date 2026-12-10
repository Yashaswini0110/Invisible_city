import { useEffect, useState } from "react";
import {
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
  onMode: (mode: Mode) => void;
};

function formatMinutes(value: number | null): string {
  if (value === null || !Number.isFinite(value)) {
    return "—";
  }
  return `${Math.round(value)} min`;
}

function formatDistance(metres: number): string {
  if (metres < 1000) {
    return `${Math.max(1, Math.round(metres))} m`;
  }
  if (metres < 10000) {
    return `${(metres / 1000).toFixed(1)} km`;
  }
  return `${Math.round(metres / 1000)} km`;
}

function modeName(mode: Mode): string {
  return mode === "walk" ? "Walk" : "Drive";
}

function compareTrips(walkMin: number | null, driveMin: number | null, walkM: number | null, driveM: number | null) {
  let faster: Mode | null = null;
  if (walkMin != null && driveMin != null && Math.round(walkMin) !== Math.round(driveMin)) {
    faster = walkMin < driveMin ? "walk" : "drive";
  }
  let nearer: Mode | null = null;
  if (walkM != null && driveM != null && Math.abs(walkM - driveM) >= 100) {
    nearer = walkM < driveM ? "walk" : "drive";
  }
  let text = "";
  if (faster && nearer && faster === nearer) {
    text = `${modeName(faster)} is faster and nearer.`;
  } else if (faster && nearer) {
    text = `${modeName(faster)} is faster, and ${modeName(nearer).toLowerCase()} is nearer.`;
  } else if (faster) {
    text = `${modeName(faster)} is faster.`;
  } else if (nearer && walkMin != null && driveMin != null) {
    text = `Same time. ${modeName(nearer)} is nearer.`;
  } else if (walkMin != null && driveMin != null && walkM != null && driveM != null) {
    text = "Walk and drive are about the same.";
  }
  return { faster, nearer, text };
}

export function SpotCard({ selection, place, mode, cells, facilities, caption, onClose, onMode }: Props) {
  const [more, setMore] = useState(false);
  const cellId = selection.kind === "cell" ? selection.cell.id : "outside";

  useEffect(() => {
    setMore(false);
  }, [cellId]);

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
  const rows = spotRows(cell, mode);
  const walkMinutes = minutesFor(cell, place, "walk");
  const driveMinutes = minutesFor(cell, place, "drive");
  const walkFacility = facilityById(facilities, nearestId(cell, place, "walk"), place.id);
  const driveFacility = facilityById(facilities, nearestId(cell, place, "drive"), place.id);
  const walkMetres = walkFacility
    ? kmBetween(cell.lon, cell.lat, walkFacility.lon, walkFacility.lat) * 1000
    : null;
  const driveMetres = driveFacility
    ? kmBetween(cell.lon, cell.lat, driveFacility.lon, driveFacility.lat) * 1000
    : null;
  const comparison = compareTrips(walkMinutes, driveMinutes, walkMetres, driveMetres);
  const samePlace = walkFacility?.id === driveFacility?.id;
  const shown = mode === "drive" ? driveFacility : walkFacility;

  const choice = (choiceMode: Mode, choiceMinutes: number | null, metres: number | null, facility: Facility | null) => {
    const tags = [
      comparison.faster === choiceMode ? "Faster" : null,
      comparison.nearer === choiceMode ? "Nearer" : null,
    ].filter((tag): tag is string => tag != null);
    return (
      <button
        type="button"
        className={mode === choiceMode ? "on" : undefined}
        aria-pressed={mode === choiceMode}
        onClick={() => onMode(choiceMode)}
      >
        <span className="choice-mode">{modeName(choiceMode)}</span>
        <span className="choice-min">{formatMinutes(choiceMinutes)}</span>
        <span className="choice-meta">{metres == null ? "—" : formatDistance(metres)}</span>
        {tags.length > 0 ? (
          <span className="choice-tags">
            {tags.map((tag) => (
              <span key={tag} className={tag === "Faster" ? "choice-tag" : "choice-tag near"}>
                {tag}
              </span>
            ))}
          </span>
        ) : null}
        {!samePlace && facility ? (
          <span className="choice-name">{facility.name?.trim() || "Unnamed"}</span>
        ) : null}
      </button>
    );
  };

  return (
    <aside className="spot" role="dialog" aria-label="This spot">
      <button type="button" className="spot-close" aria-label="Close" onClick={onClose}>
        ×
      </button>
      <p className="spot-ward">{ward?.ward_name ?? "This spot"}</p>
      <p className="spot-how">To a {place.noun}</p>
      <div className="choice" role="group" aria-label="Walk or drive">
        {choice("walk", walkMinutes, walkMetres, walkFacility)}
        {choice("drive", driveMinutes, driveMetres, driveFacility)}
      </div>
      {comparison.text ? <p className="choice-verdict">{comparison.text}</p> : null}
      {samePlace && shown ? (
        <p className="spot-place">Nearest {place.noun}: {shown.name?.trim() || "Unnamed"}.</p>
      ) : null}
      <button
        type="button"
        className="spot-more"
        aria-expanded={more}
        onClick={() => setMore((open) => !open)}
      >
        {more ? "Less" : "More"}
      </button>
      {more ? (
        <>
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
          {caption ? <p className="spot-caption">{caption}</p> : null}
        </>
      ) : null}
    </aside>
  );
}
