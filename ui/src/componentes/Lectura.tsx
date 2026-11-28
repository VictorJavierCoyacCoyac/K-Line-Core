export function Lectura({ etiqueta, valor, unidad, decimales = 0, estado }: {
  etiqueta: string; valor: number | null | undefined; unidad: string; decimales?: number;
  estado?: "aviso" | "critico" | null;
}) {
  const color = estado === "critico" ? "text-critico" : estado === "aviso" ? "text-aviso" : "text-hielo";
  return (
    <div className="flex flex-col border-l-2 border-linea pl-3">
      <span className="text-[13px] text-tenue">{etiqueta}</span>
      <span className={`num text-[34px] font-semibold leading-tight ${valor == null ? "text-tenue/50" : color}`}>
        {valor == null ? "—" : valor.toLocaleString("es-MX", { minimumFractionDigits: decimales, maximumFractionDigits: decimales })}
        <span className="ml-1 font-sans text-[14px] font-normal text-tenue">{unidad}</span>
      </span>
    </div>
  );
}
