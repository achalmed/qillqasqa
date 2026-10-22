"""Qillqasqa SOLA: Gestión documental, Proyectos de ley y Semana de representación sin Qillqa y sin la base documental,
con el anfitrión mínimo de Tiqsi (fase 10.2b, Q6a, 2026-10-21; en su repositorio desde el 2026-10-22).

    QILLQASQA_DATABASE_URL=postgresql+asyncpg://…/qillqasqa  QILLQASQA_DIR=…  JWT_SECRET=<32 o más caracteres> \\
      [MDD_RUTA=<carpeta del marco documental>]  [MDD_DOCUMENTOS=<archivo documental>] \\
      .venv/bin/uvicorn qillqasqa.sola:app --port 8040

Sin MDD_RUTA, el marco es el del repositorio (marco_documental/).

Las cuentas viven en QILLQASQA_CUENTAS (por omisión <QILLQASQA_DIR>/cuentas.json) y se crean con
`python -m tiqsi.minimo cuenta <archivo> <usuario> --rol administrador --nombre …`. Sin MDD_DOCUMENTOS, el archivo
documental es <QILLQASQA_DIR>/documentos y los informes de la semana, <QILLQASQA_DIR>/representacion; sin MDD_PERFIL, el
marco usa su perfil neutro.

Sin Qillqa: no hay directorio (no se reconoce a quién va un documento: todo es externo), ni campana ni reglas (su
bandeja guarda lo que contaría), ni Mapa (las Estadísticas, sin correspondencia), ni pegado, ni biblioteca, ni
Contraseñas, ni Mediateca (la semana, sin banco de fotos), ni Tareas y Agenda. Redactar, numerar, compilar con el marco,
firmar, la bandeja y los proyectos de ley funcionan con lo suyo. Una semana nueva se crea copiando `_plantilla/` de la
carpeta de los informes (ISR_RAIZ); sola, sin la de la entidad, el generador usa la NEUTRA del marco
(generadores/informe-sr/plantilla-semana/) y, sin perfil de marca, sus tokens de color neutros.

Su página (Q6b-4, QILLQASQA_WEB = web/dist, `npm run web:construir`): la
cáscara mínima de Tiqsi con sus tres módulos y una barra para pasar de uno a otro. Sola, la web no ofrece lo que es
de Qillqa (el directorio: el destinatario se escribe a mano; la mesa de partes virtual; quién más está; la Mediateca;
la Agenda; la edición simultánea: sin su servidor, todo se escribe por turnos y no se ofrece encenderla). El equipo para
encargar un documento o un pedido sale de sus cuentas (`/api/documentos/equipo`, por «identidad.v1»).
"""
from __future__ import annotations

import os
from pathlib import Path

if not os.environ.get("QILLQASQA_DATABASE_URL"):
    raise SystemExit("Qillqasqa sola necesita su base: QILLQASQA_DATABASE_URL.")
if not os.environ.get("QILLQASQA_DIR"):
    raise SystemExit("Qillqasqa sola necesita dónde guardar sus cuentas (y, sin MDD_DOCUMENTOS, sus documentos): QILLQASQA_DIR.")
if not os.environ.get("JWT_SECRET"):
    raise SystemExit("Qillqasqa sola necesita su secreto: JWT_SECRET (firma las sesiones).")
# El marco documental viaja con ella: sin MDD_RUTA, el del repositorio.
os.environ.setdefault("MDD_RUTA", str(Path(__file__).resolve().parents[1] / "marco_documental"))
_DIR = Path(os.environ["QILLQASQA_DIR"])
# Su archivo documental y sus informes, en su carpeta si no se dicen (antes de leer su configuración).
os.environ.setdefault("MDD_DOCUMENTOS", str(_DIR / "documentos"))
os.environ.setdefault("ISR_RAIZ", str(_DIR / "representacion"))
# Su base es la propia: la documental no existe aquí (su seguro de arranque solo mira cuando hay DATABASE_URL).
os.environ.pop("DATABASE_URL", None)

from tiqsi.minimo import crear_app  # noqa: E402

from qillqasqa.config import config  # noqa: E402
from qillqasqa.manifiesto import MANIFIESTOS  # noqa: E402

app = crear_app(MANIFIESTOS, nombre="Qillqasqa", secreto=config.jwt_secret,
                cuentas=os.environ.get("QILLQASQA_CUENTAS") or _DIR / "cuentas.json",
                web=os.environ.get("QILLQASQA_WEB") or None)
