"""Vigilancia indirecta de la transmisión: relación RPM/velocidad por marcha y detección de patinaje.

El OBD genérico del TL 2003 no ve la computadora de la transmisión, pero si para una misma
marcha las RPM suben sin que suba la velocidad, la transmisión está patinando.
"""

from __future__ import annotations

# Relaciones RPM por km/h de referencia (se ajustan solas con los datos del auto)
RELACIONES_INICIALES = [105.0, 62.0, 40.0, 29.0, 22.0]


class DetectorPatinaje:
    def __init__(self, umbral: float = 0.10, muestras_seguidas: int = 2):
        self.centros = list(RELACIONES_INICIALES)
        self.umbral = umbral
        self.necesarias = muestras_seguidas
        self._seguidas = 0
        self._en_patinaje = False
        self.eventos = 0

    def _marcha(self, r: float) -> int:
        return min(range(len(self.centros)), key=lambda i: abs(r / self.centros[i] - 1))

    def procesar(self, rpm: float | None, vel: float | None, tps: float | None) -> bool:
        """Devuelve True cuando empieza un evento de patinaje."""
        if not rpm or not vel or vel < 25 or rpm < 900:
            self._seguidas = 0
            self._en_patinaje = False
            return False
        r = rpm / vel
        i = self._marcha(r)
        desv = r / self.centros[i] - 1
        bajo_carga = (tps or 0) >= 20
        if abs(desv) < 0.04:
            # aprende la relación real de esta marcha (promedio móvil lento)
            self.centros[i] += (r - self.centros[i]) * 0.02
        # patinaje: la relación queda "entre marchas", por encima de la marcha más cercana
        # (si coincide con la marcha inferior es solo una reducción de marcha)
        inferior_cercana = desv > 0 and i > 0 and abs(r / self.centros[i - 1] - 1) < 0.06
        if bajo_carga and desv > self.umbral and not inferior_cercana:
            self._seguidas += 1
        else:
            self._seguidas = 0
            self._en_patinaje = False
        if self._seguidas >= self.necesarias and not self._en_patinaje:
            self._en_patinaje = True
            self.eventos += 1
            return True
        return False


def contar_patinajes(tabla: dict) -> int:
    det = DetectorPatinaje()
    n = 0
    def rellenar(serie):
        out, ultimo = [], None
        for v in serie:
            ultimo = v if v is not None else ultimo
            out.append(ultimo)
        return out

    rpms = tabla.get("rpm", [])
    vels = rellenar(tabla.get("vel") or [None] * len(rpms))
    tpss = rellenar(tabla.get("tps") or [None] * len(rpms))
    for rpm, vel, tps in zip(rpms, vels, tpss):
        if det.procesar(rpm, vel, tps):
            n += 1
    return n
