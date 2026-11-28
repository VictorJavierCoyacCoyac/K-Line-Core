import { ArrowLeft } from "lucide-react";
import { unidades, useAlmacen } from "../almacen";

/** Pantalla para el tablero: un solo número enorme y el color del testigo. Nada que tocar. */
export function Conduccion() {
  const a = useAlmacen();
  const v = a.valores;
  const u = unidades(a.ajustes);
  const ect = v.ect;
  const avisoC = a.ajustes?.aviso_c ?? 100;
  const criticoC = a.ajustes?.critico_c ?? 106;
  const vapor = a.alertas.some((x) => x.codigo === "sensor_vapor" && Date.now() - x.recibida < 120000);
  const estado = ect == null ? "sin" : vapor || ect >= criticoC ? "critico" : ect >= avisoC ? "aviso" : "ok";
  const fondo = { sin: "bg-noche", ok: "bg-noche", aviso: "bg-[#2a1f05]", critico: "bg-[#3a0d0a]" }[estado];
  const color = { sin: "text-tenue", ok: "text-hielo", aviso: "text-aviso", critico: "text-critico" }[estado];
  const mensaje = {
    sin: a.estado.conectado ? "Esperando lectura de temperatura" : "Sin conexión con el auto",
    ok: "Temperatura normal",
    aviso: "Arriba de lo normal. Enciende el A/C para forzar los ventiladores.",
    critico: vapor ? "La temperatura cayó de golpe: el sensor puede estar en vapor. Orilla y apaga el motor."
      : "Orilla y apaga el motor. No abras el radiador en caliente.",
  }[estado];

  return (
    <div className={`flex h-full flex-col ${fondo} transition-colors`}>
      <div className="flex items-center justify-between px-5 py-3">
        <a href="#/vivo" className="inline-flex items-center gap-2 rounded-md px-2 py-1 text-tenue hover:text-hielo">
          <ArrowLeft size={18} /> Salir
        </a>
        <span className="text-[14px] text-tenue">
          {a.estado.trayecto_id ? `Grabando trayecto #${a.estado.trayecto_id}` : a.estado.conectado ? "Conectado" : "Sin conexión"}
        </span>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-2 px-4 text-center">
        <span className="text-[18px] text-tenue">Refrigerante</span>
        <span className={`num font-semibold leading-none ${color} ${estado === "critico" ? "parpadea" : ""}`} style={{ fontSize: "min(38vw, 46vh)" }}>
          {ect == null ? "—" : Math.round(ect)}
          <span className="align-top text-[0.22em] text-tenue">°C</span>
        </span>
        <p className={`max-w-[30ch] text-[clamp(18px,3vw,30px)] ${estado === "ok" || estado === "sin" ? "text-tenue" : color}`}>{mensaje}</p>
      </div>
      <div className="grid grid-cols-3 border-t border-linea">
        {[
          ["Velocidad", u.vel(v.vel), u.velUnidad, 0],
          ["RPM", v.rpm, "", 0],
          ["Voltaje", v.volt, "V", 1],
        ].map(([n, val, un, d]) => (
          <div key={n as string} className="flex flex-col items-center py-4">
            <span className="text-[15px] text-tenue">{n as string}</span>
            <span className="num text-[clamp(32px,6vw,60px)] font-semibold leading-tight">
              {val == null ? "—" : (val as number).toFixed(d as number)}
              <span className="ml-1 font-sans text-[16px] font-normal text-tenue">{un as string}</span>
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
