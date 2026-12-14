"""La puerta de firma: firmar en otra laptop sin USB y sin instalar ni abrir sesión (2026-12-11).

Edison: «tenemos una laptop para firmar y ahí no podemos instalar Qillqa por temas de seguridad, porque es del
Congreso… crear un túnel de acceso seguro solo para recibir y enviar documentos temporalmente, para no estar usando
USB; incluso puede funcionar para otras laptops poco seguras». El mismo día, por firmar desde una copia vieja de la
carpeta, se firmó dos veces un PDF que ya había cambiado (los oficios 0019 y 0287).

Qué es. Alguien del equipo, con su sesión, ABRE una puerta desde Qillqa: elige los documentos por firmar y cuánto
dura. Recibe un código. En la otra laptop se abre `/firma` en el navegador y se escribe el código: la página muestra
solo esos documentos, deja descargar el PDF VIGENTE de cada uno y subir su firmado, que pasa por la misma validación
que cualquier otro (firma digital, mismo documento, versión vigente). Nada más de Qillqa es alcanzable desde ahí.

Las reglas, que este archivo guarda en funciones puras (lo prueba tests/test_puerta_firma.py):

- El código es de un solo dueño y caduca: 12 letras y cifras sin las que se confunden (unos 59 bits), que nadie
  adivina probando; aun así, cada equivocación cuenta contra su origen y el freno lo corta (`Freno`).
- En la base se guarda la HUELLA del código, nunca el código: quien lea la base no puede entrar.
- La puerta se cierra sola al vencer, a mano desde Qillqa o desde la propia página («Terminar»). Cerrada o vencida,
  responde igual que un código que no existe.
- Solo sirve documentos NUMERADOS que esperan firma (un borrador no se firma) y que quien la abrió puede ver.
- El código viaja en una cabecera, no en la dirección: las direcciones quedan en el registro del servidor.

Lo que NO puede hacer: borrar lo descargado en la otra laptop. La página lo dice al terminar, con la lista de
archivos (`por_borrar`), y eso lo hace la persona.
"""

from __future__ import annotations

import hashlib
import ipaddress
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Sin 0/O, 1/I/L: el código se dicta o se copia a mano de una pantalla a otra.
ALFABETO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
LARGO = 12
GRUPO = 4

# Cuánto puede durar abierta, en minutos. La más corta que alcance: es una puerta a documentos sin firmar.
DURACIONES = (15, 30, 60, 120)
DURACION_POR_OMISION = 30

# Los estados que esperan firma: numerado y aprobado. Lo demás no sale por la puerta.
ESPERAN_FIRMA = ("APROBADO",)

CABECERA = "X-Puerta-Firma"


def nuevo_codigo() -> str:
    """Un código nuevo, ya agrupado para leerlo: «K7QF-2M9X-TB4H»."""
    crudo = "".join(secrets.choice(ALFABETO) for _ in range(LARGO))
    return agrupado(crudo)


def agrupado(crudo: str) -> str:
    return "-".join(crudo[i:i + GRUPO] for i in range(0, len(crudo), GRUPO))


def normalizar(codigo: str | None) -> str:
    """El código como se guarda su huella: sin guiones ni espacios y en mayúsculas. Vacío si no tiene la forma de un
    código (así un texto cualquiera ni siquiera llega a consultarse en la base). Pura."""
    crudo = "".join(c for c in (codigo or "").upper() if c.isalnum())
    if len(crudo) != LARGO or any(c not in ALFABETO for c in crudo):
        return ""
    return crudo


def huella(codigo: str | None) -> str:
    """Lo que se guarda en la base en lugar del código. Vacío si el código no tiene forma. Pura."""
    crudo = normalizar(codigo)
    return hashlib.sha256(crudo.encode()).hexdigest() if crudo else ""


def duracion_valida(minutos: int | None) -> int:
    """La duración pedida si es una de las permitidas; si no, la de siempre. Pura."""
    return minutos if minutos in DURACIONES else DURACION_POR_OMISION


def vence_en(ahora: datetime, minutos: int | None) -> datetime:
    return ahora + timedelta(minutes=duracion_valida(minutos))


def _con_zona(momento: datetime) -> datetime:
    return momento if momento.tzinfo else momento.replace(tzinfo=timezone.utc)


def situacion(vence: datetime, cerrada: datetime | None, ahora: datetime) -> str:
    """«abierta», «cerrada» (a mano) o «vencida». Pura."""
    if cerrada is not None:
        return "cerrada"
    return "abierta" if _con_zona(ahora) < _con_zona(vence) else "vencida"


