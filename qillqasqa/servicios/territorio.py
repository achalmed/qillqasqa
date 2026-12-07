"""Territorio: distritos con su norma y fecha de creación (2026-10-06).

Pedido de Edison: «aniversarios de los distritos de Ayacucho». Son datos
PÚBLICOS (INEI, Directorio Nacional de Municipalidades, cuadro «Dispositivo
legal de creación del distrito»; El Peruano para los recientes), versionados en
`app/catalogos/distritos_<departamento>.csv` y leídos de ahí (sin tabla: el dato
es público y estable; cambiarlo es cambiar el CSV y su procedencia queda en
git).

El aniversario que se ofrece es el de la FECHA JURÍDICA de creación (la de la
norma). La planilla de origen advierte que muchos distritos celebran otra fecha
(fiesta patronal, acuerdo municipal): por eso la interfaz dice «por su ley de
creación» y no «aniversario oficial». Los distritos de la «Época de la
Independencia» no tienen fecha jurídica y no entran a los avisos.
"""
from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

DATOS = Path(__file__).resolve().parent.parent / "catalogos"

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}
_FECHA = re.compile(r"(\d{1,2})\s+de\s+([a-záéíóú]+)(?:\s+de\s+(\d{4}))?", re.IGNORECASE)
_ANIO = re.compile(r"\b(1[5-9]\d\d|20\d\d)\b")


def leer_fecha(texto: str) -> tuple[int, int, int | None] | None:
    """«23 de noviembre de 1964» → (1964, 11, 23); «25 de abril (…, 1540)» → (1540, 4, 25).
    Sin día y mes reconocibles → None (p. ej. «Época de la Independencia»)."""
    m = _FECHA.search(texto or "")
    if not m or m.group(2).lower() not in MESES:
        return None
    dia, mes = int(m.group(1)), MESES[m.group(2).lower()]
    anio = int(m.group(3)) if m.group(3) else None
    if anio is None:
        a = _ANIO.search(texto[m.end():])
        anio = int(a.group(1)) if a else None
    try:
        date(2000, mes, dia)  # año bisiesto: admite el 29 de febrero
    except ValueError:
        return None
    return anio, mes, dia


def filas_csv() -> list[dict]:
    """Todas las filas de los CSV de `app/catalogos/distritos_*.csv`."""
    filas: list[dict] = []
    for archivo in sorted(DATOS.glob("distritos_*.csv")):
        with archivo.open(encoding="utf-8", newline="") as f:
            filas.extend(csv.DictReader(f))
    return filas


_CACHE: list[dict] | None = None


def distritos() -> list[dict]:
    """Los distritos de los CSV, con la fecha de creación leída (anio, mes, dia)."""
    global _CACHE
    if _CACHE is None:
        salida = []
        for i, f in enumerate(filas_csv(), start=1):
            fecha = leer_fecha(f.get("creacion", ""))
            anio, mes, dia = fecha if fecha else (None, None, None)
            salida.append({
                "id": i, "departamento": f["departamento"], "provincia": f["provincia"],
                "distrito": f["distrito"], "norma": f.get("norma", ""), "creacion": f.get("creacion", ""),
                "observacion": f.get("observacion", ""), "anio": anio, "mes": mes, "dia": dia,
            })
        _CACHE = salida
    return _CACHE


def proximo_aniversario(mes: int, dia: int, hoy: date) -> date:
    """La próxima fecha (hoy incluido) con ese día y mes; el 29 de febrero, el 28 en años comunes."""
    for anio in (hoy.year, hoy.year + 1):
        try:
            f = date(anio, mes, dia)
        except ValueError:
            f = date(anio, 2, 28)
        if f >= hoy:
            return f
    return date(hoy.year + 1, mes, min(dia, 28))


def aniversarios(distritos: list[dict], hoy: date, dias: int) -> list[dict]:
    """Distritos cuya fecha de creación cae en los próximos `dias` días, del más cercano al más lejano."""
    salida = []
    for d in distritos:
        if not d.get("mes") or not d.get("dia"):
            continue
        f = proximo_aniversario(d["mes"], d["dia"], hoy)
        faltan = (f - hoy).days
        if faltan <= dias:
            anios = f.year - d["anio"] if d.get("anio") else None
            salida.append({**d, "fecha_aniversario": f.isoformat(), "faltan": faltan, "anios": anios})
    return sorted(salida, key=lambda x: (x["faltan"], x["provincia"], x["distrito"]))


