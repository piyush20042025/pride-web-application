// Apache ECharts (open source, Apache 2.0). Only the parts the MIS uses are loaded.
import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, LineChart } from "echarts/charts";
import { DatasetComponent, GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([BarChart, LineChart, DatasetComponent, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

// The MIS palette (styles.css --c1…--c6), then two extras for a 7th and 8th series.
export const COLORS = ["#0f766e", "#2f7fd1", "#e07b39", "#8a5cd1", "#3fa68a", "#c2506a", "#d9a218", "#6b7c8c"];
const INK2 = "#4a5a6a";
const LINE = "#e2e8ef";

/** Shared look: axis labels, grid lines, tooltip and legend in the MIS style. */
export function base(extra = {}) {
  return {
    color: COLORS,
    textStyle: { fontFamily: "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif", color: INK2 },
    grid: { left: 8, right: 16, top: 36, bottom: 8, containLabel: true },
    tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
    legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 12, itemHeight: 8, textStyle: { color: INK2 } },
    xAxis: { type: "category", axisLine: { lineStyle: { color: LINE } }, axisTick: { show: false }, axisLabel: { color: INK2 } },
    yAxis: { type: "value", splitLine: { lineStyle: { color: LINE } }, axisLabel: { color: INK2 } },
    ...extra,
  };
}

/** One ECharts chart. `option` is a normal ECharts option; it is redrawn when it changes. */
export function Chart({ option, height = 280, label }) {
  const el = useRef(null);
  const chart = useRef(null);
  useEffect(() => {
    chart.current = echarts.init(el.current, null, { renderer: "canvas" });
    const ro = new ResizeObserver(() => chart.current?.resize());
    ro.observe(el.current);
    return () => { ro.disconnect(); chart.current?.dispose(); chart.current = null; };
  }, []);
  useEffect(() => {
    if (chart.current && option) chart.current.setOption(option, { notMerge: true });
  }, [option]);
  return <div ref={el} role="img" aria-label={label} style={{ width: "100%", height }} />;
}
