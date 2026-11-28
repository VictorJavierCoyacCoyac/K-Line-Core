import { useEffect, useRef } from "react";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import * as echarts from "echarts/core";
import { BarChart, LineChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";

echarts.use([LineChart, BarChart, GridComponent, TooltipComponent, LegendComponent, DataZoomComponent, MarkLineComponent, MarkAreaComponent, CanvasRenderer]);

export const COLORES = {
  hielo: "#dceaf3",
  tenue: "#87a0b0",
  linea: "#233b4b",
  dato: "#7fd3ff",
  lila: "#b3a6ff",
  acero: "#9fb3c2",
  menta: "#8fe3c4",
  aviso: "#ffb020",
  critico: "#ff4d3d",
};

export interface SerieVivo {
  etiqueta: string;
  color: string;
  eje?: "y" | "y2";
  valores: (number | null)[];
  ancho?: number;
}

function minutos(s: number) {
  const m = Math.floor(s / 60);
  return `${m}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
}

/** Gráfica en vivo con uPlot (ligera para actualizar varias veces por segundo). */
export function GraficaVivo({ t, series, alto = 220, umbrales = [], unidadY = "", unidadY2 = "", version }: {
  t: number[]; series: SerieVivo[]; alto?: number; umbrales?: { valor: number; color: string }[];
  unidadY?: string; unidadY2?: string; version: number;
}) {
  const caja = useRef<HTMLDivElement>(null);
  const grafica = useRef<uPlot | null>(null);
  const umbralesRef = useRef(umbrales);
  umbralesRef.current = umbrales;
  const firma = series.map((s) => s.etiqueta).join("|");

  useEffect(() => {
    if (!caja.current) return;
    const conY2 = series.some((s) => s.eje === "y2");
    const ejeBase = { stroke: COLORES.tenue, grid: { stroke: COLORES.linea, width: 1 }, ticks: { stroke: COLORES.linea, width: 1 } };
    const opts: uPlot.Options = {
      width: caja.current.clientWidth,
      height: alto,
      legend: { show: true, live: false },
      cursor: { drag: { x: false, y: false } },
      scales: { x: { time: false }, y2: { auto: true } },
      axes: [
        { ...ejeBase, values: (_u, vals) => vals.map((v) => minutos(v)) },
        { ...ejeBase, label: unidadY, labelSize: 18, size: 48 },
        ...(conY2 ? [{ ...ejeBase, scale: "y2", side: 1, grid: { show: false }, label: unidadY2, labelSize: 18, size: 48 } as uPlot.Axis] : []),
      ],
      series: [
        {},
        ...series.map((s) => ({
          label: s.etiqueta, stroke: s.color, width: s.ancho ?? 2, scale: s.eje ?? "y", spanGaps: true, points: { show: false },
        })),
      ],
      hooks: {
        draw: [
          (u) => {
            const ctx = u.ctx;
            for (const um of umbralesRef.current) {
              const y = u.valToPos(um.valor, "y", true);
              if (y < u.bbox.top || y > u.bbox.top + u.bbox.height) continue;
              ctx.save();
              ctx.strokeStyle = um.color;
              ctx.setLineDash([6, 6]);
              ctx.lineWidth = 1.5;
              ctx.beginPath();
              ctx.moveTo(u.bbox.left, y);
              ctx.lineTo(u.bbox.left + u.bbox.width, y);
              ctx.stroke();
              ctx.restore();
            }
          },
        ],
      },
    };
    const datos = [t, ...series.map((s) => s.valores)] as uPlot.AlignedData;
    grafica.current = new uPlot(opts, datos, caja.current);
    const obs = new ResizeObserver(() => {
      if (caja.current && grafica.current) grafica.current.setSize({ width: caja.current.clientWidth, height: alto });
    });
    obs.observe(caja.current);
    return () => {
      obs.disconnect();
      grafica.current?.destroy();
      grafica.current = null;
    };
    // la gráfica se recrea solo si cambian las series
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [firma, alto]);

  useEffect(() => {
    grafica.current?.setData([t, ...series.map((s) => s.valores)] as uPlot.AlignedData);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version]);

  return <div ref={caja} className="w-full" />;
}

/** Envoltura mínima de ECharts para gráficas de análisis (trayectos, comparación, tendencias). */
export function GraficaE({ opcion, alto = 360 }: { opcion: echarts.EChartsCoreOption; alto?: number }) {
  const caja = useRef<HTMLDivElement>(null);
  const inst = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!caja.current) return;
    inst.current = echarts.init(caja.current, undefined, { renderer: "canvas" });
    const obs = new ResizeObserver(() => inst.current?.resize());
    obs.observe(caja.current);
    return () => {
      obs.disconnect();
      inst.current?.dispose();
    };
  }, []);

  useEffect(() => {
    inst.current?.setOption(opcion, true);
  }, [opcion]);

  return <div ref={caja} style={{ height: alto }} className="w-full" />;
}

export const BASE_ECHARTS = {
  backgroundColor: "transparent",
  textStyle: { fontFamily: "Barlow, system-ui, sans-serif", color: COLORES.tenue },
  tooltip: {
    trigger: "axis",
    backgroundColor: "#182d3c",
    borderColor: COLORES.linea,
    textStyle: { color: COLORES.hielo },
  },
  legend: { textStyle: { color: COLORES.tenue }, top: 0, right: 0, icon: "roundRect", itemWidth: 14, itemHeight: 6 },
};

export function ejeE(extra: Record<string, unknown> = {}) {
  return {
    axisLine: { lineStyle: { color: COLORES.linea } },
    axisLabel: { color: COLORES.tenue },
    splitLine: { lineStyle: { color: COLORES.linea } },
    nameTextStyle: { color: COLORES.tenue },
    ...extra,
  };
}

export { minutos };
