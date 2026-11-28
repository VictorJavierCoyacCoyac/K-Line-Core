import time

from fastapi.testclient import TestClient

from k_line_core.api.servidor import crear_app


def test_api_de_punta_a_punta(entorno):
    db, aj = entorno
    app = crear_app(db, aj)
    with TestClient(app) as c:
        est = c.get("/api/estado").json()
        assert est["estado"]["conectado"] is False
        assert "ventilador_falla" in est["escenarios"]

        r = c.post("/api/conectar", json={"modo": "sim", "escenario": "junta", "velocidad": 30})
        assert r.status_code == 200
        with c.websocket_connect("/ws") as ws:
            tipos = set()
            for _ in range(60):
                tipos.add(ws.receive_json()["tipo"])
                if "muestra" in tipos:
                    break
            assert "muestra" in tipos

        limite = time.time() + 30
        while time.time() < limite and not c.get("/api/estado").json()["estado"]["trayecto_id"]:
            time.sleep(0.2)
        assert c.get("/api/estado").json()["estado"]["trayecto_id"]

        assert c.post("/api/evento", json={"tipo": "ventilador_on"}).status_code == 200
        foto = c.post("/api/foto").json()
        assert "monitores" in foto and foto["protocolo"].startswith("Simulador")
        assert c.post("/api/codigos/borrar", json={"confirmacion": "no"}).status_code == 400

        tr = c.post("/api/trayecto/terminar").json()
        tid = tr["id"]
        detalle = c.get(f"/api/trayectos/{tid}").json()
        assert detalle["tabla"]["t"] and detalle["eventos"][0]["tipo"] == "ventilador_on"
        assert c.get(f"/api/trayectos/{tid}/csv").text.startswith("t_seg,")
        assert c.patch(f"/api/trayectos/{tid}", json={"nombre": "Universidad a casa", "etiquetas": ["subida"]}).json()["nombre"] == "Universidad a casa"
        assert "Reporte de diagnóstico" in c.get("/api/reporte").text
        c.post("/api/desconectar")

        assert c.post("/api/cargas", json={"litros": 10.5, "pesos": 300, "millas_b": 38}).status_code == 200
        assert c.get("/api/consumo").json()["real"]["n"] == 1
        mant = c.get("/api/mantenimiento").json()
        c.patch(f"/api/mantenimiento/{mant[0]['id']}", json={"estado": "hecho"})
        assert any(m["estado"] == "hecho" for m in c.get("/api/mantenimiento").json())
        assert c.put("/api/ajustes", json={"aviso_c": 99}).json()["aviso_c"] == 99
        assert c.get("/api/salud").status_code == 200
