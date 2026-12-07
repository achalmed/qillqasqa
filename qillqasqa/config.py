"""La configuración PROPIA de Qillqasqa: Gestión documental, Proyectos de ley y Semana de representación (fase 10.2b,
Q2, 2026-10-21; docs/plataforma/propuesta-repositorios.md §3.4). Lee las mismas variables que Qillqa (DATABASE_URL,
MDD_RUTA, MDD_DOCUMENTOS, PERIODO, SIGLAS…) más la suya, QILLQASQA_DATABASE_URL (vacía: la base documental, como hasta
hoy). No depende de `app.config`: viaja con el módulo. tests/test_qillqasqa.py comprueba que diga lo mismo que Qillqa.
"""
from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings


class ConfigQillqasqa(BaseSettings):
    database_url: str = "postgresql+asyncpg://qillqa:qillqa@db:5432/qillqa"
    qillqasqa_database_url: str = ""
    # El secreto común de las sesiones: de él sale el del servidor de edición simultánea (servicios/colab.py).
    jwt_secret: str = "cambiar-en-produccion"
    # El marco documental (LaTeX) y el archivo documental de la entidad (sin él, <mdd_ruta>/documentos).
    mdd_ruta: str = "/framework"
    mdd_documentos: str = ""
    # El perfil de la entidad (perfil-despacho.tex): el titular, su cargo y el lugar que llena la ficha de un proyecto.
    mdd_perfil: str = ""
    tiempo_max_compilacion: int = 180  # segundos
    # Identidad de la entidad: del .env; aquí solo valores neutros (nada de un despacho concreto en el código).
    periodo: str = "2026-2027"
    siglas: str = "DESPACHO-CD/CRP"
    siglas_bancada: str = "BANCADA-CR"
    nombre_bancada: str = "Bancada"
    lugar: str = "Lima"
    # Los informes de la semana de representación y el intérprete de su generador.
    isr_raiz: str = ""
    isr_python: str = "python3"
    # El caché de páginas rasterizadas (copiar un documento como imagen).
    imagenes_cache_dir: str = ""
    imagenes_cache_mb: int = 200
    imagenes_cache_dias: int = 30
    xdg_cache_home: str = ""
    # El archivo donde Qillqa escribe cada sigla con su significado; lo leen los dos (2026-11-30).
    siglas_tex: str = ""
    zona_horaria: str = "America/Lima"


config = ConfigQillqasqa()


def url_base() -> str:
    """La URL de su base: QILLQASQA_DATABASE_URL o, mientras no se separe, la documental."""
    return config.qillqasqa_database_url or config.database_url


def raiz_documentos() -> Path:
    """Raíz del archivo documental: MDD_DOCUMENTOS o, si falta, <mdd_ruta>/documentos."""
    return Path(config.mdd_documentos) if config.mdd_documentos else Path(config.mdd_ruta) / "documentos"


def raiz_informes_sr() -> Path:
    """Carpeta de los ISR: ISR_RAIZ o, si falta, <archivo documental>/../representacion."""
    return Path(config.isr_raiz) if config.isr_raiz else raiz_documentos().parent / "representacion"


def ruta_siglas() -> Path:
    """El archivo que Qillqa escribe con cada sigla de la entidad y su significado: SIGLAS_TEX o
    $XDG_DATA_HOME/qillqa/diccionario/siglas-diccionario.tex (por omisión ~/.local/share/…). Es el mismo que el
    marco documental carga por TEXINPUTS; aquí se lee solo para saber QUÉ siglas existen."""
    if config.siglas_tex:
        return Path(config.siglas_tex)
    # El mismo cálculo que hace Qillqa al escribirlo (app/servicios/palabras_escritorio.py): la carpeta XDG de
    # datos, que no va en la configuración porque es del estándar, no de la entidad.
    xdg = os.environ.get("XDG_DATA_HOME", "").strip()
    base = Path(xdg) if xdg else Path.home() / ".local" / "share"
    return base / "qillqa" / "diccionario" / "siglas-diccionario.tex"


def raiz_cache_imagenes() -> Path | None:
    """Carpeta del caché de páginas rasterizadas: IMAGENES_CACHE_DIR o $XDG_CACHE_HOME/qillqa/imagenes (por omisión
    ~/.cache/qillqa/imagenes). None = caché apagado (IMAGENES_CACHE_MB=0)."""
    if config.imagenes_cache_mb <= 0:
        return None
    if config.imagenes_cache_dir:
        return Path(config.imagenes_cache_dir)
    base = Path(config.xdg_cache_home) if config.xdg_cache_home else Path.home() / ".cache"
    return base / "qillqa" / "imagenes"