def segundos_restantes(vence: datetime, cerrada: datetime | None, ahora: datetime) -> int:
    if situacion(vence, cerrada, ahora) != "abierta":
        return 0
    return max(0, int((_con_zona(vence) - _con_zona(ahora)).total_seconds()))


def sale_por_la_puerta(estado: str, numero: int | None, tiene_pdf: bool) -> bool:
    """¿Este documento puede salir a firmarse? Numerado, esperando firma y con su PDF compilado. Pura."""
    return numero is not None and estado in ESPERAN_FIRMA and tiene_pdf


def por_borrar(nombres_pdf: list[str]) -> list[str]:
    """Los archivos que quedan en la otra laptop y hay que borrar al terminar: cada PDF descargado y el firmado que
    el firmador dejó a su lado («…[R].pdf»). Pura."""
    salida: list[str] = []
    for nombre in nombres_pdf:
        if not nombre or nombre in salida:
            continue
        salida.append(nombre)
        salida.append(f"{Path(nombre).stem}[R]{Path(nombre).suffix or '.pdf'}")
    return salida


class Freno:
    """Corta a quien prueba códigos (2026-12-11). En memoria: una puerta dura minutos y el servidor es uno solo.

    Cada código equivocado cuenta contra su ORIGEN; pasado el tope, de ese origen ni los códigos buenos se miran
    hasta que la ventana corre. No hay un tope para todos a la vez, a propósito: con un código de 59 bits, probar
    desde muchos orígenes no acerca a nadie, y un tope común le daría a cualquiera de internet la manera de cerrarle
    la puerta a quien sí tiene el código. La memoria tiene techo: se olvidan los fallos más viejos.
    """

    def __init__(self, por_origen: int = 8, ventana_s: int = 600, techo: int = 5000) -> None:
        self.por_origen, self.ventana_s, self.techo = por_origen, ventana_s, techo
        self._fallos: list[tuple[float, str]] = []

    def _vigentes(self, ahora: float) -> list[tuple[float, str]]:
        self._fallos = [(t, o) for t, o in self._fallos if ahora - t < self.ventana_s][-self.techo:]
        return self._fallos

    def permite(self, origen: str, ahora: float) -> bool:
        return sum(1 for _, o in self._vigentes(ahora) if o == origen) < self.por_origen

    def fallo(self, origen: str, ahora: float) -> None:
        self._vigentes(ahora).append((ahora, origen))

    def espera_s(self, origen: str, ahora: float) -> int:
        """Cuántos segundos faltan para que ese origen pueda volver a probar (0 si ya puede)."""
        if self.permite(origen, ahora):
            return 0
        propios = [t for t, o in self._vigentes(ahora) if o == origen]
        return max(1, int(self.ventana_s - (ahora - min(propios))))


def _ip(texto: str):
    try:
        return ipaddress.ip_address((texto or "").strip())
    except ValueError:
        return None


def ip_real(par: str, reenviado: str = "") -> str:
    """De dónde viene la petición, para el freno. La API escucha en 127.0.0.1 y todo le llega por el proxy de la web
    (y, desde fuera, por el enlace público): solo si el par inmediato es local se cree a `X-Forwarded-For`, leída de
    derecha a izquierda y saltando los saltos locales, así lo que un cliente escriba a la izquierda no lo disfraza.
    La misma regla que la mesa de partes virtual (los módulos no se importan entre sí). Pura."""
    p = _ip(par)
    if p is None or not p.is_loopback:
        return str(p) if p else (par or "")
    for parte in reversed([x for x in (reenviado or "").split(",") if x.strip()]):
        ip = _ip(parte)
        if ip is None:
            break
        if ip.is_loopback:
            continue
        return str(ip)
    return str(p)


def con_movimiento(movimientos: list | None, documento: int, que: str, cuando: datetime, nombre: str = "") -> list:
    """La lista de movimientos con uno más; el mismo (documento, qué, nombre) no se repite. El nombre cuenta porque un
    documento que cambia de asunto cambia el nombre de su PDF: bajarlo otra vez deja OTRO archivo en la laptop.
    Devuelve una lista NUEVA (una columna JSON solo se guarda si cambia el objeto). Pura."""
    actuales = list(movimientos or [])
    if any(m.get("documento") == documento and m.get("que") == que and (m.get("nombre") or "") == nombre for m in actuales):
        return actuales
    return [*actuales, {"documento": documento, "que": que, "cuando": cuando.isoformat(), "nombre": nombre}]


def paso(movimientos: list | None, documento: int, que: str) -> bool:
    return any(m.get("documento") == documento and m.get("que") == que for m in (movimientos or []))
