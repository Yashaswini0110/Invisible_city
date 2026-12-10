import type { Config, Data, Layout } from "plotly.js";

const PAPER = "#0c0c0c";
const INK = "#f2f2f2";
const GRID = "#2a2e38";

export const plotConfig: Partial<Config> = {
  displayModeBar: false,
  responsive: true,
};

export function darkLayout(partial: Partial<Layout> = {}): Partial<Layout> {
  return {
    paper_bgcolor: PAPER,
    plot_bgcolor: PAPER,
    font: { color: INK, family: "Segoe UI, sans-serif", size: 12 },
    margin: { l: 48, r: 16, t: 40, b: 48 },
    ...partial,
  };
}

export type InsightsFile = {
  access: { place: string; share: number }[];
  gaps: {
    ward: string;
    minutes: number;
    pop: number;
    n_hospital: number;
    gap: number;
    distance_deg: number | null;
  }[];
  gapMeta: {
    citySpan: number;
    topSpan: number;
    cityHospitalMedian: number;
    topHospitalMedian: number | null;
    topMinutesMedian: number | null;
  };
  core: { ring: string; place: string; minutes: number }[];
  modeGap: { place: string; share: number }[];
  far: { ward: string; far_count: number; pop: number }[];
  farSeveral: number;
};

export type NetworkFile = {
  inside: number;
  gapLimit: number;
  wards: { id: number; name: string; lon: number; lat: number; pop: number; gap: number | null }[];
  links: [number, number][];
};

export function accessFigure(data: InsightsFile["access"]): { data: Data[]; layout: Partial<Layout> } {
  return {
    data: [
      {
        type: "bar",
        x: data.map((row) => row.place),
        y: data.map((row) => row.share),
        marker: { color: "#FDE725" },
        hovertemplate: "%{x}: %{y:.0%}<extra></extra>",
      },
    ],
    layout: darkLayout({
      title: { text: "More than 15 minutes on foot", font: { size: 14 } },
      yaxis: { tickformat: ".0%", title: { text: "Share of sampled people" }, gridcolor: GRID, zeroline: false },
      xaxis: { title: { text: "" } },
      height: 320,
    }),
  };
}

export function gapsFigure(data: InsightsFile["gaps"]): { data: Data[]; layout: Partial<Layout> } {
  const ordered = [...data].sort((a, b) => a.minutes - b.minutes);
  return {
    data: [
      {
        type: "bar",
        orientation: "h",
        x: ordered.map((row) => row.minutes),
        y: ordered.map((row) => row.ward),
        marker: { color: "#E69F00" },
        customdata: ordered.map((row) => [row.pop, row.n_hospital, row.gap]),
        hovertemplate: "%{y}<br>%{x:.0f} min<br>%{customdata[1]} hospitals<br>gap %{customdata[2]:.0f}<extra></extra>",
      },
    ],
    layout: darkLayout({
      title: { text: "Widest hospital-walk gaps", font: { size: 14 } },
      xaxis: { title: { text: "Walk to a hospital (minutes)" }, gridcolor: GRID, zeroline: false },
      yaxis: { title: { text: "" }, automargin: true },
      height: 380,
      margin: { l: 140, r: 16, t: 40, b: 48 },
    }),
  };
}

const RING_ORDER = ["Core", "Inner", "Outer", "Edge"];
const PLACE_COLORS = ["#FDE725", "#E69F00", "#56B4E9", "#CC79A7", "#009E73"];

export function coreFigure(data: InsightsFile["core"]): { data: Data[]; layout: Partial<Layout> } {
  const places = [...new Set(data.map((row) => row.place))];
  const traces: Data[] = places.map((place, index) => {
    const rows = RING_ORDER.map((ring) => data.find((row) => row.ring === ring && row.place === place));
    return {
      type: "bar",
      name: place,
      x: RING_ORDER,
      y: rows.map((row) => row?.minutes ?? null),
      marker: { color: PLACE_COLORS[index % PLACE_COLORS.length] },
      hovertemplate: "%{x} · %{fullData.name}: %{y:.0f} min<extra></extra>",
    };
  });
  return {
    data: traces,
    layout: darkLayout({
      title: { text: "Walk time from the centre outward", font: { size: 14 } },
      barmode: "group",
      yaxis: { title: { text: "Walk (minutes)" }, gridcolor: GRID, zeroline: false },
      xaxis: { title: { text: "" }, categoryorder: "array", categoryarray: RING_ORDER },
      legend: { orientation: "h", y: -0.2 },
      height: 360,
      margin: { l: 48, r: 16, t: 40, b: 72 },
    }),
  };
}

export function modeGapFigure(data: InsightsFile["modeGap"]): { data: Data[]; layout: Partial<Layout> } {
  return {
    data: [
      {
        type: "bar",
        x: data.map((row) => row.place),
        y: data.map((row) => row.share),
        marker: { color: "#56B4E9" },
        hovertemplate: "%{x}: %{y:.0%}<extra></extra>",
      },
    ],
    layout: darkLayout({
      title: { text: "Inside 15 minutes by car, beyond 15 on foot", font: { size: 14 } },
      yaxis: { tickformat: ".0%", title: { text: "Share of sampled people" }, gridcolor: GRID, zeroline: false },
      xaxis: { title: { text: "" } },
      height: 320,
    }),
  };
}

