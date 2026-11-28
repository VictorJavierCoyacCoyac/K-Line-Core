"""Alertas en tiempo real, pensadas a partir de las fallas reales del TL 2003."""

from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass

from k_line_core.analisis.transmision import DetectorPatinaje
from k_line_core.core.dtc_es import es_transmision


@dataclass
class Alerta:
    codigo: str
    nivel: str        # info | aviso | critico
    mensaje: str
    t: float

    def dict(self) -> dict:
        return asdict(self)


class MotorAlertas:
    def __init__(self, aviso_c: float = 100.0, critico_c: float = 106.0):
        self.aviso_c = aviso_c
        self.critico_c = critico_c
        self._ultima: dict[str, float] = {}
        self._hist: deque = deque()          # (t, ect, vel)
        self._volt_bajo_desde: float | None = None
        self._dtcs_vistos: set[str] = set()
        self._mil_avisado = False
        self.patinaje = DetectorPatinaje(muestras_seguidas=3)

    def _emitir(self, out: list, t: float, codigo: str, nivel: str, mensaje: str, espera: float) -> None:
        if t - self._ultima.get(codigo, -1e9) >= espera:
            self._ultima[codigo] = t
            out.append(Alerta(codigo, nivel, mensaje, t))

    def evaluar(self, t: float, v: dict, nuevos: dict) -> list[Alerta]:
        out: list[Alerta] = []
        ect = v.get("ect")
        vel = v.get("vel")
        rpm = v.get("rpm")
        if "ect" in nuevos and ect is not None:
            self._hist.append((t, ect, vel or 0))
        while self._hist and t - self._hist[0][0] > 120:
            self._hist.popleft()

        if ect is not None and "ect" in nuevos:
            # --- sensor en vapor: cae de golpe estando caliente (la aguja que "se apagó")
            recientes = [e for (tt, e, _) in self._hist if t - tt <= 6]
            if recientes and max(recientes) >= 95 and ect <= max(recientes) - 10:
                self._emitir(out, t, "sensor_vapor", "critico",
                             f"La temperatura cayó de golpe ({max(recientes):.0f} → {ect:.0f} °C) estando caliente. "
                             "El sensor puede estar en vapor por falta de refrigerante: calentamiento severo, "
                             "orilla y apaga el motor.", 60)
            elif ect >= self.critico_c:
                self._emitir(out, t, "ect_critico", "critico",
                             f"Temperatura {ect:.0f} °C: orilla y apaga el motor. No abras el radiador en caliente.", 20)
            elif ect >= self.aviso_c:
                self._emitir(out, t, "ect_alto", "aviso",
                             f"Temperatura {ect:.0f} °C, arriba de lo normal. Enciende el A/C para forzar los "
                             "ventiladores y vigila.", 60)
            # --- calentando estando detenido (patrón semáforo)
            detenido = [(tt, e) for (tt, e, s) in self._hist if t - tt <= 60]
            if len(detenido) >= 5 and all(s < 2 for (tt, _, s) in self._hist if t - tt <= 60) \
                    and t - detenido[0][0] >= 45 and ect >= 95:
                pendiente = (detenido[-1][1] - detenido[0][1]) / ((detenido[-1][0] - detenido[0][0]) / 60)
                if pendiente >= 3:
                    self._emitir(out, t, "calienta_detenido", "aviso",
                                 f"Sube la temperatura estando detenido (+{pendiente:.1f} °C/min). Revisa si el "
                                 "ventilador del radiador gira y márcalo con el botón 'Ventilador'.", 120)

        # --- carga eléctrica
        volt = v.get("volt")
        if volt is not None and rpm and rpm > 600:
            if volt < 12.6:
                self._volt_bajo_desde = self._volt_bajo_desde or t
                if t - self._volt_bajo_desde >= 10:
                    self._emitir(out, t, "carga_baja", "aviso",
                                 f"Voltaje {volt:.1f} V con el motor encendido: el alternador no está cargando bien "
                                 "o hay una conexión floja/sucia.", 300)
            else:
                self._volt_bajo_desde = None
            if volt > 15.2:
                self._emitir(out, t, "sobrecarga", "aviso", f"Voltaje {volt:.1f} V: posible regulador del "
                             "alternador dañado.", 300)

        # --- mezcla
        for b in ("1", "2"):
            s, lt = v.get(f"stft{b}"), v.get(f"ltft{b}")
            if s is not None and lt is not None and abs(s + lt) > 20:
                self._emitir(out, t, f"mezcla_b{b}", "aviso",
                             f"Banco {b}: la computadora corrige la mezcla {s + lt:+.0f} %. Posible fuga de vacío, "
                             "inyector o sensor de oxígeno.", 300)

        # --- transmisión (patinaje)
        if "rpm" in nuevos and self.patinaje.procesar(rpm, vel, v.get("tps")):
            self._emitir(out, t, "patinaje", "aviso",
                         "Las RPM subieron sin que subiera la velocidad: posible patinaje de la transmisión. "
                         "Maneja suave y revisa el ATF.", 30)
        return out

    def evaluar_codigos(self, t: float, dtcs: list[tuple[str, str]], pendientes: list[tuple[str, str]],
                        mil: bool) -> list[Alerta]:
        out: list[Alerta] = []
        for codigo, desc in list(dtcs) + list(pendientes):
            if codigo in self._dtcs_vistos:
                continue
            self._dtcs_vistos.add(codigo)
            if es_transmision(codigo):
                out.append(Alerta("transmision", "aviso",
                                  f"Código de transmisión {codigo}: {desc}. Es lo que te avisaría el indicador D5 "
                                  "(fundido). Maneja suave y revisa el ATF.", t))
            else:
                out.append(Alerta(f"dtc_{codigo}", "aviso", f"Código {codigo}: {desc}", t))
        if mil and not self._mil_avisado:
            self._mil_avisado = True
            out.append(Alerta("mil", "aviso", "La computadora encendió el check engine (MIL). Si no ves la luz "
                                              "en el tablero, su foco está fundido.", t))
        return out
