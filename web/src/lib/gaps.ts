import type { Cell, WardProps } from "./lookup";
import type { Mode, Place } from "../places";

export type GapRow = {
  ward_no: number;
  ward_name: string;
  minutes: number;
  count: number;
  gap: number;
};

function asEligible(value: WardProps["is_eligible_for_hidden_gaps"]): boolean {
  if (typeof value === "boolean") {
    return value;
  }
  if (typeof value === "number") {
    return value === 1;
  }
  if (typeof value === "string") {
    return ["true", "1", "yes"].includes(value.trim().toLowerCase());
  }
  return false;
}

export function hiddenGaps(
  wards: Map<number, WardProps>,
  place: Place,
  mode: Mode,
): GapRow[] {
  const gapKey = `gap_${place.id}_${mode}`;
  const meanKey = `mean_minutes_${place.id}_${mode}`;
  const countKey = `n_${place.id}`;
  const rows: GapRow[] = [];
  for (const ward of wards.values()) {
    if (!asEligible(ward.is_eligible_for_hidden_gaps)) {
      continue;
    }
    const gap = Number(ward[gapKey]);
    const minutes = Number(ward[meanKey]);
    const count = Number(ward[countKey]);
    if (!Number.isFinite(gap) || gap <= 0 || !Number.isFinite(minutes)) {
      continue;
    }
    rows.push({
      ward_no: Number(ward.ward_no),
      ward_name: String(ward.ward_name),
      minutes,
      count: Number.isFinite(count) ? count : 0,
      gap,
    });
  }
  rows.sort((a, b) => b.gap - a.gap);
  return rows.slice(0, 10);
}

export function topCellInWard(cells: Cell[], wardNo: number): Cell | null {
  let best: Cell | null = null;
  let bestPop = -1;
  for (const cell of cells) {
    if (cell.w !== wardNo) {
      continue;
    }
    if (cell.pop > bestPop) {
      bestPop = cell.pop;
      best = cell;
    }
  }
  return best;
}

export function featureBounds(
  feature: GeoJSON.Feature,
): [[number, number], [number, number]] | null {
  const geometry = feature.geometry;
  if (!geometry) {
    return null;
  }
  let west = Infinity;
  let south = Infinity;
  let east = -Infinity;
  let north = -Infinity;
  const visit = (coords: number[] | number[][] | number[][][] | number[][][][]) => {
    if (typeof coords[0] === "number") {
      const [lon, lat] = coords as number[];
      west = Math.min(west, lon);
      east = Math.max(east, lon);
      south = Math.min(south, lat);
      north = Math.max(north, lat);
      return;
    }
    for (const child of coords as Array<number[] | number[][] | number[][][]>) {
      visit(child);
    }
  };
  if (geometry.type === "GeometryCollection") {
    for (const part of geometry.geometries) {
      if (part.type === "GeometryCollection") {
        continue;
      }
      visit(part.coordinates as number[] | number[][] | number[][][] | number[][][][]);
    }
  } else {
    visit(geometry.coordinates as number[] | number[][] | number[][][] | number[][][][]);
  }
  if (!Number.isFinite(west)) {
    return null;
  }
  return [
    [west, south],
    [east, north],
  ];
}
