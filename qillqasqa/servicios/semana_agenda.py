"""La AGENDA alimenta la Semana de representación (2026-11-09; `docs/arquitectura.md` §15 de Qillqa, `docs/decisiones.md`
§La agenda alimenta la Semana).

Edison: «que la agenda alimente sola la rendición de cuentas de la Semana de representación, con un solo lugar de verdad
para cada actividad». Tres reglas:

1. **Qué entra.** Un evento de la Agenda (Minka, «agenda.v1») pasa solo a la Semana, y con ella a la rendición, si cae en
   el periodo de la semana, es de tipo «Semana de representación» y está confirmado o realizado.
2. **Qué no entra, y se muestra.** Lo demás del periodo queda fuera con su motivo a la vista («Reunión en el despacho»,
   «Por confirmar», «Cancelado»): la reunión que alguien del equipo que no viajó agendó en el despacho no se cuela, pero
   tampoco se esconde. Lo automático se apaga (`automatica`) y cada evento se incluye o se excluye a mano.
3. **Un confirmado que ya pasó se revisa.** Confirmado con su día ya pasado: entra, pero queda «por revisar» hasta que
   alguien diga si se realizó (pasa a realizado en la Agenda) o no (se cancela y sale).

**Un solo lugar de verdad.** La actividad de la Semana guarda la referencia `datos.evento` = «tareas:evento:<id>» (el
contrato de referencias de Tiqsi) y lo suyo (sector, hallazgos, participantes, pedidos, fotos). Lo que comparte con el
evento (título, día, horas, lugar) se LEE siempre del evento (`superponer`) y se ESCRIBE en él (`agenda.cambiar_actividad`),
desde la Semana, su informe o la rendición. Lo que queda en `datos` de esos campos es el último valor conocido, para cuando
la Semana corre sin la Agenda; con la Agenda presente nunca se lee.

Lo puro (`clasificar`, `superponer`, `evento_de`) se prueba sin base (tests/test_semana_agenda.py).
"""
from __future__ import annotations

import re
import unicodedata

PREFIJO = "tareas:evento:"
TIPO_SR = "semana_representacion"
ENTRAN = ("confirmado", "realizado")
# Lo que la actividad comparte con su evento (y viaja a la Agenda al cambiarlo).
COMPARTIDOS = ("titulo", "fecha", "hora_inicio", "hora_fin", "lugar")
# Claves internas: no van al informe.
INTERNAS = ("evento", "origen", "excluida", "agenda")
# Una semana cerrada no la cambia la agenda: lo informado queda como se informó.
CERRADAS = ("hecho", "archivado")


def ref(evento_id: int) -> str:
    return f"{PREFIJO}{int(evento_id)}"


def evento_de(datos: dict | None) -> int | None:
    """El id del evento de la Agenda al que remite la actividad, o None."""
    valor = str((datos or {}).get("evento") or "")
    resto = valor[len(PREFIJO):] if valor.startswith(PREFIJO) else ""
    return int(resto) if resto.isdigit() else None


def ajustes_de(resto: dict | None) -> dict:
    """{automatica, incluir: [ids], excluir: [ids]} de `semana.resto["agenda"]` (por omisión, automática)."""
    a = dict((resto or {}).get("agenda") or {})
    return {"automatica": a.get("automatica", True) is not False,
            "incluir": sorted({int(i) for i in a.get("incluir") or [] if str(i).isdigit()}),
            "excluir": sorted({int(i) for i in a.get("excluir") or [] if str(i).isdigit()})}


def motivo_fuera(ficha: dict, inicio: str, fin: str) -> str:
    """Por qué el evento NO entra solo a la semana ('' si entra). Pura."""
    if not (inicio <= ficha["fecha"] <= fin):
        return "Fuera del periodo de la semana"
    if ficha.get("serie"):
        return "Se repite en la agenda (una serie no entra sola)"
    if ficha.get("tipo") != TIPO_SR:
        return f"No es de la Semana: {ficha.get('tipo_nombre') or ficha.get('tipo')}"
    if ficha.get("todo_el_dia") and int(ficha.get("dias") or 1) > 1:
        return "Marca los días de la semana, no es una actividad"
    if ficha.get("estado") not in ENTRAN:
        return str(ficha.get("estado_nombre") or ficha.get("estado"))
    return ""


