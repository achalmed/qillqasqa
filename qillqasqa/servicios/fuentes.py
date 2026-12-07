"""FUENTES ENLAZADAS de un proyecto (paso 4.6 de la hoja de ruta).

Una fuente puede citar, además de un texto libre, una CLAVE ESTABLE de otro
almacén del ecosistema, y Qillqa muestra lo que esa clave es hoy:

  zotero:ABCD1234                       una obra de Zotero: autoridad de la referencia y la cita
                                        (servicios/zotero.py); si Zotero la enlaza a un archivo de
                                        Calibre, se dice cuál (`calibre:N`, la ubicación del archivo)
  calibre:10086                         libro de la biblioteca (metadata.db): el ARCHIVO
  datafw:contexto-macro-peru@v1         paquete de resultados de datafw (inmutable)
  datafw:contexto-macro-peru@v1#pbi     … y un indicador suyo
  qillqa:doc:272                          un documento del propio Qillqa

Y la evidencia que vive detrás de un módulo con permisos, que aquí SOLO SE
RECONOCE (2026-12-02, `../qillqa/docs/plataforma/propuesta-taller-de-produccion.md`
§9.7): quien dice lo que es hoy es la API con la sesión y el rol de quien mira
(`api/proyectos.py::_resolver_fuentes`), preguntando a Yachay, como ya se hace
con `inteligencia:idea:<id>`. Aquí no hay sesión, ni usuario, ni rol, así que
`resolver` devuelve None para todas ellas, igual que para `qillqa:doc:`:

  inteligencia:tema:12                  el estudio del que salió la evidencia
  inteligencia:escenario:7              el escenario de costo (su contenido se recalcula: no tiene versión)
  inteligencia:ficha:84                 la ficha textual de un pasaje (cita, paráfrasis, resumen o comentario)
  inteligencia:unidad:1902              el pasaje del acervo: la página o el artículo
  inteligencia:idea:5                   la idea de ley de la que nació el proyecto
  lectura:glosa:3f9a1c0b7d4e2a86        la glosa: el subrayado con su intención y su nota

La glosa se nombra por la BASE DE LECTURA de Biblioteca Studio, no por
Ñawinchay: el `uid` es suyo (`secrets.token_hex(8)`, dieciséis hexadecimales) y
la misma glosa puede venir de KOReader, Zotero, Okular, Yachay o Ñawinchay.
Quién la escribió es un dato que se muestra, no parte de su nombre.

Las bases ajenas se abren SOLO EN LECTURA (`mode=ro`) y si no están (Docker,
otra máquina) la fuente sigue valiendo: se ve la clave tal cual. Las rutas:
CALIBRE_DB y DATAFW_CATALOGO, o las del workspace (core/env.py) si existe.
"""

from __future__ import annotations

import os
import re
import sqlite3
from pathlib import Path

#: Lo que puede nombrar una clave de Yachay. La idea tiene además su propio accesor donde la usan,
#: `servicios/proyectos_contrato.py::id_de_idea`, que nació antes que esta familia.
COSAS_YACHAY = ("tema", "escenario", "ficha", "unidad", "idea")
LARGO_UID_GLOSA = 16

RE_CLAVE = re.compile(
    r"^(calibre:(?P<calibre>\d+)"
    r"|datafw:(?P<estudio>[a-z0-9][a-z0-9_-]*)@(?P<version>v\d+)(?:#(?P<indicador>[\w.-]+))?"
    r"|qillqa:doc:(?P<doc>\d+)"
    r"|inteligencia:(?P<cosa>" + "|".join(COSAS_YACHAY) + r"):(?P<yachay>\d+)"
    rf"|lectura:glosa:(?P<glosa>[0-9a-f]{{{LARGO_UID_GLOSA}}})"
    r"|zotero:(?P<zotero>[A-Z0-9]{8}))$"
)


def es_clave(texto: str) -> bool:
    return bool(RE_CLAVE.match(texto.strip()))


def yachay_id(clave: str) -> tuple[str, int] | None:
    """(«tema», 12) de «inteligencia:tema:12»; None si no es una clave de Yachay. Pura."""
    m = RE_CLAVE.match((clave or "").strip())
    return (m.group("cosa"), int(m.group("yachay"))) if m and m.group("cosa") else None


