/** Medidor de temperatura al estilo del tablero: arco de 240°, marcas C y H, zonas de aviso y crítico. */
const CX = 150;
const CY = 150;
const R = 118;
const INI = 150;
const BARRIDO = 240;

function punto(angulo: number, r: number) {
  const rad = (angulo * Math.PI) / 180;
  return [CX + r * Math.cos(rad), CY + r * Math.sin(rad)];
}

function arco(a1: number, a2: number, r: number) {
  const [x1, y1] = punto(a1, r);
  const [x2, y2] = punto(a2, r);
  const grande = a2 - a1 > 180 ? 1 : 0;
  return `M ${x1} ${y1} A ${r} ${r} 0 ${grande} 1 ${x2} ${y2}`;
}

export function Medidor({ valor, minimo = 40, maximo = 130, aviso = 100, critico = 106, unidad = "°C", etiqueta }: {
  valor: number | null | undefined; minimo?: number; maximo?: number; aviso?: number; critico?: number;
  unidad?: string; etiqueta: string;
}) {
  const ang = (v: number) => INI + ((Math.min(Math.max(v, minimo), maximo) - minimo) / (maximo - minimo)) * BARRIDO;
  const v = valor ?? minimo;
  const estado = valor == null ? "sin" : valor >= critico ? "critico" : valor >= aviso ? "aviso" : "ok";
  const colorAguja = { sin: "#2b4455", ok: "#dceaf3", aviso: "#ffb020", critico: "#ff4d3d" }[estado];
  const marcas = [];
  for (let t = minimo; t <= maximo; t += 5) {
    const mayor = t % 30 === 10 || t === minimo || t === maximo;
    const [x1, y1] = punto(ang(t), R - 4);
    const [x2, y2] = punto(ang(t), R - (mayor ? 20 : 11));
    marcas.push(<line key={t} x1={x1} y1={y1} x2={x2} y2={y2} stroke={t >= critico ? "#ff4d3d" : t >= aviso ? "#ffb020" : "#87a0b0"} strokeWidth={mayor ? 3 : 1.6} />);
  }
  const etiquetas = [70, 100].map((t) => {
    const [x, y] = punto(ang(t), R - 38);
    return <text key={t} x={x} y={y + 5} textAnchor="middle" className="num" fontSize="16" fill="#87a0b0">{t}</text>;
  });
  const [cx, cy] = punto(INI - 8, R + 4);
  const [hx, hy] = punto(INI + BARRIDO + 8, R + 4);

  return (
    <figure className="m-0 flex flex-col items-center">
      <svg viewBox="0 0 300 232" className="w-full max-w-[380px]" role="img" aria-label={`${etiqueta}: ${valor == null ? "sin lectura" : `${Math.round(valor)} ${unidad}`}`}>
        <path d={arco(INI, INI + BARRIDO, R)} stroke="#233b4b" strokeWidth="8" fill="none" strokeLinecap="round" />
        <path d={arco(ang(aviso), ang(critico), R)} stroke="#ffb020" strokeWidth="8" fill="none" opacity="0.85" />
        <path d={arco(ang(critico), INI + BARRIDO, R)} stroke="#ff4d3d" strokeWidth="8" fill="none" strokeLinecap="round" opacity="0.9" />
        {marcas}
        {etiquetas}
        <text x={cx} y={cy + 4} fontSize="20" fill="#7fd3ff" fontWeight="600" textAnchor="middle">C</text>
        <text x={hx} y={hy + 4} fontSize="20" fill="#ff4d3d" fontWeight="600" textAnchor="middle">H</text>
        <g style={{ transform: `rotate(${ang(v) - 90}deg)`, transformOrigin: `${CX}px ${CY}px`, transition: "transform 0.5s ease-out" }}>
          <path d={`M ${CX - 4} ${CY} L ${CX} ${CY - R + 14} L ${CX + 4} ${CY} Z`} fill={colorAguja} transform={`rotate(180 ${CX} ${CY})`} />
        </g>
        <circle cx={CX} cy={CY} r="11" fill="#182d3c" stroke={colorAguja} strokeWidth="3" />
        <text x={CX} y={CY + 64} textAnchor="middle" className="num" fontSize="56" fontWeight="600"
          fill={estado === "sin" ? "#87a0b0" : estado === "ok" ? "#dceaf3" : colorAguja}>
          {valor == null ? "—" : Math.round(valor)}
          <tspan fontSize="22" fill="#87a0b0" dx="4">{unidad}</tspan>
        </text>
      </svg>
      <figcaption className="-mt-1 text-[14px] text-tenue">{etiqueta}</figcaption>
    </figure>
  );
}
