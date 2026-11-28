import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, Download, GitCompare, Pencil, Play, RefreshCw, Square, Trash2 } from "lucide-react";
import { api } from "../api";
import { unidades, useAlmacen } from "../almacen";
import { ir } from "../App";
import { BASE_ECHARTS, COLORES, GraficaE, ejeE } from "../componentes/Graficas";
import { Boton, Campo, Insignia, Panel, Vacio, claseEntrada, fmtDuracion, fmtFecha, fmtNum } from "../componentes/ui";
import type { Hallazgo, Trayecto, TrayectoDetalle } from "../tipos";

const NOMBRE_EVENTO: Record<string, string> = {
  ventilador_on: "Ventilador ON", ventilador_off: "Ventilador OFF", ac_on: "A/C ON", ac_off: "A/C OFF",
  humo: "Humo", burbujas: "Burbujas", manguera_dura: "Manguera dura", aguja_alta: "Aguja alta", nota: "Nota",
  codigos_borrados: "Códigos borrados",
};

export function Hallazgos({ lista }: { lista: Hallazgo[] }) {
  if (!lista.length) return <p className="text-tenue">Nada fuera de lo normal en este trayecto.</p>;
  return (
    <ul className="flex flex-col gap-3">
      {lista.map((h, i) => (
        <li key={i} className="flex flex-col gap-1 border-l-2 pl-3" style={{ borderColor: h.nivel === "critico" ? COLORES.critico : h.nivel === "aviso" ? COLORES.aviso : "#3bd68a" }}>
          <div className="flex flex-wrap items-center gap-2">
            <Insignia nivel={h.nivel} />
            <strong className="font-medium">{h.titulo}</strong>
          </div>
          <p className="max-w-[80ch] text-[14px] text-tenue">{h.detalle}</p>
        </li>
      ))}
    </ul>
  );
}

