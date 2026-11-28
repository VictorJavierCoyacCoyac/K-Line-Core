import { useState } from "react";
import { Cloud, Fan, Maximize2, Snowflake, StickyNote, Waves } from "lucide-react";
import { api } from "../api";
import { unidades, useAlmacen } from "../almacen";
import { COLORES, GraficaVivo } from "../componentes/Graficas";
import { Lectura } from "../componentes/Lectura";
import { Medidor } from "../componentes/Medidor";
import { Boton, COLOR_NIVEL, Panel, Vacio, claseEntrada } from "../componentes/ui";

const BOTONES = [
  { tipo: "ventilador_on", nombre: "Ventilador encendió", icono: Fan },
  { tipo: "ventilador_off", nombre: "Ventilador apagó", icono: Fan },
  { tipo: "ac_on", nombre: "A/C encendido", icono: Snowflake },
  { tipo: "ac_off", nombre: "A/C apagado", icono: Snowflake },
  { tipo: "humo", nombre: "Humo o vapor", icono: Cloud },
  { tipo: "burbujas", nombre: "Burbujas en depósito", icono: Waves },
];

function Eventos() {
  const [nota, setNota] = useState("");
  const [ultimo, setUltimo] = useState<string | null>(null);
  async function marcar(tipo: string, texto = "") {
    await api("/evento", "POST", { tipo, nota: texto });
    setUltimo(tipo === "nota" ? `Nota: ${texto}` : BOTONES.find((b) => b.tipo === tipo)?.nombre ?? tipo);
    setTimeout(() => setUltimo(null), 3000);
  }
  return (
    <Panel titulo="Lo que ves en el auto" accion={ultimo && <span className="text-[14px] text-ok">Marcado: {ultimo}</span>}>
      <p className="mb-3 max-w-[70ch] text-[14px] text-tenue">
        La computadora no ve el ventilador ni el humo. Márcalos cuando pasen y el análisis sabrá a qué temperatura ocurrió cada cosa.
        Que lo haga un acompañante, no quien maneja.
      </p>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">
        {BOTONES.map(({ tipo, nombre, icono: Icono }) => (
          <button key={tipo} onClick={() => marcar(tipo)}
            className="flex min-h-[64px] flex-col items-start justify-between gap-2 rounded-lg border border-linea bg-tablero-2 px-3 py-2.5 text-left text-[14px] hover:border-dato active:translate-y-px">
            <Icono size={18} className={tipo.endsWith("off") ? "text-tenue" : "text-dato"} />
            {nombre}
          </button>
        ))}
      </div>
      <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); if (nota.trim()) { marcar("nota", nota.trim()); setNota(""); } }}>
        <input className={`${claseEntrada} flex-1`} placeholder="Escribe una nota, por ejemplo: subida de la universidad" value={nota} onChange={(e) => setNota(e.target.value)} />
        <Boton type="submit" disabled={!nota.trim()}><StickyNote size={16} /> Anotar</Boton>
      </form>
    </Panel>
  );
}

