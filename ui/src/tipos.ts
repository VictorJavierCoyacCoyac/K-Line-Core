export type Nivel = "info" | "aviso" | "critico";

export interface Estado {
  conectado: boolean;
  conectando: boolean;
  modo: "real" | "sim" | "reproduccion" | null;
  escenario: string | null;
  protocolo: string;
  puerto?: string;
  soportados?: string[];
  trayecto_id: number | null;
  motor_encendido: boolean;
  lecturas_s: number | null;
  ciclo_s: number | null;
  mil: boolean;
  dtcs: string[];
  pendientes: string[];
  error: string | null;
}

export interface Alerta {
  codigo: string;
  nivel: Nivel;
  mensaje: string;
  t: number | null;
}

export interface Pid {
  clave: string;
  comando: string;
  etiqueta: string;
  unidad: string;
  cada: number;
  minimo: number;
  maximo: number;
}

export interface Hallazgo {
  codigo: string;
  nivel: Nivel;
  titulo: string;
  detalle: string;
}

export interface Trayecto {
  id: number;
  inicio: string;
  fin: string | null;
  duracion_s: number;
  distancia_km: number;
  nombre: string;
  etiquetas: string[];
  modo: string;
  fuente: string;
  resumen: Record<string, number | null>;
  hallazgos: Hallazgo[];
}

export interface EventoReg {
  id: number;
  trayecto_id: number | null;
  t: number | null;
  tipo: string;
  nota: string;
  fecha?: string;
}

export interface TrayectoDetalle extends Trayecto {
  tabla: Record<string, (number | null)[]>;
  eventos: EventoReg[];
  alertas: (Alerta & { id: number; fecha: string })[];
}

export interface Ajustes {
  modo: string;
  puerto: string | null;
  protocolo: string | null;
  timeout: number;
  escenario: string;
  velocidad_sim: number;
  aviso_c: number;
  critico_c: number;
  distancia: "mi" | "km";
  carpeta_exportacion: string;
  exportar_al_terminar: boolean;
  segundos_para_cerrar: number;
  eficiencia_volumetrica: number;
  factor_consumo: number;
  precio_litro: number | null;
  vehiculo: { alias: string; vin: string; motor: string; cilindrada_l: number; transmision: string; protocolo_esperado: string };
}

export interface CodigoDTC {
  codigo: string;
  descripcion: string;
  transmision: boolean;
}

export interface Foto {
  id: number;
  fecha: string;
  protocolo: string;
  puerto: string;
  voltaje: number | null;
  mil: boolean;
  n_dtc: number;
  monitores: Record<string, string>;
  guardados: CodigoDTC[];
  pendientes: CodigoDTC[];
  freeze_frame: Record<string, number | string> | null;
  vin: string | null;
  soportados: string[];
  no_soportados: string[];
  en_vivo: Record<string, number | null>;
  notas: string[];
}

export interface Mantenimiento {
  id: number;
  titulo: string;
  detalle: string;
  prioridad: number;
  estado: "pendiente" | "hecho";
  fecha_hecho: string | null;
  millas: number | null;
  costo: number | null;
  nota: string;
}

export interface Carga {
  id: number;
  fecha: string;
  pesos: number | null;
  litros: number;
  millas_b: number | null;
  lleno: number;
  nota: string;
}
