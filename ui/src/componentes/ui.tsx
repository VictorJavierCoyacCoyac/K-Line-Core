import type { ButtonHTMLAttributes, ReactNode } from "react";
import type { Nivel } from "../tipos";

type Variante = "primario" | "normal" | "peligro" | "fantasma";

const VARIANTES: Record<Variante, string> = {
  primario: "bg-dato text-noche font-semibold hover:bg-[#a6e2ff] disabled:bg-apagado disabled:text-tenue",
  normal: "bg-tablero-2 border border-linea hover:border-tenue disabled:opacity-50",
  peligro: "border border-critico/60 text-critico hover:bg-critico/10 disabled:opacity-40",
  fantasma: "text-tenue hover:text-hielo hover:bg-tablero-2",
};

export function Boton({
  variante = "normal", className = "", children, ...resto
}: ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante }) {
  return (
    <button
      {...resto}
      className={`inline-flex items-center justify-center gap-2 rounded-md px-3.5 py-2 text-[14px] transition-colors disabled:cursor-not-allowed ${VARIANTES[variante]} ${className}`}
    >
      {children}
    </button>
  );
}

export function Panel({ titulo, accion, children, className = "" }: {
  titulo?: ReactNode; accion?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`rounded-[10px] border border-linea bg-tablero ${className}`}>
      {(titulo || accion) && (
        <header className="flex items-center justify-between gap-3 border-b border-linea px-4 py-2.5">
          <h2 className="font-display text-[17px] font-semibold tracking-wide">{titulo}</h2>
          {accion}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  );
}

export const COLOR_NIVEL: Record<Nivel, string> = {
  critico: "text-critico",
  aviso: "text-aviso",
  info: "text-ok",
};

const NOMBRE_NIVEL: Record<Nivel, string> = { critico: "Crítico", aviso: "Aviso", info: "Bien" };

export function Insignia({ nivel }: { nivel: Nivel }) {
  const fondo = { critico: "bg-critico/15", aviso: "bg-aviso/15", info: "bg-ok/15" }[nivel];
  return (
    <span className={`inline-flex shrink-0 items-center gap-1.5 rounded px-2 py-0.5 text-[13px] font-medium ${fondo} ${COLOR_NIVEL[nivel]}`}>
      <span className="h-1.5 w-1.5 rounded-full bg-current" />
      {NOMBRE_NIVEL[nivel]}
    </span>
  );
}

export function Campo({ etiqueta, ayuda, children }: { etiqueta: string; ayuda?: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1.5">
      <span className="text-[14px] text-tenue">{etiqueta}</span>
      {children}
      {ayuda && <span className="text-[13px] text-tenue/80">{ayuda}</span>}
    </label>
  );
}

export const claseEntrada =
  "rounded-md border border-linea bg-noche px-3 py-2 text-[15px] outline-none focus:border-dato placeholder:text-tenue/60";

export function Vacio({ titulo, children, accion }: { titulo: string; children?: ReactNode; accion?: ReactNode }) {
  return (
    <div className="flex flex-col items-start gap-3 rounded-[10px] border border-dashed border-linea px-6 py-8">
      <h3 className="font-display text-xl font-semibold">{titulo}</h3>
      {children && <div className="max-w-[62ch] text-tenue">{children}</div>}
      {accion}
    </div>
  );
}

export function Dialogo({ titulo, abierto, alCerrar, children }: {
  titulo: string; abierto: boolean; alCerrar: () => void; children: ReactNode;
}) {
  if (!abierto) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4" onMouseDown={alCerrar}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={titulo}
        className="w-full max-w-lg rounded-xl border border-linea bg-tablero shadow-2xl"
        onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => e.key === "Escape" && alCerrar()}
      >
        <header className="border-b border-linea px-5 py-3">
          <h2 className="font-display text-xl font-semibold">{titulo}</h2>
        </header>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function fmtNum(v: number | null | undefined, dec = 0, unidad = "") {
  if (v == null || Number.isNaN(v)) return "—";
  return `${v.toLocaleString("es-MX", { minimumFractionDigits: dec, maximumFractionDigits: dec })}${unidad}`;
}

export function fmtFecha(iso: string | null | undefined) {
  if (!iso) return "—";
  const d = new Date(iso);
  return d.toLocaleString("es-MX", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function fmtDuracion(s: number | null | undefined) {
  if (s == null) return "—";
  const m = Math.floor(s / 60);
  const seg = Math.round(s % 60);
  return m >= 60 ? `${Math.floor(m / 60)} h ${m % 60} min` : `${m}:${String(seg).padStart(2, "0")}`;
}
