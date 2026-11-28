import { useSyncExternalStore } from "react";
import { api, guardarLocal, leerLocal } from "./api";
import type { Ajustes, Alerta, Estado, Pid } from "./tipos";

const CLAVES_SERIE = ["ect", "vel", "rpm", "volt", "carga", "tps", "stft1", "stft2", "ltft1", "ltft2"] as const;
type ClaveSerie = (typeof CLAVES_SERIE)[number];
const VENTANA_S = 15 * 60;

export interface AlertaUI extends Alerta {
  id: number;
  recibida: number;
}

const ESTADO_VACIO: Estado = {
  conectado: false, conectando: false, modo: null, escenario: null, protocolo: "", trayecto_id: null,
  motor_encendido: false, lecturas_s: null, ciclo_s: null, mil: false, dtcs: [], pendientes: [], error: null,
};

class Almacen {
  version = 0;
  wsAbierto = false;
  estado: Estado = ESTADO_VACIO;
  valores: Record<string, number> = {};
  ajustes: Ajustes | null = null;
  catalogo: Pid[] = [];
  escenarios: Record<string, string> = {};
  tiposEvento: Record<string, string> = {};
  serie: { t: number[] } & Record<ClaveSerie, (number | null)[]> = this.serieVacia();
  alertas: AlertaUI[] = [];
  avisosVisibles: AlertaUI[] = [];
  ultimoTrayectoCerrado: number | null = null;
  ventilador: "on" | "off" | null = null;
  sonido = leerLocal("klc.sonido", true);
  private t0: number | null = null;
  private oyentes = new Set<() => void>();
  private idAlerta = 0;

  private serieVacia() {
    const s: Record<string, (number | null)[]> & { t: number[] } = { t: [] };
    for (const c of CLAVES_SERIE) s[c] = [];
    return s as { t: number[] } & Record<ClaveSerie, (number | null)[]>;
  }

  suscribir = (fn: () => void) => {
    this.oyentes.add(fn);
    return () => this.oyentes.delete(fn);
  };

  instantanea = () => this.version;

  avisar() {
    this.version++;
    this.oyentes.forEach((f) => f());
  }

  private iniciado = false;

  async iniciar() {
    if (this.iniciado) return;
    this.iniciado = true;
    await this.recargar();
    this.abrirWS();
  }

  async recargar() {
    try {
      const d = await api<{
        estado: Estado; valores: Record<string, number>; alertas: Alerta[]; catalogo: Pid[];
        escenarios: Record<string, string>; tipos_evento: Record<string, string>; ajustes: Ajustes;
      }>("/estado");
      this.estado = d.estado;
      this.valores = d.valores || {};
      this.catalogo = d.catalogo;
      this.escenarios = d.escenarios;
      this.tiposEvento = d.tipos_evento;
      this.ajustes = d.ajustes;
      this.alertas = d.alertas.map((a) => ({ ...a, id: ++this.idAlerta, recibida: Date.now() })).reverse();
      this.avisar();
    } catch {
      /* el servidor aún no responde; el WebSocket reintentará */
    }
  }

  private abrirWS() {
    const url = new URL("./ws", window.location.href);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(url);
    ws.onopen = () => {
      this.wsAbierto = true;
      this.avisar();
    };
    ws.onclose = () => {
      this.wsAbierto = false;
      this.avisar();
      setTimeout(() => this.abrirWS(), 1500);
    };
    ws.onmessage = (ev) => this.mensaje(JSON.parse(ev.data));
  }

  private mensaje(m: any) {
    switch (m.tipo) {
      case "estado":
        if (m.estado.conectando && !this.estado.conectado) this.limpiarSerie();
        this.estado = { ...this.estado, ...m.estado };
        break;
      case "muestra":
        this.estado = { ...this.estado, ...m.estado };
        this.valores = m.valores;
        this.agregarMuestra(m.t, m.valores, m.nuevos);
        for (const a of m.alertas as Alerta[]) this.nuevaAlerta(a);
        break;
      case "trayecto_cerrado":
        this.ultimoTrayectoCerrado = m.trayecto.id;
        break;
      case "evento":
        if (m.evento.tipo === "ventilador_on") this.ventilador = "on";
        if (m.evento.tipo === "ventilador_off") this.ventilador = "off";
        break;
      case "foto":
        this.estado = { ...this.estado, mil: m.foto.mil };
        break;
    }
    this.avisar();
  }

  private limpiarSerie() {
    this.ventilador = null;
    this.serie = this.serieVacia();
    this.t0 = null;
  }

  private agregarMuestra(t: number, valores: Record<string, number>, nuevos: string[]) {
    if (this.t0 === null) this.t0 = t;
    const s = this.serie;
    s.t.push(t - this.t0);
    for (const c of CLAVES_SERIE) s[c].push(nuevos.includes(c) ? valores[c] ?? null : null);
    const limite = s.t[s.t.length - 1] - VENTANA_S;
    let quitar = 0;
    while (quitar < s.t.length && s.t[quitar] < limite) quitar++;
    if (quitar > 0) {
      s.t.splice(0, quitar);
      for (const c of CLAVES_SERIE) s[c].splice(0, quitar);
    }
  }

  private nuevaAlerta(a: Alerta) {
    const ui: AlertaUI = { ...a, id: ++this.idAlerta, recibida: Date.now() };
    this.alertas = [ui, ...this.alertas].slice(0, 100);
    this.avisosVisibles = [ui, ...this.avisosVisibles.filter((x) => x.codigo !== a.codigo)].slice(0, window.innerWidth < 640 ? 2 : 4);
    if (this.sonido) pitido(a.nivel === "critico" ? 3 : 1);
    const id = ui.id;
    setTimeout(() => {
      this.avisosVisibles = this.avisosVisibles.filter((x) => x.id !== id);
      this.avisar();
    }, a.nivel === "critico" ? 20000 : 9000);
  }

  cerrarAviso(id: number) {
    this.avisosVisibles = this.avisosVisibles.filter((x) => x.id !== id);
    this.avisar();
  }

  alternarSonido() {
    this.sonido = !this.sonido;
    guardarLocal("klc.sonido", this.sonido);
    this.avisar();
  }

  async guardarAjustes(cambios: Partial<Ajustes>) {
    this.ajustes = await api<Ajustes>("/ajustes", "PUT", cambios);
    this.avisar();
  }
}

let contextoAudio: AudioContext | null = null;
function pitido(veces: number) {
  try {
    contextoAudio = contextoAudio || new AudioContext();
    const ctx = contextoAudio;
    for (let i = 0; i < veces; i++) {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.frequency.value = veces > 1 ? 1180 : 880;
      g.gain.value = 0.08;
      osc.connect(g).connect(ctx.destination);
      const ini = ctx.currentTime + i * 0.22;
      osc.start(ini);
      osc.stop(ini + 0.14);
    }
  } catch {
    /* sin audio disponible */
  }
}

export const almacen = new Almacen();

export function useAlmacen() {
  useSyncExternalStore(almacen.suscribir, almacen.instantanea);
  return almacen;
}

/** Conversión de velocidad/distancia según la preferencia (el TL 2003 usa millas). */
export function unidades(aj: Ajustes | null) {
  const mi = (aj?.distancia ?? "mi") === "mi";
  return {
    mi,
    vel: (kmh: number | null | undefined) => (kmh == null ? null : mi ? kmh / 1.609344 : kmh),
    velUnidad: mi ? "mph" : "km/h",
    dist: (km: number | null | undefined) => (km == null ? null : mi ? km / 1.609344 : km),
    distUnidad: mi ? "mi" : "km",
  };
}