def clasificar(fichas: list[dict], inicio: str, fin: str, ajustes: dict, hoy: str) -> dict:
    """Reparte los eventos del periodo: {entran: [ficha + {a_mano, por_revisar}], fuera: [ficha + {motivo, a_mano}]}.

    - Excluido a mano: fuera, aunque cumpla. Incluido a mano: entra aunque no sea de la Semana (no si se repite ni si
      está cancelado, descartado o suspendido: lo que no ocurrió no se rinde).
    - Con lo automático apagado, lo que cumple sale «fuera» con ese motivo, salvo lo incluido a mano.
    - `por_revisar`: confirmado y su día ya pasó (¿se realizó?). Pura."""
    entran, fuera = [], []
    for f in sorted(fichas, key=lambda x: (x["fecha"], x.get("hora_inicio") or "99:99", x["id"])):
        motivo = motivo_fuera(f, inicio, fin)
        a_mano = False
        if f["id"] in ajustes["excluir"]:
            motivo, a_mano = "Excluido a mano", True
        elif f["id"] in ajustes["incluir"] and not f.get("serie") and f.get("estado") not in ("cancelado", "descartado", "suspendido") \
                and inicio <= f["fecha"] <= fin:
            motivo, a_mano = "", True
        elif not motivo and not ajustes["automatica"]:
            motivo = "Lo automático está apagado"
        if motivo:
            fuera.append({**f, "motivo": motivo, "a_mano": a_mano})
        else:
            entran.append({**f, "a_mano": a_mano, "por_revisar": f.get("estado") == "confirmado" and f["fecha"] < hoy})
    return {"entran": entran, "fuera": fuera}


def _palabras(texto: str) -> set[str]:
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return {p for p in re.findall(r"[a-z0-9ñ]+", t) if len(p) >= 4}


def parecido(a: str, b: str) -> float:
    """0 a 1: cuántas palabras (de cuatro letras o más, sin tildes) comparten dos títulos. Pura."""
    pa, pb = _palabras(a), _palabras(b)
    return len(pa & pb) / len(pa | pb) if pa and pb else 0.0


def casar(ficha: dict, sueltas: list[dict]) -> str | None:
    """El código de la actividad ya registrada SIN evento que es este evento (del mismo día, con el título parecido o la
    misma hora de inicio), o None. Así, al encender la agenda en una semana que ya tenía actividades, se vinculan en vez de
    duplicarse. Solo si hay una sola candidata clara. Pura; `sueltas`: los `datos` de las actividades sin evento."""
    candidatas = []
    for d in sueltas:
        if str(d.get("fecha") or "")[:10] != ficha["fecha"]:
            continue
        p = parecido(ficha.get("titulo") or "", d.get("titulo") or "")
        misma_hora = bool(ficha.get("hora_inicio")) and str(d.get("hora_inicio") or "")[:5] == ficha["hora_inicio"]
        puntaje = p + (0.3 if misma_hora else 0.0)
        if p >= 0.34 or (misma_hora and p >= 0.15):
            candidatas.append((puntaje, str(d.get("id") or "")))
    candidatas.sort(reverse=True)
    if not candidatas or (len(candidatas) > 1 and candidatas[0][0] - candidatas[1][0] < 0.15):
        return None
    return candidatas[0][1] or None


def superponer(datos: dict, ficha: dict | None) -> dict:
    """La actividad con lo que comparte tomado del evento VIGENTE, y `agenda` (id, estado, tipo) para mostrarlo. Sin ficha
    (la Agenda no está o el evento se borró), los datos como están. Pura."""
    if ficha is None:
        return dict(datos)
    salida = {**datos, **{k: ficha.get(k) or None for k in COMPARTIDOS}}
    salida["titulo"] = ficha.get("titulo") or datos.get("titulo")
    salida["agenda"] = {"id": ficha["id"], "estado": ficha.get("estado"), "estado_nombre": ficha.get("estado_nombre"),
                        "tipo_nombre": ficha.get("tipo_nombre"), "participantes": ficha.get("participantes") or []}
    return salida


def para_informe(datos: dict) -> dict:
    """La actividad sin las claves internas (lo que el generador del informe lee)."""
    return {k: v for k, v in datos.items() if k not in INTERNAS}


