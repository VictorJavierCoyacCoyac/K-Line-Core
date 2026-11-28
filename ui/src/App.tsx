import { useEffect, useState } from "react";
import { Activity, CarFront, ClipboardList, Fuel, HeartPulse, Route, Settings, Stethoscope, Volume2, VolumeX } from "lucide-react";
import { almacen, useAlmacen } from "./almacen";
import { Avisos } from "./componentes/Avisos";
import { BotonConexion, DialogoConexion } from "./componentes/Conexion";
import { Testigos } from "./componentes/Testigos";
import { fmtDuracion } from "./componentes/ui";
import { Ajustes } from "./paginas/Ajustes";
import { Conduccion } from "./paginas/Conduccion";
import { Consumo } from "./paginas/Consumo";
import { Diagnostico } from "./paginas/Diagnostico";
import { EnVivo } from "./paginas/EnVivo";
import { Mantenimiento } from "./paginas/Mantenimiento";
import { Salud } from "./paginas/Salud";
import { Trayectos } from "./paginas/Trayectos";

const NAV = [
  { ruta: "vivo", nombre: "En vivo", icono: Activity },
  { ruta: "conduccion", nombre: "Conducción", icono: CarFront },
  { ruta: "diagnostico", nombre: "Diagnóstico", icono: Stethoscope },
  { ruta: "trayectos", nombre: "Trayectos", icono: Route },
  { ruta: "salud", nombre: "Salud del auto", icono: HeartPulse },
  { ruta: "consumo", nombre: "Consumo", icono: Fuel },
  { ruta: "mantenimiento", nombre: "Mantenimiento", icono: ClipboardList },
  { ruta: "ajustes", nombre: "Ajustes", icono: Settings },
];

export function useRuta(): string[] {
  const [hash, setHash] = useState(window.location.hash);
  useEffect(() => {
    const f = () => setHash(window.location.hash);
    window.addEventListener("hashchange", f);
    return () => window.removeEventListener("hashchange", f);
  }, []);
  const partes = hash.replace(/^#\/?/, "").split("/").filter(Boolean);
  return partes.length ? partes : ["vivo"];
}

export function ir(ruta: string) {
  window.location.hash = `#/${ruta}`;
}

function EstadoConexion() {
  const a = useAlmacen();
  const e = a.estado;
  const [, tic] = useState(0);
  useEffect(() => {
    const id = setInterval(() => tic((x) => x + 1), 1000);
    return () => clearInterval(id);
  }, []);
  let texto = "Sin conexión";
  let color = "bg-apagado";
  if (!a.wsAbierto) { texto = "Reconectando con K-Line Core…"; color = "bg-aviso"; }
  else if (e.conectando) { texto = "Conectando…"; color = "bg-aviso"; }
  else if (e.conectado) {
    color = "bg-ok";
    texto = e.modo === "sim" ? `Simulador: ${e.escenario?.replace(/_/g, " ")}` : e.modo === "reproduccion" ? "Reproduciendo CSV" : `OBDLink en ${e.puerto || "USB"}`;
  } else if (e.error) { texto = "Error de conexión"; color = "bg-critico"; }
  return (
    <div className="flex min-w-0 flex-col items-end overflow-hidden text-right">
      <span className="flex items-center gap-2 text-[14px]">
        <span className={`h-2.5 w-2.5 shrink-0 rounded-full ${color}`} />
        <span className="hidden truncate sm:inline">{texto}</span>
      </span>
      <span className="hidden max-w-[48ch] truncate text-[13px] text-tenue sm:block">
        {e.conectado
          ? e.trayecto_id ? `Grabando trayecto #${e.trayecto_id}, ${fmtDuracion(a.serie.t.at(-1) ?? 0)}` : e.motor_encendido ? "Motor encendido" : "Esperando que arranque el motor"
          : e.error ? e.error : "Conecta el adaptador o usa el simulador"}
        {e.conectado && e.lecturas_s ? `, ${e.lecturas_s} lecturas/s` : ""}
      </span>
    </div>
  );
}

export function App() {
  const a = useAlmacen();
  const ruta = useRuta();
  const [dialogo, setDialogo] = useState<null | "real" | "sim">(null);
  useEffect(() => { almacen.iniciar(); }, []);

  if (ruta[0] === "conduccion") return <Conduccion />;

  let pagina;
  switch (ruta[0]) {
    case "diagnostico": pagina = <Diagnostico />; break;
    case "trayectos": pagina = <Trayectos ruta={ruta.slice(1)} />; break;
    case "salud": pagina = <Salud />; break;
    case "consumo": pagina = <Consumo />; break;
    case "mantenimiento": pagina = <Mantenimiento />; break;
    case "ajustes": pagina = <Ajustes />; break;
    default: pagina = <EnVivo abrirConexion={(m) => setDialogo(m)} />;
  }

  return (
    <div className="flex h-full">
      <nav className="flex w-[68px] shrink-0 flex-col border-r border-linea bg-tablero lg:w-[212px]" aria-label="Secciones">
        <a href="#/vivo" className="flex items-center gap-2.5 px-4 py-5">
          <img src="./icono.svg" alt="" className="h-8 w-8" />
          <span className="hidden font-display text-[21px] font-semibold leading-none lg:block">K-Line Core</span>
        </a>
        <ul className="flex flex-col gap-0.5 px-2">
          {NAV.map(({ ruta: r, nombre, icono: Icono }) => {
            const activa = ruta[0] === r || (r === "vivo" && !NAV.some((n) => n.ruta === ruta[0]));
            return (
              <li key={r}>
                <a href={`#/${r}`} aria-current={activa ? "page" : undefined}
                  className={`flex items-center gap-3 rounded-md px-3 py-2.5 text-[15px] ${activa ? "bg-tablero-2 text-hielo" : "text-tenue hover:bg-tablero-2/60 hover:text-hielo"}`}>
                  <Icono size={19} className={activa ? "text-dato" : ""} />
                  <span className="hidden lg:inline">{nombre}</span>
                </a>
              </li>
            );
          })}
        </ul>
        <div className="mt-auto hidden px-4 py-4 text-[13px] text-tenue lg:block">
          {a.ajustes?.vehiculo.alias}
          <br />
          {a.ajustes?.vehiculo.motor}
        </div>
      </nav>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-b border-linea bg-tablero/60 px-5 py-3">
          <Testigos />
          <div className="flex w-full min-w-0 items-center justify-end gap-3 sm:w-auto">
            <EstadoConexion />
            <button className="rounded-md p-2 text-tenue hover:bg-tablero-2 hover:text-hielo" onClick={() => almacen.alternarSonido()}
              aria-label={a.sonido ? "Silenciar alertas" : "Activar sonido de alertas"} title={a.sonido ? "Silenciar alertas" : "Activar sonido"}>
              {a.sonido ? <Volume2 size={19} /> : <VolumeX size={19} />}
            </button>
            <BotonConexion abrir={() => setDialogo("real")} />
          </div>
        </header>
        <main className="flex-1 overflow-y-auto px-5 py-5 lg:px-8">{pagina}</main>
      </div>

      <DialogoConexion abierto={dialogo !== null} modoInicial={dialogo ?? undefined} alCerrar={() => setDialogo(null)} />
      <Avisos />
    </div>
  );
}
