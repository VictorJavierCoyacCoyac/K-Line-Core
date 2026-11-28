"""Sesión de monitoreo: un hilo lee la fuente, guarda trayectos, evalúa alertas y emite cada ciclo.

La API (WebSocket) y la línea de comandos se suscriben a los mensajes con `suscribir()`.
"""

from __future__ import annotations

import queue
import threading
import time
from collections import deque
from concurrent.futures import Future
from typing import Callable

from k_line_core.analisis import reglas
from k_line_core.analisis.alertas import MotorAlertas
from k_line_core.config import Ajustes
from k_line_core.core.diagnostico import tomar_foto
from k_line_core.core.fuentes import Fuente, FuenteReproduccion, crear_fuente
from k_line_core.core.planificador import Planificador
from k_line_core.datos.db import BaseDatos
from k_line_core.datos.exportar import exportar_archivos

RPM_ENCENDIDO = 300


class GestorTrayecto:
    """Abre un trayecto cuando el motor arranca (incluye los 60 s previos: arranque y voltaje)
    y lo cierra cuando el motor lleva apagado `segundos_para_cerrar`."""

    def __init__(self, db: BaseDatos, ajustes: Ajustes, modo: str, fuente: str):
        self.db, self.ajustes, self.modo, self.fuente = db, ajustes, modo, fuente
        self.id: int | None = None
        self.t0: float | None = None
        self.previo: deque = deque()
        self._pend: list = []
        self._apagado_desde: float | None = None
        self._ultimo_guardado = 0.0
        self.forzado = False

    def trel(self, t: float) -> float | None:
        return round(t - self.t0, 2) if self.id is not None and self.t0 is not None else None

    def abrir(self, t: float) -> int:
        self.t0 = self.previo[0][0] if self.previo else t
        self.id = self.db.crear_trayecto(self.t0, self.modo, self.fuente)
        self._pend = [(round(ti - self.t0, 2), vals) for ti, vals in self.previo]
        self.previo.clear()
        self._apagado_desde = None
        return self.id

    def procesar(self, t: float, nuevos: dict, encendido: bool) -> dict:
        out: dict = {}
        if self.id is None:
            self.previo.append((t, nuevos))
            while self.previo and t - self.previo[0][0] > 60:
                self.previo.popleft()
            if encendido:
                out["abierto"] = self.abrir(t)
            return out
        self._pend.append((round(t - self.t0, 2), nuevos))
        if encendido or self.forzado:
            self._apagado_desde = None
        else:
            self._apagado_desde = self._apagado_desde or t
            if t - self._apagado_desde >= float(self.ajustes.get("segundos_para_cerrar", 15)):
                out["cerrado"] = self.cerrar()
                return out
        if len(self._pend) >= 25 or time.time() - self._ultimo_guardado > 3:
            self.guardar()
        return out

    def guardar(self) -> None:
        if self.id is not None and self._pend:
            self.db.agregar_muestras(self.id, self._pend)
            self._pend = []
            self._ultimo_guardado = time.time()

    def cerrar(self) -> dict | None:
        if self.id is None:
            return None
        self.guardar()
        tid = self.id
        tabla = self.db.tabla(tid)
        resumen, hallazgos = reglas.analizar(tabla, self.db.eventos(tid), self.ajustes.todos())
        self.db.cerrar_trayecto(tid, resumen, hallazgos)
        if self.ajustes.get("exportar_al_terminar") and len(tabla.get("t", [])) > 5:
            try:
                exportar_archivos(self.db, tid, self.ajustes.carpeta_exportacion(), self.ajustes.todos())
            except OSError:
                pass
        self.id, self.t0, self.forzado = None, None, False
        self._apagado_desde = None
        return self.db.obtener_trayecto(tid)


