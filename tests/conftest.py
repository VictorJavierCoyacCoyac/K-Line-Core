import time

import pytest

from k_line_core.config import Ajustes
from k_line_core.core.sesion import Sesion
from k_line_core.datos.db import BaseDatos


@pytest.fixture()
def entorno(tmp_path, monkeypatch):
    monkeypatch.setenv("KLC_HOME", str(tmp_path))
    aj = Ajustes(tmp_path / "ajustes.json")
    aj.actualizar({"carpeta_exportacion": str(tmp_path / "exportes")})
    db = BaseDatos(tmp_path / "prueba.db")
    yield db, aj
    db.cerrar()


def correr_sim(db, aj, escenario, segundos=1500, al_paso=None, semilla=3):
    """Corre el simulador sin dormir hasta `segundos` de tiempo simulado y devuelve el trayecto y las alertas."""
    s = Sesion(db, aj)
    alertas = []
    s.suscribir(lambda m: alertas.extend(m.get("alertas", [])) if m["tipo"] == "muestra" else None)
    s.conectar("sim", escenario=escenario, dormir=False, semilla=semilla)
    limite = time.time() + 60
    while s.activa and s.fuente.auto.t < segundos and time.time() < limite:
        if al_paso:
            al_paso(s)
        time.sleep(0.005)
    s.desconectar()
    return db.listar_trayectos(1)[0], {a["codigo"] for a in alertas}
