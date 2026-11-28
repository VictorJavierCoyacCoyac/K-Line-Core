"""Servidor local de K-Line Core: REST + WebSocket en vivo + la interfaz web compilada."""

from __future__ import annotations

import asyncio
import contextlib
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from k_line_core import __version__
from k_line_core.analisis import consumo, reglas
from k_line_core.config import Ajustes, ruta_db
from k_line_core.core.pids import catalogo
from k_line_core.core.sesion import Sesion
from k_line_core.datos.db import BaseDatos
from k_line_core.datos.exportar import csv_trayecto, json_resumen, reporte_html
from k_line_core.sim.modelo import ESCENARIOS

UI_DIST = Path(__file__).resolve().parent.parent / "ui_dist"
TIPOS_EVENTO = {
    "ventilador_on": "Ventilador del radiador encendió",
    "ventilador_off": "Ventilador del radiador apagó",
    "ac_on": "A/C encendido",
    "ac_off": "A/C apagado",
    "humo": "Humo o vapor",
    "manguera_dura": "Manguera superior dura",
    "burbujas": "Burbujas en el depósito",
    "aguja_alta": "Aguja del tablero alta",
    "nota": "Nota",
}


class Conectar(BaseModel):
    modo: str | None = None
    escenario: str | None = None
    puerto: str | None = None
    protocolo: str | None = None
    velocidad: float | None = None
    archivo: str | None = None


class Evento(BaseModel):
    tipo: str
    nota: str = ""


class Confirmacion(BaseModel):
    confirmacion: str


class TrayectoCambios(BaseModel):
    nombre: str | None = None
    etiquetas: list[str] | None = None


class CargaNueva(BaseModel):
    litros: float
    pesos: float | None = None
    millas_b: float | None = None
    lleno: bool = False
    nota: str = ""
    fecha: str | None = None


class MantNuevo(BaseModel):
    titulo: str
    detalle: str = ""
    prioridad: int = 2


class MantCambios(BaseModel):
    titulo: str | None = None
    detalle: str | None = None
    prioridad: int | None = None
    estado: str | None = None
    millas: float | None = None
    costo: float | None = None
    nota: str | None = None


class Factor(BaseModel):
    factor: float


class Difusor:
    """Reparte los mensajes del hilo de lectura a todos los WebSocket conectados."""

    def __init__(self):
        self.clientes: set[WebSocket] = set()
        self.cola: asyncio.Queue | None = None
        self.loop: asyncio.AbstractEventLoop | None = None

    def desde_hilo(self, msg: dict) -> None:
        if self.loop and self.cola is not None:
            with contextlib.suppress(RuntimeError):
                self.loop.call_soon_threadsafe(self._encolar, msg)

    def _encolar(self, msg: dict) -> None:
        if self.cola.qsize() > 500:  # si nadie consume, no acumular sin límite
            with contextlib.suppress(asyncio.QueueEmpty):
                self.cola.get_nowait()
        self.cola.put_nowait(msg)

    async def repartir(self) -> None:
        while True:
            msg = await self.cola.get()
            texto = json.dumps(msg, ensure_ascii=False, default=str)
            for ws in list(self.clientes):
                try:
                    await ws.send_text(texto)
                except Exception:  # noqa: BLE001
                    self.clientes.discard(ws)


