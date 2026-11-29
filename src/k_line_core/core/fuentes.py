"""Fuentes de datos: adaptador OBD real (python-OBD), auto simulado y reproducción de CSV.

Todas exponen la misma interfaz para que el resto de K-Line Core no sepa de dónde vienen los datos.
"""

from __future__ import annotations

import csv
import time
from pathlib import Path

from k_line_core.core.dtc_es import describir
from k_line_core.core.pids import POR_CLAVE, POR_COMANDO, PIDS
from k_line_core.sim.modelo import AutoSimulado


class ErrorConexion(RuntimeError):
    pass


class Fuente:
    nombre = "base"

    def abrir(self) -> None: ...
    def cerrar(self) -> None: ...
    def conectada(self) -> bool: return True
    def protocolo(self) -> str: return ""
    def puerto(self) -> str: return ""
    def soportados(self) -> set[str]: return {p.clave for p in PIDS}
    def leer(self, clave: str) -> float | None: return None
    def dtcs(self) -> list[tuple[str, str]]: return []
    def pendientes(self) -> list[tuple[str, str]]: return []
    def estado(self) -> dict: return {"mil": False, "n_dtc": 0, "monitores": {}}
    def freeze_frame(self) -> dict | None: return None
    def vin(self) -> str | None: return None
    def borrar_codigos(self) -> bool: return False
    def reloj(self) -> float: return time.time()
    def esperar(self, s: float) -> None: time.sleep(s)
    def evento(self, tipo: str) -> None: ...
    def terminada(self) -> bool: return False


# --------------------------------------------------------------------------- simulador
class FuenteSimulada(Fuente):
    """Simulador con reloj propio. `velocidad` > 1 acelera el tiempo (útil para demos y pruebas)."""

    nombre = "sim"
    LATENCIA_PID = 0.07      # parecido a la línea K real
    LATENCIA_VOLT = 0.02

    def __init__(self, escenario: str = "sano", velocidad: float = 1.0, semilla: int | None = None,
                 dormir: bool = True, t0: float | None = None):
        self.auto = AutoSimulado(escenario, semilla=semilla)
        self.velocidad = max(0.1, float(velocidad))
        self.dormir = dormir
        self._t0 = t0 if t0 is not None else time.time()
        self._abierta = False

    def abrir(self): self._abierta = True
    def cerrar(self): self._abierta = False
    def conectada(self): return self._abierta
    def protocolo(self): return f"Simulador ({self.auto.esc})"
    def puerto(self): return "simulador"

    def _avanzar(self, dt: float):
        self.auto.avanzar(dt)
        if self.dormir:
            time.sleep(dt / self.velocidad)

    def leer(self, clave):
        self._avanzar(self.LATENCIA_VOLT if clave == "volt" else self.LATENCIA_PID)
        return self.auto.leer(clave)

    def dtcs(self):
        self._avanzar(self.LATENCIA_PID)
        return [(c, describir(c)) for c in self.auto.dtcs]

    def pendientes(self):
        self._avanzar(self.LATENCIA_PID)
        return [(c, describir(c)) for c in self.auto.pendientes]

    def estado(self):
        self._avanzar(self.LATENCIA_PID)
        return {"mil": self.auto.mil(), "n_dtc": len(self.auto.dtcs), "monitores": self.auto.monitores()}

    def freeze_frame(self):
        return dict(self.auto.freeze) if self.auto.freeze else None

    def vin(self):
        return None  # muchos ECM de 2003 no reportan el VIN por OBD

    def borrar_codigos(self):
        self.auto.borrar_codigos()
        return True

    def reloj(self):
        return self._t0 + self.auto.t

    def esperar(self, s):
        self._avanzar(s)

    def evento(self, tipo):
        self.auto.evento(tipo)


