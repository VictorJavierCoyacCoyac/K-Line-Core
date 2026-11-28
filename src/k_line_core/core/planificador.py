"""Decide qué datos leer en cada ciclo, según la prioridad de cada uno y si el motor está encendido."""

from __future__ import annotations

from k_line_core.core.pids import PIDS, PIDS_MOTOR_APAGADO


class Planificador:
    def __init__(self, soportados: set[str]):
        self.soportados = set(soportados)
        self.pids = [p for p in PIDS if p.clave in self.soportados]
        self.n = 0

    def siguientes(self, motor_encendido: bool) -> list[str]:
        self.n += 1
        if not motor_encendido:
            claves = [c for c in PIDS_MOTOR_APAGADO if c in self.soportados]
            if self.n % 8 == 0 and "ect" in self.soportados:
                claves.append("ect")
            return claves
        return [p.clave for p in self.pids if self.n % p.cada == 0]
