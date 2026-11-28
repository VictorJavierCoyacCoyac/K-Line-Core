"""Rutas y ajustes del usuario (XDG). KLC_HOME redirige todo, útil para pruebas."""

from __future__ import annotations

import copy
import json
import os
import threading
from pathlib import Path

AJUSTES_POR_DEFECTO: dict = {
    # Conexión
    "modo": "real",                # real | sim | reproduccion
    "puerto": None,                # None = autodetectar (/dev/ttyUSB0 con OBDLink EX)
    "protocolo": None,             # None = auto; "3" = ISO 9141-2; "4"/"5" = KWP2000
    "timeout": 1.0,
    "escenario": "sano",           # para el simulador
    "velocidad_sim": 1.0,          # 1 = tiempo real
    # Umbrales (°C)
    "aviso_c": 100.0,
    "critico_c": 106.0,
    # Unidades
    "distancia": "mi",             # mi | km (el odómetro del TL 2003 está en millas)
    # Exportación para revisar con Claude u otras herramientas
    "carpeta_exportacion": "~/k-line-core-exportes",
    "exportar_al_terminar": True,
    # Trayectos
    "segundos_para_cerrar": 15.0,
    # Consumo
    "eficiencia_volumetrica": 0.85,
    "factor_consumo": 1.0,
    "precio_litro": None,
    # Vehículo (el VIN se guarda solo en tu equipo, no en el repositorio)
    "vehiculo": {
        "alias": "Acura 3.2 TL 2003",
        "vin": "",
        "motor": "J32A1 3.2 L V6",
        "cilindrada_l": 3.2,
        "transmision": "Automática de 5 velocidades",
        "protocolo_esperado": "ISO 9141-2 (línea K)",
    },
}


def dir_base() -> Path | None:
    base = os.environ.get("KLC_HOME")
    return Path(base).expanduser() if base else None


def dir_datos() -> Path:
    base = dir_base()
    if base:
        d = base / "datos"
    else:
        d = Path(os.environ.get("XDG_DATA_HOME", "~/.local/share")).expanduser() / "k-line-core"
    d.mkdir(parents=True, exist_ok=True)
    return d


def dir_config() -> Path:
    base = dir_base()
    if base:
        d = base / "config"
    else:
        d = Path(os.environ.get("XDG_CONFIG_HOME", "~/.config")).expanduser() / "k-line-core"
    d.mkdir(parents=True, exist_ok=True)
    return d


def ruta_db() -> Path:
    return dir_datos() / "k-line-core.db"


def _fusionar(base: dict, extra: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _fusionar(out[k], v)
        else:
            out[k] = v
    return out


class Ajustes:
    """Ajustes persistentes en ~/.config/k-line-core/ajustes.json, seguros entre hilos."""

    def __init__(self, ruta: Path | None = None):
        self.ruta = ruta or (dir_config() / "ajustes.json")
        self._lock = threading.Lock()
        self._datos = copy.deepcopy(AJUSTES_POR_DEFECTO)
        if self.ruta.exists():
            try:
                self._datos = _fusionar(AJUSTES_POR_DEFECTO, json.loads(self.ruta.read_text("utf-8")))
            except (OSError, json.JSONDecodeError):
                pass

    def __getitem__(self, k):
        with self._lock:
            return copy.deepcopy(self._datos[k])

    def get(self, k, defecto=None):
        with self._lock:
            return copy.deepcopy(self._datos.get(k, defecto))

    def todos(self) -> dict:
        with self._lock:
            return copy.deepcopy(self._datos)

    def actualizar(self, cambios: dict) -> dict:
        with self._lock:
            permitidos = {k: v for k, v in cambios.items() if k in AJUSTES_POR_DEFECTO}
            self._datos = _fusionar(self._datos, permitidos)
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            self.ruta.write_text(json.dumps(self._datos, ensure_ascii=False, indent=2), "utf-8")
            return copy.deepcopy(self._datos)

    def carpeta_exportacion(self) -> Path:
        return Path(self.get("carpeta_exportacion") or "~/k-line-core-exportes").expanduser()
