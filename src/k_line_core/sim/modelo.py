"""Auto simulado: un TL 2003 con física simplificada de enfriamiento, transmisión y eléctrico.

Sirve para desarrollar y probar K-Line Core sin el adaptador, y para reproducir las fallas
que vimos en el caso real (ventilador que no entra, sensor en vapor, cable de arranque, etc.).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

ESCENARIOS: dict[str, str] = {
    "sano": "Auto sano: el ventilador entra cerca de 96 °C y la temperatura se mantiene entre 85 y 96 °C.",
    "ventilador_falla": "El ventilador del radiador no entra por temperatura (como tu caso). "
                        "Si marcas 'A/C encendido', los ventiladores giran y la temperatura baja.",
    "sensor_vapor": "Ventilador sin funcionar y pérdida de refrigerante: la temperatura sube y luego "
                    "'cae' de golpe porque el sensor queda en vapor.",
    "junta": "Junta de cabeza dañada: lecturas erráticas por burbujas, falla de encendido P0302 "
             "y corrección de mezcla alta en el banco 1.",
    "patinaje": "Transmisión que patina en 3ª y 4ª bajo carga; aparece el código P0730.",
    "cable_arranque": "Cable del motor de arranque con aceite: tres intentos sin giro (el voltaje casi "
                      "no baja) y después arranca normal.",
}

# RPM por km/h en cada marcha (aprox. para la automática de 5 vel. del TL)
K_MARCHA = {1: 105.0, 2: 62.0, 3: 40.0, 4: 29.0, 5: 22.0}
SUBE = {1: 18, 2: 35, 3: 55, 4: 70}       # km/h para subir de marcha
BAJA = {2: 13, 3: 29, 4: 48, 5: 63}       # km/h para bajar


@dataclass
class Segmento:
    nombre: str
    duracion: float
    vel: float
    subida: bool = False


GUION_INICIAL = [Segmento("ralenti_frio", 150, 0)]
GUION_CICLO = [
    Segmento("ciudad", 70, 50), Segmento("semaforo", 35, 0),
    Segmento("ciudad", 60, 55), Segmento("semaforo", 40, 0),
    Segmento("subida", 100, 70, subida=True), Segmento("semaforo_tras_subida", 75, 0),
    Segmento("avenida", 160, 80), Segmento("semaforo", 45, 0),
    Segmento("ciudad", 60, 45), Segmento("ralenti", 60, 0),
]


class AutoSimulado:
    def __init__(self, escenario: str = "sano", semilla: int | None = None, ambiente: float = 32.0):
        if escenario not in ESCENARIOS:
            raise ValueError(f"Escenario desconocido: {escenario}. Opciones: {', '.join(ESCENARIOS)}")
        self.esc = escenario
        self.rng = random.Random(semilla)
        self.amb = ambiente
        self.t = 0.0
        # estado mecánico
        self.motor = False
        self.dando_marcha = False
        self.ect_real = ambiente + 2.0
        self.iat = ambiente + 3.0
        self.vel = 0.0
        self.marcha = 1
        self.rpm = 0.0
        self.tps = 0.0
        self.carga = 0.0
        self.map = 101.0
        self.avance = 0.0
        self.fan = False
        self.ac = False
        self.nivel = 0.75 if escenario == "sensor_vapor" else 1.0
        self.vapor = False
        self._prox_cambio_vapor = 0.0
        self.burbuja = 0.0
        self.desliz = 0.0
        self._fin_desliz = 0.0
        self._prox_desliz = 40.0
        self.n_desliz = 0
        self.volt = 12.55
        self.t_arranque: float | None = None
        self.dtcs: list[str] = []
        self.pendientes: list[str] = []
        self.freeze: dict | None = None
        if escenario == "cable_arranque":
            self._intentos = [(3.0, 1.2, False), (7.0, 1.2, False), (11.0, 1.2, False), (16.0, 1.4, True)]
        else:
            self._intentos = [(3.0, 1.3, True)]

    # ------------------------------------------------------------------ API pública
    def avanzar(self, dt: float) -> None:
        pasos = max(1, int(round(dt / 0.1)))
        for _ in range(pasos):
            self._paso(dt / pasos)

    def evento(self, tipo: str) -> None:
        if tipo in ("ac_on", "AC_encendido"):
            self.ac = True
        elif tipo in ("ac_off", "AC_apagado"):
            self.ac = False

    @property
    def ect(self) -> float:
        lectura = self.ect_real + self.burbuja
        if self.vapor:
            lectura = self.ect_real - 30.0
        return lectura

    def leer(self, clave: str) -> float | None:
        r = self.rng
        if clave == "volt":
            return round(self.volt + r.uniform(-0.03, 0.03), 2)
        if clave == "rpm":
            if self.motor:
                return round(self.rpm + r.uniform(-15, 15))
            if self.dando_marcha:
                return round(r.uniform(150, 230))
            return 0.0
        if not self.motor and not self.dando_marcha:
            # llave en ON, motor apagado: el ECM responde con valores estáticos
            estaticos = {"ect": round(self.ect), "vel": 0.0, "carga": 0.0, "tps": 0.4, "map": 101.0,
                         "iat": round(self.iat), "avance": 0.0}
            return estaticos.get(clave)
        valores = {
            "ect": round(self.ect),
            "vel": round(self.vel),
            "carga": round(self.carga + r.uniform(-1.5, 1.5), 1),
            "tps": round(max(0.0, self.tps + r.uniform(-0.5, 0.5)), 1),
            "map": round(self.map + r.uniform(-1, 1)),
            "avance": round(self.avance + r.uniform(-1, 1), 1),
            "iat": round(self.iat),
            "stft1": round(r.gauss(1.5 if self.esc == "junta" else 0.0, 2.0), 1),
            "stft2": round(r.gauss(0.0, 2.0), 1),
            "ltft1": 7.8 if self.esc == "junta" else 2.3,
            "ltft2": 1.6,
            "o2b1s2": round(0.68 + r.uniform(-0.05, 0.05), 3),
            "o2b2s2": round(0.70 + r.uniform(-0.05, 0.05), 3),
        }
        return valores.get(clave)

    def mil(self) -> bool:
        return bool(self.dtcs)

    def monitores(self) -> dict[str, str]:
        return {
            "MISFIRE_MONITORING": "completo",
            "FUEL_SYSTEM_MONITORING": "completo",
            "COMPONENT_MONITORING": "completo",
            "CATALYST_MONITORING": "completo" if self.t > 900 else "incompleto",
            "EVAPORATIVE_SYSTEM_MONITORING": "incompleto",
            "OXYGEN_SENSOR_MONITORING": "completo",
            "OXYGEN_SENSOR_HEATER_MONITORING": "completo",
        }

    def borrar_codigos(self) -> None:
        self.dtcs, self.pendientes, self.freeze = [], [], None

    # ------------------------------------------------------------------ física
    def _segmento(self) -> Segmento:
        tt = self.t - (self.t_arranque or self.t)
        ini = sum(s.duracion for s in GUION_INICIAL)
        if tt < ini:
            acc = 0.0
            for s in GUION_INICIAL:
                acc += s.duracion
                if tt < acc:
                    return s
        total = sum(s.duracion for s in GUION_CICLO)
        tt = (tt - ini) % total
        acc = 0.0
        for s in GUION_CICLO:
            acc += s.duracion
            if tt < acc:
                return s
        return GUION_CICLO[-1]

    def _paso(self, dt: float) -> None:
        self.t += dt
        r = self.rng
        if not self.motor:
            self._paso_arranque()
            # el motor apagado se enfría muy despacio hacia el ambiente
            self.ect_real += (self.amb - self.ect_real) * 0.0003 * dt
            return

        seg = self._segmento()
        # --- velocidad
        if self.vel < seg.vel:
            self.vel = min(seg.vel, self.vel + 3.0 * dt)
        else:
            self.vel = max(seg.vel, self.vel - 5.0 * dt)
        acelerando = self.vel < seg.vel - 1
        # --- marcha
        if self.marcha < 5 and self.vel > SUBE[self.marcha]:
            self.marcha += 1
        elif self.marcha > 1 and self.vel < BAJA[self.marcha]:
            self.marcha -= 1
        # --- acelerador y carga
        if seg.subida and self.vel > 5:
            self.tps, self.carga = 42.0, 76.0
        elif acelerando:
            self.tps, self.carga = 30.0, 58.0
        elif self.vel > 1:
            self.tps, self.carga = 14.0, 30.0
        else:
            self.tps, self.carga = 0.4, 21.0 + (4.0 if self.ac else 0.0)
        # --- patinaje de transmisión
        if self.esc == "patinaje" and self.marcha in (3, 4) and self.tps > 25 and self.t >= self._prox_desliz:
            self.desliz = 0.18
            self._fin_desliz = self.t + 5.0
            self._prox_desliz = self.t + r.uniform(20, 35)
            self.n_desliz += 1
            if self.n_desliz == 3:
                self.pendientes = ["P0730"]
            if self.n_desliz == 6:
                self._guardar_codigo("P0730")
        if self.t > self._fin_desliz:
            self.desliz = 0.0
        # --- RPM
        if self.vel < 8:
            rpm_obj = 720 + self.vel * 60 + (30 if self.ac else 0)
        else:
            rpm_obj = max(800.0, self.vel * K_MARCHA[self.marcha])
        rpm_obj *= 1 + self.desliz
        self.rpm += (rpm_obj - self.rpm) * min(1.0, dt * 3)
        # --- admisión y encendido
        self.map = 28 + self.carga * 0.78
        self.avance = 12.0 if self.vel < 1 else 30 - self.carga * 0.18
        objetivo_iat = self.amb + (18 if self.vel < 3 else 3)
        self.iat += (objetivo_iat - self.iat) * 0.004 * dt
        # --- ventilador del radiador
        if self.esc in ("ventilador_falla", "sensor_vapor"):
            self.fan = self.ac
        else:
            if self.ect_real >= 96:
                self.fan = True
            elif self.ect_real <= 91:
                self.fan = self.ac
            self.fan = self.fan or self.ac
        # --- balance térmico
        calor = 0.30 + 0.75 * (self.carga / 100) * (self.rpm / 2500) + (0.03 if self.ac else 0)
        perdida = 0.025 * (self.ect_real - self.amb) / 50
        if self.ect_real > 82:
            apertura = min(1.0, (self.ect_real - 82) / 10)
            aire = max(min(1.0, self.vel / 55), 0.9 if self.fan else 0.0) + 0.03
            perdida += apertura * (self.ect_real - self.amb) / 55 * aire * 0.55 * self.nivel
        inercia = 0.4 + 0.6 * self.nivel
        self.ect_real += (calor - perdida) * dt * 0.45 / inercia
        self.ect_real = min(self.ect_real, 118.0)
        # --- pérdida de refrigerante
        if self.ect_real > 108:
            self.nivel = max(0.5, self.nivel - 0.0002 * dt)   # hierve y sale por el depósito
        if self.esc == "sensor_vapor":
            self.nivel = max(0.2, self.nivel - 0.0003 * dt)
            if self.nivel < 0.55 and self.ect_real > 100:
                if self.t >= self._prox_cambio_vapor:
                    self.vapor = not self.vapor if self.vapor else True
                    self._prox_cambio_vapor = self.t + r.uniform(15, 30)
            else:
                self.vapor = False
        if self.esc == "junta":
            self.nivel = max(0.2, self.nivel - 0.00005 * dt)
            if self.ect_real > 80 and r.random() < 0.004:
                self.burbuja = r.choice([-6.0, 6.0, 8.0])
            self.burbuja *= 0.97
            tt = self.t - (self.t_arranque or 0)
            if tt > 300 and "P0302" not in self.pendientes:
                self.pendientes = ["P0302"]
            if tt > 600 and "P0302" not in self.dtcs:
                self._guardar_codigo("P0302")
        # --- eléctrico
        self.volt = 14.15 - (0.15 if self.fan else 0) - (0.2 if self.ac else 0)

    def _paso_arranque(self) -> None:
        self.dando_marcha = False
        self.volt = 12.55
        for inicio, dur, gira in self._intentos:
            if inicio <= self.t < inicio + dur:
                self.dando_marcha = gira
                self.volt = 10.1 if gira else 12.28
                return
            if gira and self.t >= inicio + dur:
                self.motor = True
                self.t_arranque = self.t
                self.rpm = 1300.0
                self.volt = 14.1
                return

    def _guardar_codigo(self, codigo: str) -> None:
        if codigo not in self.dtcs:
            self.dtcs.append(codigo)
            if self.freeze is None:
                self.freeze = {
                    "codigo": codigo, "ect": round(self.ect), "rpm": round(self.rpm), "vel": round(self.vel),
                    "carga": round(self.carga, 1), "map": round(self.map), "iat": round(self.iat),
                    "stft1": 1.5, "ltft1": 7.8 if self.esc == "junta" else 2.3, "stft2": 0.0, "ltft2": 1.6,
                }
