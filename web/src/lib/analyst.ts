import type { WardProps } from "./lookup";
import type { Place } from "../places";

export type ModeRank = {
  wardNo: number;
  name: string;
  walk: number;
  drive: number;
  saved: number;
};

export type ModeRanks = {
  counted: number;
  walkFaster: ModeRank[];
  driveFaster: ModeRank[];
  walkFasterCount: number;
  driveFasterCount: number;
  closest: ModeRank[];
};

function byName(a: ModeRank, b: ModeRank): number {
  return a.name.localeCompare(b.name);
}

export function modeRanks(wards: Map<number, WardProps>, place: Place): ModeRanks {
  const rows: ModeRank[] = [];
  for (const ward of wards.values()) {
    const walk = Number(ward[`mean_minutes_${place.id}_walk`]);
    const drive = Number(ward[`mean_minutes_${place.id}_drive`]);
    if (!Number.isFinite(walk) || !Number.isFinite(drive)) {
      continue;
    }
    rows.push({
      wardNo: Number(ward.ward_no),
      name: String(ward.ward_name),
      walk,
      drive,
      saved: walk - drive,
    });
  }

  const walkWins = rows
    .filter((row) => Math.round(row.walk) < Math.round(row.drive))
    .sort((a, b) => b.saved - a.saved || byName(a, b));
  const driveWins = rows
    .filter((row) => Math.round(row.drive) < Math.round(row.walk))
    .sort((a, b) => b.saved - a.saved || byName(a, b));
  const closest = [...rows].sort((a, b) => a.saved - b.saved || byName(a, b));

  return {
    counted: rows.length,
    walkFaster: walkWins.slice(0, 5),
    driveFaster: driveWins.slice(0, 5),
    walkFasterCount: walkWins.length,
    driveFasterCount: driveWins.length,
    closest: closest.slice(0, 5),
  };
}