def pie(datos: dict) -> str:
    """El pie propuesto para una foto de la actividad: su título y su localidad o distrito («Visita de trabajo al Hospital…,
    Huanta»). Pura; es el mismo que proponen las fotos al asignarse a la actividad."""
    titulo = str(datos.get("titulo") or "").strip()
    lugar = str(datos.get("localidad") or datos.get("distrito") or "").strip()
    return f"{titulo}, {lugar}" if titulo and lugar and lugar.lower() not in titulo.lower() else titulo


def cambio_compartido(guardados: dict, ficha: dict | None) -> dict:
    """{campo: valor vigente} de lo compartido que cambió en la Agenda respecto del último valor conocido de la actividad
    (vacío si nada o sin ficha). Pura."""
    if ficha is None:
        return {}
    return {k: ficha.get(k) or None for k in COMPARTIDOS if (ficha.get(k) or None) != (guardados.get(k) or None)}


def para_guardar(datos: dict) -> dict:
    """Lo que se guarda en `datos`: sin `agenda` (el estado y el tipo del evento se leen de él, no se copian)."""
    return {k: v for k, v in datos.items() if k != "agenda"}


def ordenar_dias(filas: list) -> None:
    """`orden_dia` de cada actividad por su hora de inicio (las sin hora, al final, por código), en cada día. Sobre filas
    con `.codigo` y `.datos` ya superpuestos en `vigentes` (se escribe solo `orden_dia`)."""
    por_dia: dict[str, list] = {}
    for a in filas:
        por_dia.setdefault(str(a.datos.get("fecha") or ""), []).append(a)
    for del_dia in por_dia.values():
        del_dia.sort(key=lambda a: (str(a.datos.get("hora_inicio") or "99:99"), a.codigo))
        for i, a in enumerate(del_dia, start=1):
            if a.datos.get("orden_dia") != i:
                a.datos = {**a.datos, "orden_dia": i}


# --- Con la base y la Agenda -----------------------------------------------------------------------------------------


def _agenda():
    from qillqasqa.servicios.personal import opcional

    agenda = opcional("agenda.v1")
    return agenda if agenda is not None and hasattr(agenda, "del_periodo") else None


async def fichas_de(filas: list) -> dict[int, dict]:
    """{evento_id: ficha} de las actividades vinculadas (vacío sin la Agenda)."""
    agenda = _agenda()
    ids = {evento_de(a.datos) for a in filas} - {None}
    return await agenda.actividades_de(ids) if agenda is not None and ids else {}


def hecho_actividad(semana, codigo: str, datos: dict, origen: str) -> tuple[str, str, dict, str]:
    """«sr.actividad_registrada» de una actividad nueva de la Semana (2026-11-12, auditoría de integraciones, pendiente 7:
    el vocabulario de reglas lo ofrecía y nadie lo emitía): (nombre, entidad, datos, clave). `origen`: «a mano» o
    «agenda». Pura."""
    d = datos or {}
    return ("sr.actividad_registrada", f"sr:{semana.id}",
            {"semana": semana.codigo or str(semana.id), "codigo": codigo, "titulo": str(d.get("titulo") or "")[:300],
             "fecha": str(d.get("fecha") or ""), "distrito": str(d.get("distrito") or d.get("localidad") or ""), "origen": origen},
            f"sr:{semana.id}:actividad:{codigo}:registrada")


