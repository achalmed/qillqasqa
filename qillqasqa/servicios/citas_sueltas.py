"""CITAS SUELTAS: lo que el texto nombra y el expediente no respalda (2026-12-01).

El PL-2026-010 llegó a trece partes escritas con UNA sola fuente registrada. Su parte «Antecedentes
legislativos» citaba diez proyectos del Congreso por su número y ninguno tenía fila en «Fuentes y
archivos»: el texto y el expediente son dos almacenes sin contrato entre ellos (propuesta del Taller
§9.2.A). Las citas hechas con el nodo `referencia` del editor sí se vuelven fuente solas
(`servicios/relaciones.py`); las que se escriben a mano, no las ve nadie.

Esto no corrige el texto ni crea fuentes: solo nombra lo que se citó sin respaldo, para que quien
guarda lo vea y decida. Automatismo con su control manual: el aviso se puede ignorar.

Puro: solo texto y conjuntos. Pruebas: tests/test_citas_sueltas.py.
"""

from __future__ import annotations

import re
import unicodedata

#: Cada patrón nombra una clase de norma y deja en el grupo 1 su número, que es lo que la identifica.
#: Se escribe de muchas maneras («Ley N.° 30512», «Ley Nº 30512», «ley 30512»), así que la forma
#: canónica es la clase más el número, en minúsculas y sin adornos.
_PATRONES: tuple[tuple[str, str], ...] = (
    ("ley", r"\bley\s*(?:n[°º\.\s]*)?\s*(\d{4,6})\b"),
    ("pl", r"\b(?:pl|proyecto\s+de\s+ley)\s*(?:n[°º\.\s]*)?\s*(\d{3,6})\s*[-/]\s*\d{4}"),
    ("ds", r"\b(?:d\.?\s*s\.?|decreto\s+supremo)\s*(?:n[°º\.\s]*)?\s*(\d{3}-\d{4})"),
    ("exp", r"\bexp(?:ediente)?\.?\s*(?:n[°º\.\s]*)?\s*(\d{5}-\d{4})"),
)

#: Las que no son cita de una norma ajena aunque lo parezcan: la Constitución y el Reglamento se
#: nombran sin número, y un año suelto nunca es una ley.
_MINIMO_ANIO = 1800


def _normal(texto: str) -> str:
    """Sin tildes, en minúsculas y con los espacios juntos: para comparar, no para mostrar."""
    sin = unicodedata.normalize("NFD", texto or "")
    sin = "".join(c for c in sin if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", sin).strip().lower()


def citas_del_texto(texto: str) -> list[str]:
    """Las citas que el texto nombra, en su forma canónica («ley 30512», «pl 00838»), sin repetir
    y en el orden en que aparecen."""
    plano = _normal(texto)
    vistas: list[str] = []
    for clase, patron in _PATRONES:
        for m in re.finditer(patron, plano):
            numero = m.group(1)
            if clase == "ley" and len(numero) == 4 and int(numero) > _MINIMO_ANIO:
                # «la ley 2024» casi siempre es un año mal escrito; una ley peruana viva tiene cinco cifras.
                continue
            cita = f"{clase} {numero}"
            if cita not in vistas:
                vistas.append(cita)
    return vistas


def respaldo_de(referencia: str) -> list[str]:
    """Las citas que una fila de «Fuentes y archivos» respalda. Una referencia en APA 7 nombra su
    norma («Ley 30512. (s. f.). Diario Oficial El Peruano.»), así que se lee con la misma vara."""
    return citas_del_texto(referencia)


def sin_respaldo(texto: str, referencias: list[str]) -> list[str]:
    """Lo que el texto cita y ninguna fuente del proyecto respalda.

    `referencias` son las filas de «Fuentes y archivos» tal como se muestran. Devuelve las citas
    canónicas que faltan, en el orden del texto; vacío si no falta ninguna.
    """
    respaldadas = {c for r in referencias for c in respaldo_de(r)}
    return [c for c in citas_del_texto(texto) if c not in respaldadas]


def legibles(citas: list[str]) -> list[str]:
    """Cada cita como se muestra: ['Ley 30512', 'PL 00838']."""
    return [en_palabras([c]) for c in citas]


def en_palabras(citas: list[str]) -> str:
    """El aviso, dicho como lo leería una persona: «Ley 30512», «PL 00838»."""
    nombres = {"ley": "Ley", "pl": "PL", "ds": "D.S.", "exp": "Exp."}
    partes = []
    for c in citas:
        clase, _, numero = c.partition(" ")
        partes.append(f"{nombres.get(clase, clase)} {numero}")
    return ", ".join(partes)