function Lista() {
  const a = useAlmacen();
  const u = unidades(a.ajustes);
  const [lista, setLista] = useState<Trayecto[] | null>(null);
  const [sel, setSel] = useState<number[]>([]);

  useEffect(() => {
    api<Trayecto[]>("/trayectos").then(setLista);
  }, [a.ultimoTrayectoCerrado, a.estado.trayecto_id]);

  const alternar = (id: number) => setSel((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id].slice(-2)));
  const grabando = a.estado.trayecto_id;

  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-[30px] font-semibold leading-tight">Trayectos</h1>
          <p className="max-w-[70ch] text-tenue">Se graban solos: empiezan cuando arranca el motor (con el voltaje del arranque) y terminan cuando lo apagas.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {a.estado.conectado && (grabando
            ? <Boton onClick={() => api("/trayecto/terminar", "POST")}><Square size={15} /> Terminar trayecto</Boton>
            : <Boton onClick={() => api("/trayecto/iniciar", "POST")}><Play size={15} /> Iniciar trayecto</Boton>)}
          <Boton variante="primario" disabled={sel.length !== 2} onClick={() => ir(`trayectos/comparar/${sel[0]}/${sel[1]}`)}>
            <GitCompare size={16} /> Comparar {sel.length}/2
          </Boton>
        </div>
      </div>
      {lista === null ? <p className="text-tenue">Cargando…</p> : lista.length === 0 ? (
        <Vacio titulo="Sin trayectos todavía">Conecta el adaptador y arranca el motor; el primer trayecto aparecerá aquí cuando lo apagues.</Vacio>
      ) : (
        <div className="overflow-x-auto rounded-[10px] border border-linea">
          <table className="w-full min-w-[760px] text-left text-[14px]">
            <thead className="bg-tablero text-tenue">
              <tr>
                <th className="w-10 px-3 py-2.5"><span className="sr-only">Comparar</span></th>
                <th className="px-3 py-2.5 font-normal">Trayecto</th>
                <th className="px-3 py-2.5 font-normal">Inicio</th>
                <th className="px-3 py-2.5 text-right font-normal">Duración</th>
                <th className="px-3 py-2.5 text-right font-normal">Distancia</th>
                <th className="px-3 py-2.5 text-right font-normal">Temp. máx.</th>
                <th className="px-3 py-2.5 font-normal">Hallazgos</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-linea">
              {lista.map((t) => {
                const crit = t.hallazgos.filter((h) => h.nivel === "critico").length;
                const avis = t.hallazgos.filter((h) => h.nivel === "aviso").length;
                const ectMax = t.resumen.ect_max;
                return (
                  <tr key={t.id} className="cursor-pointer hover:bg-tablero/70" onClick={() => ir(`trayectos/${t.id}`)}>
                    <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                      <input type="checkbox" aria-label={`Seleccionar trayecto ${t.id} para comparar`} checked={sel.includes(t.id)} onChange={() => alternar(t.id)} className="h-4 w-4 accent-[#7fd3ff]" />
                    </td>
                    <td className="px-3 py-2.5">
                      <span className="font-medium">{t.nombre || `Trayecto #${t.id}`}</span>
                      {t.id === grabando && <span className="ml-2 text-[13px] text-critico">grabando</span>}
                      {t.modo !== "real" && <span className="ml-2 text-[13px] text-tenue">{t.modo === "sim" ? "simulado" : "reproducido"}</span>}
                      {t.etiquetas.length > 0 && <span className="ml-2 text-[13px] text-dato">{t.etiquetas.join(", ")}</span>}
                    </td>
                    <td className="px-3 py-2.5 text-tenue">{fmtFecha(t.inicio)}</td>
                    <td className="num px-3 py-2.5 text-right text-[16px]">{t.fin ? fmtDuracion(t.duracion_s) : "—"}</td>
                    <td className="num px-3 py-2.5 text-right text-[16px]">{fmtNum(u.dist(t.distancia_km), 1)} {u.distUnidad}</td>
                    <td className={`num px-3 py-2.5 text-right text-[16px] ${ectMax != null && ectMax >= (a.ajustes?.critico_c ?? 106) ? "text-critico" : ectMax != null && ectMax >= (a.ajustes?.aviso_c ?? 100) ? "text-aviso" : ""}`}>
                      {ectMax != null ? `${ectMax} °C` : "—"}
                    </td>
                    <td className="px-3 py-2.5">
                      {crit > 0 && <span className="mr-3 text-critico">{crit} crítico{crit > 1 ? "s" : ""}</span>}
                      {avis > 0 && <span className="text-aviso">{avis} aviso{avis > 1 ? "s" : ""}</span>}
                      {!crit && !avis && <span className="text-tenue">{t.fin ? "Sin problemas" : "En curso"}</span>}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function opcionTrayecto(d: TrayectoDetalle, avisoC: number, criticoC: number, velConv: (x: number | null) => number | null, velUnidad: string) {
  const t = d.tabla.t as number[];
  const par = (clave: string, conv?: (x: number | null) => number | null) =>
    t.map((ti, i) => [ti / 60, conv ? conv(d.tabla[clave]?.[i] ?? null) : d.tabla[clave]?.[i] ?? null]).filter((p) => p[1] !== null);
  const marcas = d.eventos.filter((e) => e.t != null).map((e) => ({
    xAxis: (e.t as number) / 60, label: { formatter: NOMBRE_EVENTO[e.tipo] ?? e.tipo, color: COLORES.hielo, fontSize: 11 },
    lineStyle: { color: COLORES.lila, type: "solid" as const, width: 1 },
  }));
  const grids = [
    { top: 44, height: "32%", left: 56, right: 56 },
    { top: "50%", height: "20%", left: 56, right: 56 },
    { top: "78%", height: "14%", left: 56, right: 56 },
  ];
  const xAxis = grids.map((_, i) => ejeE({ type: "value", gridIndex: i, min: 0, max: t.length ? t[t.length - 1] / 60 : 1,
    axisLabel: { color: COLORES.tenue, show: i === 2, formatter: (v: number) => `${Math.floor(v)}m` }, splitLine: { show: false } }));
  return {
    ...BASE_ECHARTS,
    grid: grids,
    axisPointer: { link: [{ xAxisIndex: "all" }] },
    tooltip: { ...BASE_ECHARTS.tooltip, valueFormatter: (v: number) => (typeof v === "number" ? v.toFixed(1) : v) },
    dataZoom: [{ type: "inside", xAxisIndex: [0, 1, 2] }, { type: "slider", xAxisIndex: [0, 1, 2], bottom: 4, height: 18,
      borderColor: COLORES.linea, fillerColor: "rgba(127,211,255,0.12)", textStyle: { color: COLORES.tenue } }],
    xAxis,
    yAxis: [
      ejeE({ type: "value", gridIndex: 0, name: "°C", min: (v: { min: number }) => Math.floor(Math.min(v.min, 60) / 10) * 10 }),
      ejeE({ type: "value", gridIndex: 0, name: velUnidad, position: "right", splitLine: { show: false } }),
      ejeE({ type: "value", gridIndex: 1, name: "rpm" }),
      ejeE({ type: "value", gridIndex: 2, name: "V", min: 9, max: 15.5 }),
    ],
    legend: { ...BASE_ECHARTS.legend, right: undefined, left: 56, data: ["Refrigerante", "Velocidad", "RPM", "Voltaje"] },
    series: [
      { name: "Refrigerante", type: "line", xAxisIndex: 0, yAxisIndex: 0, data: par("ect"), showSymbol: false, lineStyle: { width: 2.2 }, color: COLORES.dato,
        markLine: { symbol: "none", silent: true, data: [
          { yAxis: avisoC, lineStyle: { color: COLORES.aviso, type: "dashed" }, label: { show: false } },
          { yAxis: criticoC, lineStyle: { color: COLORES.critico, type: "dashed" }, label: { show: false } },
          ...marcas] } },
      { name: "Velocidad", type: "line", xAxisIndex: 0, yAxisIndex: 1, data: par("vel", velConv), showSymbol: false, lineStyle: { width: 1.2 }, color: COLORES.acero },
      { name: "RPM", type: "line", xAxisIndex: 1, yAxisIndex: 2, data: par("rpm"), showSymbol: false, lineStyle: { width: 1.2 }, color: COLORES.lila },
      { name: "Voltaje", type: "line", xAxisIndex: 2, yAxisIndex: 3, data: par("volt"), showSymbol: false, lineStyle: { width: 1.2 }, color: COLORES.menta },
    ],
  };
}

function Detalle({ id }: { id: number }) {
  const a = useAlmacen();
  const u = unidades(a.ajustes);
  const [d, setD] = useState<TrayectoDetalle | null>(null);
  const [editando, setEditando] = useState(false);
  const [nombre, setNombre] = useState("");
  const [etiquetas, setEtiquetas] = useState("");
  const [error, setError] = useState("");

  const cargar = () => api<TrayectoDetalle>(`/trayectos/${id}`).then((x) => {
    setD(x); setNombre(x.nombre); setEtiquetas(x.etiquetas.join(", "));
  }).catch((e) => setError(e.message));
  useEffect(() => { cargar(); }, [id, a.ultimoTrayectoCerrado]); // eslint-disable-line react-hooks/exhaustive-deps

  const opcion = useMemo(() => d && opcionTrayecto(d, a.ajustes?.aviso_c ?? 100, a.ajustes?.critico_c ?? 106, u.vel, u.velUnidad),
    [d, a.ajustes, u.mi]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <p className="text-critico">{error}</p>;
  if (!d || !opcion) return <p className="text-tenue">Cargando…</p>;
  const r = d.resumen;
  const datos: [string, string][] = [
    ["Duración", fmtDuracion(d.duracion_s || r.duracion_s)],
    ["Distancia", `${fmtNum(u.dist(d.distancia_km), 1)} ${u.distUnidad}`],
    ["Temperatura máxima", r.ect_max != null ? `${r.ect_max} °C` : "—"],
    ["Minutos arriba del aviso", fmtNum(r.min_sobre_aviso, 1)],
    ["Ventilador entró a", r.ect_ventilador != null ? `${r.ect_ventilador} °C` : "sin marcar"],
    ["Mezcla banco 1 / 2", `${fmtNum(r.trim_b1, 1, " %")} / ${fmtNum(r.trim_b2, 1, " %")}`],
    ["Voltaje en marcha", fmtNum(r.volt_marcha, 2, " V")],
    ["Consumo estimado", r.km_l_est ? `${fmtNum(r.km_l_est, 1)} km/L (${fmtNum(r.mpg_est, 1)} mpg)` : "—"],
  ];

  async function guardar() {
    await api(`/trayectos/${id}`, "PATCH", { nombre, etiquetas: etiquetas.split(",").map((x) => x.trim()).filter(Boolean) });
    setEditando(false);
    cargar();
  }

  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <a href="#/trayectos" className="inline-flex w-fit items-center gap-1.5 text-[14px] text-dato hover:underline"><ArrowLeft size={15} /> Todos los trayectos</a>
      <div className="flex flex-wrap items-end justify-between gap-3">
        {editando ? (
          <div className="grid w-full max-w-xl gap-3 sm:grid-cols-2">
            <Campo etiqueta="Nombre"><input className={claseEntrada} value={nombre} onChange={(e) => setNombre(e.target.value)} placeholder="Universidad a casa" /></Campo>
            <Campo etiqueta="Etiquetas (separadas por coma)"><input className={claseEntrada} value={etiquetas} onChange={(e) => setEtiquetas(e.target.value)} placeholder="subida, humo" /></Campo>
            <div className="flex gap-2"><Boton variante="primario" onClick={guardar}>Guardar</Boton><Boton variante="fantasma" onClick={() => setEditando(false)}>Cancelar</Boton></div>
          </div>
        ) : (
          <div>
            <h1 className="font-display text-[30px] font-semibold leading-tight">{d.nombre || `Trayecto #${d.id}`}</h1>
            <p className="text-tenue">{fmtFecha(d.inicio)}{d.modo !== "real" ? `, ${d.modo === "sim" ? "simulado" : "reproducido"}` : ""}{d.etiquetas.length ? `, ${d.etiquetas.join(", ")}` : ""}</p>
          </div>
        )}
        {!editando && (
          <div className="flex flex-wrap gap-2">
            <Boton variante="fantasma" onClick={() => setEditando(true)}><Pencil size={15} /> Renombrar</Boton>
            <Boton variante="fantasma" onClick={async () => { await api(`/trayectos/${id}/reanalizar`, "POST"); cargar(); }}><RefreshCw size={15} /> Reanalizar</Boton>
            <Boton onClick={() => window.open(`./api/trayectos/${id}/csv`)}><Download size={15} /> CSV</Boton>
            <Boton onClick={() => window.open(`./api/trayectos/${id}/json`)}><Download size={15} /> Resumen JSON</Boton>
            <Boton variante="peligro" onClick={async () => {
              if (window.confirm("¿Borrar este trayecto y sus datos?")) { await api(`/trayectos/${id}`, "DELETE"); ir("trayectos"); }
            }}><Trash2 size={15} /></Boton>
          </div>
        )}
      </div>

      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 rounded-[10px] border border-linea bg-tablero p-5 md:grid-cols-4">
        {datos.map(([k, v]) => (
          <div key={k}><dt className="text-[13px] text-tenue">{k}</dt><dd className="num text-[24px] font-semibold leading-tight">{v}</dd></div>
        ))}
      </dl>

      <Panel titulo="Hallazgos"><Hallazgos lista={d.hallazgos} /></Panel>
      <Panel titulo="Gráficas del trayecto">
        <GraficaE opcion={opcion} alto={560} />
        <p className="mt-2 text-[13px] text-tenue">Arrastra la barra de abajo o usa la rueda del ratón para acercar. Las líneas moradas son los eventos que marcaste.</p>
      </Panel>
      {d.alertas.length > 0 && (
        <Panel titulo="Alertas durante el trayecto">
          <ul className="flex flex-col divide-y divide-linea text-[14px]">
            {d.alertas.map((al) => (
              <li key={al.id} className="flex gap-3 py-2">
                <span className="num w-14 shrink-0 text-tenue">{al.t != null ? fmtDuracion(al.t) : "—"}</span>
                <Insignia nivel={al.nivel} />
                <span>{al.mensaje}</span>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}

function Comparar({ ids }: { ids: number[] }) {
  const a = useAlmacen();
  const u = unidades(a.ajustes);
  const [ds, setDs] = useState<TrayectoDetalle[]>([]);
  useEffect(() => { Promise.all(ids.map((i) => api<TrayectoDetalle>(`/trayectos/${i}`))).then(setDs); }, [ids.join(",")]); // eslint-disable-line react-hooks/exhaustive-deps
  const colores = [COLORES.dato, COLORES.aviso];
  const opcion = useMemo(() => ({
    ...BASE_ECHARTS,
    grid: { top: 36, left: 56, right: 24, bottom: 48 },
    legend: { ...BASE_ECHARTS.legend },
    dataZoom: [{ type: "inside" }, { type: "slider", height: 18, bottom: 4, borderColor: COLORES.linea, textStyle: { color: COLORES.tenue } }],
    xAxis: ejeE({ type: "value", name: "min", axisLabel: { color: COLORES.tenue, formatter: (v: number) => `${Math.floor(v)}m` }, splitLine: { show: false } }),
    yAxis: ejeE({ type: "value", name: "°C", min: 30 }),
    series: ds.map((d, k) => ({
      name: d.nombre || `#${d.id} ${fmtFecha(d.inicio)}`, type: "line", showSymbol: false, color: colores[k], lineStyle: { width: 2 },
      data: (d.tabla.t as number[]).map((t, i) => [t / 60, d.tabla.ect?.[i] ?? null]).filter((p) => p[1] !== null),
      markLine: k === 0 ? { symbol: "none", silent: true, label: { show: false }, data: [
        { yAxis: a.ajustes?.aviso_c ?? 100, lineStyle: { color: COLORES.aviso, type: "dashed" } },
        { yAxis: a.ajustes?.critico_c ?? 106, lineStyle: { color: COLORES.critico, type: "dashed" } }] } : undefined,
    })),
  }), [ds, a.ajustes]); // eslint-disable-line react-hooks/exhaustive-deps
  const filas: [string, (d: TrayectoDetalle) => string][] = [
    ["Duración", (d) => fmtDuracion(d.duracion_s)],
    ["Distancia", (d) => `${fmtNum(u.dist(d.distancia_km), 1)} ${u.distUnidad}`],
    ["Temperatura máxima", (d) => `${fmtNum(d.resumen.ect_max)} °C`],
    ["Minutos arriba del aviso", (d) => fmtNum(d.resumen.min_sobre_aviso, 1)],
    ["Ventilador entró a", (d) => (d.resumen.ect_ventilador != null ? `${d.resumen.ect_ventilador} °C` : "sin marcar")],
    ["Mezcla B1 / B2", (d) => `${fmtNum(d.resumen.trim_b1, 1)} / ${fmtNum(d.resumen.trim_b2, 1)} %`],
    ["Voltaje en marcha", (d) => fmtNum(d.resumen.volt_marcha, 2, " V")],
    ["Hallazgos", (d) => `${d.hallazgos.filter((h) => h.nivel !== "info").length}`],
  ];
  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <a href="#/trayectos" className="inline-flex w-fit items-center gap-1.5 text-[14px] text-dato hover:underline"><ArrowLeft size={15} /> Todos los trayectos</a>
      <h1 className="font-display text-[30px] font-semibold leading-tight">Comparar trayectos</h1>
      <p className="max-w-[72ch] text-tenue">Útil para el antes y el después: por ejemplo, el trayecto de la universidad con el ventilador fallando contra el mismo trayecto ya reparado.</p>
      {ds.length === 2 && (
        <>
          <Panel titulo="Temperatura del refrigerante"><GraficaE opcion={opcion} alto={380} /></Panel>
          <div className="overflow-x-auto rounded-[10px] border border-linea">
            <table className="w-full text-[14px]">
              <thead className="bg-tablero text-tenue"><tr><th className="px-4 py-2.5 text-left font-normal" />
                {ds.map((d, k) => <th key={d.id} className="px-4 py-2.5 text-right font-medium" style={{ color: colores[k] }}>{d.nombre || `Trayecto #${d.id}`}</th>)}</tr></thead>
              <tbody className="divide-y divide-linea">
                {filas.map(([n, f]) => <tr key={n}><td className="px-4 py-2 text-tenue">{n}</td>{ds.map((d) => <td key={d.id} className="num px-4 py-2 text-right text-[17px]">{f(d)}</td>)}</tr>)}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

export function Trayectos({ ruta }: { ruta: string[] }) {
  if (ruta[0] === "comparar" && ruta.length === 3) return <Comparar ids={[Number(ruta[1]), Number(ruta[2])]} />;
  if (ruta[0] && /^\d+$/.test(ruta[0])) return <Detalle id={Number(ruta[0])} />;
  return <Lista />;
}
