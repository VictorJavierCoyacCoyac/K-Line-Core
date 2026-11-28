import { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../api";
import { almacen, useAlmacen } from "../almacen";
import { Boton, Campo, Panel, claseEntrada, fmtFecha, fmtNum } from "../componentes/ui";
import type { Carga } from "../tipos";

interface Rend { km_l: number | null; mpg: number | null; l_100km: number | null }
interface ResumenConsumo {
  real: Partial<Rend> & { n: number; litros?: number; millas?: number; km?: number; pesos_km?: number; pesos_litro?: number };
  estimado: Rend & { trayectos: number; km: number; litros: number };
  factor_actual: number;
  factor_sugerido: number | null;
  linea_base: Rend & { pesos: number; litros: number; millas: number };
}

function Cifra({ titulo, valor, unidad, nota }: { titulo: string; valor: string; unidad: string; nota?: string }) {
  return (
    <div className="flex flex-col">
      <span className="text-[13px] text-tenue">{titulo}</span>
      <span className="num text-[34px] font-semibold leading-tight">{valor}<span className="ml-1 font-sans text-[14px] font-normal text-tenue">{unidad}</span></span>
      {nota && <span className="text-[13px] text-tenue">{nota}</span>}
    </div>
  );
}

export function Consumo() {
  const a = useAlmacen();
  const [cargas, setCargas] = useState<Carga[]>([]);
  const [res, setRes] = useState<ResumenConsumo | null>(null);
  const [f, setF] = useState({ pesos: "", litros: "", millas_b: "", lleno: false, nota: "" });
  const [error, setError] = useState("");

  const cargar = async () => {
    setCargas(await api<Carga[]>("/cargas"));
    setRes(await api<ResumenConsumo>("/consumo"));
  };
  useEffect(() => { cargar(); }, []);

  async function agregar(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    try {
      await api("/cargas", "POST", {
        litros: Number(f.litros), pesos: f.pesos ? Number(f.pesos) : null, millas_b: f.millas_b ? Number(f.millas_b) : null,
        lleno: f.lleno, nota: f.nota,
      });
      setF({ pesos: "", litros: "", millas_b: "", lleno: false, nota: "" });
      cargar();
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const real = res?.real;
  const base = res?.linea_base;
  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <div>
        <h1 className="font-display text-[30px] font-semibold leading-tight">Consumo</h1>
        <p className="max-w-[72ch] text-tenue">
          Anota cada carga con lo que marca el contador B al momento de cargar (las millas desde la carga anterior) y reinícialo.
          Con eso se calcula el rendimiento real y se calibra el estimado de cada trayecto.
        </p>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Panel titulo="Rendimiento real" className="lg:col-span-2">
          {real && real.n > 0 ? (
            <div className="grid grid-cols-2 gap-5 sm:grid-cols-4">
              <Cifra titulo="Kilómetros por litro" valor={fmtNum(real.km_l, 2)} unidad="km/L" />
              <Cifra titulo="Millas por galón" valor={fmtNum(real.mpg, 1)} unidad="mpg" />
              <Cifra titulo="Litros cada 100 km" valor={fmtNum(real.l_100km, 1)} unidad="L" />
              <Cifra titulo="Costo por kilómetro" valor={real.pesos_km ? `$${fmtNum(real.pesos_km, 2)}` : "—"} unidad="MXN" nota={`${real.n} carga${real.n > 1 ? "s" : ""}`} />
            </div>
          ) : (
            <p className="text-tenue">Sin cargas con millas registradas. Mientras tanto, tu línea base: 300 pesos de premium, unos 10.5 litros y 38 millas.</p>
          )}
          {base && (
            <p className="mt-4 border-t border-linea pt-3 text-[14px] text-tenue">
              Línea base del 22 de noviembre: {fmtNum(base.km_l, 1)} km/L ({fmtNum(base.mpg, 1)} mpg). La EPA estima 17 mpg en ciudad para el 3.2 TL 2003.
            </p>
          )}
        </Panel>
        <Panel titulo="Estimado por los trayectos">
          {res && res.estimado.trayectos > 0 ? (
            <div className="flex flex-col gap-3">
              <Cifra titulo={`${res.estimado.trayectos} trayectos reales`} valor={fmtNum(res.estimado.km_l, 2)} unidad="km/L" />
              <p className="text-[14px] text-tenue">Factor de calibración actual: {res.factor_actual}</p>
              {res.factor_sugerido && Math.abs(res.factor_sugerido - res.factor_actual) > 0.02 && (
                <Boton onClick={async () => { await api("/consumo/factor", "POST", { factor: res.factor_sugerido }); await almacen.recargar(); cargar(); }}>
                  Calibrar con tus cargas (factor {res.factor_sugerido})
                </Boton>
              )}
            </div>
          ) : <p className="text-tenue">Aparecerá cuando tengas trayectos grabados con el adaptador.</p>}
        </Panel>
      </div>

      <Panel titulo="Registrar carga">
        <form onSubmit={agregar} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Campo etiqueta="Pesos"><input className={claseEntrada} inputMode="decimal" value={f.pesos} onChange={(e) => setF({ ...f, pesos: e.target.value })} placeholder="300" /></Campo>
          <Campo etiqueta="Litros"><input className={claseEntrada} inputMode="decimal" required value={f.litros} onChange={(e) => setF({ ...f, litros: e.target.value })} placeholder="10.5" /></Campo>
          <Campo etiqueta="Millas del contador B"><input className={claseEntrada} inputMode="decimal" value={f.millas_b} onChange={(e) => setF({ ...f, millas_b: e.target.value })} placeholder="38" /></Campo>
          <Campo etiqueta="Nota"><input className={claseEntrada} value={f.nota} onChange={(e) => setF({ ...f, nota: e.target.value })} placeholder="Premium" /></Campo>
          <div className="flex flex-col justify-end gap-2">
            <label className="flex items-center gap-2 text-[14px] text-tenue">
              <input type="checkbox" checked={f.lleno} onChange={(e) => setF({ ...f, lleno: e.target.checked })} className="h-4 w-4 accent-[#7fd3ff]" />
              Tanque lleno
            </label>
            <Boton variante="primario" type="submit" disabled={!f.litros}><Plus size={16} /> Agregar carga</Boton>
          </div>
        </form>
        {error && <p className="mt-3 text-critico">{error}</p>}
        {a.ajustes?.distancia === "km" && <p className="mt-3 text-[13px] text-tenue">El contador B del TL está en millas; anótalo tal cual.</p>}
      </Panel>

      {cargas.length > 0 && (
        <div className="overflow-x-auto rounded-[10px] border border-linea">
          <table className="w-full min-w-[640px] text-[14px]">
            <thead className="bg-tablero text-tenue">
              <tr>{["Fecha", "Pesos", "Litros", "Millas B", "km/L", "Nota", ""].map((h) => <th key={h} className="px-4 py-2.5 text-left font-normal">{h}</th>)}</tr>
            </thead>
            <tbody className="divide-y divide-linea">
              {cargas.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-2 text-tenue">{fmtFecha(c.fecha)}</td>
                  <td className="num px-4 py-2 text-[16px]">{c.pesos != null ? `$${fmtNum(c.pesos)}` : "—"}</td>
                  <td className="num px-4 py-2 text-[16px]">{fmtNum(c.litros, 2)}</td>
                  <td className="num px-4 py-2 text-[16px]">{fmtNum(c.millas_b, 1)}</td>
                  <td className="num px-4 py-2 text-[16px]">{c.millas_b ? fmtNum((c.millas_b * 1.609344) / c.litros, 2) : "—"}</td>
                  <td className="px-4 py-2">{c.nota}{c.lleno ? " (lleno)" : ""}</td>
                  <td className="px-4 py-2 text-right">
                    <button aria-label="Borrar carga" className="text-tenue hover:text-critico" onClick={async () => { await api(`/cargas/${c.id}`, "DELETE"); cargar(); }}><Trash2 size={16} /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
