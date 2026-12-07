"""La papelera de documentos (2026-10-22, Edison: «debe haber una función o capacidad de recuperación de documentos
eliminados por error o algún factor»).

Eliminar un documento de la plataforma (origen «qillqa») lo guarda entero en `papelera_documentos` (datos, cuerpo,
versiones y lo que tenía alrededor) y mueve su carpeta a `<archivo documental>/.papelera/` en vez de borrarla. Durante
`DIAS` días se puede restaurar: vuelve como un BORRADOR nuevo, sin número, con su contenido, sus versiones y sus
adjuntos comunes (el firmado y los cargos eran del número de antes y no vuelven: se quedan en la papelera hasta que se
descarte). La numeración no cambia: solo se elimina el último número de una serie (el contador retrocede), así que el
número vuelve a darse al numerar el borrador restaurado. Pasados los días, la papelera se vacía sola.
"""
from __future__ import annotations

import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from qillqasqa.config import raiz_documentos
from qillqasqa.modelos import Adjunto, Documento, PapeleraDocumento, VersionDocumento
from qillqasqa.servicios.carpetas import asegurar_carpeta, carpeta
from qillqasqa.servicios.numeracion import numero_mostrado

DIAS = 30
# Lo que no vuelve con el borrador restaurado: era del documento numerado (su firma, sus cargos, sus respuestas).
NO_VUELVEN = ("firmado", "recepcion", "recepcion_copia", "respuesta")


def raiz() -> Path:
    return raiz_documentos() / ".papelera"


async def guardar(sesion: AsyncSession, doc: Documento, usuario_id: int | None) -> PapeleraDocumento:
    """Lo guarda antes de borrarlo y aparta su carpeta (no la borra). Va en la misma transacción que la eliminación."""
    versiones = (await sesion.execute(
        select(VersionDocumento).where(VersionDocumento.documento_id == doc.id).order_by(VersionDocumento.numero_version)
    )).scalars().all()
    adjuntos = (await sesion.execute(select(Adjunto).where(Adjunto.documento_id == doc.id).order_by(Adjunto.id))).scalars().all()
    ahora = datetime.now(timezone.utc)
    destino = ""
    origen = carpeta(doc)
    if origen is not None and origen.exists():
        apartada = raiz() / f"{ahora:%Y%m%d-%H%M%S}_{doc.id}"
        apartada.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(origen), str(apartada))
        destino = str(apartada)
    fila = PapeleraDocumento(
        documento_id=doc.id, etiqueta=numero_mostrado(doc), tipo=doc.tipo,
        asunto=str((doc.campos or {}).get("asunto") or (doc.campos or {}).get("sumilla") or ""),
        campos=dict(doc.campos or {}), cuerpo=dict(doc.cuerpo or {}),
        datos={
            "estado": doc.estado, "numero": doc.numero, "serie": doc.serie, "periodo": doc.periodo, "origen": doc.origen,
            "folios": doc.folios, "expediente_entidad": doc.expediente_entidad, "std_numero": doc.std_numero,
            "plazo_legal": doc.plazo_legal or {}, "responsable_id": doc.responsable_id,
            "versiones": [{"numero_version": v.numero_version, "campos": v.campos, "cuerpo": v.cuerpo, "nota": v.nota,
                           "creado_por": v.creado_por} for v in versiones],
            "adjuntos": [{"nombre_original": a.nombre_original, "nombre_archivo": a.nombre_archivo, "categoria": a.categoria,
                          "etiqueta": a.etiqueta, "es_anexo": a.es_anexo, "tipo_mime": a.tipo_mime, "tamano": a.tamano}
                         for a in adjuntos],
        },
        carpeta=destino, creado_por=doc.creado_por, eliminado_por=usuario_id,
    )
    sesion.add(fila)
    return fila


async def vaciar_viejos(sesion: AsyncSession) -> int:
    """Descarta lo que lleva más de DIAS días (y su carpeta apartada)."""
    corte = datetime.now(timezone.utc) - timedelta(days=DIAS)
    viejos = (await sesion.execute(select(PapeleraDocumento).where(PapeleraDocumento.eliminado_en < corte))).scalars().all()
    for f in viejos:
        if f.carpeta and Path(f.carpeta).is_relative_to(raiz()):
            shutil.rmtree(f.carpeta, ignore_errors=True)
        await sesion.delete(f)
    return len(viejos)


def ficha(f: PapeleraDocumento, nombres: dict[int, str]) -> dict:
    vence = f.eliminado_en + timedelta(days=DIAS)
    return {
        "id": f.id, "documento_id": f.documento_id, "etiqueta": f.etiqueta, "tipo": f.tipo, "asunto": f.asunto,
        "estado": (f.datos or {}).get("estado"), "numerado": (f.datos or {}).get("numero") is not None,
        "eliminado_en": f.eliminado_en.isoformat(), "eliminado_por": nombres.get(f.eliminado_por or 0, ""),
        "se_descarta_el": vence.date().isoformat(), "restaurado_como": f.restaurado_como,
        "adjuntos": len((f.datos or {}).get("adjuntos") or []),
    }


async def restaurar(sesion: AsyncSession, f: PapeleraDocumento, usuario_id: int, periodo: str) -> Documento:
    """Un borrador nuevo con lo que tenía. Devuelve el documento (sin commit)."""
    d = f.datos or {}
    doc = Documento(despacho_id=1, periodo=periodo, tipo=f.tipo, serie=d.get("serie") or "", campos=dict(f.campos or {}),
                    cuerpo=dict(f.cuerpo or {}), creado_por=f.creado_por or usuario_id, folios=d.get("folios"),
                    responsable_id=d.get("responsable_id"))
    sesion.add(doc)
    await sesion.flush()
    for v in d.get("versiones") or []:
        sesion.add(VersionDocumento(documento_id=doc.id, numero_version=v.get("numero_version") or 1, campos=v.get("campos") or {},
                                    cuerpo=v.get("cuerpo") or {}, nota=(v.get("nota") or "")[:120], creado_por=v.get("creado_por") or usuario_id))
    apartada = Path(f.carpeta) if f.carpeta else None
    comunes = [a for a in d.get("adjuntos") or [] if a.get("categoria") not in NO_VUELVEN]
    if apartada is not None and apartada.is_dir() and comunes:
        base = await asegurar_carpeta(doc)
        (base / "adjuntos").mkdir(parents=True, exist_ok=True)
        for a in comunes:
            archivo = apartada / "adjuntos" / a["nombre_archivo"]
            if not archivo.is_file():
                continue
            shutil.copy2(archivo, base / "adjuntos" / a["nombre_archivo"])
            sesion.add(Adjunto(documento_id=doc.id, nombre_original=a.get("nombre_original") or a["nombre_archivo"],
                               nombre_archivo=a["nombre_archivo"], categoria=a.get("categoria") or "", etiqueta=a.get("etiqueta") or "",
                               es_anexo=bool(a.get("es_anexo")), tipo_mime=a.get("tipo_mime") or "", tamano=a.get("tamano") or 0,
                               subido_por=usuario_id))
    f.restaurado_en = datetime.now(timezone.utc)
    f.restaurado_como = doc.id
    return doc