def glosa_uid(clave: str) -> str:
    """El uid de «lectura:glosa:3f9a1c0b7d4e2a86»; '' si no es la clave de una glosa. Pura."""
    m = RE_CLAVE.match((clave or "").strip())
    return m.group("glosa") if m and m.group("glosa") else ""


def rutas() -> dict[str, Path | None]:
    from qillqasqa.puertos import workspace   # por «biblioteca.v1» (Qillqasqa Q4c)

    env = workspace()
    calibre = os.environ.get("CALIBRE_DB") or (str(env.CALIBRE_DB) if env else "")
    datafw = os.environ.get("DATAFW_CATALOGO") or (str(env.DATAFW_DIR / "catalog" / "catalogo.sqlite") if env else "")
    return {
        "calibre": Path(calibre) if calibre and Path(calibre).is_file() else None,
        "datafw": Path(datafw) if datafw and Path(datafw).is_file() else None,
    }


def _leer(base: Path, sql: str, args: tuple) -> tuple | None:
    try:
        # as_uri() escapa espacios, «#» y «?» («datafw»): a mano, una ruta
        # con «#» se leería como fragmento y abriría otra base.
        con = sqlite3.connect(f"{base.resolve().as_uri()}?mode=ro", uri=True, timeout=2)
        try:
            return con.execute(sql, args).fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return None


def resolver(clave: str, bases: dict[str, Path | None] | None = None) -> dict | None:
    """{origen, titulo, detalle} de una clave externa de un ALMACÉN DE ARCHIVO
    (Calibre, datafw, Zotero). None si la clave no se reconoce, si su base no
    está a mano, o si es de las que resuelve la API con su sesión y su rol:
    `qillqa:doc:`, `inteligencia:…` y `lectura:glosa:` (ver el encabezado)."""
    m = RE_CLAVE.match((clave or "").strip())
    if not m:
        return None
    bases = bases if bases is not None else rutas()
    if m.group("calibre") and bases.get("calibre"):
        fila = _leer(
            bases["calibre"],
            "SELECT b.title, (SELECT group_concat(a.name, '; ') FROM books_authors_link l JOIN authors a ON a.id = l.author "
            "WHERE l.book = b.id), substr(b.pubdate, 1, 4) FROM books b WHERE b.id = ?",
            (int(m.group("calibre")),),
        )
        if fila:
            anio = fila[2] if fila[2] and fila[2] != "0101" else ""
            return {"origen": "Biblioteca", "titulo": fila[0], "detalle": ", ".join(x for x in (fila[1], anio) if x)}
    if m.group("zotero"):
        from qillqasqa import puertos   # Zotero, por «biblioteca.v1» (Qillqasqa Q4c)
        try:
            d = puertos.obra(m.group("zotero"))
        except Exception:   # Zotero cerrado y sin copia: la fuente sigue valiendo, con su clave
            d = None
        if d:
            # Con la cita APA de Zotero (2026-11-16), autores y año ya van en ella: el detalle queda en la clave y el archivo.
            detalle = [] if d.get("cita") else [", ".join(x for x in ("; ".join(d["autores"]), d["anio"]) if x)]
            if d.get("citekey"):
                detalle.append(f"@{d['citekey']}")
            if d.get("calibre_id") is not None:
                detalle.append(f"archivo en la biblioteca: calibre:{d['calibre_id']}")
            return {"origen": "Zotero", "titulo": d["titulo"], "detalle": " · ".join(x for x in detalle if x),
                    "cita": d.get("cita") or "", "calibre_id": d.get("calibre_id")}
    if m.group("estudio") and bases.get("datafw"):
        fila = _leer(
            bases["datafw"],
            "SELECT titulo, fecha, n_indicadores FROM resultados WHERE estudio = ? AND version = ?",
            (m.group("estudio"), m.group("version")),
        )
        if fila:
            partes = [f"{m.group('estudio')}@{m.group('version')}", fila[1] or ""]
            if m.group("indicador"):
                partes.insert(1, f"indicador {m.group('indicador')}")
            return {"origen": "Datos (datafw)", "titulo": fila[0], "detalle": " · ".join(p for p in partes if p)}
    return None


def documento_id(clave: str) -> int | None:
    m = RE_CLAVE.match((clave or "").strip())
    return int(m.group("doc")) if m and m.group("doc") else None
