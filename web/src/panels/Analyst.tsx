import { modeRanks, type ModeRank } from "../lib/analyst";
import type { WardProps } from "../lib/lookup";
import type { Place } from "../places";

type Props = {
  wards: Map<number, WardProps>;
  place: Place;
  onPick: (wardNo: number) => void;
};

function minutes(value: number): string {
  const rounded = Math.round(value);
  if (rounded === 0 && value > 0) {
    return "under 1 min";
  }
  return `${rounded} min`;
}

function shownGap(walk: number, drive: number): string {
  const gap = Math.abs(Math.round(walk) - Math.round(drive));
  return gap === 0 ? "under 1 min" : `${gap} min`;
}

function RankList({
  title,
  note,
  rows,
  kind,
  onPick,
}: {
  title: string;
  note: string;
  rows: ModeRank[];
  kind: "walk" | "drive" | "close";
  onPick: (wardNo: number) => void;
}) {
  return (
    <section className="rank-card">
      <h3>{title}</h3>
      <p className="rank-note">{note}</p>
      {rows.length === 0 ? (
        <p className="rank-empty">No wards in this list.</p>
      ) : (
        <ol className="rank-list">
          {rows.map((row, index) => {
            const gap = shownGap(row.walk, row.drive);
            const detail =
              kind === "walk"
                ? `saves ${gap}`
                : kind === "drive"
                  ? `saves ${gap}`
                  : `${gap} behind`;
            return (
              <li key={row.wardNo}>
                <button
                  type="button"
                  className="rank-row"
                  onClick={() => onPick(row.wardNo)}
                  aria-label={`${row.name}, walk ${minutes(row.walk)}, drive ${minutes(row.drive)}, ${detail}`}
                >
                  <span className="rank-n">{index + 1}</span>
                  <span className="rank-body">
                    <span className="rank-head">
                      <span className="rank-name">{row.name}</span>
                      <span className={kind === "walk" ? "rank-delta walk" : "rank-delta"}>{detail}</span>
                    </span>
                    <span className="rank-times">
                      Walk {minutes(row.walk)} · Drive {minutes(row.drive)}
                    </span>
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      )}
    </section>
  );
}

export function Analyst({ wards, place, onPick }: Props) {
  const ranks = modeRanks(wards, place);
  const walkTitle = ranks.walkFasterCount === 0 ? "A walk comes closest" : "Walking is faster";
  const walkNote =
    ranks.walkFasterCount === 0
      ? `Walking is faster in none of the ${ranks.counted} wards. These five are the smallest gaps.`
      : `${ranks.walkFasterCount} ${ranks.walkFasterCount === 1 ? "ward" : "wards"}. These five save the most time on foot.`;
  const driveNote = `${ranks.driveFasterCount} ${ranks.driveFasterCount === 1 ? "ward" : "wards"}. These five save the most time by car.`;

  return (
    <section className="finding mode-ranks">
      <h2>Where walking or driving is faster</h2>
      <p className="finding-reading">
        Each figure is the ward average trip to the nearest {place.noun}. Driving is faster in{" "}
        {ranks.driveFasterCount} of {ranks.counted} wards. Walking is faster in {ranks.walkFasterCount}.
      </p>
      <div className="rank-grid">
        <RankList
          title={walkTitle}
          note={walkNote}
          rows={ranks.walkFasterCount === 0 ? ranks.closest : ranks.walkFaster}
          kind={ranks.walkFasterCount === 0 ? "close" : "walk"}
          onPick={onPick}
        />
        <RankList
          title="Driving is faster"
          note={driveNote}
          rows={ranks.driveFaster}
          kind="drive"
          onPick={onPick}
        />
      </div>
      <p className="finding-limit">
        A ward average can hide a short trip in one corner. Drive time is free-flow, with no traffic. Open an area to
        see it on the map.
      </p>
    </section>
  );
}
