"""Línea de comandos de K-Line Core.

  k-line-core                 abre la interfaz (equivale a `k-line-core ui`)
  k-line-core ui --sim ventilador_falla
  k-line-core foto            códigos, freeze frame y monitores
  k-line-core registrar       registra trayectos sin interfaz (ideal para dejarlo grabando)
  k-line-core trayectos       lista los trayectos guardados
  k-line-core analizar 12     hallazgos de un trayecto (o --csv archivo.csv)
  k-line-core exportar 12     CSV + JSON para revisar con Claude
  k-line-core puertos         puertos serie detectados
  k-line-core doctor          revisa que todo esté listo para conectar el adaptador
  k-line-core escenarios      escenarios del simulador
  k-line-core acceso-directo  crea el ícono en el menú de aplicaciones
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

from k_line_core import __version__
from k_line_core.config import Ajustes, dir_config, dir_datos, ruta_db

ROJO, AMBAR, VERDE, GRIS, NEGRITA, FIN = "\033[31m", "\033[33m", "\033[32m", "\033[90m", "\033[1m", "\033[0m"


def _color(nivel: str) -> str:
    return {"critico": ROJO, "aviso": AMBAR, "info": VERDE}.get(nivel, "")


def _args_conexion(p: argparse.ArgumentParser) -> None:
    p.add_argument("--sim", metavar="ESCENARIO", help="usar el simulador (ver `k-line-core escenarios`)")
    p.add_argument("--reproducir", metavar="CSV", help="reproducir un CSV grabado")
    p.add_argument("--puerto", help="puerto serie, p. ej. /dev/ttyUSB0 (vacío = autodetectar)")
    p.add_argument("--protocolo", help="3 = ISO 9141-2, 4/5 = KWP2000 (vacío = automático)")
    p.add_argument("--velocidad", type=float, help="velocidad del simulador/reproducción (1 = tiempo real)")


def _conexion(a) -> dict:
    if a.sim:
        return {"modo": "sim", "escenario": a.sim, "velocidad": a.velocidad}
    if a.reproducir:
        return {"modo": "reproduccion", "archivo": a.reproducir, "velocidad": a.velocidad}
    return {"modo": "real", "puerto": a.puerto, "protocolo": a.protocolo}


# ---------------------------------------------------------------------------- ui
def cmd_ui(a) -> None:
    import uvicorn

    from k_line_core.api.servidor import crear_app

    auto = _conexion(a) if (a.sim or a.reproducir or a.conectar) else None
    app = crear_app(autoconectar=auto)
    host = "0.0.0.0" if a.red else "127.0.0.1"
    url = f"http://127.0.0.1:{a.puerto_http}"
    print(f"{NEGRITA}K-Line Core {__version__}{FIN} → {url}")
    if a.red:
        print(f"{AMBAR}Escuchando en toda la red local: ábrelo desde tu teléfono con la IP de esta laptop.{FIN}")
    if not a.no_abrir:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=a.puerto_http, log_level="warning")


# ---------------------------------------------------------------------------- foto
def _sesion():
    from k_line_core.core.sesion import Sesion
    from k_line_core.datos.db import BaseDatos

    return Sesion(BaseDatos(ruta_db()), Ajustes())


def _esperar_conexion(s, timeout: float = 40.0) -> None:
    t0 = time.time()
    while s.estado.get("conectando") and time.time() - t0 < timeout:
        time.sleep(0.1)
    if not s.estado.get("conectado"):
        sys.exit(f"{ROJO}No se pudo conectar:{FIN} {s.estado.get('error')}")


def cmd_foto(a) -> None:
    s = _sesion()
    s.conectar(**_conexion(a))
    _esperar_conexion(s)
    try:
        f = s.foto()
    finally:
        s.desconectar()
    print(f"\n{NEGRITA}=== FOTO DE DIAGNÓSTICO ==={FIN}  {f['fecha']}")
    print(f"Protocolo: {f['protocolo']}   Voltaje: {f.get('voltaje')} V")
    print(f"Check engine: {ROJO + 'ENCENDIDO' + FIN if f['mil'] else 'apagado'}   códigos: {f['n_dtc']}")
    for titulo, clave in (("Códigos guardados", "guardados"), ("Códigos pendientes", "pendientes")):
        print(f"\n{titulo}:")
        if not f[clave]:
            print("  (ninguno)")
        for d in f[clave]:
            marca = f"{AMBAR}[transmisión]{FIN} " if d["transmision"] else ""
            print(f"  {NEGRITA}{d['codigo']}{FIN}  {marca}{d['descripcion']}")
    if f.get("freeze_frame"):
        print(f"\nFreeze frame: {json.dumps(f['freeze_frame'], ensure_ascii=False)}")
    inc = [k for k, v in f["monitores"].items() if v != "completo"]
    print(f"\nMonitores incompletos: {', '.join(inc) or 'ninguno'}")
    print(f"Datos que reporta tu auto: {', '.join(f['soportados'])}")
    for n in f.get("notas", []):
        print(f"{AMBAR}• {n}{FIN}")
    print(f"\n{GRIS}Guardada en la base de datos (id {f['id']}).{FIN}")


# ---------------------------------------------------------------------------- registrar
def cmd_registrar(a) -> None:
    s = _sesion()

    def mostrar(m: dict) -> None:
        if m["tipo"] == "muestra":
            v = m["valores"]
            ect = v.get("ect")
            col = ROJO if ect and ect >= s.ajustes["critico_c"] else AMBAR if ect and ect >= s.ajustes["aviso_c"] else ""
            tr = m["estado"].get("trayecto_id")
            print(f"\r{col}ECT {ect if ect is not None else '--':>5} °C{FIN}  RPM {v.get('rpm') or 0:>5.0f}  "
                  f"Vel {v.get('vel') or 0:>3.0f} km/h  {v.get('volt') or 0:4.1f} V  "
                  f"{'● grabando #' + str(tr) if tr else '○ esperando arranque'}      ", end="", flush=True)
            for al in m["alertas"]:
                print(f"\n{_color(al['nivel'])}[{al['nivel'].upper()}] {al['mensaje']}{FIN}\a")
        elif m["tipo"] == "trayecto_cerrado":
            tr = m["trayecto"]
            print(f"\n{VERDE}Trayecto #{tr['id']} cerrado.{FIN} Hallazgos:")
            for h in tr["hallazgos"]:
                print(f"  {_color(h['nivel'])}{h['titulo']}{FIN}")

    s.suscribir(mostrar)
    s.conectar(**_conexion(a))
    _esperar_conexion(s)
    print(f"{NEGRITA}Registrando{FIN} ({s.estado['protocolo']}). Ctrl+C para terminar. Los trayectos se abren y cierran "
          "solos con el motor.")
    print(f"{GRIS}Notas desde el teclado: v = ventilador, a = A/C, h = humo, o escribe un texto y Enter.{FIN}")
    atajos = {"v": "ventilador_on", "vo": "ventilador_off", "a": "ac_on", "ao": "ac_off", "h": "humo",
              "m": "manguera_dura", "b": "burbujas", "t": "aguja_alta"}

    def teclado():
        for linea in sys.stdin:
            txt = linea.strip()
            if txt:
                tipo = atajos.get(txt.lower(), "nota")
                s.evento(tipo, "" if tipo != "nota" else txt)

    threading.Thread(target=teclado, daemon=True).start()
    t0 = time.time()
    try:
        while s.activa:
            time.sleep(0.3)
            if a.duracion and time.time() - t0 >= a.duracion:
                break
    except KeyboardInterrupt:
        pass
    s.desconectar()
    print()


# ---------------------------------------------------------------------------- trayectos / analizar / exportar
def cmd_trayectos(a) -> None:
    from k_line_core.datos.db import BaseDatos

    db = BaseDatos(ruta_db())
    aj = Ajustes()
    millas = aj["distancia"] == "mi"
    print(f"{'#':>4}  {'inicio':19}  {'min':>5}  {'dist':>7}  {'ECT máx':>7}  hallazgos")
    for t in db.listar_trayectos(a.limite):
        r = t["resumen"]
        d = (t["distancia_km"] or 0) / (1.609344 if millas else 1)
        crit = sum(1 for h in t["hallazgos"] if h["nivel"] == "critico")
        avis = sum(1 for h in t["hallazgos"] if h["nivel"] == "aviso")
        print(f"{t['id']:>4}  {t['inicio'][:19]:19}  {(t['duracion_s'] or 0) / 60:5.1f}  "
              f"{d:6.1f}{'mi' if millas else 'km'}  {r.get('ect_max', '--'):>7}  "
              f"{ROJO}{crit} crít{FIN} {AMBAR}{avis} avisos{FIN}  {t['nombre'] or ''} {GRIS}{t['modo']}{FIN}")


def _tabla_desde_csv(ruta: str) -> tuple[dict, list]:
    from k_line_core.core.pids import POR_COMANDO

    tabla: dict = {"t": []}
    eventos = []
    with open(ruta, encoding="utf-8") as f:
        filas = list(csv.DictReader(f))
    claves = set()
    for fila in filas:
        for k in fila:
            if k and k not in ("t_seg", "hora", "nota", "evento"):
                claves.add(POR_COMANDO[k].clave if k in POR_COMANDO else ("volt" if k == "volt_adaptador" else k))
    for c in claves:
        tabla[c] = []
    for fila in filas:
        t = float(fila["t_seg"])
        tabla["t"].append(t)
        conv = {}
        for k, v in fila.items():
            if not k or k in ("t_seg", "hora", "nota", "evento"):
                continue
            c = POR_COMANDO[k].clave if k in POR_COMANDO else ("volt" if k == "volt_adaptador" else k)
            try:
                conv[c] = float(v) if v not in ("", None) else None
            except ValueError:
                conv[c] = None
        for c in claves:
            tabla[c].append(conv.get(c))
        nota = (fila.get("nota") or fila.get("evento") or "").lower()
        if "ventilador_radiador_on" in nota or "ventilador_on" in nota:
            eventos.append({"t": t, "tipo": "ventilador_on"})
        if "ac_encendido" in nota or "ac_on" in nota:
            eventos.append({"t": t, "tipo": "ac_on"})
    return tabla, eventos


def cmd_analizar(a) -> None:
    from k_line_core.analisis import reglas
    from k_line_core.datos.db import BaseDatos

    aj = Ajustes()
    if a.csv:
        tabla, eventos = _tabla_desde_csv(a.csv)
        resumen, hallazgos = reglas.analizar(tabla, eventos, aj.todos())
        titulo = a.csv
    else:
        db = BaseDatos(ruta_db())
        tid = a.id or (db.listar_trayectos(1) or [{}])[0].get("id")
        if not tid:
            sys.exit("No hay trayectos guardados.")
        resumen, hallazgos = reglas.analizar(db.tabla(tid), db.eventos(tid), aj.todos())
        titulo = f"trayecto #{tid}"
    print(f"{NEGRITA}=== ANÁLISIS: {titulo} ==={FIN}")
    for k, v in resumen.items():
        if v is not None:
            print(f"  {k}: {v}")
    print(f"\n{NEGRITA}Hallazgos{FIN}")
    if not hallazgos:
        print("  Nada anormal.")
    for h in hallazgos:
        print(f"  {_color(h['nivel'])}● {h['titulo']}{FIN}\n    {h['detalle']}")


def cmd_exportar(a) -> None:
    from k_line_core.datos.db import BaseDatos
    from k_line_core.datos.exportar import exportar_archivos, reporte_html

    db = BaseDatos(ruta_db())
    aj = Ajustes()
    carpeta = Path(a.salida).expanduser() if a.salida else aj.carpeta_exportacion()
    if a.reporte:
        carpeta.mkdir(parents=True, exist_ok=True)
        p = carpeta / f"reporte_{time.strftime('%Y%m%d_%H%M')}.html"
        p.write_text(reporte_html(db, aj.todos(), a.id), "utf-8")
        print(f"Reporte: {p}")
        return
    tid = a.id or (db.listar_trayectos(1) or [{}])[0].get("id")
    if not tid:
        sys.exit("No hay trayectos guardados.")
    for p in exportar_archivos(db, tid, carpeta, aj.todos()):
        print(p)


# ---------------------------------------------------------------------------- utilidades
def _puertos() -> list:
    try:
        from serial.tools import list_ports
    except ImportError:
        return []
    return list(list_ports.comports())


def cmd_puertos(_a) -> None:
    ps = _puertos()
    if not ps:
        print("No se detectó ningún puerto serie. Conecta el OBDLink EX por USB.")
    for p in ps:
        ftdi = f"{VERDE}FTDI (OBDLink){FIN}" if p.vid == 0x0403 else ""
        print(f"{p.device:16} {p.description}  {ftdi}")


def cmd_doctor(_a) -> None:
    ok = lambda b: f"{VERDE}✔{FIN}" if b else f"{ROJO}✘{FIN}"  # noqa: E731
    print(f"{NEGRITA}K-Line Core {__version__} — revisión{FIN}")
    try:
        import obd
        print(f"{ok(True)} python-OBD {getattr(obd, '__version__', '')}")
    except ImportError:
        print(f"{ok(False)} python-OBD no instalado (pip install obd)")
    ps = _puertos()
    ftdi = [p for p in ps if p.vid == 0x0403]
    print(f"{ok(bool(ftdi))} Adaptador FTDI (OBDLink EX): "
          f"{', '.join(p.device for p in ftdi) if ftdi else 'no conectado (conéctalo por USB)'}")
    for p in ftdi:
        try:
            import grp
            st = os.stat(p.device)
            grupo = grp.getgrgid(st.st_gid).gr_name
            acceso = os.access(p.device, os.R_OK | os.W_OK)
            print(f"{ok(acceso)} Permiso de lectura/escritura en {p.device} (grupo '{grupo}')")
            if not acceso:
                print(f"   → sudo usermod -aG {grupo} $USER   y luego cierra sesión y vuelve a entrar")
        except (OSError, KeyError):
            pass
    if not ftdi:
        try:
            import grp
            mios = {g.gr_name for g in grp.getgrall() if os.environ.get("USER", "") in g.gr_mem}
            grupo = "uucp" if Path("/etc/arch-release").exists() else "dialout"
            print(f"{ok(grupo in mios)} Tu usuario en el grupo '{grupo}' (necesario para /dev/ttyUSB0)")
            if grupo not in mios:
                print(f"   → sudo usermod -aG {grupo} $USER   y luego cierra sesión y vuelve a entrar")
        except (ImportError, KeyError):
            pass
    ui = Path(__file__).resolve().parent / "ui_dist" / "index.html"
    print(f"{ok(ui.exists())} Interfaz compilada")
    print(f"{ok(True)} Datos: {dir_datos()}   Ajustes: {dir_config()}")


def cmd_escenarios(_a) -> None:
    from k_line_core.sim.modelo import ESCENARIOS

    for k, v in ESCENARIOS.items():
        print(f"{NEGRITA}{k:18}{FIN} {v}")


def cmd_acceso(_a) -> None:
    import shutil

    exe = shutil.which("k-line-core") or f"{sys.executable} -m k_line_core"
    destino = Path("~/.local/share/applications/k-line-core.desktop").expanduser()
    destino.parent.mkdir(parents=True, exist_ok=True)
    icono = Path(__file__).resolve().parent / "ui_dist" / "icono.svg"
    destino.write_text(
        "[Desktop Entry]\nType=Application\nName=K-Line Core\nComment=Diagnóstico OBD-II en tiempo real\n"
        f"Exec={exe} ui\nIcon={icono}\nTerminal=false\nCategories=Utility;Development;\n", "utf-8")
    print(f"Acceso directo creado: {destino}")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="k-line-core", description="Diagnóstico OBD-II en tiempo real.")
    ap.add_argument("--version", action="version", version=f"K-Line Core {__version__}")
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("ui", help="abrir la interfaz")
    _args_conexion(p)
    p.add_argument("--conectar", action="store_true", help="conectar al adaptador al abrir")
    p.add_argument("--puerto-http", type=int, default=8765)
    p.add_argument("--red", action="store_true", help="permitir abrirla desde otros equipos de tu red")
    p.add_argument("--no-abrir", action="store_true", help="no abrir el navegador")
    p.set_defaults(fn=cmd_ui)

    p = sub.add_parser("foto", help="códigos, freeze frame y monitores")
    _args_conexion(p)
    p.set_defaults(fn=cmd_foto)

    p = sub.add_parser("registrar", help="registrar trayectos sin interfaz")
    _args_conexion(p)
    p.add_argument("--duracion", type=float, default=0, help="segundos (0 = hasta Ctrl+C)")
    p.set_defaults(fn=cmd_registrar)

    p = sub.add_parser("trayectos", help="listar trayectos")
    p.add_argument("--limite", type=int, default=30)
    p.set_defaults(fn=cmd_trayectos)

    p = sub.add_parser("analizar", help="hallazgos de un trayecto o de un CSV")
    p.add_argument("id", type=int, nargs="?")
    p.add_argument("--csv")
    p.set_defaults(fn=cmd_analizar)

    p = sub.add_parser("exportar", help="exportar CSV + JSON (o --reporte HTML)")
    p.add_argument("id", type=int, nargs="?")
    p.add_argument("--salida")
    p.add_argument("--reporte", action="store_true")
    p.set_defaults(fn=cmd_exportar)

    sub.add_parser("puertos", help="puertos serie detectados").set_defaults(fn=cmd_puertos)
    sub.add_parser("doctor", help="revisar instalación y permisos").set_defaults(fn=cmd_doctor)
    sub.add_parser("escenarios", help="escenarios del simulador").set_defaults(fn=cmd_escenarios)
    sub.add_parser("acceso-directo", help="crear ícono en el menú").set_defaults(fn=cmd_acceso)

    a = ap.parse_args(argv)
    if not a.cmd:
        a = ap.parse_args(["ui"] + (argv or sys.argv[1:]))
    a.fn(a)


if __name__ == "__main__":
    main()