def crear_app(db: BaseDatos | None = None, ajustes: Ajustes | None = None,
              autoconectar: dict | None = None) -> FastAPI:
    ajustes = ajustes or Ajustes()
    db = db or BaseDatos(ruta_db())
    sesion = Sesion(db, ajustes)
    difusor = Difusor()
    sesion.suscribir(difusor.desde_hilo)

    @contextlib.asynccontextmanager
    async def ciclo_vida(app: FastAPI):
        difusor.loop = asyncio.get_running_loop()
        difusor.cola = asyncio.Queue()
        tarea = asyncio.create_task(difusor.repartir())
        if autoconectar:
            with contextlib.suppress(Exception):
                sesion.conectar(**autoconectar)
        yield
        sesion.desconectar(esperar=True, timeout=10)
        tarea.cancel()

    app = FastAPI(title="K-Line Core", version=__version__, lifespan=ciclo_vida)
    app.state.sesion, app.state.db, app.state.ajustes = sesion, db, ajustes

    def _trayecto_o_404(tid: int) -> dict:
        tr = db.obtener_trayecto(tid)
        if tr is None:
            raise HTTPException(404, "No existe ese trayecto")
        return tr

    # ------------------------------------------------------------------ estado y conexión
    @app.get("/api/estado")
    def estado():
        return {"version": __version__, "estado": sesion.estado, "valores": sesion.ultimo,
                "alertas": list(sesion.alertas_recientes), "catalogo": catalogo(), "escenarios": ESCENARIOS,
                "tipos_evento": TIPOS_EVENTO, "ajustes": ajustes.todos()}

    @app.post("/api/conectar")
    def conectar(c: Conectar):
        try:
            return sesion.conectar(c.modo, escenario=c.escenario, puerto=c.puerto, protocolo=c.protocolo,
                                   velocidad=c.velocidad, archivo=c.archivo)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e

    @app.post("/api/desconectar")
    async def desconectar():
        await run_in_threadpool(sesion.desconectar)
        return sesion.estado

    @app.get("/api/puertos")
    def puertos():
        try:
            from serial.tools import list_ports
        except ImportError:
            return []
        return [{"puerto": p.device, "descripcion": p.description, "fabricante": p.manufacturer,
                 "ftdi": p.vid == 0x0403} for p in list_ports.comports()]

    @app.post("/api/evento")
    def evento(e: Evento):
        return sesion.evento(e.tipo, e.nota)

    @app.post("/api/foto")
    async def foto():
        try:
            return await run_in_threadpool(sesion.foto)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e

    @app.get("/api/foto/ultima")
    def ultima_foto():
        return db.ultima_foto() or {}

    @app.post("/api/codigos/borrar")
    async def borrar(c: Confirmacion):
        if c.confirmacion.strip().upper() != "BORRAR":
            raise HTTPException(400, "Escribe BORRAR para confirmar")
        try:
            return await run_in_threadpool(sesion.borrar_codigos)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e

    @app.post("/api/trayecto/iniciar")
    async def iniciar():
        try:
            return {"id": await run_in_threadpool(sesion.iniciar_trayecto)}
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e

    @app.post("/api/trayecto/terminar")
    async def terminar():
        try:
            return await run_in_threadpool(sesion.terminar_trayecto) or {}
        except Exception as e:  # noqa: BLE001
            raise HTTPException(400, str(e)) from e

    # ------------------------------------------------------------------ trayectos
    @app.get("/api/trayectos")
    def trayectos():
        return db.listar_trayectos()

    @app.get("/api/trayectos/{tid}")
    def trayecto(tid: int):
        tr = _trayecto_o_404(tid)
        return {**tr, "tabla": db.tabla(tid), "eventos": db.eventos(tid), "alertas": db.alertas(tid)}

    @app.patch("/api/trayectos/{tid}")
    def editar(tid: int, c: TrayectoCambios):
        _trayecto_o_404(tid)
        db.actualizar_trayecto(tid, c.nombre, c.etiquetas)
        return db.obtener_trayecto(tid)

    @app.delete("/api/trayectos/{tid}")
    def borrar_trayecto(tid: int):
        if sesion.estado.get("trayecto_id") == tid:
            raise HTTPException(400, "Ese trayecto se está grabando")
        db.borrar_trayecto(tid)
        return {"ok": True}

    @app.post("/api/trayectos/{tid}/reanalizar")
    def reanalizar(tid: int):
        _trayecto_o_404(tid)
        resumen, hallazgos = reglas.analizar(db.tabla(tid), db.eventos(tid), ajustes.todos())
        db.cerrar_trayecto(tid, resumen, hallazgos)
        return db.obtener_trayecto(tid)

    @app.get("/api/trayectos/{tid}/csv")
    def exportar_csv(tid: int):
        _trayecto_o_404(tid)
        return PlainTextResponse(csv_trayecto(db, tid), media_type="text/csv",
                                 headers={"Content-Disposition": f'attachment; filename="trayecto_{tid}.csv"'})

    @app.get("/api/trayectos/{tid}/json")
    def exportar_json(tid: int):
        _trayecto_o_404(tid)
        return JSONResponse(json_resumen(db, tid, ajustes.todos()),
                            headers={"Content-Disposition": f'attachment; filename="trayecto_{tid}.json"'})

    @app.get("/api/reporte", response_class=HTMLResponse)
    def reporte(trayecto_id: int | None = None):
        return reporte_html(db, ajustes.todos(), trayecto_id)

    @app.get("/api/salud")
    def salud():
        out = []
        for tr in reversed(db.listar_trayectos(500)):
            r = tr["resumen"]
            if not r.get("muestras"):
                continue
            out.append({"id": tr["id"], "inicio": tr["inicio"], "nombre": tr["nombre"], "modo": tr["modo"],
                        **{k: r.get(k) for k in ("ect_max", "min_sobre_aviso", "trim_b1", "trim_b2", "volt_marcha",
                                                 "patinajes", "km_l_est", "distancia_km", "caidas_bruscas",
                                                 "saltos_ect", "ect_ventilador")}})
        return out

    # ------------------------------------------------------------------ consumo
    @app.get("/api/cargas")
    def cargas():
        return db.cargas()

    @app.post("/api/cargas")
    def nueva_carga(c: CargaNueva):
        if c.litros <= 0:
            raise HTTPException(400, "Los litros deben ser mayores a cero")
        return {"id": db.agregar_carga(c.litros, c.pesos, c.millas_b, c.lleno, c.nota, c.fecha)}

    @app.delete("/api/cargas/{cid}")
    def borrar_carga(cid: int):
        db.borrar_carga(cid)
        return {"ok": True}

    @app.get("/api/consumo")
    def resumen_consumo():
        real = consumo.resumen_cargas(db.cargas())
        reales = [t for t in db.listar_trayectos(500) if t["modo"] == "real" and t["distancia_km"]]
        km = sum(t["distancia_km"] for t in reales)
        litros = sum(t["resumen"].get("litros_est") or 0 for t in reales)
        estimado = {"trayectos": len(reales), "km": round(km, 1), "litros": round(litros, 2),
                    **consumo.rendimiento(km, litros)}
        fac = ajustes.get("factor_consumo", 1.0)
        return {"real": real, "estimado": estimado, "factor_actual": fac,
                "factor_sugerido": consumo.factor_sugerido(real.get("l_100km"), estimado.get("l_100km"), fac),
                "linea_base": {"pesos": 300, "litros": 10.5, "millas": 38,
                               **consumo.rendimiento(38 * consumo.KM_POR_MILLA, 10.5)}}

    @app.post("/api/consumo/factor")
    def aplicar_factor(f: Factor):
        if not 0.3 <= f.factor <= 3:
            raise HTTPException(400, "Factor fuera de rango (0.3 a 3)")
        ajustes.actualizar({"factor_consumo": f.factor})
        return {"factor_consumo": f.factor}

    # ------------------------------------------------------------------ mantenimiento
    @app.get("/api/mantenimiento")
    def mantenimiento():
        return db.mantenimiento()

    @app.post("/api/mantenimiento")
    def nuevo_mant(m: MantNuevo):
        return {"id": db.agregar_mantenimiento(m.titulo, m.detalle, m.prioridad)}

    @app.patch("/api/mantenimiento/{mid}")
    def editar_mant(mid: int, m: MantCambios):
        db.actualizar_mantenimiento(mid, **{k: v for k, v in m.model_dump().items() if v is not None})
        return {"ok": True}

    @app.delete("/api/mantenimiento/{mid}")
    def borrar_mant(mid: int):
        db.borrar_mantenimiento(mid)
        return {"ok": True}

    # ------------------------------------------------------------------ ajustes
    @app.get("/api/ajustes")
    def ver_ajustes():
        return ajustes.todos()

    @app.put("/api/ajustes")
    def guardar_ajustes(cambios: dict):
        return ajustes.actualizar(cambios)

    # ------------------------------------------------------------------ WebSocket
    @app.websocket("/ws")
    async def ws(socket: WebSocket):
        await socket.accept()
        difusor.clientes.add(socket)
        await socket.send_text(json.dumps({"tipo": "estado", "estado": sesion.estado}, ensure_ascii=False, default=str))
        try:
            while True:
                await socket.receive_text()
        except WebSocketDisconnect:
            pass
        finally:
            difusor.clientes.discard(socket)

    # ------------------------------------------------------------------ interfaz
    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return Response(status_code=204)

    if (UI_DIST / "index.html").exists():
        app.mount("/", StaticFiles(directory=UI_DIST, html=True), name="ui")
    else:
        @app.get("/", response_class=HTMLResponse)
        def sin_ui():
            return ("<h1>K-Line Core</h1><p>La interfaz no está compilada. En la carpeta <code>ui/</code> corre "
                    "<code>npm install && npm run build</code>. La API funciona en <a href='/docs'>/docs</a>.</p>")

    return app
