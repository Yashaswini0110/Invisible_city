import { useEffect, useRef, useState } from "react";
import {
  accessFigure,
  accessReading,
  coreFigure,
  coreReading,
  farFigure,
  farReading,
  gapsFigure,
  gapsReading,
  modeGapFigure,
  modeGapReading,
  plotConfig,
  type InsightsFile,
} from "../lib/charts";
import type { WardProps } from "../lib/lookup";
import type { Place } from "../places";
import { Analyst } from "./Analyst";
import { NetworkPanel } from "./NetworkPanel";

type Block = {
  id: string;
  reading: string;
  limit: string;
  figure: { data: unknown[]; layout: Record<string, unknown> };
};

function Chart({ figure }: { figure: Block["figure"] }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) {
      return;
    }
    let cancelled = false;
    import("plotly.js-basic-dist-min").then((Plotly) => {
      if (cancelled || !ref.current) {
        return;
      }
      Plotly.newPlot(ref.current, figure.data as never, figure.layout as never, plotConfig);
    });
    return () => {
      cancelled = true;
      if (node && (node as HTMLDivElement & { data?: unknown }).data) {
        import("plotly.js-basic-dist-min").then((Plotly) => {
          Plotly.purge(node);
        });
      }
    };
  }, [figure]);

  return <div className="chart" ref={ref} />;
}

type Props = {
  wards: Map<number, WardProps>;
  place: Place;
  onPick: (wardNo: number) => void;
};

export function Findings({ wards, place, onPick }: Props) {
  const [insights, setInsights] = useState<InsightsFile | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetch("/data/insights.json")
      .then((response) => response.json())
      .then((data: InsightsFile) => {
        if (!cancelled) {
          setInsights(data);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setInsights(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const blocks: Block[] = insights
    ? [
    {
      id: "access",
      reading: accessReading(insights.access),
      limit:
        "This uses the 500 m WorldPop sample, so everyone in a cell shares one walk, and OpenStreetMap can miss a place that is actually there.",
      figure: accessFigure(insights.access) as Block["figure"],
    },
    {
      id: "gaps",
      reading: gapsReading(insights.gapMeta),
      limit:
        "A Hidden Gap is a rank gap, so a ward can appear here with hospitals inside it when the people still face a long walk. Wards in the bottom 5% by population are left off the list.",
      figure: gapsFigure(insights.gaps) as Block["figure"],
    },
    {
      id: "core",
      reading: coreReading(insights.core),
      limit:
        "The rings are quartiles of distance from the population-weighted centre of the cells, not an official core. The times are free-flow, with no traffic.",
      figure: coreFigure(insights.core) as Block["figure"],
    },
    {
      id: "mode",
      reading: modeGapReading(insights.modeGap),
      limit: "Drive time is free-flow speed from OpenStreetMap, with no traffic and no wait.",
      figure: modeGapFigure(insights.modeGap) as Block["figure"],
    },
    {
      id: "far",
      reading: farReading(insights.farSeveral),
      limit:
        "A ward mean can hide a short walk in one corner and a long walk in another. These bars use the ward mean.",
      figure: farFigure(insights.far) as Block["figure"],
    },
  ]
    : [];

  return (
    <div className="findings">
      <div className="findings-inner">
        <Analyst wards={wards} place={place} onPick={onPick} />
        {insights ? (
          blocks.map((block) => (
            <section key={block.id} className="finding">
              <Chart figure={block.figure} />
              <p className="finding-reading">{block.reading}</p>
              <p className="finding-limit">{block.limit}</p>
            </section>
          ))
        ) : (
          <p className="finding-limit">Loading the charts…</p>
        )}
        <NetworkPanel />
      </div>
    </div>
  );
}
