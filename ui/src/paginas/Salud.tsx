import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { useAlmacen } from "../almacen";
import { BASE_ECHARTS, COLORES, GraficaE, ejeE } from "../componentes/Graficas";
import { Panel, Vacio } from "../componentes/ui";

interface PuntoSalud {
  id: number; inicio: string; nombre: string; modo: string;
  ect_max: number | null; min_sobre_aviso: number | null; trim_b1: number | null; trim_b2: number | null;
  volt_marcha: number | null; patinajes: number | null; km_l_est: number | null; distancia_km: number | null;
  caidas_bruscas: number | null; saltos_ect: number | null; ect_ventilador: number | null;
}

export function Salud() {
  const a = useAlmacen();
  const [datos, setDatos] = useState<PuntoSalud[] | null>(null);
  const [soloReales, setSoloReales] = useState(true);
  useEffect(() => { api<PuntoSalud[]>("/salud").then(setDatos); }, [a.ultimoTrayectoCerrado]);

  const lista = useMemo(() => (datos ?? []).filter((d) => !soloReales || d.modo === "real"), [datos, soloReales]);
  const etiquetas = lista.map((d) => `#${d.id}`);
  const base = (series: object[], ejeY: Record<string, unknown>, extra: object = {}) => ({
    ...BASE_ECHARTS, grid: { top: 44, left: 52, right: 44, bottom: 30 },
    xAxis: ejeE({ type: "category", data: etiquetas, splitLine: { show: false } }), yAxis: ejeE(ejeY), series, ...extra,
  });
  const linea = (nombre: string, clave: keyof PuntoSalud, color: string) => ({
    name: nombre, type: "line", data: lista.map((d) => d[clave]), color, symbolSize: 6, connectNulls: true,
  });

  const temp = useMemo(() => base([
    linea("Temperatura máxima", "ect_max", COLORES.dato),
    { name: "Minutos arriba del aviso", type: "bar", yAxisIndex: 1, data: lista.map((d) => d.min_sobre_aviso), color: "rgba(255,176,32,0.55)", barMaxWidth: 18 },
  ], { type: "value", name: "°C", min: 60 }, {
    yAxis: [ejeE({ type: "value", name: "°C", min: 60 }), ejeE({ type: "value", name: "min", position: "right", splitLine: { show: false } })],
    legend: { ...BASE_ECHARTS.legend, right: undefined, left: 52 },
  }), [lista]); // eslint-disable-line react-hooks/exhaustive-deps
  const mezcla = useMemo(() => base([linea("Banco 1", "trim_b1", COLORES.dato), linea("Banco 2", "trim_b2", COLORES.lila)],
    { type: "value", name: "%" }, { legend: { ...BASE_ECHARTS.legend, right: undefined, left: 52 } }), [lista]); // eslint-disable-line react-hooks/exhaustive-deps
  const volt = useMemo(() => base([linea("Voltaje en marcha", "volt_marcha", COLORES.menta)],
    { type: "value", name: "V", min: 12, max: 15 }), [lista]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-[30px] font-semibold leading-tight">Salud del auto</h1>
          <p className="max-w-[72ch] text-tenue">
            Cada punto es un trayecto. Lo que importa es la tendencia: una temperatura máxima que sube semana a semana o una mezcla
            que se aleja de cero avisan antes de que algo falle.
          </p>
        </div>
        <label className="flex items-center gap-2 text-[14px] text-tenue">
          <input type="checkbox" checked={soloReales} onChange={(e) => setSoloReales(e.target.checked)} className="h-4 w-4 accent-[#7fd3ff]" />
          Solo trayectos reales
        </label>
      </div>
      {datos === null ? <p className="text-tenue">Cargando…</p> : lista.length < 2 ? (
        <Vacio titulo="Hacen falta al menos dos trayectos">
          {soloReales ? "Todavía no hay suficientes trayectos con el adaptador. Desmarca la casilla para ver los del simulador." : "Graba un par de trayectos para ver la tendencia."}
        </Vacio>
      ) : (
        <>
          <Panel titulo="Temperatura"><GraficaE opcion={temp} alto={300} /></Panel>
          <div className="grid gap-5 xl:grid-cols-2">
            <Panel titulo="Corrección de mezcla por banco"><GraficaE opcion={mezcla} alto={260} /></Panel>
            <Panel titulo="Carga del alternador"><GraficaE opcion={volt} alto={260} /></Panel>
          </div>
        </>
      )}
    </div>
  );
}
