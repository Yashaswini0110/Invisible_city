import type { GapRow } from "../lib/gaps";
import type { Place } from "../places";

type Props = {
  place: Place;
  rows: GapRow[];
  open: boolean;
  onToggle: () => void;
  onPick: (wardNo: number) => void;
};

export function GapsPanel({ place, rows, open, onToggle, onPick }: Props) {
  return (
    <section className="gaps">
      <button type="button" className="gaps-toggle" aria-expanded={open} onClick={onToggle}>
        <span>Where the count is kinder than the walk</span>
        <span className="gaps-chevron" aria-hidden>
          {open ? "▾" : "▸"}
        </span>
      </button>
      {open ? (
        <ul className="gaps-list">
          {rows.length === 0 ? (
            <li className="gaps-empty">No eligible wards for {place.label.toLowerCase()}.</li>
          ) : (
            rows.map((row) => (
              <li key={row.ward_no}>
                <button type="button" className="gaps-row" onClick={() => onPick(row.ward_no)}>
                  {row.ward_name} · {Math.round(row.minutes)} min · {row.count}{" "}
                  {row.count === 1 ? place.noun : place.plural}
                </button>
              </li>
            ))
          )}
        </ul>
      ) : null}
    </section>
  );
}
