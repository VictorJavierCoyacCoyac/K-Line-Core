import { useEffect, useState } from "react";
import { almacen, useAlmacen } from "../almacen";
import { Boton, Campo, Panel, claseEntrada } from "../componentes/ui";
import type { Ajustes as TAjustes } from "../tipos";

export function Ajustes() {
  const a = useAlmacen();
  const [f, setF] = useState<TAjustes | null>(null);
  const [guardado, setGuardado] = useState(false);
  useEffect(() => { if (a.ajustes && !f) setF(structuredClone(a.ajustes)); }, [a.ajustes, f]);
  if (!f) return <p className="text-tenue">Cargando…</p>;

  const set = <K extends keyof TAjustes>(k: K, v: TAjustes[K]) => { setF({ ...f, [k]: v }); setGuardado(false); };
  const setV = (k: keyof TAjustes["vehiculo"], v: string | number) => { setF({ ...f, vehiculo: { ...f.vehiculo, [k]: v } }); setGuardado(false); };
  const num = (v: string) => (v === "" ? 0 : Number(v));

  return (
    <form className="flex max-w-4xl flex-col gap-5" onSubmit={async (e) => {
      e.preventDefault();
      await almacen.guardarAjustes(f);
      setGuardado(true);
    }}>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-[30px] font-semibold leading-tight">Ajustes</h1>
          <p className="text-tenue">Se guardan en tu equipo, en ~/.config/k-line-core/ajustes.json.</p>
        </div>
        <div className="flex items-center gap-3">
          {guardado && <span className="text-[14px] text-ok">Ajustes guardados</span>}
          <Boton variante="primario" type="submit">Guardar ajustes</Boton>
        </div>
      </div>

      <Panel titulo="Alertas de temperatura">
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo etiqueta="Aviso a partir de (°C)" ayuda="Lo normal en tu motor es 85 a 96 °C.">
            <input className={claseEntrada} type="number" value={f.aviso_c} onChange={(e) => set("aviso_c", num(e.target.value))} />
          </Campo>
          <Campo etiqueta="Crítico a partir de (°C)" ayuda="Aquí la indicación es orillarse y apagar el motor.">
            <input className={claseEntrada} type="number" value={f.critico_c} onChange={(e) => set("critico_c", num(e.target.value))} />
          </Campo>
        </div>
      </Panel>

      <Panel titulo="Unidades">
        <div className="flex gap-2">
          {(["mi", "km"] as const).map((u) => (
            <button type="button" key={u} onClick={() => set("distancia", u)}
              className={`rounded-md border px-4 py-2 text-[14px] ${f.distancia === u ? "border-dato text-hielo" : "border-linea text-tenue"}`}>
              {u === "mi" ? "Millas y mph (como tu tablero)" : "Kilómetros y km/h"}
            </button>
          ))}
        </div>
      </Panel>

      <Panel titulo="Conexión">
        <div className="grid gap-4 sm:grid-cols-3">
          <Campo etiqueta="Puerto" ayuda="Vacío para detectarlo solo.">
            <input className={claseEntrada} value={f.puerto ?? ""} onChange={(e) => set("puerto", e.target.value || null)} placeholder="/dev/ttyUSB0" />
          </Campo>
          <Campo etiqueta="Protocolo">
            <select className={claseEntrada} value={f.protocolo ?? ""} onChange={(e) => set("protocolo", e.target.value || null)}>
              <option value="">Automático</option>
              <option value="3">ISO 9141-2 (línea K)</option>
              <option value="4">KWP2000, inicio lento</option>
              <option value="5">KWP2000, inicio rápido</option>
            </select>
          </Campo>
          <Campo etiqueta="Espera por respuesta (s)">
            <input className={claseEntrada} type="number" step="0.1" value={f.timeout} onChange={(e) => set("timeout", num(e.target.value))} />
          </Campo>
          <Campo etiqueta="Cerrar el trayecto tras motor apagado (s)">
            <input className={claseEntrada} type="number" value={f.segundos_para_cerrar} onChange={(e) => set("segundos_para_cerrar", num(e.target.value))} />
          </Campo>
        </div>
      </Panel>

      <Panel titulo="Exportación">
        <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
          <Campo etiqueta="Carpeta" ayuda="Al terminar cada trayecto se guardan ahí un CSV y un resumen JSON. Si conectas esta carpeta a Claude, puede revisarlos.">
            <input className={claseEntrada} value={f.carpeta_exportacion} onChange={(e) => set("carpeta_exportacion", e.target.value)} />
          </Campo>
          <label className="flex items-center gap-2 pb-2 text-[14px]">
            <input type="checkbox" checked={f.exportar_al_terminar} onChange={(e) => set("exportar_al_terminar", e.target.checked)} className="h-4 w-4 accent-[#7fd3ff]" />
            Exportar al terminar
          </label>
        </div>
      </Panel>

      <Panel titulo="Vehículo">
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo etiqueta="Nombre"><input className={claseEntrada} value={f.vehiculo.alias} onChange={(e) => setV("alias", e.target.value)} /></Campo>
          <Campo etiqueta="VIN" ayuda="Solo se guarda en tu equipo; no se incluye en los resúmenes exportados.">
            <input className={claseEntrada} value={f.vehiculo.vin} onChange={(e) => setV("vin", e.target.value.toUpperCase())} maxLength={17} />
          </Campo>
          <Campo etiqueta="Motor"><input className={claseEntrada} value={f.vehiculo.motor} onChange={(e) => setV("motor", e.target.value)} /></Campo>
          <Campo etiqueta="Cilindrada (L)"><input className={claseEntrada} type="number" step="0.1" value={f.vehiculo.cilindrada_l} onChange={(e) => setV("cilindrada_l", num(e.target.value))} /></Campo>
        </div>
      </Panel>

      <Panel titulo="Estimación de consumo">
        <div className="grid gap-4 sm:grid-cols-3">
          <Campo etiqueta="Eficiencia volumétrica" ayuda="0.85 es un buen punto de partida.">
            <input className={claseEntrada} type="number" step="0.01" value={f.eficiencia_volumetrica} onChange={(e) => set("eficiencia_volumetrica", num(e.target.value))} />
          </Campo>
          <Campo etiqueta="Factor de calibración" ayuda="Se ajusta desde Consumo con tus cargas reales.">
            <input className={claseEntrada} type="number" step="0.01" value={f.factor_consumo} onChange={(e) => set("factor_consumo", num(e.target.value))} />
          </Campo>
          <Campo etiqueta="Precio por litro (MXN)">
            <input className={claseEntrada} type="number" step="0.01" value={f.precio_litro ?? ""} onChange={(e) => set("precio_litro", e.target.value ? Number(e.target.value) : null)} />
          </Campo>
        </div>
      </Panel>

      <Panel titulo="Simulador">
        <div className="grid gap-4 sm:grid-cols-2">
          <Campo etiqueta="Escenario por defecto">
            <select className={claseEntrada} value={f.escenario} onChange={(e) => set("escenario", e.target.value)}>
              {Object.keys(a.escenarios).map((k) => <option key={k} value={k}>{k.replace(/_/g, " ")}</option>)}
            </select>
          </Campo>
          <Campo etiqueta="Velocidad del tiempo">
            <input className={claseEntrada} type="number" min={1} max={60} value={f.velocidad_sim} onChange={(e) => set("velocidad_sim", num(e.target.value))} />
          </Campo>
        </div>
      </Panel>
    </form>
  );
}
