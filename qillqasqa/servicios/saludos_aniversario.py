"""Mociones de saludo por el aniversario de cada distrito (2026-10-27).

Por defecto se preparan A PEDIDO (Edison, 2026-10-27: «lo automático lo desactivamos por ahora; cuando llegue la fecha
y haga clic, que recomiende generar su moción, una sola cuando en una fecha hay varios aniversarios o una por
distrito»): `crear` hace el borrador de uno o varios distritos a nombre de quien lo pide. Lo automático sigue
implementado y apagado por defecto (se enciende en Directorio › Distritos).

Pedido de Edison: «tenemos las fechas de aniversario de los distritos de nuestra región; que unos días antes se
genere solo el borrador de su moción de saludo, para revisarlo y enviarlo». Cada hora, `ciclo` mira los aniversarios
que caen en los próximos `dias_antes` días (`territorio.aniversarios`, la fecha jurídica de creación) y, una sola vez
por distrito y año, crea el borrador del tipo `mocion` con la clase «Mociones de saludo»: sumilla, considerandos y
acuerdos ya redactados, a cargo de la persona elegida, con su aviso en la campana. Es un borrador como cualquiera: se
revisa, se corrige y se numera por el camino de siempre; borrarlo no lo hace volver.

Lo automático se muestra y se puede apagar (`AJUSTE`: activo, días de anticipación, encargado), en la página de
distritos. Lo ya creado queda en `HECHOS` (clave «año|provincia|distrito» → id del documento).
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.modelos import AjusteQillqasqa
from qillqasqa.servicios import mociones, territorio

log = logging.getLogger("qillqasqa.saludos")

AJUSTE = "saludos_aniversario"
HECHOS = "saludos_aniversario_hechos"
DEFECTO = {"activo": False, "dias_antes": 15, "encargado_id": None}
INTERVALO = 3600

_MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre"]
_SALUDO = next(t["nombre"] for t in mociones.TIPOS_MOCION if t.get("titulo") == "Moción de saludo")


def _fecha_larga(f: date) -> str:
    return f"{f.day} de {_MESES[f.month - 1]} de {f.year}"


def clave(d: dict) -> str:
    """Una moción por distrito y año: «2026|Huamanga|Acocro»."""
    return f"{d['fecha_aniversario'][:4]}|{d['provincia']}|{d['distrito']}"


def _y(nombres: list[str]) -> str:
    """«A», «A y B», «A, B y C»."""
    return nombres[0] if len(nombres) == 1 else f"{', '.join(nombres[:-1])} y {nombres[-1]}"


def _nombre(d: dict) -> str:
    return d["distrito"].replace("(capital)", "").strip()


def _cuantos(d: dict) -> str:
    return f"{d['anios']}.° aniversario" if d.get("anios") else "aniversario"


def _hecho(d: dict) -> str:
    return "fundación" if "fundaci" in (d.get("creacion") or "").lower() else "creación política"


def _con_ley(d: dict) -> bool:
    return (d.get("norma") or "").strip().lower().startswith(("ley", "decreto", "resolución"))


def contenido(d: dict) -> tuple[dict, dict]:
    """Los campos y el cuerpo de la moción de un aniversario de `territorio.aniversarios`. Pura."""
    return contenido_de([d])


def _aniversario_titulo(d: dict) -> str:
    """«62.° Aniversario de Creación Política» (como el modelo: «108° Aniversario de Creación»)."""
    hecho = "Fundación" if _hecho(d) == "fundación" else "Creación Política"
    return f"{d['anios']}.° Aniversario de {hecho}" if d.get("anios") else f"Aniversario de {hecho}"


def _municipio(d: dict) -> str:
    return (f"la Municipalidad Provincial de {d['provincia']}" if "(capital)" in d["distrito"]
            else f"la Municipalidad Distrital de {_nombre(d)}")


def contenido_de(lista: list[dict]) -> tuple[dict, dict]:
    """Los campos y el cuerpo (considerandos) de UNA moción de saludo para uno o varios aniversarios. Pura.

    Con la forma del modelo de la entidad (2026-10-27): considerandos «Que, …;» y lo que se resuelve con el verbo en
    mayúsculas (EXPRESAR SALUDOS, RECONOCER, TRANSCRIBIR), que el PDF numera «Artículo Primero.-»… Es un primer texto
    para revisar: dice solo lo que el catálogo sabe (la norma, la fecha y los años) y deja a la entidad lo demás."""
    departamentos = sorted({d["departamento"] for d in lista})
    region = departamentos[0] if len(departamentos) == 1 else ""
    considerandos = []
    if len(lista) == 1:
        d = lista[0]
        nombre = _nombre(d)
        lugar_corto = f"del distrito de {nombre}, provincia de {d['provincia']}, departamento de {d['departamento']}"
        f = date.fromisoformat(d["fecha_aniversario"])
        if _con_ley(d):
            considerandos.append(f"Que, el distrito de {nombre}, de la provincia de {d['provincia']}, departamento de "
                                 f"{d['departamento']}, fue creado mediante {d['norma'].strip()}, del {d['creacion'].strip()};")
        considerandos.append(
            f"Que, el {_fecha_larga(f)} se conmemora el {_cuantos(d)} de la {_hecho(d)} {lugar_corto}, fecha que su "
            "población celebra con identidad y compromiso con el desarrollo de su localidad;"
        )
        asunto = f"Saludo {lugar_corto}, al conmemorarse el {_cuantos(d)} de su {_hecho(d)}"
        expresar = (f"EXPRESAR SALUDOS por el {_aniversario_titulo(d)} {lugar_corto}, que se conmemora el "
                    f"{_fecha_larga(f)}, a sus autoridades y a toda su población.")
        reconocer = (f"RECONOCER la labor de las autoridades y de la población del distrito de {nombre} por su "
                     f"compromiso con el desarrollo de su localidad{f' y de la región {region}' if region else ''}.")
        transcribir = f"TRANSCRIBIR la presente moción de saludo a {_municipio(d)}."
    else:
        dep = f", departamento de {region}" if region else ""
        nombres = [f"{_nombre(d)} (provincia de {d['provincia']})" for d in lista]
        fechas = sorted({d["fecha_aniversario"] for d in lista})
        cuando = f", que se conmemora el {_fecha_larga(date.fromisoformat(fechas[0]))}" if len(fechas) == 1 else ""
        for d in lista:
            f = date.fromisoformat(d["fecha_aniversario"])
            ley = f", creado mediante {d['norma'].strip()}, del {d['creacion'].strip()}," if _con_ley(d) else ""
            considerandos.append(
                f"Que, el distrito de {_nombre(d)}, de la provincia de {d['provincia']}{ley} conmemora el "
                f"{_fecha_larga(f)} el {_cuantos(d)} de su {_hecho(d)};"
            )
        considerandos.append(
            "Que, son fechas que su población celebra con identidad y compromiso con el desarrollo de su localidad;"
        )
        asunto = f"Saludo de los distritos de {_y(nombres)}{dep}, al conmemorarse el aniversario de su creación"
        expresar = (f"EXPRESAR SALUDOS por el Aniversario de Creación de los distritos de {_y(nombres)}{dep}{cuando}, "
                    "a sus autoridades y a toda su población.")
        reconocer = (f"RECONOCER la labor de las autoridades y de la población de los distritos de "
                     f"{_y([_nombre(d) for d in lista])} por su compromiso con el desarrollo de sus localidades"
                     f"{f' y de la región {region}' if region else ''}.")
        transcribir = f"TRANSCRIBIR la presente moción de saludo a {_y([_municipio(d) for d in lista])}."
    considerandos.append(
        f"Que, por su historia y el aporte de su población al desarrollo{f' de la región {region}' if region else ' del país'}, "
        "es justo que la Cámara de Diputados se sume al reconocimiento de su aniversario;"
    )
    campos = {"tipo_mocion": _SALUDO, "asunto": asunto, "acuerdo": "\n".join([expresar, reconocer, transcribir])}
    cuerpo = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": t}]}
                                         for t in considerandos]}
    return campos, cuerpo


async def _leer(sesion: AsyncSession, nombre: str, defecto: dict) -> dict:
    fila = await sesion.get(AjusteQillqasqa, nombre)
    return {**defecto, **(dict(fila.valor) if fila else {})}


async def _poner(sesion: AsyncSession, nombre: str, valor: dict) -> None:
    fila = await sesion.get(AjusteQillqasqa, nombre)
    if fila is None:
        sesion.add(AjusteQillqasqa(clave=nombre, valor=valor))
    else:
        fila.valor = valor


async def ajuste(sesion: AsyncSession) -> dict:
    return await _leer(sesion, AJUSTE, DEFECTO)


async def guardar_ajuste(sesion: AsyncSession, valor: dict) -> dict:
    nuevo = {**await ajuste(sesion), **{k: v for k, v in valor.items() if k in DEFECTO}}
    nuevo["dias_antes"] = max(1, min(60, int(nuevo["dias_antes"] or DEFECTO["dias_antes"])))
    await _poner(sesion, AJUSTE, nuevo)
    return nuevo


async def hechos(sesion: AsyncSession) -> dict:
    return await _leer(sesion, HECHOS, {})


async def _encargado(id_elegido: int | None):
    """La cuenta que recibe los borradores: la elegida o, sin ella, la primera administradora activa."""
    from qillqasqa import puertos

    if id_elegido:
        c = await puertos.cuenta(id_elegido)
        if c and getattr(c, "activo", True):
            return c
    return next((c for c in await puertos.cuentas(solo_activas=True) if c.rol == "administrador"), None)


async def crear(sesion: AsyncSession, quien, ids: list[int], hoy: date | None = None) -> int:
    """El borrador de UNA moción de saludo para los distritos `ids` (su próximo aniversario), a nombre de `quien`
    (procesa y queda a cargo). Lo anota en lo hecho, así el distrito muestra «Moción». Devuelve el id; sin commit."""
    from qillqasqa.api.documentos import _nuevo_borrador
    from qillqasqa.tipos import tipo_config

    pedidos = set(ids)
    lista = [d for d in territorio.aniversarios(await territorio.con_celebraciones(sesion), hoy or date.today(), 366) if d["id"] in pedidos]
    if not lista:
        raise ValueError("Ninguno de esos distritos tiene fecha de aniversario.")
    campos, cuerpo = contenido_de(lista)
    nombres = ", ".join(d["distrito"] for d in lista)
    doc = await _nuevo_borrador(sesion, quien, tipo_config("mocion"), campos, cuerpo,
                                detalle=f"Moción de saludo por el aniversario de {nombres}")
    doc.responsable_id = quien.id
    ya = await hechos(sesion)
    for d in lista:
        ya[clave(d)] = doc.id
    await _poner(sesion, HECHOS, ya)
    return doc.id


async def ciclo(sesion: AsyncSession, hoy: date | None = None) -> int:
    """Crea los borradores que tocan hoy; devuelve cuántos. Idempotente (lo hecho no se repite)."""
    from qillqasqa import eventos
    from qillqasqa.api.documentos import _nuevo_borrador
    from qillqasqa.tipos import tipo_config

    cfg = await ajuste(sesion)
    if not cfg["activo"]:
        return 0
    hoy = hoy or date.today()
    ya = await hechos(sesion)
    pendientes = [d for d in territorio.aniversarios(await territorio.con_celebraciones(sesion), hoy, int(cfg["dias_antes"]))
                  if clave(d) not in ya]
    if not pendientes:
        return 0
    quien = await _encargado(cfg.get("encargado_id"))
    if quien is None:
        log.warning("Mociones de saludo: no hay cuenta encargada activa.")
        return 0
    tipo = tipo_config("mocion")
    for d in pendientes:
        campos, cuerpo = contenido(d)
        doc = await _nuevo_borrador(
            sesion, quien, tipo, campos, cuerpo,
            detalle=f"Moción de saludo programada: aniversario de {d['distrito']} ({d['fecha_aniversario']})",
        )
        doc.responsable_id = quien.id
        ya[clave(d)] = doc.id
        f = date.fromisoformat(d["fecha_aniversario"])
        eventos.avisar(sesion, quien.id, f"Moción de saludo lista para revisar: {d['distrito']}, aniversario el "
                                         f"{f.day} de {_MESES[f.month - 1]}", tipo="documento", documento_id=doc.id)
    await _poner(sesion, HECHOS, ya)
    await sesion.commit()
    log.info("Mociones de saludo programadas: %s", len(pendientes))
    return len(pendientes)


async def bucle() -> None:
    """La vuelta de cada hora (la lanza el manifiesto). Un fallo no detiene la API: se anota y se reintenta."""
    from qillqasqa.db import SesionQillqasqa

    await asyncio.sleep(90)
    while True:
        try:
            async with SesionQillqasqa() as sesion:
                await ciclo(sesion)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception("Mociones de saludo programadas")
        await asyncio.sleep(INTERVALO)
