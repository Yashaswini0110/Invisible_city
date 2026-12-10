import { fieldFor, PLACES, type Mode, type Place, type PlaceId } from "../places";

export type Cell = {
  id: string;
  lon: number;
  lat: number;
  pop: number;
  w?: number;
  hw?: number;
  hd?: number;
  sw?: number;
  sd?: number;
  pw?: number;
  pd?: number;
  mw?: number;
  md?: number;
  bw?: number;
  bd?: number;
  nhw?: string;
  nhd?: string;
  nsw?: string;
  nsd?: string;
  npw?: string;
  npd?: string;
  nmw?: string;
  nmd?: string;
  nbw?: string;
  nbd?: string;
};

export type Facility = {
  id: string;
  service: string;
  name: string | null;
  lon: number;
  lat: number;
  ward: number | null;
};

export type WardProps = {
  ward_no: number;
  ward_name: string;
  pop: number;
  [key: string]: string | number | null | undefined;
};

const SNAP_M = 800;
const EARTH_M = 6371000;

function haversineM(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const toRad = Math.PI / 180;
  const dLat = (lat2 - lat1) * toRad;
  const dLon = (lon2 - lon1) * toRad;
  const a =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1 * toRad) * Math.cos(lat2 * toRad) * Math.sin(dLon / 2) ** 2;
  return 2 * EARTH_M * Math.asin(Math.min(1, Math.sqrt(a)));
}

export function nearestCell(cells: Cell[], lon: number, lat: number): { cell: Cell; metres: number } | null {
  let best: Cell | null = null;
  let bestM = Infinity;
  for (const cell of cells) {
    const metres = haversineM(lon, lat, cell.lon, cell.lat);
    if (metres < bestM) {
      bestM = metres;
      best = cell;
    }
  }
  if (!best || bestM > SNAP_M) {
    return null;
  }
  return { cell: best, metres: bestM };
}

export function worseThanShare(cells: Cell[], field: keyof Cell, value: number): number | null {
  let shorter = 0;
  let total = 0;
  for (const cell of cells) {
    const minutes = cell[field];
    if (typeof minutes !== "number" || !Number.isFinite(minutes) || !(cell.pop > 0)) {
      continue;
    }
    total += cell.pop;
    if (minutes < value) {
      shorter += cell.pop;
    }
  }
  if (total <= 0) {
    return null;
  }
  return shorter / total;
}

export function minutesFor(cell: Cell, place: Place, mode: Mode): number | null {
  const value = cell[fieldFor(place, mode) as keyof Cell];
  return typeof value === "number" ? value : null;
}

export function nearestId(cell: Cell, place: Place, mode: Mode): string | null {
  const key = `n${fieldFor(place, mode)}` as keyof Cell;
  const value = cell[key];
  return typeof value === "string" && value ? value : null;
}

export function facilityById(
  facilities: Map<string, Facility>,
  id: string | null,
  service: PlaceId,
): Facility | null {
  if (!id) {
    return null;
  }
  const found = facilities.get(`${service}:${id}`);
  return found ?? null;
}

export function indexFacilities(list: Facility[]): Map<string, Facility> {
  const map = new Map<string, Facility>();
  for (const item of list) {
    map.set(`${item.service}:${item.id}`, item);
  }
  return map;
}

export function wardMean(ward: WardProps | null, place: Place, mode: Mode): number | null {
  if (!ward) {
    return null;
  }
  const key = `mean_minutes_${place.id}_${mode}`;
  const value = ward[key];
  return typeof value === "number" && Number.isFinite(value) ? value : null;
}

export function distanceLabel(metres: number): string {
  if (metres < 1000) {
    return "under 1 km";
  }
  return `${Math.round(metres / 1000)} km`;
}

export function spotRows(cell: Cell, mode: Mode): { place: Place; minutes: number | null }[] {
  return PLACES.map((place) => ({ place, minutes: minutesFor(cell, place, mode) }));
}

export function kmBetween(lon1: number, lat1: number, lon2: number, lat2: number): number {
  return haversineM(lon1, lat1, lon2, lat2) / 1000;
}

export function indexWards(
  features: GeoJSON.Feature[],
): Map<number, WardProps> {
  const map = new Map<number, WardProps>();
  for (const feature of features) {
    const props = feature.properties as WardProps | null;
    if (!props || props.ward_no == null) {
      continue;
    }
    map.set(Number(props.ward_no), props);
  }
  return map;
}
