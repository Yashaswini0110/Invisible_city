import { decodePolyline } from "./polyline";
import { facilityById, nearestId, type Cell, type Facility } from "./lookup";
import type { Mode, Place, PlaceId } from "../places";

export type RoutesFile = Partial<Record<PlaceId, Record<string, string>>>;

export type RouteGeometry = {
  coordinates: [number, number][];
  destination: [number, number] | null;
  kind: "walk" | "straight";
  missingPath: boolean;
};

export function routeForSpot(
  cell: Cell,
  place: Place,
  mode: Mode,
  routes: RoutesFile,
  facilities: Map<string, Facility>,
): RouteGeometry | null {
  const facility = facilityById(facilities, nearestId(cell, place, mode), place.id);
  const destination: [number, number] | null = facility ? [facility.lon, facility.lat] : null;
  const start: [number, number] = [cell.lon, cell.lat];

  if (mode === "drive") {
    if (!destination) {
      return null;
    }
    return {
      coordinates: [start, destination],
      destination,
      kind: "straight",
      missingPath: false,
    };
  }

  const encoded = routes[place.id]?.[cell.id];
  if (encoded) {
    const coordinates = decodePolyline(encoded);
    if (coordinates.length >= 2) {
      return {
        coordinates,
        destination,
        kind: "walk",
        missingPath: false,
      };
    }
  }

  if (!destination) {
    return null;
  }
  return {
    coordinates: [start, destination],
    destination,
    kind: "straight",
    missingPath: true,
  };
}

export function routeCaption(mode: Mode, route: RouteGeometry | null): string | null {
  if (!route) {
    return null;
  }
  if (mode === "drive") {
    return "The line is straight. The minutes are the drive.";
  }
  if (route.missingPath) {
    return "The street path was not stored. The line is straight. The minutes are unchanged.";
  }
  return null;
}
