const PRECISION = 5;

const MASK_RING: GeoJSON.Position[] = [
  [68, 6],
  [90, 6],
  [90, 20],
  [68, 20],
  [68, 6],
];

function pointKey(coord: GeoJSON.Position): string {
  return `${coord[0].toFixed(PRECISION)},${coord[1].toFixed(PRECISION)}`;
}

function edgeKey(a: string, b: string): string {
  return a < b ? `${a}|${b}` : `${b}|${a}`;
}

function ringArea(ring: GeoJSON.Position[]): number {
  let sum = 0;
  for (let index = 0; index < ring.length - 1; index += 1) {
    sum += ring[index][0] * ring[index + 1][1] - ring[index + 1][0] * ring[index][1];
  }
  return sum / 2;
}

function exteriorRings(geometry: GeoJSON.Geometry): GeoJSON.Position[][] {
  if (geometry.type === "Polygon") {
    return [geometry.coordinates[0]];
  }
  if (geometry.type === "MultiPolygon") {
    return geometry.coordinates.map((polygon) => polygon[0]);
  }
  return [];
}

function outerRing(wards: GeoJSON.FeatureCollection): GeoJSON.Position[] | null {
  const positions = new Map<string, GeoJSON.Position>();
  const counts = new Map<string, number>();

  for (const feature of wards.features) {
    if (!feature.geometry) {
      continue;
    }
    for (const ring of exteriorRings(feature.geometry)) {
      for (let index = 0; index < ring.length - 1; index += 1) {
        const start = pointKey(ring[index]);
        const end = pointKey(ring[index + 1]);
        positions.set(start, ring[index]);
        positions.set(end, ring[index + 1]);
        if (start === end) {
          continue;
        }
        const edge = edgeKey(start, end);
        counts.set(edge, (counts.get(edge) ?? 0) + 1);
      }
    }
  }

  const neighbors = new Map<string, string[]>();
  for (const [edge, count] of counts) {
    if (count !== 1) {
      continue;
    }
    const [start, end] = edge.split("|");
    const startNeighbors = neighbors.get(start) ?? [];
    const endNeighbors = neighbors.get(end) ?? [];
    startNeighbors.push(end);
    endNeighbors.push(start);
    neighbors.set(start, startNeighbors);
    neighbors.set(end, endNeighbors);
  }

  const used = new Set<string>();
  let best: string[] | null = null;
  for (const start of neighbors.keys()) {
    for (const neighbor of neighbors.get(start) ?? []) {
      const first = edgeKey(start, neighbor);
      if (used.has(first)) {
        continue;
      }
      const ring = [start];
      let previous = start;
      let current = neighbor;
      used.add(first);
      while (current !== start) {
        ring.push(current);
        const next = (neighbors.get(current) ?? []).find(
          (candidate) => candidate !== previous && !used.has(edgeKey(current, candidate)),
        );
        if (!next) {
          break;
        }
        used.add(edgeKey(current, next));
        previous = current;
        current = next;
      }
      if (!best || ring.length > best.length) {
        best = ring;
      }
    }
  }

  if (!best || best.length < 4) {
    return null;
  }
  const ring = best.map((key) => positions.get(key)).filter((coord): coord is GeoJSON.Position => coord != null);
  if (ring.length < 4) {
    return null;
  }
  const first = ring[0];
  const last = ring[ring.length - 1];
  if (first[0] !== last[0] || first[1] !== last[1]) {
    ring.push(first);
  }
  return ring;
}

export function coveragePolygon(wards: GeoJSON.FeatureCollection | null): GeoJSON.Polygon | null {
  const ring = wards ? outerRing(wards) : null;
  if (!ring) {
    return null;
  }
  const exterior = ringArea(ring) < 0 ? [...ring].reverse() : ring;
  return { type: "Polygon", coordinates: [exterior] };
}

export function coverageCollection(wards: GeoJSON.FeatureCollection | null): GeoJSON.FeatureCollection {
  const ring = wards ? outerRing(wards) : null;
  if (!ring) {
    return { type: "FeatureCollection", features: [] };
  }
  const hole = ringArea(ring) > 0 ? [...ring].reverse() : ring;
  const boundary = hole[0][0] === hole[hole.length - 1][0] ? hole : [...hole, hole[0]];
  return {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        properties: { kind: "mask" },
        geometry: { type: "Polygon", coordinates: [MASK_RING, boundary] },
      },
      {
        type: "Feature",
        properties: { kind: "boundary" },
        geometry: { type: "LineString", coordinates: boundary },
      },
    ],
  };
}