# --------------------------------------------------------------------------- reproducción
class FuenteReproduccion(Fuente):
    """Reproduce un CSV de K-Line Core (columna t_seg + claves) o de escanner_tl.py (nombres de python-OBD)."""

    nombre = "reproduccion"

    def __init__(self, ruta: str | Path, velocidad: float = 1.0, dormir: bool = True):
        self.ruta = Path(ruta).expanduser()
        self.velocidad = max(0.1, float(velocidad))
        self.dormir = dormir
        self.filas: list[dict] = []
        self.i = 0
        self._t0 = time.time()
        self._t_actual = 0.0

    def abrir(self):
        if not self.ruta.exists():
            raise ErrorConexion(f"No existe el archivo {self.ruta}")
        with open(self.ruta, encoding="utf-8") as f:
            for fila in csv.DictReader(f):
                conv: dict = {}
                for k, v in fila.items():
                    if k is None:
                        continue
                    clave = POR_COMANDO[k].clave if k in POR_COMANDO else k
                    if clave == "volt_adaptador":
                        clave = "volt"
                    try:
                        conv[clave] = float(v) if v not in ("", None) else None
                    except ValueError:
                        conv[clave] = v
                if conv.get("t_seg") is not None:
                    self.filas.append(conv)
        if not self.filas:
            raise ErrorConexion("El CSV no tiene filas con la columna t_seg")

    def protocolo(self): return f"Reproducción de {self.ruta.name}"
    def puerto(self): return str(self.ruta)

    def soportados(self):
        claves = set(self.filas[0].keys()) if self.filas else set()
        return {p.clave for p in PIDS if p.clave in claves}

    def _fila(self) -> dict:
        return self.filas[min(self.i, len(self.filas) - 1)]

    def leer(self, clave):
        return self._fila().get(clave)

    def reloj(self):
        return self._t0 + self._t_actual

    def esperar(self, s):
        # en reproducción, "esperar" avanza a la siguiente fila
        pass

    def siguiente(self) -> None:
        if self.i + 1 < len(self.filas):
            dt = (self.filas[self.i + 1]["t_seg"] or 0) - (self.filas[self.i]["t_seg"] or 0)
            self.i += 1
            self._t_actual = self.filas[self.i]["t_seg"] or 0
            if self.dormir and dt > 0:
                time.sleep(dt / self.velocidad)
        else:
            self.i = len(self.filas)

    def terminada(self):
        return self.i >= len(self.filas)


