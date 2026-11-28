import { CarBattery, Fan, Fuel, Thermometer } from "lucide-react";
import type { ReactNode } from "react";
import { useAlmacen } from "../almacen";

type EstadoTestigo = "apagado" | "ok" | "info" | "aviso" | "critico";

const COLOR: Record<EstadoTestigo, string> = {
  apagado: "text-apagado",
  ok: "text-ok testigo-on",
  info: "text-dato testigo-on",
  aviso: "text-aviso testigo-on",
  critico: "text-critico testigo-on parpadea",
};

function MotorIcono() {
  // Silueta clásica del testigo "check engine"
  return (
    <svg viewBox="0 0 32 24" width="30" height="22" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinejoin="round">
      <path d="M7 6h7V3h-4M14 3h4M18 6h5l2 3h3v-3h2v11h-2v-3h-3l-3 5H11l-3-3H5v3H2V9h3V6h2z" />
    </svg>
  );
}

function Testigo({ estado, etiqueta, titulo, children }: {
  estado: EstadoTestigo; etiqueta: string; titulo: string; children: ReactNode;
}) {
  return (
    <div className="flex w-[48px] flex-col items-center gap-1 sm:w-[64px]" title={titulo} aria-label={`${etiqueta}: ${titulo}`}>
      <div className={`flex h-7 items-center ${COLOR[estado]}`}>{children}</div>
      <span className={`text-[11px] leading-none sm:text-[12px] ${estado === "apagado" ? "text-tenue/70" : "text-hielo"}`}>{etiqueta}</span>
    </div>
  );
}

/** La fila de testigos: el color solo aparece cuando algo merece atención. */
export function Testigos() {
  const a = useAlmacen();
  const v = a.valores;
  const aj = a.ajustes;
  const activo = a.estado.conectado;
  const ect = v.ect;
  const avisoC = aj?.aviso_c ?? 100;
  const criticoC = aj?.critico_c ?? 106;
  const recientes = a.alertas.filter((x) => Date.now() - x.recibida < 5 * 60 * 1000);
  const hay = (codigo: string) => recientes.some((x) => x.codigo === codigo || x.codigo.startsWith(codigo));

  const temp: EstadoTestigo = !activo || ect == null ? "apagado"
    : hay("sensor_vapor") || ect >= criticoC ? "critico" : ect >= avisoC ? "aviso" : "apagado";
  const trans: EstadoTestigo = !activo ? "apagado"
    : a.estado.dtcs.concat(a.estado.pendientes).some((c) => c.startsWith("P07")) || hay("patinaje") || hay("transmision") ? "aviso" : "apagado";
  const carga: EstadoTestigo = !activo ? "apagado" : hay("carga_baja") || hay("sobrecarga") ? "aviso" : "apagado";
  const mezcla: EstadoTestigo = !activo ? "apagado" : hay("mezcla_b") ? "aviso" : "apagado";
  const ventiladorOn = a.ventilador === "on";

  return (
    <div className="flex items-end gap-0.5 sm:gap-1" role="group" aria-label="Testigos">
      <Testigo estado={activo && a.estado.mil ? "aviso" : "apagado"} etiqueta="Motor"
        titulo={a.estado.mil ? "La computadora encendió el check engine" : "Check engine apagado"}>
        <MotorIcono />
      </Testigo>
      <Testigo estado={temp} etiqueta="Temp." titulo={ect != null ? `${Math.round(ect)} °C` : "Sin lectura"}>
        <Thermometer size={24} strokeWidth={2.2} />
      </Testigo>
      <Testigo estado={trans} etiqueta="Trans." titulo="Reemplaza al indicador D5: códigos P07xx o patinaje">
        <span className="num rounded-[5px] border-2 border-current px-1 text-[15px] font-bold leading-[18px]">D5</span>
      </Testigo>
      <Testigo estado={carga} etiqueta="Carga" titulo="Voltaje del alternador">
        <CarBattery size={24} strokeWidth={2.2} />
      </Testigo>
      <Testigo estado={mezcla} etiqueta="Mezcla" titulo="Corrección de combustible">
        <Fuel size={22} strokeWidth={2.2} />
      </Testigo>
      <Testigo estado={activo && ventiladorOn ? "info" : "apagado"} etiqueta="Ventil."
        titulo={ventiladorOn ? "Marcaste que el ventilador del radiador encendió" : "Ventilador sin marcar"}>
        <Fan size={23} strokeWidth={2.2} />
      </Testigo>
    </div>
  );
}
