import { useEffect, useRef, useState } from "react";
import { networkFigure, plotConfig, type NetworkFile } from "../lib/charts";

export function NetworkPanel() {
  const [open, setOpen] = useState(false);
  const [file, setFile] = useState<NetworkFile | null>(null);
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open || file) {
      return;
    }
    let cancelled = false;
    fetch("/data/network.json")
      .then((response) => response.json())
      .then((data: NetworkFile) => {
        if (!cancelled) {
          setFile(data);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setFile(null);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, file]);

  useEffect(() => {
    const node = chartRef.current;
    if (!open || !file || !node) {
      return;
    }
    let cancelled = false;
    const figure = networkFigure(file);
    import("plotly.js-basic-dist-min").then((Plotly) => {
      if (cancelled || !chartRef.current) {
        return;
      }
      Plotly.newPlot(chartRef.current, figure.data as never, figure.layout as never, plotConfig);
    });
    return () => {
      cancelled = true;
      if (node && (node as HTMLDivElement & { data?: unknown }).data) {
        import("plotly.js-basic-dist-min").then((Plotly) => {
          Plotly.purge(node);
        });
      }
    };
  }, [open, file]);

  return (
    <section className="finding network">
      <button type="button" className="gaps-toggle" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        <span>Each ward points at the ward that holds its nearest hospital</span>
        <span className="gaps-chevron" aria-hidden>
          {open ? "▾" : "▸"}
        </span>
      </button>
      {open ? (
        <>
          <div className="chart" ref={chartRef} />
          {file ? (
            <>
              <p className="finding-reading">
                {file.inside} wards keep their nearest hospital inside the ward. The lines are the other wards,
                drawn to the ward that holds the hospital their residents are closest to. Dot size is population.
                Orange means the hospital count is kinder than the walk.
              </p>
              <p className="finding-limit">
                Links use the nearest hospital stored for each population cell. Free-flow walk times only.
              </p>
            </>
          ) : (
            <p className="findings-loading">Loading network…</p>
          )}
        </>
      ) : null}
    </section>
  );
}
