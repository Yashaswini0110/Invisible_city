export type PlaceId = "hospital" | "school" | "park" | "metro" | "bus_station";
export type Mode = "walk" | "drive";

export type Place = {
  id: PlaceId;
  label: string;
  noun: string;
  plural: string;
  walk: string;
  drive: string;
};

export const PLACES: Place[] = [
  { id: "hospital", label: "Hospitals", noun: "hospital", plural: "hospitals", walk: "hw", drive: "hd" },
  { id: "school", label: "Schools", noun: "school", plural: "schools", walk: "sw", drive: "sd" },
  { id: "park", label: "Parks", noun: "park", plural: "parks", walk: "pw", drive: "pd" },
  { id: "metro", label: "Metro", noun: "metro station", plural: "metro stations", walk: "mw", drive: "md" },
  { id: "bus_station", label: "Bus stations", noun: "bus station", plural: "bus stations", walk: "bw", drive: "bd" },
];

export type GapTop = {
  ward: string;
  minutes: number;
  count: number;
};

export type PlaceSummary = {
  walkFar: number;
  driveFar: number;
  top: { walk: GapTop | null; drive: GapTop | null };
};

export type Summary = Record<PlaceId, PlaceSummary>;

export function fieldFor(place: Place, mode: Mode): string {
  return mode === "drive" ? place.drive : place.walk;
}

function percent(value: number): string {
  return `${Math.round(value * 100)}%`;
}

function counted(count: number, place: Place): string {
  const word = count === 1 ? place.noun : place.plural;
  return `${count} ${word}`;
}

export function cityFigure(
  summary: Summary,
  place: Place,
  mode: Mode,
): { value: string; caption: string; detail: string | null } {
  const row = summary[place.id];
  if (mode === "drive") {
    return {
      value: percent(1 - row.driveFar),
      caption: `within 15 minutes of a ${place.noun} by car`,
      detail: `${percent(row.walkFar)} are still beyond 15 minutes on foot`,
    };
  }
  const top = row.top.walk;
  let detail: string | null = null;
  if (top) {
    const minutes = Math.round(top.minutes);
    detail =
      top.count === 0
        ? `In ${top.ward} the nearest ${place.noun} is ${minutes} minutes away`
        : `${top.ward} has ${counted(top.count, place)}, and the walk is still ${minutes} minutes`;
  }
  return {
    value: percent(row.walkFar),
    caption: `of the city is more than 15 minutes from a ${place.noun}`,
    detail,
  };
}

export function openingLine(summary: Summary, place: Place, mode: Mode): string {
  const row = summary[place.id];
  const walkFar = percent(row.walkFar);
  if (mode === "drive") {
    const close = percent(1 - row.driveFar);
    return `By car, ${close} of people are within 15 minutes of a ${place.noun}. On foot, ${walkFar} are beyond 15 minutes.`;
  }
  const farText = `${walkFar} of the city is more than 15 minutes from a ${place.noun}.`;
  const top = row.top.walk;
  if (!top) {
    return farText;
  }
  const minutes = Math.round(top.minutes);
  if (top.count === 0) {
    return `In ${top.ward} the nearest ${place.noun} is ${minutes} minutes away. ${farText}`;
  }
  return `${top.ward} has ${counted(top.count, place)}, and the walk is still ${minutes} minutes. ${farText}`;
}
