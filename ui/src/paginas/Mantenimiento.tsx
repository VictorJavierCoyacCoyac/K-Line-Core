import { useEffect, useState } from "react";
import { Plus, RotateCcw, Trash2 } from "lucide-react";
import { api } from "../api";
import { Boton, Campo, Panel, claseEntrada, fmtFecha } from "../componentes/ui";
import type { Mantenimiento as Item } from "../tipos";

const PRIORIDAD: Record<number, { nombre: string; color: string }> = {
  1: { nombre: "Urgente", color: "#ff4d3d" },
  2: { nombre: "Pronto", color: "#ffb020" },
  3: { nombre: "Cuando se pueda", color: "#87a0b0" },
};

export function Mantenimiento() {
  const [items, setItems] = useState<Item[]>([]);
  const [nuevo, setNuevo] = useState({ titulo: "", detalle: "", prioridad: 2 });
  const cargar = () => api<Item[]>("/mantenimiento").then(setItems);
  useEffect(() => { cargar(); }, []);

  const pendientes = items.filter((i) => i.estado !== "hecho").sort((a, b) => a.prioridad - b.prioridad);
  const hechos = items.filter((i) => i.estado === "hecho");

  async function cambiar(id: number, cambios: Partial<Item>) {
    await api(`/mantenimiento/${id}`, "PATCH", cambios);
    cargar();
  }

  return (
    <div className="flex max-w-4xl flex-col gap-5">
      <div>
        <h1 className="font-display text-[30px] font-semibold leading-tight">Mantenimiento</h1>
        <p className="max-w-[70ch] text-tenue">Lo pendiente de tu TL, ordenado por urgencia. Empieza con lo que encontramos en el diagnóstico.</p>
      </div>

      <ul className="flex flex-col gap-3">
        {pendientes.map((i) => (
          <li key={i.id} className="flex gap-4 rounded-[10px] border border-linea bg-tablero p-4" style={{ borderLeft: `4px solid ${PRIORIDAD[i.prioridad]?.color}` }}>
            <div className="flex-1">
              <div className="flex flex-wrap items-baseline gap-x-3">
                <h3 className="font-display text-[19px] font-semibold">{i.titulo}</h3>
                <span className="text-[13px]" style={{ color: PRIORIDAD[i.prioridad]?.color }}>{PRIORIDAD[i.prioridad]?.nombre}</span>
              </div>
              <p className="mt-1 max-w-[75ch] text-[14px] text-tenue">{i.detalle}</p>
            </div>
            <div className="flex shrink-0 flex-col items-end gap-2">
              <Boton onClick={() => cambiar(i.id, { estado: "hecho" })}>Marcar como hecho</Boton>
              <button aria-label="Borrar" className="p-1 text-tenue hover:text-critico" onClick={async () => {
                if (window.confirm("¿Borrar este pendiente?")) { await api(`/mantenimiento/${i.id}`, "DELETE"); cargar(); }
              }}><Trash2 size={16} /></button>
            </div>
          </li>
        ))}
        {pendientes.length === 0 && <p className="text-tenue">Sin pendientes.</p>}
      </ul>

      <Panel titulo="Agregar pendiente">
        <form className="grid gap-4 sm:grid-cols-[1fr_180px]" onSubmit={async (e) => {
          e.preventDefault();
          await api("/mantenimiento", "POST", nuevo);
          setNuevo({ titulo: "", detalle: "", prioridad: 2 });
          cargar();
        }}>
          <Campo etiqueta="Qué hay que hacer"><input className={claseEntrada} required value={nuevo.titulo} onChange={(e) => setNuevo({ ...nuevo, titulo: e.target.value })} placeholder="Cambiar aceite" /></Campo>
          <Campo etiqueta="Urgencia">
            <select className={claseEntrada} value={nuevo.prioridad} onChange={(e) => setNuevo({ ...nuevo, prioridad: Number(e.target.value) })}>
              {[1, 2, 3].map((p) => <option key={p} value={p}>{PRIORIDAD[p].nombre}</option>)}
            </select>
          </Campo>
          <div className="sm:col-span-2">
            <Campo etiqueta="Detalle"><textarea className={`${claseEntrada} min-h-[70px]`} value={nuevo.detalle} onChange={(e) => setNuevo({ ...nuevo, detalle: e.target.value })} /></Campo>
          </div>
          <div><Boton variante="primario" type="submit" disabled={!nuevo.titulo.trim()}><Plus size={16} /> Agregar</Boton></div>
        </form>
      </Panel>

      {hechos.length > 0 && (
        <Panel titulo="Hecho">
          <ul className="flex flex-col divide-y divide-linea">
            {hechos.map((i) => (
              <li key={i.id} className="flex items-center justify-between gap-3 py-2 text-[14px]">
                <span><span className="text-ok">{i.titulo}</span><span className="ml-2 text-tenue">{fmtFecha(i.fecha_hecho)}</span></span>
                <Boton variante="fantasma" onClick={() => cambiar(i.id, { estado: "pendiente" })}><RotateCcw size={14} /> Reabrir</Boton>
              </li>
            ))}
          </ul>
        </Panel>
      )}
    </div>
  );
}
