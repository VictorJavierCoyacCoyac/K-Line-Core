"""Base de datos SQLite de K-Line Core: trayectos, muestras, eventos, alertas, códigos, cargas y mantenimiento."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS trayecto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    inicio TEXT NOT NULL,
    fin TEXT,
    t0 REAL NOT NULL,
    duracion_s REAL DEFAULT 0,
    distancia_km REAL DEFAULT 0,
    nombre TEXT DEFAULT '',
    etiquetas TEXT DEFAULT '',
    modo TEXT DEFAULT '',
    fuente TEXT DEFAULT '',
    resumen TEXT DEFAULT '{}',
    hallazgos TEXT DEFAULT '[]'
);
CREATE TABLE IF NOT EXISTS muestra (
    trayecto_id INTEGER NOT NULL,
    t REAL NOT NULL,
    clave TEXT NOT NULL,
    valor REAL
);
CREATE INDEX IF NOT EXISTS idx_muestra_trayecto ON muestra(trayecto_id, t);
CREATE TABLE IF NOT EXISTS evento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trayecto_id INTEGER,
    t REAL,
    fecha TEXT NOT NULL,
    tipo TEXT NOT NULL,
    nota TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS alerta (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trayecto_id INTEGER,
    t REAL,
    fecha TEXT NOT NULL,
    nivel TEXT NOT NULL,
    codigo TEXT NOT NULL,
    mensaje TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS dtc_foto (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    datos TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS carga (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fecha TEXT NOT NULL,
    pesos REAL,
    litros REAL NOT NULL,
    millas_b REAL,
    lleno INTEGER DEFAULT 0,
    nota TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS mantenimiento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL,
    detalle TEXT DEFAULT '',
    prioridad INTEGER DEFAULT 2,
    estado TEXT DEFAULT 'pendiente',
    fecha_hecho TEXT,
    millas REAL,
    costo REAL,
    nota TEXT DEFAULT '',
    creado TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT);
"""

# Pendientes reales del caso, para que la bitácora no empiece vacía.
MANTENIMIENTO_INICIAL = [
    ("Revisar el recall de la bolsa de aire Takata por VIN",
     "Los 3.2TL 2002-2003 están en la lista 'No conducir' de NHTSA/Honda (inflador Alpha del conductor). "
     "Consulta tu VIN en nhtsa.gov/recalls o en una agencia Honda/Acura. La reparación es gratuita.", 1),
    ("Ventilador del radiador: Fan Switch A / conector / relé",
     "El ventilador no entra por temperatura (con el A/C sí gira). Limpia el conector, haz la prueba de puente "
     "y reemplaza el interruptor si corresponde. Después purga el aire del sistema.", 1),
    ("Purgar el aire del sistema de enfriamiento",
     "Después de cambiar el interruptor o de rellenar: radiador lleno en frío, motor en ralentí con el tapón "
     "abierto hasta que dejen de salir burbujas y entre el ventilador.", 1),
    ("Vigilar señales de junta de cabeza tras el calentamiento del 26-nov",
     "Baja de refrigerante con el sistema ya reparado, humo blanco dulce por el escape, burbujas en el depósito "
     "o manguera dura recién arrancado en frío → prueba de CO2 y compresión.", 2),
    ("Juntas de tapas de punterías y sellos de bujías (fuga de aceite)",
     "La fuga ya empapó dos veces el cable de arranque. Cambiar el juego completo; la tapa trasera requiere "
     "quitar el múltiple de admisión superior.", 2),
    ("Cambiar el foco del indicador D5",
     "No enciende ni en la prueba de llave ON. Sin él no ves el aviso de falla de transmisión (K-Line Core lo "
     "reemplaza alertando códigos P07xx). Aprovecha para cambiar los demás focos del tablero.", 2),
    ("Revisar el ATF (aceite de transmisión)",
     "Motor caliente, en plano: debe verse rojo y sin olor a quemado. Usar solo Honda ATF DW-1, cambio en 2-3 "
     "vaciados y rellenados.", 3),
    ("Confirmar cuándo se cambió la banda de distribución y la bomba de agua",
     "Honda indica aprox. cada 105,000 millas. La bomba la mueve la banda: cambiarlas juntas.", 3),
]


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


