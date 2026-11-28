"""Catálogo de datos que K-Line Core lee, con su prioridad de lectura.

La línea K del TL 2003 es lenta (~1 juego completo por segundo), así que cada dato se lee
cada `cada` ciclos: lo crítico (temperatura, RPM, velocidad, voltaje) en todos los ciclos.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class Pid:
    clave: str        # clave corta interna
    comando: str      # nombre del comando en python-OBD
    etiqueta: str
    unidad: str
    cada: int         # leer cada N ciclos
    minimo: float
    maximo: float
    del_vehiculo: bool = True  # False = lo mide el adaptador (no usa la línea K)

    def dict(self) -> dict:
        return asdict(self)


PIDS: list[Pid] = [
    Pid("ect", "COOLANT_TEMP", "Temperatura del refrigerante", "°C", 1, 0, 130),
    Pid("rpm", "RPM", "RPM", "rpm", 1, 0, 7000),
    Pid("vel", "SPEED", "Velocidad", "km/h", 1, 0, 220),
    Pid("volt", "ELM_VOLTAGE", "Voltaje en el puerto OBD", "V", 1, 0, 16, del_vehiculo=False),
    Pid("carga", "ENGINE_LOAD", "Carga del motor", "%", 2, 0, 100),
    Pid("tps", "THROTTLE_POS", "Acelerador", "%", 2, 0, 100),
    Pid("map", "INTAKE_PRESSURE", "Presión de admisión (MAP)", "kPa", 2, 0, 105),
    Pid("avance", "TIMING_ADVANCE", "Avance de encendido", "°", 3, -10, 50),
    Pid("stft1", "SHORT_FUEL_TRIM_1", "Corrección corta banco 1", "%", 3, -25, 25),
    Pid("stft2", "SHORT_FUEL_TRIM_2", "Corrección corta banco 2", "%", 3, -25, 25),
    Pid("iat", "INTAKE_TEMP", "Temperatura del aire de admisión", "°C", 4, 0, 90),
    Pid("ltft1", "LONG_FUEL_TRIM_1", "Corrección larga banco 1", "%", 4, -25, 25),
    Pid("ltft2", "LONG_FUEL_TRIM_2", "Corrección larga banco 2", "%", 4, -25, 25),
    Pid("o2b1s2", "O2_B1S2", "Sensor O2 banco 1, después del catalizador", "V", 6, 0, 1.1),
    Pid("o2b2s2", "O2_B2S2", "Sensor O2 banco 2, después del catalizador", "V", 6, 0, 1.1),
]

POR_CLAVE: dict[str, Pid] = {p.clave: p for p in PIDS}
POR_COMANDO: dict[str, Pid] = {p.comando: p for p in PIDS}

# Cuando el motor está apagado (o dando marcha) solo se vigila lo necesario para
# detectar el arranque y medir la caída de voltaje del motor de arranque.
PIDS_MOTOR_APAGADO = ["rpm", "volt"]


def catalogo() -> list[dict]:
    return [p.dict() for p in PIDS]