# --------------------------------------------------------------------------- adaptador real
class FuenteOBD(Fuente):
    """Adaptador ELM327/OBDLink vía python-OBD. Pensado para la línea K del TL 2003."""

    nombre = "real"

    def __init__(self, puerto: str | None = None, protocolo: str | None = None, timeout: float = 1.0,
                 baudios: int | None = None):
        self._puerto = puerto or None
        self._protocolo = protocolo or None
        self.timeout = timeout
        self.baudios = baudios
        self.con = None
        self._obd = None
        self._soportados: set[str] = set()

    def abrir(self):
        try:
            import obd  # noqa: WPS433
        except ImportError as e:  # pragma: no cover
            raise ErrorConexion("Falta python-OBD: pip install obd") from e
        self._obd = obd
        obd.logger.setLevel(obd.logging.WARNING)
        self.con = obd.OBD(portstr=self._puerto, baudrate=self.baudios, protocol=self._protocolo,
                           fast=False, timeout=self.timeout)
        if not self.con.is_connected():
            estado = self.con.status()
            self.con.close()
            raise ErrorConexion(
                f"No hubo conexión con la computadora del auto ({estado}). "
                "Revisa: llave en ON, puerto correcto (/dev/ttyUSB0), permisos (grupo uucp o dialout) "
                "y prueba forzar el protocolo 3 (ISO 9141-2)."
            )
        sop = {c.name for c in self.con.supported_commands}
        self._soportados = {p.clave for p in PIDS if (not p.del_vehiculo) or p.comando in sop}

    def cerrar(self):
        if self.con is not None:
            self.con.close()

    def conectada(self):
        return bool(self.con and self.con.is_connected())

    def protocolo(self):
        return self.con.protocol_name() if self.con else ""

    def puerto(self):
        return self.con.port_name() if self.con else (self._puerto or "")

    def soportados(self):
        return set(self._soportados)

    # FREEZE_DTC (0102, "qué código disparó el freeze frame") vive en modo 1 en la
    # tabla de python-OBD aunque es un comando de diagnóstico: algunos ECU de línea
    # K (confirmado en el TL 2003) no lo declaran como "soportado" en su bitmask de
    # modo 1 aunque sí lo respondan, así que "cmd.mode != 1" lo deja sin forzar y
    # se pierde el freeze frame. Se fuerza explícitamente junto con el resto de
    # comandos de diagnóstico.
    _SIEMPRE_FORZAR = {"FREEZE_DTC"}

    def _query(self, nombre: str):
        cmds = self._obd.commands
        if not cmds.has_name(nombre):
            return None
        cmd = getattr(cmds, nombre)
        # Modo 01 solo si el ECM lo reporta como soportado; el resto se fuerza (DTC, freeze, VIN, AT)
        forzar = cmd.mode != 1 or nombre in self._SIEMPRE_FORZAR
        r = self.con.query(cmd, force=forzar)
        return None if r.is_null() else r.value

    def leer(self, clave):
        pid = POR_CLAVE.get(clave)
        if pid is None:
            return None
        v = self._query(pid.comando)
        if v is None:
            return None
        if hasattr(v, "magnitude"):
            v = v.magnitude
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    def dtcs(self):
        v = self._query("GET_DTC") or []
        return [(c, describir(c, d)) for c, d in v]

    def pendientes(self):
        v = self._query("GET_CURRENT_DTC") or []
        return [(c, describir(c, d)) for c, d in v]

    def estado(self):
        st = self._query("STATUS")
        if st is None:
            return {"mil": False, "n_dtc": 0, "monitores": {}}
        mon = {}
        for k, v in vars(st).items():
            if hasattr(v, "available") and v.available:
                mon[k] = "completo" if v.complete else "incompleto"
        return {"mil": bool(st.MIL), "n_dtc": int(st.DTC_count), "monitores": mon}

    def freeze_frame(self):
        ff = self._query("FREEZE_DTC")
        if not ff:
            return None
        codigo = ff[0] if isinstance(ff, (tuple, list)) else str(ff)
        datos = {"codigo": codigo}
        for p in PIDS:
            if not p.del_vehiculo:
                continue
            v = self._query("DTC_" + p.comando)
            if v is not None:
                datos[p.clave] = round(float(v.magnitude if hasattr(v, "magnitude") else v), 2)
        return datos

    def vin(self):
        v = self._query("VIN")
        if v is None:
            return None
        if isinstance(v, (bytes, bytearray)):
            v = v.decode("ascii", "ignore")
        return str(v).strip() or None

    def borrar_codigos(self):
        cmds = self._obd.commands
        self.con.query(cmds.CLEAR_DTC, force=True)
        return True


def crear_fuente(modo: str, *, escenario: str = "sano", velocidad: float = 1.0, puerto: str | None = None,
                 protocolo: str | None = None, timeout: float = 1.0, archivo: str | None = None,
                 dormir: bool = True, semilla: int | None = None) -> Fuente:
    if modo == "sim":
        return FuenteSimulada(escenario, velocidad=velocidad, dormir=dormir, semilla=semilla)
    if modo == "reproduccion":
        if not archivo:
            raise ErrorConexion("Indica el archivo CSV a reproducir")
        return FuenteReproduccion(archivo, velocidad=velocidad, dormir=dormir)
    if modo == "real":
        return FuenteOBD(puerto=puerto, protocolo=protocolo, timeout=timeout)
    raise ErrorConexion(f"Modo desconocido: {modo}")
