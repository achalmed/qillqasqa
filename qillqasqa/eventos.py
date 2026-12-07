"""Lo que Qillqasqa cuenta y avisa, por su bandeja de salida (Gestión documental, Proyectos de ley y Semana de
representación; fase 10.2b, Q4a, 2026-10-21).

    await emitir(sesion, "documento.numerado", "doc:12", {...}, usuario=…)    # un hecho: las reglas de Qillqa, Minka…
    avisar(sesion, usuario_id, "Le encargaron …", "proyecto", proyecto_id=3, evitar=…, destino="fase:7")   # la campana
    await conciliar(sesion, ficha, usuario_id)                                 # la Mesa de Partes pone al día sus recibidos

Ninguna hace commit ni sale de la transacción de quien llama: se anotan en `qillqasqa_bandeja` y el repartidor del
anfitrión los entrega al bus después del commit. Un hecho viaja como los eventos del sistema de Qillqa ({…datos,
entidad, emitido_por, clave}): quien ya los escuchaba (Tareas y Agenda) no cambia. Qillqa aplica sus reglas al
recibirlo (servicios/eventos_sistema.py::desde_qillqasqa), a lo sumo unos segundos después.

La tabla es de su Base propia (app/modelos_qillqasqa.py, desde Q5a) y nace al prepararla (servicios/qillqasqa_db.py).
"""
from __future__ import annotations

from tiqsi.bandeja_sql import BandejaSQL, guardar

from qillqasqa.modelos import BANDEJA, BaseQillqasqa
from qillqasqa.servicios import personal

ORIGEN = "qillqasqa"


class SalidaQillqasqa(BaseQillqasqa):
    """Una fila de la bandeja (para anotarla con `sesion.add`, como un aviso de antes)."""

    __table__ = BANDEJA


def _quien(usuario, usuario_id: int | None) -> int | None:
    return getattr(usuario, "id", None) if usuario is not None else usuario_id


async def emitir(sesion, nombre: str, entidad: str, datos: dict | None = None, clave: str | None = None,
                 usuario=None, usuario_id: int | None = None) -> None:
    """Un hecho para las reglas de Qillqa y para quien lo escuche en el bus. Sin `clave`, Qillqa pone la de siempre
    (nombre y entidad): una segunda entrega no hace nada. Dentro del espacio personal no sale nada (servicios/personal.py)."""
    if personal.silencio():
        return
    await guardar(sesion, BANDEJA, nombre, {**dict(datos or {}), "entidad": entidad or "",
                                            "emitido_por": _quien(usuario, usuario_id), "clave": clave}, origen=ORIGEN)


def avisar(sesion, usuario_id: int | None, texto: str, tipo: str = "", documento_id: int | None = None,
           evitar: int | None = None, proyecto_id: int | None = None, destino: str = "") -> None:
    """Un aviso en la campana de `usuario_id` (los mismos campos que `notificaciones.crear`); nadie se avisa a sí
    mismo (`evitar`)."""
    if not usuario_id or usuario_id == evitar or personal.silencio():
        return
    sesion.add(SalidaQillqasqa(tipo="aviso.nuevo", origen=ORIGEN, intentos=0, error="", datos={
        "usuario_id": usuario_id, "texto": texto[:500], "tipo": tipo, "documento_id": documento_id,
        "proyecto_id": proyecto_id, "destino": destino[:80]}))


async def conciliar(sesion, documento: dict, usuario_id: int | None) -> None:
    """«recibidos.conciliar»: la Mesa de Partes pone al día los recibidos que este documento responde."""
    if personal.silencio():
        return
    await guardar(sesion, BANDEJA, "recibidos.conciliar", {"documento": documento, "usuario_id": usuario_id}, origen=ORIGEN)


def bandeja() -> BandejaSQL:
    from qillqasqa.db import SesionQillqasqa

    return BandejaSQL(SesionQillqasqa, BANDEJA)
