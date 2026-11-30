import { useEffect, useState } from "react";
import { Camera, Check, Eraser, Printer, X } from "lucide-react";
import { api } from "../api";
import { useAlmacen } from "../almacen";
import { Boton, Campo, Dialogo, Panel, Vacio, claseEntrada, fmtFecha } from "../componentes/ui";
import type { CodigoDTC, Foto } from "../tipos";

const MONITORES: Record<string, string> = {
  MISFIRE_MONITORING: "Fallas de encendido",
  FUEL_SYSTEM_MONITORING: "Sistema de combustible",
  COMPONENT_MONITORING: "Componentes",
  CATALYST_MONITORING: "Catalizador",
  HEATED_CATALYST_MONITORING: "Catalizador calentado",
  EVAPORATIVE_SYSTEM_MONITORING: "Vapores de gasolina (EVAP)",
  SECONDARY_AIR_SYSTEM_MONITORING: "Aire secundario",
  OXYGEN_SENSOR_MONITORING: "Sensores de oxígeno",
  OXYGEN_SENSOR_HEATER_MONITORING: "Calentadores de los sensores de oxígeno",
  EGR_VVT_SYSTEM_MONITORING: "EGR",
};

function ListaCodigos({ titulo, codigos, vacio }: { titulo: string; codigos: CodigoDTC[]; vacio: string }) {
  return (
    <div>
      <h3 className="mb-2 font-display text-[17px] font-semibold">{titulo}</h3>
      {codigos.length === 0 ? <p className="text-tenue">{vacio}</p> : (
        <ul className="flex flex-col gap-2">
          {codigos.map((c) => (
            <li key={c.codigo} className="flex gap-3 rounded-md border border-linea bg-noche/50 px-3 py-2">
              <span className={`num text-[22px] font-bold ${c.transmision ? "text-aviso" : "text-hielo"}`}>{c.codigo}</span>
              <span className="text-[14px]">
                {c.descripcion}
                {c.transmision && <span className="block text-aviso">Transmisión: es lo que te avisaría el indicador D5.</span>}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Diagnostico() {
  const a = useAlmacen();
  const [foto, setFoto] = useState<Foto | null>(null);
  const [tomando, setTomando] = useState(false);
  const [error, setError] = useState("");
  const [borrar, setBorrar] = useState(false);
  const [confirmacion, setConfirmacion] = useState("");

  useEffect(() => {
    api<Foto | Record<string, never>>("/foto/ultima").then((f) => setFoto("fecha" in f ? (f as Foto) : null));
  }, []);

  async function tomar() {
    setTomando(true);
    setError("");
    try {
      setFoto(await api<Foto>("/foto", "POST"));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setTomando(false);
    }
  }

  async function borrarCodigos() {
    try {
      await api("/codigos/borrar", "POST", { confirmacion });
      setBorrar(false);
      setConfirmacion("");
      await tomar();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const conectado = a.estado.conectado;
  return (
    <div className="flex max-w-6xl flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-[30px] font-semibold leading-tight">Diagnóstico</h1>
          <p className="max-w-[70ch] text-tenue">
            Códigos, freeze frame y monitores de la computadora del motor. No se ejecuta solo: presiona
            <strong> "Ejecutar diagnóstico"</strong> cada vez que quieras leerlo. No borra nada.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Boton onClick={() => window.open("./api/reporte", "_blank")}><Printer size={16} /> Reporte para el mecánico</Boton>
          <Boton variante="primario" onClick={tomar} disabled={!conectado || tomando}><Camera size={16} /> {tomando ? "Diagnosticando…" : "Ejecutar diagnóstico (foto)"}</Boton>
        </div>
      </div>
      {!conectado && <p className="text-tenue">Conéctate al auto (o al simulador) para tomar una foto nueva.</p>}
      {error && <p className="rounded-md bg-critico/10 px-4 py-3 text-critico">{error}</p>}

      {!foto ? (
        <Vacio titulo="Aún no hay foto de diagnóstico">
          Conéctate y presiona el botón verde <strong>"Ejecutar diagnóstico"</strong> arriba a la derecha — no se hace
          solo al conectar. Se guarda para el reporte del mecánico.
        </Vacio>
      ) : (
        <>
          <div className="grid gap-5 lg:grid-cols-[1fr_320px]">
            <Panel titulo={`Foto del ${fmtFecha(foto.fecha)}`}>
              <div className="mb-5 flex flex-wrap gap-x-10 gap-y-3">
                <div>
                  <span className="block text-[13px] text-tenue">Check engine</span>
                  <span className={`num text-[26px] font-semibold ${foto.mil ? "text-aviso" : "text-hielo"}`}>{foto.mil ? "Encendido" : "Apagado"}</span>
                </div>
                <div>
                  <span className="block text-[13px] text-tenue">Voltaje</span>
                  <span className="num text-[26px] font-semibold">{foto.voltaje ?? "—"} V</span>
                </div>
                <div>
                  <span className="block text-[13px] text-tenue">Protocolo</span>
                  <span className="text-[16px]">{foto.protocolo}</span>
                </div>
              </div>
              <div className="grid gap-5 md:grid-cols-2">
                <ListaCodigos titulo="Códigos guardados" codigos={foto.guardados} vacio="Ninguno." />
                <ListaCodigos titulo="Códigos pendientes" codigos={foto.pendientes} vacio="Ninguno. Los pendientes aparecen antes de encender el check engine." />
              </div>
              {foto.notas.map((n) => <p key={n} className="mt-4 rounded-md bg-aviso/10 px-3 py-2 text-[14px] text-aviso">{n}</p>)}
            </Panel>
            <Panel titulo="Monitores">
              <ul className="flex flex-col gap-1.5 text-[14px]">
                {Object.entries(foto.monitores).map(([k, v]) => (
                  <li key={k} className="flex items-center gap-2">
                    {v === "completo" ? <Check size={16} className="text-ok" /> : <X size={16} className="text-aviso" />}
                    <span className={v === "completo" ? "" : "text-aviso"}>{MONITORES[k] ?? k}</span>
                  </li>
                ))}
              </ul>
              {Object.keys(foto.monitores).length === 0 && <p className="text-tenue">La computadora no reportó monitores.</p>}
            </Panel>
          </div>

          {foto.freeze_frame && (
            <Panel titulo={`Freeze frame del código ${foto.freeze_frame.codigo}`}>
              <p className="mb-3 text-[14px] text-tenue">Así estaba el motor en el momento en que la computadora guardó el código.</p>
              <dl className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
                {Object.entries(foto.freeze_frame).filter(([k]) => k !== "codigo").map(([k, v]) => (
                  <div key={k}>
                    <dt className="text-[13px] text-tenue">{a.catalogo.find((p) => p.clave === k)?.etiqueta ?? k}</dt>
                    <dd className="num text-[22px]">{v} <span className="font-sans text-[13px] text-tenue">{a.catalogo.find((p) => p.clave === k)?.unidad}</span></dd>
                  </div>
                ))}
              </dl>
            </Panel>
          )}

          <Panel titulo="Datos que reporta tu auto">
            <div className="flex flex-wrap gap-1.5">
              {foto.soportados.map((s) => <span key={s} className="rounded border border-linea px-2 py-0.5 text-[13px]">{s}</span>)}
            </div>
            {foto.no_soportados.length > 0 && (
              <p className="mt-3 text-[14px] text-tenue">No disponibles en esta computadora: {foto.no_soportados.join(", ")}.</p>
            )}
          </Panel>

          <Panel titulo="Borrar códigos">
            <p className="mb-3 max-w-[72ch] text-[14px] text-tenue">
              Borrar apaga el check engine, pero también reinicia los monitores y no arregla la falla. Antes de borrar se guarda una foto
              con el freeze frame. Hazlo solo después de reparar.
            </p>
            <Boton variante="peligro" disabled={!conectado} onClick={() => setBorrar(true)}><Eraser size={16} /> Borrar códigos</Boton>
          </Panel>
        </>
      )}

      <Dialogo titulo="Borrar códigos" abierto={borrar} alCerrar={() => setBorrar(false)}>
        <div className="flex flex-col gap-4">
          <p>Se guardará una foto antes de borrar. Escribe <strong>BORRAR</strong> para confirmar.</p>
          <Campo etiqueta="Confirmación">
            <input className={claseEntrada} value={confirmacion} onChange={(e) => setConfirmacion(e.target.value)} autoFocus />
          </Campo>
          <div className="flex justify-end gap-2">
            <Boton variante="fantasma" onClick={() => setBorrar(false)}>Cancelar</Boton>
            <Boton variante="peligro" disabled={confirmacion.trim().toUpperCase() !== "BORRAR"} onClick={borrarCodigos}>Borrar códigos</Boton>
          </div>
        </div>
      </Dialogo>
    </div>
  );
}