async def sincronizar(sesion, semana, hoy: str) -> dict | None:
    """Pone la Semana al día con la Agenda, en la sesión de quien llama (sin commit; bloquea la semana mientras): crea la
    actividad de cada evento que entra y aún no la tiene (código siguiente, `origen` «agenda»; o vincula la ya registrada
    sin evento que es la misma, `casar`) y marca `excluida` (con su motivo) la vinculada cuyo evento dejó de cumplir, o la
    limpia si volvió a cumplir. Una semana cerrada («hecho», «archivado») no se toca: solo se lee. Devuelve el resumen para la pantalla
    {automatica, cerrada, entran, fuera, por_revisar, creadas, vinculadas} o None sin la Agenda o sin periodo."""
    from sqlalchemy import select

    from qillqasqa.modelos import ActividadSR, SemanaSR
    from qillqasqa.servicios import semanas_sr as sr

    agenda = _agenda()
    periodo = (semana.expediente or {}).get("periodo") or {}
    inicio, fin = str(periodo.get("inicio") or "")[:10], str(periodo.get("fin") or "")[:10]
    if agenda is None or len(inicio) != 10 or len(fin) != 10:
        return None
    await sesion.execute(select(SemanaSR.id).where(SemanaSR.id == semana.id).with_for_update())
    filas = list((await sesion.execute(select(ActividadSR).where(ActividadSR.semana_id == semana.id)
                                       .order_by(ActividadSR.orden, ActividadSR.id))).scalars().all())
    ajustes = ajustes_de(semana.resto)
    fichas = {f["id"]: f for f in await agenda.del_periodo(inicio, fin)}
    vinculadas = {evento_de(a.datos): a for a in filas if evento_de(a.datos) is not None}
    # Lo vinculado que salió del periodo (se movió de día) o se borró también se mira.
    faltan = set(vinculadas) - set(fichas)
    if faltan:
        fichas.update(await agenda.actividades_de(faltan))
    reparto = clasificar(list(fichas.values()), inicio, fin, ajustes, hoy)
    creadas, vinculadas_ahora = [], []
    cerrada = semana.estado in CERRADAS
    sueltas = {a.codigo: a for a in filas if evento_de(a.datos) is None}
    orden = max((a.orden for a in filas), default=0)
    codigos = [a.codigo for a in filas]
    for f in reparto["entran"]:
        if f["id"] in vinculadas or cerrada:
            continue
        # La que ya estaba registrada a mano (sin evento) se vincula: no se duplica.
        previa = sueltas.get(casar(f, [a.datos for a in sueltas.values()]) or "")
        if previa is not None:
            previa.datos = {**previa.datos, "evento": ref(f["id"])}
            vinculadas[f["id"]] = previa
            del sueltas[previa.codigo]
            vinculadas_ahora.append(previa.codigo)
            continue
        codigo = sr.siguiente_codigo("actividades", codigos)
        codigos.append(codigo)
        orden += 1
        datos = {"id": codigo, "evento": ref(f["id"]), "origen": "agenda", **{k: f.get(k) or None for k in COMPARTIDOS},
                 "tipo": None, "sector": None, "participantes": [], "hallazgos": [], "pedidos": [], "documentos": [],
                 "fotos": []}
        nueva = ActividadSR(semana_id=semana.id, codigo=codigo, orden=orden, datos=datos)
        sesion.add(nueva)
        filas.append(nueva)
        creadas.append(codigo)
        # Lo que la Agenda trajo cuenta como actividad registrada (2026-11-12): las reglas y el chat se enteran.
        from qillqasqa import eventos as qillqasqa_eventos

        nombre, entidad, hecho, clave = hecho_actividad(semana, codigo, datos, "agenda")
        await qillqasqa_eventos.emitir(sesion, "sr.actividad_registrada", entidad, hecho, clave=clave)
    motivos = {f["id"]: f["motivo"] for f in reparto["fuera"]}
    for eid, a in vinculadas.items():
        if cerrada:
            break
        motivo = motivos.get(eid) if eid in fichas else "El evento ya no está en la agenda"
        if motivo and (a.datos.get("excluida") or {}).get("motivo") != motivo:
            a.datos = {**a.datos, "excluida": {"motivo": motivo}}
        elif not motivo and a.datos.get("excluida"):
            a.datos = {k: v for k, v in a.datos.items() if k != "excluida"}
    # Lo que copian del nombre de la actividad otras partes de la semana sigue al vigente (2026-11-09): el último valor
    # conocido, los pies de foto que eran el propuesto (los escritos a mano no se tocan) y el álbum de la Mediateca.
    albumes = []
    if not cerrada:
        fotos = None
        for eid, a in vinculadas.items():
            cambios = cambio_compartido(a.datos, fichas.get(eid))
            if not cambios:
                continue
            nuevo = {**a.datos, **cambios}
            pie_viejo, pie_nuevo = pie(a.datos), pie(nuevo)
            if pie_viejo != pie_nuevo:
                if fotos is None:
                    from qillqasqa.modelos import FotoSR
                    fotos = list((await sesion.execute(select(FotoSR).where(FotoSR.semana_id == semana.id))).scalars().all())
                for f in fotos:
                    if f.datos.get("actividad") == a.codigo and str(f.datos.get("pie") or "") in (pie_viejo, ""):
                        f.datos = {**f.datos, "pie": pie_nuevo}
            if "titulo" in cambios:
                albumes.append((f"{semana.codigo} · {a.codigo}", f"{semana.codigo} · {a.codigo} · {cambios['titulo']}"))
            a.datos = nuevo
    if creadas or vinculadas_ahora:
        vigentes_ = [_Vista(a.codigo, superponer(a.datos, fichas.get(evento_de(a.datos)))) for a in filas]
        ordenar_dias(vigentes_)
        orden_dia = {v.codigo: v.datos.get("orden_dia") for v in vigentes_}
        for a in filas:
            if a.datos.get("orden_dia") != orden_dia.get(a.codigo):
                a.datos = {**a.datos, "orden_dia": orden_dia.get(a.codigo)}
        await sesion.flush()
    codigo_de = {evento_de(a.datos): a.codigo for a in filas if evento_de(a.datos) is not None}
    entran = [{**f, "codigo": codigo_de.get(f["id"])} for f in reparto["entran"]]
    return {"automatica": ajustes["automatica"], "cerrada": cerrada, "vinculadas": vinculadas_ahora, "albumes": albumes, "entran": entran,
            "fuera": [{**f, "codigo": codigo_de.get(f["id"])} for f in reparto["fuera"]],
            "por_revisar": [f for f in entran if f["por_revisar"]], "creadas": creadas}