class Sesion:
    def __init__(self, db: BaseDatos, ajustes: Ajustes):
        self.db = db
        self.ajustes = ajustes
        self._oyentes: list[Callable[[dict], None]] = []
        self._hilo: threading.Thread | None = None
        self._parar = threading.Event()
        self._solicitudes: queue.Queue = queue.Queue()
        self.fuente: Fuente | None = None
        self.gestor: GestorTrayecto | None = None
        self.ultimo: dict = {}
        self.alertas_recientes: deque = deque(maxlen=50)
        self.estado: dict = self._estado_inicial()

    @staticmethod
    def _estado_inicial() -> dict:
        return {"conectado": False, "conectando": False, "modo": None, "escenario": None, "protocolo": "",
                "puerto": "", "soportados": [], "trayecto_id": None, "motor_encendido": False,
                "lecturas_s": None, "ciclo_s": None, "mil": False, "dtcs": [], "pendientes": [], "error": None}

    # ------------------------------------------------------------------ suscripciones
    def suscribir(self, fn: Callable[[dict], None]) -> Callable[[], None]:
        self._oyentes.append(fn)
        return lambda: self._oyentes.remove(fn) if fn in self._oyentes else None

    def _emitir(self, msg: dict) -> None:
        for fn in list(self._oyentes):
            try:
                fn(msg)
            except Exception:  # un oyente roto no debe tumbar la lectura
                pass

    # ------------------------------------------------------------------ control
    @property
    def activa(self) -> bool:
        return bool(self._hilo and self._hilo.is_alive())

    def conectar(self, modo: str | None = None, *, escenario: str | None = None, puerto: str | None = None,
                 protocolo: str | None = None, velocidad: float | None = None, archivo: str | None = None,
                 dormir: bool = True, semilla: int | None = None) -> dict:
        if self.activa:
            raise RuntimeError("Ya hay una conexión activa; desconecta primero.")
        aj = self.ajustes
        modo = modo or aj["modo"]
        escenario = escenario or aj["escenario"]
        self.fuente = crear_fuente(modo, escenario=escenario, velocidad=velocidad or aj["velocidad_sim"],
                                   puerto=puerto if puerto is not None else aj["puerto"],
                                   protocolo=protocolo if protocolo is not None else aj["protocolo"],
                                   timeout=float(aj["timeout"]), archivo=archivo, dormir=dormir, semilla=semilla)
        self.estado = self._estado_inicial()
        self.estado.update(conectando=True, modo=modo, escenario=escenario if modo == "sim" else None)
        self.ultimo = {}
        self._parar.clear()
        self._hilo = threading.Thread(target=self._bucle, name="klc-lectura", daemon=True)
        self._hilo.start()
        self._emitir({"tipo": "estado", "estado": dict(self.estado)})
        return dict(self.estado)

    def desconectar(self, esperar: bool = True, timeout: float = 15.0) -> None:
        self._parar.set()
        if esperar and self._hilo:
            self._hilo.join(timeout)

    def esperar_fin(self, timeout: float | None = None) -> None:
        if self._hilo:
            self._hilo.join(timeout)

    def ejecutar(self, fn: Callable[[Fuente], object], timeout: float = 60.0):
        """Ejecuta fn(fuente) dentro del hilo de lectura (la conexión serie no es compartible)."""
        if not self.activa:
            raise RuntimeError("No hay conexión activa.")
        fut: Future = Future()
        self._solicitudes.put((fn, fut))
        return fut.result(timeout)

    def foto(self) -> dict:
        datos = self.ejecutar(tomar_foto)
        datos["id"] = self.db.guardar_foto(datos)
        self.estado["mil"] = datos.get("mil", False)
        self.estado["dtcs"] = [d["codigo"] for d in datos.get("guardados", [])]
        self.estado["pendientes"] = [d["codigo"] for d in datos.get("pendientes", [])]
        self._emitir({"tipo": "foto", "foto": datos})
        return datos

    def borrar_codigos(self) -> dict:
        antes = self.foto()  # el freeze frame queda guardado antes de borrar
        self.ejecutar(lambda f: f.borrar_codigos())
        self.evento("codigos_borrados", f"Antes: {', '.join(d['codigo'] for d in antes['guardados']) or 'sin códigos'}")
        return {"borrado": True, "foto_previa": antes["id"]}

    def evento(self, tipo: str, nota: str = "") -> dict:
        t_rel = None
        if self.gestor and self.gestor.id is not None and self.fuente:
            t_rel = self.gestor.trel(self.fuente.reloj())
        tid = self.gestor.id if self.gestor else None
        eid = self.db.agregar_evento(tid, t_rel, tipo, nota)
        if self.activa:
            self._solicitudes.put((lambda f: f.evento(tipo), None))
        msg = {"id": eid, "trayecto_id": tid, "t": t_rel, "tipo": tipo, "nota": nota}
        self._emitir({"tipo": "evento", "evento": msg})
        return msg

    def iniciar_trayecto(self) -> int | None:
        def _ini(f):
            if self.gestor and self.gestor.id is None:
                self.gestor.forzado = True
                return self.gestor.abrir(f.reloj())
            return self.gestor.id if self.gestor else None
        return self.ejecutar(_ini)

    def terminar_trayecto(self) -> dict | None:
        tr = self.ejecutar(lambda f: self.gestor.cerrar() if self.gestor else None)
        if tr:
            self.estado["trayecto_id"] = None
            self._emitir({"tipo": "trayecto_cerrado", "trayecto": tr})
        return tr

    # ------------------------------------------------------------------ bucle de lectura
    def _atender(self, f: Fuente) -> None:
        while True:
            try:
                fn, fut = self._solicitudes.get_nowait()
            except queue.Empty:
                return
            try:
                r = fn(f)
                if fut:
                    fut.set_result(r)
            except Exception as e:  # noqa: BLE001
                if fut:
                    fut.set_exception(e)

    def _bucle(self) -> None:
        f = self.fuente
        assert f is not None
        try:
            f.abrir()
        except Exception as e:  # noqa: BLE001
            self.estado.update(conectando=False, conectado=False, error=str(e))
            self._emitir({"tipo": "estado", "estado": dict(self.estado)})
            return
        sop = f.soportados()
        self.estado.update(conectando=False, conectado=True, protocolo=f.protocolo(), puerto=f.puerto(),
                           soportados=sorted(sop), error=None)
        self._emitir({"tipo": "estado", "estado": dict(self.estado)})
        plan = Planificador(sop)
        aj = self.ajustes
        alertas = MotorAlertas(float(aj["aviso_c"]), float(aj["critico_c"]))
        self.gestor = GestorTrayecto(self.db, aj, self.estado["modo"], f.protocolo())
        ultimo_codigos = -1e9
        ciclos: deque = deque(maxlen=30)
        try:
            while not self._parar.is_set():
                self._atender(f)
                if isinstance(f, FuenteReproduccion) and f.terminada():
                    break
                encendido = (self.ultimo.get("rpm") or 0) > RPM_ENCENDIDO
                nuevos: dict = {}
                for clave in plan.siguientes(encendido):
                    if self._parar.is_set():
                        break
                    v = f.leer(clave)
                    if v is not None:
                        nuevos[clave] = v
                t = f.reloj()
                if isinstance(f, FuenteReproduccion):
                    f.siguiente()
                self.ultimo.update(nuevos)
                encendido = (self.ultimo.get("rpm") or 0) > RPM_ENCENDIDO
                cambios = self.gestor.procesar(t, nuevos, encendido)
                nuevas = alertas.evaluar(t, self.ultimo, nuevos)
                if encendido and t - ultimo_codigos >= 45 and not isinstance(f, FuenteReproduccion):
                    ultimo_codigos = t
                    dt, pend, est = f.dtcs(), f.pendientes(), f.estado()
                    self.estado.update(mil=est.get("mil", False), dtcs=[c for c, _ in dt],
                                       pendientes=[c for c, _ in pend])
                    nuevas += alertas.evaluar_codigos(t, dt, pend, est.get("mil", False))
                tid = self.gestor.id
                for a in nuevas:
                    self.db.agregar_alerta(tid, self.gestor.trel(t), a.nivel, a.codigo, a.mensaje)
                    self.alertas_recientes.append({**a.dict(), "t": self.gestor.trel(t)})
                ciclos.append((t, len(nuevos)))
                if len(ciclos) >= 2 and ciclos[-1][0] > ciclos[0][0]:
                    span = ciclos[-1][0] - ciclos[0][0]
                    self.estado["lecturas_s"] = round(sum(n for _, n in list(ciclos)[1:]) / span, 2)
                    self.estado["ciclo_s"] = round(span / (len(ciclos) - 1), 2)
                self.estado.update(motor_encendido=encendido, trayecto_id=self.gestor.id)
                self._emitir({"tipo": "muestra", "t": t, "t_rel": self.gestor.trel(t), "valores": dict(self.ultimo),
                              "nuevos": sorted(nuevos), "alertas": [{**a.dict(), "t": self.gestor.trel(t)} for a in nuevas],
                              "estado": self._estado_corto()})
                if "abierto" in cambios:
                    self._emitir({"tipo": "trayecto_abierto", "id": cambios["abierto"]})
                if cambios.get("cerrado"):
                    self._emitir({"tipo": "trayecto_cerrado", "trayecto": cambios["cerrado"]})
                if not encendido and not isinstance(f, FuenteReproduccion):
                    f.esperar(0.15)
        except Exception as e:  # noqa: BLE001
            self.estado["error"] = f"Se perdió la conexión: {e}"
        finally:
            try:
                cerrado = self.gestor.cerrar() if self.gestor else None
                if cerrado:
                    self._emitir({"tipo": "trayecto_cerrado", "trayecto": cerrado})
            finally:
                try:
                    f.cerrar()
                finally:
                    self.estado.update(conectado=False, conectando=False, motor_encendido=False, trayecto_id=None)
                    self._emitir({"tipo": "estado", "estado": dict(self.estado)})
                    # responde solicitudes pendientes para que nadie se quede esperando
                    while not self._solicitudes.empty():
                        _, fut = self._solicitudes.get_nowait()
                        if fut and not fut.done():
                            fut.set_exception(RuntimeError("La conexión se cerró."))

    def _estado_corto(self) -> dict:
        claves = ("conectado", "modo", "escenario", "protocolo", "trayecto_id", "motor_encendido", "lecturas_s",
                  "ciclo_s", "mil", "dtcs", "pendientes", "error")
        return {k: self.estado.get(k) for k in claves}
