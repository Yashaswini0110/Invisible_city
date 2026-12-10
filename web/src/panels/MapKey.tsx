import type { LayerId } from "./LeftPanel";

const MINUTE_STOPS = [
  { color: "#fff6e4", label: "Under 10 minutes" },
  { color: "#ffc56a", label: "10 to 20 minutes" },
  { color: "#ff4b3a", label: "Over 20 minutes" },
];

const GAP_STOPS = [
  { color: "#0072B2", label: "Walk kinder than the count" },
  { color: "#d0d0d0", label: "About the same" },
  { color: "#E69F00", label: "Count kinder than the walk" },
];

type Props = {
  layer: LayerId;
};

export function MapKey({ layer }: Props) {
  const stops = layer === "ward_gap" ? GAP_STOPS : MINUTE_STOPS;
  return (
    <ul className="map-key" aria-label="Colour key">
      {stops.map((stop) => (
        <li key={stop.label}>
          <span className="swatch" style={{ background: stop.color }} />
          {stop.label}
        </li>
      ))}
    </ul>
  );
}