# --------------------------------------------------------------------------
# FECHA DE CELEBRACIÓN ACORDADA (2026-11-25, Edison: «¿por qué no puedo
# actualizar o editar las fechas aquí? Dame la opción de editar; quiero poner
# la de Huanta para enviar una moción de saludo»).
#
# El CSV guarda la fecha JURÍDICA del INEI y NO se toca: su procedencia queda
# en git. La corrección vive en la BD (`qillqasqa_ajustes`, clave
# `territorio_fechas`), con el motivo y quién la puso; manda sobre la jurídica
# para los avisos y las mociones de saludo, y se quita para volver al catálogo.
# Así los distritos de la «Época de la Independencia» (Huanta, Huamanguilla,
# Luricocha) y los que celebran otro día (fiesta patronal, acuerdo municipal)
# tienen aniversario sin perder la fuente ni inventarle una ley.
# --------------------------------------------------------------------------
AJUSTE_FECHAS = "territorio_fechas"


def clave_distrito(d: dict) -> str:
    """«Ayacucho|Huanta|Huanta (capital)»: la clave de su fecha acordada.

    Va por nombre y no por `id`, porque el id es el número de fila del CSV y se
    corre al agregar un distrito."""
    return f"{d['departamento']}|{d['provincia']}|{d['distrito']}"


def normalizar_celebracion(valor: dict) -> dict:
    """La fecha acordada lista para guardar; `ValueError` si no se sostiene.

    `anio` es el de la creación: opcional, porque sin él no se cuentan los años
    (los distritos sin fecha jurídica no lo tienen)."""
    try:
        dia, mes = int(valor.get("dia") or 0), int(valor.get("mes") or 0)
    except (TypeError, ValueError):
        raise ValueError("El día y el mes deben ser números.")
    try:
        date(2000, mes, dia)  # año bisiesto: admite el 29 de febrero
    except ValueError:
        raise ValueError("Esa fecha no existe; revise el día y el mes.")
    motivo = " ".join(str(valor.get("motivo") or "").split())
    if len(motivo) < 4:
        raise ValueError("Escriba de dónde sale la fecha (acuerdo municipal, costumbre, norma…).")
    anio = valor.get("anio")
    if anio not in (None, ""):
        try:
            anio = int(anio)
        except (TypeError, ValueError):
            raise ValueError("El año de creación debe ser un número.")
        if not 1500 <= anio <= date.today().year:
            raise ValueError(f"El año de creación debe estar entre 1500 y {date.today().year}.")
    else:
        anio = None
    salida = {"dia": dia, "mes": mes, "anio": anio, "motivo": motivo[:300]}
    for k in ("quien", "cuando"):
        if valor.get(k):
            salida[k] = str(valor[k])[:120]
    return salida


def aplicar_celebraciones(distritos_: list[dict], acordadas: dict) -> list[dict]:
    """Copia de los distritos con la fecha acordada encima de la jurídica. Pura.

    El catálogo sigue intacto en `norma` y `creacion` (la pantalla los muestra);
    `celebracion` dice que esta fecha la puso el despacho y por qué."""
    salida = []
    for d in distritos_:
        c = acordadas.get(clave_distrito(d))
        if not c:
            salida.append(d)
            continue
        nuevo = {**d, "mes": c.get("mes"), "dia": c.get("dia"), "celebracion": c}
        if c.get("anio"):
            nuevo["anio"] = c["anio"]
        salida.append(nuevo)
    return salida


async def celebraciones(sesion) -> dict:
    """Las fechas acordadas guardadas (clave de distrito → fecha); {} si no hay ninguna."""
    from qillqasqa.modelos import AjusteQillqasqa

    fila = await sesion.get(AjusteQillqasqa, AJUSTE_FECHAS)
    return dict(fila.valor or {}) if fila else {}


async def con_celebraciones(sesion) -> list[dict]:
    """Los distritos del catálogo con las fechas acordadas aplicadas."""
    return aplicar_celebraciones(distritos(), await celebraciones(sesion))


async def guardar_celebracion(sesion, d: dict, valor: dict | None) -> dict:
    """Pone (o quita, con `valor` None) la fecha acordada de un distrito. Sin commit.

    Devuelve todas las acordadas ya guardadas."""
    from qillqasqa.modelos import AjusteQillqasqa

    todas = await celebraciones(sesion)
    k = clave_distrito(d)
    if valor is None:
        todas.pop(k, None)
    else:
        todas[k] = normalizar_celebracion(valor)
    fila = await sesion.get(AjusteQillqasqa, AJUSTE_FECHAS)
    if fila is None:
        sesion.add(AjusteQillqasqa(clave=AJUSTE_FECHAS, valor=todas))
    else:
        fila.valor = todas
    return todas