async def renombrar_albumes(albumes: list[tuple[str, str]]) -> None:
    """Lleva a la Mediateca («medios.v2.renombrar_album») el título nuevo de cada actividad: DESPUÉS del commit de la
    semana (la Mediateca abre su propia sesión). Sin la Mediateca, o una anterior al 2026-11-09, no hace nada."""
    from qillqasqa.servicios.personal import opcional

    medios = opcional("medios.v2")
    if medios is None or not albumes or not hasattr(medios, "renombrar_album"):
        return
    for prefijo, nombre in albumes:
        try:
            await medios.renombrar_album(prefijo, nombre)
        except Exception:  # noqa: BLE001 — la Mediateca es un añadido: la semana no falla por ella
            pass


class _Vista:
    def __init__(self, codigo: str, datos: dict):
        self.codigo, self.datos = codigo, datos


async def vigentes(filas: list, con_excluidas: bool = False) -> list[dict]:
    """Los `datos` de cada actividad con lo compartido tomado de su evento; sin las excluidas, salvo `con_excluidas`."""
    fichas = await fichas_de(filas)
    vistas = [_Vista(a.codigo, superponer(a.datos, fichas.get(evento_de(a.datos)))) for a in filas]
    # El orden del día sale de la hora VIGENTE (la del evento, que pudo cambiarse en la Agenda); las excluidas, al final.
    ordenar_dias([v for v in vistas if not v.datos.get("excluida")])
    for v in vistas:
        if v.datos.get("excluida"):
            v.datos = {**v.datos, "orden_dia": 99}
    return [v.datos for v in vistas if con_excluidas or not v.datos.get("excluida")]


async def escribir_compartidos(datos_antes: dict, datos: dict, usuario_id: int | None) -> dict:
    """Si la actividad está vinculada, lleva a la Agenda lo compartido que cambió (respecto del evento vigente) y devuelve los
    datos con lo que la Agenda dejó. ValueError si la Agenda lo rechaza. Sin vínculo o sin la Agenda, los datos tal cual."""
    agenda = _agenda()
    eid = evento_de(datos_antes) or evento_de(datos)
    if agenda is None or eid is None:
        return datos
    actual = (await agenda.actividades_de([eid])).get(eid)
    if actual is None:
        return datos
    cambios = {k: datos.get(k) or "" for k in COMPARTIDOS if k in datos and (datos.get(k) or "") != (actual.get(k) or "")}
    ficha = await agenda.cambiar_actividad(eid, cambios, usuario_id) if cambios else actual
    return para_guardar({**superponer(datos, ficha), "evento": ref(eid)})


async def agendar(semana_id: int, datos: dict, usuario_id: int | None) -> dict:
    """Una actividad nueva registrada en la Semana se agenda (tipo «Semana de representación», vinculada a la semana) y queda
    referida a su evento. Sin la Agenda o sin título y día, los datos tal cual."""
    agenda = _agenda()
    if agenda is None or not str(datos.get("titulo") or "").strip() or len(str(datos.get("fecha") or "")) < 10:
        return datos
    ficha = await agenda.crear_actividad({k: datos.get(k) or "" for k in COMPARTIDOS}, usuario_id, [f"sr:{semana_id}"])
    return para_guardar({**superponer(datos, ficha), "evento": ref(ficha["id"])})
