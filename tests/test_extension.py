"""La extensión de la mesa de partes: su versión vigente y el paquete que se descarga (2026-10-28)."""
import asyncio
import json
import zipfile
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from qillqasqa.api import mesa

PERSONA = SimpleNamespace(id=1, rol="asesor")


def _peticion() -> Request:
    return Request({"type": "http", "method": "GET", "path": "/api/mesa/extension.zip", "headers": [], "query_string": b""})


def _paquete(navegador: str) -> zipfile.ZipFile:
    r = asyncio.run(mesa.descargar_extension(_peticion(), navegador, PERSONA))
    return zipfile.ZipFile(r.path)  # enviar_archivo responde con el archivo en disco


def test_la_version_vigente_es_la_del_manifiesto():
    manifiesto = json.loads((mesa.EXTENSION / "manifest.json").read_text(encoding="utf-8"))
    assert asyncio.run(mesa.version_extension(PERSONA)) == {"nombre": manifiesto["name"], "version": manifiesto["version"]}


def test_chrome_recibe_la_carpeta_fija_con_la_version_vigente():
    """La carpeta se llama siempre igual: Chrome reconoce la extensión descomprimida por su ruta, y actualizar es
    reemplazar la carpeta y pulsar ↻."""
    z = _paquete("chrome")
    assert all(n.startswith("qillqa-mesa-de-partes/") for n in z.namelist())
    m = json.loads(z.read("qillqa-mesa-de-partes/manifest.json"))
    assert m["version"] == asyncio.run(mesa.version_extension(PERSONA))["version"]
    assert not any(n.endswith(".md") for n in z.namelist())


def test_firefox_recibe_el_manifiesto_en_la_raiz_con_su_id_fijo():
    m = json.loads(_paquete("zen").read("manifest.json"))
    assert m["background"] == {"scripts": ["fondo.js"]}
    assert m["browser_specific_settings"]["gecko"]["id"] == "sgdp-mesa-de-partes@sgdp.local"


def test_un_invitado_no_la_descarga():
    with pytest.raises(HTTPException) as e:
        asyncio.run(mesa.descargar_extension(_peticion(), "chrome", SimpleNamespace(id=2, rol="invitado")))
    assert e.value.status_code == 403