export function farFigure(data: InsightsFile["far"]): { data: Data[]; layout: Partial<Layout> } {
  const ordered = [...data].sort((a, b) => a.far_count - b.far_count);
  return {
    data: [
      {
        type: "bar",
        orientation: "h",
        x: ordered.map((row) => row.far_count),
        y: ordered.map((row) => row.ward),
        marker: { color: "#fc8d59" },
        customdata: ordered.map((row) => [row.pop]),
        hovertemplate: "%{y}<br>%{x} walks beyond 15 min<br>%{customdata[0]:.0f} people<extra></extra>",
      },
    ],
    layout: darkLayout({
      title: { text: "Wards with the most walks beyond 15 minutes", font: { size: 14 } },
      xaxis: { title: { text: "Walks beyond 15 minutes" }, gridcolor: GRID, dtick: 1, zeroline: false },
      yaxis: { title: { text: "" }, automargin: true },
      height: 380,
      margin: { l: 140, r: 16, t: 40, b: 48 },
    }),
  };
}

export function networkFigure(file: NetworkFile): { data: Data[]; layout: Partial<Layout> } {
  const byId = new Map(file.wards.map((ward) => [ward.id, ward]));
  const lineX: (number | null)[] = [];
  const lineY: (number | null)[] = [];
  for (const [origin, dest] of file.links) {
    const a = byId.get(origin);
    const b = byId.get(dest);
    if (!a || !b) {
      continue;
    }
    lineX.push(a.lon, b.lon, null);
    lineY.push(a.lat, b.lat, null);
  }
  const gaps = file.wards.map((ward) => ward.gap ?? 0);
  const sizes = file.wards.map((ward) => Math.max(4, Math.sqrt(Math.max(ward.pop, 0) / 80)));
  return {
    data: [
      {
        type: "scatter",
        mode: "lines",
        x: lineX,
        y: lineY,
        line: { width: 0.7, color: "#5c6570" },
        hoverinfo: "skip",
        showlegend: false,
      },
      {
        type: "scatter",
        mode: "markers",
        x: file.wards.map((ward) => ward.lon),
        y: file.wards.map((ward) => ward.lat),
        text: file.wards.map((ward) => ward.name),
        marker: {
          size: sizes,
          color: gaps,
          colorscale: [
            [0, "#0072B2"],
            [0.5, "#d0d0d0"],
            [1, "#E69F00"],
          ],
          cmin: -file.gapLimit,
          cmax: file.gapLimit,
          line: { width: 0 },
          colorbar: { title: { text: "Gap", font: { color: INK } }, tickfont: { color: INK } },
        },
        hovertemplate: "%{text}<extra></extra>",
        showlegend: false,
      },
    ],
    layout: darkLayout({
      title: { text: "Each ward points at the ward that holds its nearest hospital", font: { size: 14 } },
      xaxis: { visible: false },
      yaxis: { visible: false, scaleanchor: "x" },
      height: 520,
      margin: { l: 8, r: 8, t: 40, b: 8 },
    }),
  };
}

export function accessReading(data: InsightsFile["access"]): string {
  const named = data.map((row) => `${row.place.toLowerCase()} ${Math.round(row.share * 100)}%`);
  return `Share of the sampled population more than 15 minutes' walk from the nearest place: ${named.join(", ")}.`;
}

export function gapsReading(meta: InsightsFile["gapMeta"]): string {
  const where =
    meta.citySpan > 0 && meta.topSpan > 0.5 * meta.citySpan
      ? "These ten wards do not cluster in one part of the city."
      : "These ten wards sit in a similar band of distance from the population centre.";
  const topCount = meta.topHospitalMedian == null ? "—" : String(Math.round(meta.topHospitalMedian));
  const topMinutes = meta.topMinutesMedian == null ? "—" : String(Math.round(meta.topMinutesMedian));
  return `${where} Their median hospital count is ${topCount}, against ${Math.round(meta.cityHospitalMedian)} for all wards, and their median walk is ${topMinutes} minutes.`;
}

export function coreReading(data: InsightsFile["core"]): string {
  const places = [...new Set(data.map((row) => row.place))];
  const breaks: string[] = [];
  for (const place of places) {
    const ordered = data.filter((row) => row.place === place);
    const edge = ordered.find((row) => row.ring === "Edge");
    const worst = ordered.reduce((best, row) => (row.minutes > best.minutes ? row : best), ordered[0]);
    if (edge && worst && edge.minutes < worst.minutes) {
      breaks.push(`${place.toLowerCase()} is longest in the ${worst.ring.toLowerCase()} ring, not at the edge`);
    }
  }
  if (breaks.length) {
    return `The edge is not the slow walk for every place. ${breaks.join("; ")}.`;
  }
  return "For every place on the switch, the edge ring has the longest walk.";
}

export function modeGapReading(data: InsightsFile["modeGap"]): string {
  const hospital = data.find((row) => row.place === "Hospitals");
  const share = hospital ? Math.round(hospital.share * 100) : null;
  return `A 15-minute drive covers much more ground than a 15-minute walk. For hospitals, ${share == null ? "—" : `${share}%`} of sampled people are inside 15 minutes by car and beyond 15 minutes on foot.`;
}

export function farReading(several: number): string {
  return `${several} wards have three or more of these walks beyond 15 minutes. That count says how many things are far. The gap says where the facility count is kinder than the walk.`;
}