class BaseDatos:
    def __init__(self, ruta: str | Path):
        self.ruta = Path(ruta)
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self.con = sqlite3.connect(str(self.ruta), check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        with self._lock:
            self.con.executescript(ESQUEMA)
            self.con.execute("PRAGMA journal_mode=WAL")
            self._sembrar()
            self.con.commit()

    def cerrar(self):
        with self._lock:
            self.con.close()

    def _sembrar(self):
        hecho = self.con.execute("SELECT v FROM meta WHERE k='sembrado'").fetchone()
        if hecho:
            return
        for titulo, detalle, prio in MANTENIMIENTO_INICIAL:
            self.con.execute(
                "INSERT INTO mantenimiento(titulo, detalle, prioridad, creado) VALUES (?,?,?,?)",
                (titulo, detalle, prio, ahora()))
        self.con.execute("INSERT INTO meta(k, v) VALUES ('sembrado', '1')")

    def _filas(self, sql: str, params=()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self.con.execute(sql, params).fetchall()]

    def _ejecutar(self, sql: str, params=()) -> int:
        with self._lock:
            cur = self.con.execute(sql, params)
            self.con.commit()
            return cur.lastrowid

    # ------------------------------------------------------------------ trayectos
    def crear_trayecto(self, t0: float, modo: str, fuente: str, inicio: str | None = None) -> int:
        return self._ejecutar(
            "INSERT INTO trayecto(inicio, t0, modo, fuente) VALUES (?,?,?,?)",
            (inicio or ahora(), t0, modo, fuente))

    def agregar_muestras(self, trayecto_id: int, filas: list[tuple[float, dict]]) -> None:
        datos = [(trayecto_id, t, k, v) for t, vals in filas for k, v in vals.items() if v is not None]
        if not datos:
            return
        with self._lock:
            self.con.executemany("INSERT INTO muestra(trayecto_id, t, clave, valor) VALUES (?,?,?,?)", datos)
            self.con.commit()

    def cerrar_trayecto(self, trayecto_id: int, resumen: dict, hallazgos: list[dict]) -> None:
        self._ejecutar(
            "UPDATE trayecto SET fin=?, duracion_s=?, distancia_km=?, resumen=?, hallazgos=? WHERE id=?",
            (ahora(), resumen.get("duracion_s", 0), resumen.get("distancia_km", 0),
             json.dumps(resumen, ensure_ascii=False), json.dumps(hallazgos, ensure_ascii=False), trayecto_id))

    def _trayecto_dict(self, r: dict) -> dict:
        r = dict(r)
        r["resumen"] = json.loads(r.get("resumen") or "{}")
        r["hallazgos"] = json.loads(r.get("hallazgos") or "[]")
        r["etiquetas"] = [e for e in (r.get("etiquetas") or "").split(",") if e]
        return r

    def listar_trayectos(self, limite: int = 200) -> list[dict]:
        return [self._trayecto_dict(r) for r in
                self._filas("SELECT * FROM trayecto ORDER BY id DESC LIMIT ?", (limite,))]

    def obtener_trayecto(self, trayecto_id: int) -> dict | None:
        filas = self._filas("SELECT * FROM trayecto WHERE id=?", (trayecto_id,))
        return self._trayecto_dict(filas[0]) if filas else None

    def actualizar_trayecto(self, trayecto_id: int, nombre: str | None = None,
                            etiquetas: list[str] | None = None) -> None:
        if nombre is not None:
            self._ejecutar("UPDATE trayecto SET nombre=? WHERE id=?", (nombre.strip(), trayecto_id))
        if etiquetas is not None:
            limpias = ",".join(e.strip().replace(",", " ") for e in etiquetas if e.strip())
            self._ejecutar("UPDATE trayecto SET etiquetas=? WHERE id=?", (limpias, trayecto_id))

    def borrar_trayecto(self, trayecto_id: int) -> None:
        with self._lock:
            for tabla in ("muestra", "evento", "alerta"):
                self.con.execute(f"DELETE FROM {tabla} WHERE trayecto_id=?", (trayecto_id,))
            self.con.execute("DELETE FROM trayecto WHERE id=?", (trayecto_id,))
            self.con.commit()

    def tabla(self, trayecto_id: int) -> dict[str, list]:
        """Devuelve las muestras en columnas: {'t': [...], 'ect': [...], ...} (None donde no hubo lectura)."""
        filas = self._filas("SELECT t, clave, valor FROM muestra WHERE trayecto_id=? ORDER BY t", (trayecto_id,))
        tiempos: list[float] = []
        por_t: dict[float, dict] = {}
        claves: set[str] = set()
        for f in filas:
            t = f["t"]
            if t not in por_t:
                por_t[t] = {}
                tiempos.append(t)
            por_t[t][f["clave"]] = f["valor"]
            claves.add(f["clave"])
        out: dict[str, list] = {"t": tiempos}
        for c in sorted(claves):
            out[c] = [por_t[t].get(c) for t in tiempos]
        return out

    # ------------------------------------------------------------------ eventos y alertas
    def agregar_evento(self, trayecto_id: int | None, t: float | None, tipo: str, nota: str = "") -> int:
        return self._ejecutar("INSERT INTO evento(trayecto_id, t, fecha, tipo, nota) VALUES (?,?,?,?,?)",
                              (trayecto_id, t, ahora(), tipo, nota))

    def eventos(self, trayecto_id: int) -> list[dict]:
        return self._filas("SELECT * FROM evento WHERE trayecto_id=? ORDER BY t", (trayecto_id,))

    def agregar_alerta(self, trayecto_id: int | None, t: float | None, nivel: str, codigo: str, mensaje: str):
        return self._ejecutar(
            "INSERT INTO alerta(trayecto_id, t, fecha, nivel, codigo, mensaje) VALUES (?,?,?,?,?,?)",
            (trayecto_id, t, ahora(), nivel, codigo, mensaje))

    def alertas(self, trayecto_id: int | None = None, limite: int = 200) -> list[dict]:
        if trayecto_id is None:
            return self._filas("SELECT * FROM alerta ORDER BY id DESC LIMIT ?", (limite,))
        return self._filas("SELECT * FROM alerta WHERE trayecto_id=? ORDER BY t", (trayecto_id,))

    # ------------------------------------------------------------------ fotos de diagnóstico
    def guardar_foto(self, datos: dict) -> int:
        return self._ejecutar("INSERT INTO dtc_foto(fecha, datos) VALUES (?,?)",
                              (datos.get("fecha") or ahora(), json.dumps(datos, ensure_ascii=False)))

    def ultima_foto(self) -> dict | None:
        filas = self._filas("SELECT * FROM dtc_foto ORDER BY id DESC LIMIT 1")
        if not filas:
            return None
        d = json.loads(filas[0]["datos"])
        d["id"] = filas[0]["id"]
        return d

    # ------------------------------------------------------------------ cargas de gasolina
    def agregar_carga(self, litros: float, pesos: float | None = None, millas_b: float | None = None,
                      lleno: bool = False, nota: str = "", fecha: str | None = None) -> int:
        return self._ejecutar(
            "INSERT INTO carga(fecha, pesos, litros, millas_b, lleno, nota) VALUES (?,?,?,?,?,?)",
            (fecha or ahora(), pesos, litros, millas_b, 1 if lleno else 0, nota))

    def cargas(self) -> list[dict]:
        return self._filas("SELECT * FROM carga ORDER BY fecha DESC, id DESC")

    def borrar_carga(self, carga_id: int) -> None:
        self._ejecutar("DELETE FROM carga WHERE id=?", (carga_id,))

    # ------------------------------------------------------------------ mantenimiento
    def mantenimiento(self) -> list[dict]:
        return self._filas("SELECT * FROM mantenimiento ORDER BY estado DESC, prioridad, id")

    def agregar_mantenimiento(self, titulo: str, detalle: str = "", prioridad: int = 2) -> int:
        return self._ejecutar("INSERT INTO mantenimiento(titulo, detalle, prioridad, creado) VALUES (?,?,?,?)",
                              (titulo, detalle, prioridad, ahora()))

    def actualizar_mantenimiento(self, item_id: int, **cambios) -> None:
        validos = {k: v for k, v in cambios.items()
                   if k in {"titulo", "detalle", "prioridad", "estado", "millas", "costo", "nota"}}
        if "estado" in validos:
            validos["fecha_hecho"] = ahora() if validos["estado"] == "hecho" else None
        if not validos:
            return
        sets = ", ".join(f"{k}=?" for k in validos)
        self._ejecutar(f"UPDATE mantenimiento SET {sets} WHERE id=?", (*validos.values(), item_id))

    def borrar_mantenimiento(self, item_id: int) -> None:
        self._ejecutar("DELETE FROM mantenimiento WHERE id=?", (item_id,))
