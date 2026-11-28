import { useEffect, useState } from "react";
import { Plug, Unplug } from "lucide-react";
import { api } from "../api";
import { almacen, useAlmacen } from "../almacen";
import { Boton, Campo, Dialogo, claseEntrada } from "./ui";

interface Puerto { puerto: string; descripcion: string; ftdi: boolean }

export function DialogoConexion({ abierto, alCerrar, modoInicial }: {
  abierto: boolean; alCerrar: () => void; modoInicial?: "real" | "sim";
}) {
  const a = useAlmacen();
  const aj = a.ajustes;
  const [modo, setModo] = useState<"real" | "sim" | "reproduccion">("real");
  const [escenario, setEscenario] = useState("sano");
  const [velocidad, setVelocidad] = useState(1);
  const [puerto, setPuerto] = useState("");
  const [protocolo, setProtocolo] = useState("");
  const [archivo, setArchivo] = useState("");
  const [puertos, setPuertos] = useState<Puerto[]>([]);
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    if (!abierto) return;
    setError("");
    setModo(modoInicial ?? ((aj?.modo as "real" | "sim") || "real"));
    setEscenario(aj?.escenario || "sano");
    setVelocidad(aj?.velocidad_sim || 1);
    setPuerto(aj?.puerto || "");
    setProtocolo(aj?.protocolo || "");
    api<Puerto[]>("/puertos").then(setPuertos).catch(() => setPuertos([]));
  }, [abierto, modoInicial, aj]);

  async function conectar() {
    setEnviando(true);
    setError("");
    try {
      await api("/conectar", "POST", {
        modo, escenario, velocidad, puerto: puerto || null, protocolo: protocolo || null, archivo: archivo || null,
      });
      await almacen.guardarAjustes({ modo, escenario, velocidad_sim: velocidad, puerto: puerto || null, protocolo: protocolo || null });
      alCerrar();
    } catch (e) {
      setError(String((e as Error).message));
    } finally {
      setEnviando(false);
    }
  }

  const ftdi = puertos.filter((p) => p.ftdi);
  return (
    <Dialogo titulo="Conectar" abierto={abierto} alCerrar={alCerrar}>
      <div className="flex flex-col gap-4">
        <div className="grid grid-cols-3 gap-1 rounded-lg bg-noche p-1" role="tablist">
          {([["real", "Adaptador"], ["sim", "Simulador"], ["reproduccion", "Reproducir CSV"]] as const).map(([m, n]) => (
            <button key={m} role="tab" aria-selected={modo === m} onClick={() => setModo(m)}
              className={`rounded-md px-2 py-1.5 text-[14px] ${modo === m ? "bg-tablero-2 text-hielo" : "text-tenue hover:text-hielo"}`}>
              {n}
            </button>
          ))}
        </div>

        {modo === "real" && (
          <>
            <Campo etiqueta="Puerto" ayuda={ftdi.length ? `Detectado: ${ftdi.map((p) => p.puerto).join(", ")} (OBDLink)` : "No veo el OBDLink. Conéctalo por USB; si no aparece, corre `k-line-core doctor`."}>
              <select className={claseEntrada} value={puerto} onChange={(e) => setPuerto(e.target.value)}>
                <option value="">Detectar automáticamente</option>
                {puertos.map((p) => <option key={p.puerto} value={p.puerto}>{p.puerto} — {p.descripcion}</option>)}
              </select>
            </Campo>
            <Campo etiqueta="Protocolo" ayuda="Tu TL 2003 usa línea K. Si la detección automática falla, prueba ISO 9141-2.">
              <select className={claseEntrada} value={protocolo} onChange={(e) => setProtocolo(e.target.value)}>
                <option value="">Automático</option>
                <option value="3">ISO 9141-2 (línea K)</option>
                <option value="4">KWP2000, inicio lento</option>
                <option value="5">KWP2000, inicio rápido</option>
              </select>
            </Campo>
            <p className="text-[14px] text-tenue">Pon la llave en ON (o enciende el motor) antes de conectar.</p>
          </>
        )}

        {modo === "sim" && (
          <>
            <Campo etiqueta="Escenario">
              <select className={claseEntrada} value={escenario} onChange={(e) => setEscenario(e.target.value)}>
                {Object.keys(a.escenarios).map((k) => <option key={k} value={k}>{k.replace(/_/g, " ")}</option>)}
              </select>
            </Campo>
            <p className="text-[14px] text-tenue">{a.escenarios[escenario]}</p>
            <Campo etiqueta={`Velocidad del tiempo: ×${velocidad}`}>
              <input type="range" min={1} max={30} step={1} value={velocidad} onChange={(e) => setVelocidad(Number(e.target.value))} />
            </Campo>
          </>
        )}

        {modo === "reproduccion" && (
          <Campo etiqueta="Ruta del CSV" ayuda="Un CSV exportado por K-Line Core o por escanner_tl.py.">
            <input className={claseEntrada} value={archivo} onChange={(e) => setArchivo(e.target.value)} placeholder="~/k-line-core-exportes/trayecto_0001.csv" />
          </Campo>
        )}

        {error && <p className="rounded-md bg-critico/10 px-3 py-2 text-[14px] text-critico">{error}</p>}
        <div className="flex justify-end gap-2">
          <Boton variante="fantasma" onClick={alCerrar}>Cancelar</Boton>
          <Boton variante="primario" onClick={conectar} disabled={enviando || (modo === "reproduccion" && !archivo)}>
            <Plug size={16} /> Conectar
          </Boton>
        </div>
      </div>
    </Dialogo>
  );
}

export function BotonConexion({ abrir }: { abrir: () => void }) {
  const a = useAlmacen();
  const [ocupado, setOcupado] = useState(false);
  if (a.estado.conectado || a.estado.conectando) {
    return (
      <Boton disabled={ocupado} onClick={async () => { setOcupado(true); try { await api("/desconectar", "POST"); } finally { setOcupado(false); } }}>
        <Unplug size={16} /> {a.estado.conectando ? "Conectando…" : "Desconectar"}
      </Boton>
    );
  }
  return <Boton variante="primario" onClick={abrir}><Plug size={16} /> Conectar</Boton>;
}
