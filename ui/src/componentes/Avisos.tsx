import { TriangleAlert, X } from "lucide-react";
import { almacen, useAlmacen } from "../almacen";

/** Avisos emergentes: los críticos se quedan más tiempo y usan el rojo del testigo. */
export function Avisos() {
  const a = useAlmacen();
  if (!a.avisosVisibles.length) return null;
  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-40 flex w-[min(420px,calc(100vw-2rem))] flex-col gap-2" aria-live="assertive">
      {a.avisosVisibles.map((al) => (
        <div key={al.id}
          className={`pointer-events-auto flex gap-3 rounded-lg border bg-tablero-2 p-3 shadow-xl ${al.nivel === "critico" ? "border-critico" : "border-aviso/70"}`}>
          <TriangleAlert size={20} className={`mt-0.5 shrink-0 ${al.nivel === "critico" ? "text-critico" : "text-aviso"}`} />
          <p className="flex-1 text-[14px]">{al.mensaje}</p>
          <button aria-label="Cerrar aviso" className="self-start text-tenue hover:text-hielo" onClick={() => almacen.cerrarAviso(al.id)}>
            <X size={16} />
          </button>
        </div>
      ))}
    </div>
  );
}