export function EnVivo({ abrirConexion }: { abrirConexion: (m: "real" | "sim") => void }) {
  const a = useAlmacen();
  const v = a.valores;
  const aj = a.ajustes;
  const u = unidades(aj);
  const e = a.estado;
  const avisoC = aj?.aviso_c ?? 100;
  const criticoC = aj?.critico_c ?? 106;

  if (!e.conectado && !e.conectando) {
    return (
      <div className="flex max-w-3xl flex-col gap-5">
        <Vacio titulo="Todavía no hay datos del motor"
          accion={<div className="flex flex-wrap gap-2">
            <Boton variante="primario" onClick={() => abrirConexion("real")}>Conectar el adaptador</Boton>
            <Boton onClick={() => abrirConexion("sim")}>Probar con el simulador</Boton>
          </div>}>
          Conecta el OBDLink EX al puerto OBD (abajo del volante) y a la laptop por USB, pon la llave en ON y presiona Conectar.
          Mientras llega el adaptador, el simulador reproduce las fallas de tu caso: ventilador que no entra, sensor en vapor, junta, patinaje y cable de arranque.
        </Vacio>
        {e.error && <p className="rounded-md bg-critico/10 px-4 py-3 text-critico">{e.error}</p>}
      </div>
    );
  }

  const s = a.serie;
  const velSerie = s.vel.map((x) => u.vel(x));
  const volt = v.volt;
  const motor = e.motor_encendido;
  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-5 xl:grid-cols-[minmax(320px,420px)_1fr]">
        <section className="flex flex-col items-center justify-center rounded-[10px] border border-linea bg-[radial-gradient(circle_at_50%_40%,#182d3c,#12232f_70%)] px-4 pb-4 pt-5">
          <Medidor valor={v.ect} aviso={avisoC} critico={criticoC} etiqueta="Temperatura del refrigerante" />
          <a href="#/conduccion" className="mt-3 inline-flex items-center gap-1.5 text-[14px] text-dato hover:underline">
            <Maximize2 size={15} /> Pantalla de conducción
          </a>
        </section>
        <section className="grid grid-cols-2 content-start gap-x-6 gap-y-5 rounded-[10px] border border-linea bg-tablero p-5 sm:grid-cols-3">
          <Lectura etiqueta="RPM" valor={v.rpm} unidad="rpm" />
          <Lectura etiqueta="Velocidad" valor={u.vel(v.vel)} unidad={u.velUnidad} />
          <Lectura etiqueta="Voltaje" valor={volt} unidad="V" decimales={1}
            estado={motor && volt != null && volt < 12.6 ? "aviso" : null} />
          <Lectura etiqueta="Carga" valor={v.carga} unidad="%" />
          <Lectura etiqueta="Acelerador" valor={v.tps} unidad="%" />
          <Lectura etiqueta="Presión de admisión" valor={v.map} unidad="kPa" />
          <Lectura etiqueta="Avance de encendido" valor={v.avance} unidad="°" />
          <Lectura etiqueta="Aire de admisión" valor={v.iat} unidad="°C" />
          <div className="flex flex-col border-l-2 border-linea pl-3">
            <span className="text-[13px] text-tenue">Mezcla banco 1 / 2</span>
            <span className="num text-[34px] font-semibold leading-tight">
              {[["stft1", "ltft1"], ["stft2", "ltft2"]].map(([c, l], i) => {
                const tot = v[c] != null && v[l] != null ? v[c] + v[l] : null;
                return (
                  <span key={c} className={tot != null && Math.abs(tot) > 15 ? "text-aviso" : tot == null ? "text-tenue/50" : ""}>
                    {i > 0 && <span className="mx-1 text-tenue">/</span>}
                    {tot == null ? "—" : `${tot > 0 ? "+" : ""}${tot.toFixed(1)}`}
                  </span>
                );
              })}
              <span className="ml-1 font-sans text-[14px] font-normal text-tenue">%</span>
            </span>
          </div>
          <div className="col-span-full text-[13px] text-tenue">
            {e.protocolo}{e.ciclo_s ? `, un ciclo completo cada ${e.ciclo_s} s` : ""}
          </div>
        </section>
      </div>

      <Eventos />

      <Panel titulo="Temperatura y velocidad, últimos 15 minutos">
        <GraficaVivo version={a.version} t={s.t} alto={260} unidadY="°C" unidadY2={u.velUnidad}
          umbrales={[{ valor: avisoC, color: COLORES.aviso }, { valor: criticoC, color: COLORES.critico }]}
          series={[
            { etiqueta: "Refrigerante °C", color: COLORES.dato, valores: s.ect, ancho: 2.5 },
            { etiqueta: `Velocidad ${u.velUnidad}`, color: COLORES.acero, eje: "y2", valores: velSerie, ancho: 1.5 },
          ]} />
      </Panel>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel titulo="RPM y carga">
          <GraficaVivo version={a.version} t={s.t} alto={200} unidadY="rpm" unidadY2="%"
            series={[
              { etiqueta: "RPM", color: COLORES.lila, valores: s.rpm },
              { etiqueta: "Carga %", color: COLORES.acero, eje: "y2", valores: s.carga, ancho: 1.5 },
            ]} />
        </Panel>
        <Panel titulo="Corrección de mezcla">
          <GraficaVivo version={a.version} t={s.t} alto={200} unidadY="%"
            umbrales={[{ valor: 10, color: COLORES.linea }, { valor: -10, color: COLORES.linea }]}
            series={[
              { etiqueta: "Corta B1", color: COLORES.dato, valores: s.stft1, ancho: 1.5 },
              { etiqueta: "Corta B2", color: COLORES.lila, valores: s.stft2, ancho: 1.5 },
              { etiqueta: "Larga B1", color: COLORES.menta, valores: s.ltft1 },
              { etiqueta: "Larga B2", color: COLORES.acero, valores: s.ltft2 },
            ]} />
        </Panel>
      </div>

      <Panel titulo="Alertas de esta sesión">
        {a.alertas.length === 0 ? (
          <p className="text-tenue">Sin alertas. Si algo se sale de lo normal aparecerá aquí y sonará un aviso.</p>
        ) : (
          <ul className="flex flex-col divide-y divide-linea">
            {a.alertas.slice(0, 12).map((al) => (
              <li key={al.id} className="flex gap-3 py-2">
                <span className={`num w-14 shrink-0 text-[15px] ${COLOR_NIVEL[al.nivel]}`}>
                  {new Date(al.recibida).toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit", hourCycle: "h23" })}
                </span>
                <span className="text-[14px]">{al.mensaje}</span>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
