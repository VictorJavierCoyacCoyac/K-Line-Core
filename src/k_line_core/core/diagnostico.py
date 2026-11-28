"""'Foto' de diagnóstico: códigos, freeze frame, monitores, MIL, voltaje y datos soportados."""

from __future__ import annotations

from datetime import datetime

from k_line_core.core.dtc_es import es_transmision
from k_line_core.core.fuentes import Fuente
from k_line_core.core.pids import POR_CLAVE, PIDS


def tomar_foto(fuente: Fuente) -> dict:
    soportados = fuente.soportados()
    guardados = fuente.dtcs()
    pendientes = fuente.pendientes()
    est = fuente.estado()
    foto = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "protocolo": fuente.protocolo(),
        "puerto": fuente.puerto(),
        "voltaje": fuente.leer("volt"),
        "mil": est.get("mil", False),
        "n_dtc": est.get("n_dtc", len(guardados)),
        "monitores": est.get("monitores", {}),
        "guardados": [{"codigo": c, "descripcion": d, "transmision": es_transmision(c)} for c, d in guardados],
        "pendientes": [{"codigo": c, "descripcion": d, "transmision": es_transmision(c)} for c, d in pendientes],
        "freeze_frame": fuente.freeze_frame(),
        "vin": fuente.vin(),
        "soportados": [POR_CLAVE[c].etiqueta for c in sorted(soportados) if c in POR_CLAVE],
        "no_soportados": [p.etiqueta for p in PIDS if p.clave not in soportados],
        "en_vivo": {},
    }
    for clave in ("ect", "rpm", "vel", "carga", "iat", "stft1", "ltft1", "stft2", "ltft2"):
        if clave in soportados:
            foto["en_vivo"][clave] = fuente.leer(clave)
    inc = [k for k, v in foto["monitores"].items() if v != "completo"]
    notas = []
    if not guardados and inc:
        notas.append("Sin códigos pero con monitores incompletos: probablemente se borraron códigos o se "
                     "desconectó la batería hace poco.")
    if foto["mil"] and not guardados:
        notas.append("El check engine está encendido pero no se leyeron códigos guardados: repite la foto.")
    if any(d["transmision"] for d in foto["guardados"] + foto["pendientes"]):
        notas.append("Hay códigos de transmisión: es lo que avisaría el indicador D5 (que está fundido).")
    foto["notas"] = notas
    return foto
