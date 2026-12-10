declare module "plotly.js-basic-dist-min" {
  import type { Config, Data, Layout, PlotlyHTMLElement } from "plotly.js";

  export function newPlot(
    root: HTMLElement,
    data: Data[],
    layout?: Partial<Layout>,
    config?: Partial<Config>,
  ): Promise<PlotlyHTMLElement>;

  export function purge(root: HTMLElement): void;
}
