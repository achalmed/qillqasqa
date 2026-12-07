"""lib/control.py — Lo AUTOMÁTICO del informe, en un solo lugar y bajo control de quien redacta (2026-11-12).

Edison: «hay información que no está en el editor… no tengo el control total de la información que se muestra en
el PDF». Todo lo que el generador escribe solo (títulos de las partes, etiquetas de las cifras, la ruta día por día,
el párrafo del balance, la lista de pedidos urgentes, el párrafo del registro fotográfico, el título y la fuente del
gráfico) sale de aquí, y informe.yaml puede:

  - cambiar un título:          titulos: {presentacion: «Carta a la región», …}
  - cambiar una cifra:          cifras: {pedidos: {etiqueta: «…», fuente: «…»}}
  - reescribir un texto:        balance_dato, registro_fotografico, grafico_balance_titulo, grafico_balance_fuente
  - quitar un elemento:         ocultar: [ruta, urgentes, balance_dato, registro, agenda, grafico]

Sin esas claves el PDF es el de siempre (salvo la concordancia del párrafo del balance: «1 fue visita», no
«1 fueron visitas»). `automaticos()` es lo mismo en datos: main.py lo escribe en editables/automaticos.json y el
editor de Qillqa lo muestra junto a cada parte («lo que saldrá si no lo cambia»).
"""
from __future__ import annotations

TITULOS = {
    "contenido": "Contenido",
    "ficha": "Ficha técnica",
    "notas": "Notas de esta versión",
    "registro": "Registro fotográfico",
    "presentacion": "Presentación",
    "resumen": "Resumen ejecutivo",
    "ruta": "La ruta, día por día",
    "marco": "La Semana de Representación",
    "galeria": "En imágenes",
    "balance": "Balance: sectores, entidades y prioridades",
    "seguimiento": "Compromisos del diputado",
    "urgentes": "Pedidos de atención urgente",
    "conclusiones": "Conclusiones y recomendaciones",
    "agenda": "Agenda inmediata",
}

REGISTRO = ("Las fotografías son del registro de la Semana de Representación y muestran el territorio, la ciudadanía "
            "y las actividades; no se publican imágenes de menores identificables. Los retratos del diputado son sus "
            "fotografías oficiales.")

# El título del gráfico del balance sigue al gráfico elegido (antes decía «Pedidos recogidos por sector» con cualquiera).
GRAFICOS = {
    "pedidos_sector": "Pedidos recogidos por sector",
    "entidades": "Entidades más requeridas",
    "prioridad": "Pedidos por prioridad",
    "tipo": "Actividades por tipo",
    "por_dia": "Actividades por día",
    "actividades_sector": "Actividades por sector",
}

TITULO_PORTADA = ["Semana de", "Representación"]

OCULTABLES = ("ruta", "urgentes", "balance_dato", "registro", "agenda", "grafico")


def _n(n: int, uno: str, varios: str, ninguno: str | None = None) -> str:
    """«1 pedido», «3 pedidos» y, si se da, la forma para cero («ningún pedido»)."""
    if n == 0 and ninguno is not None:
        return ninguno
    return f"{n} {uno if n == 1 else varios}"


def titulos(inf: dict) -> dict:
    propios = inf.get("titulos") or {}
    return {k: (str(propios.get(k) or "").strip() or v) for k, v in TITULOS.items()}


def ocultos(inf: dict) -> set[str]:
    return {str(x) for x in (inf.get("ocultar") or []) if str(x) in OCULTABLES}


def cifras(inf: dict, stats: dict) -> list[dict]:
    """Las cuatro cifras del resumen: el valor sale de los datos; la etiqueta y la fuente se pueden cambiar."""
    tercera = inf.get("cifra_resumen") or "horas"
    if tercera == "provincias":
        c3 = dict(clave="tercera", valor=str(len(stats["provincias"])),
                  etiqueta="provincias de la región recorridas en la Semana", fuente="Registro de la Semana")
    elif tercera == "ie":
        c3 = dict(clave="tercera", valor=str(stats["n_ie"]),
                  etiqueta="visitas de trabajo a instituciones educativas", fuente="Registro de la Semana")
    else:
        c3 = dict(clave="tercera", valor=str(stats["horas_decimal"]),
                  etiqueta=f"de actividad con horario registrado ({stats['n_con_hora']} de {stats['n_actividades']} actividades)",
                  fuente="Relato cronológico")
    lista = [
        dict(clave="actividades", valor=str(stats["n_actividades"]),
             etiqueta=f"actividades en {stats['n_dias']} días de trabajo en el territorio", fuente="Relato cronológico"),
        dict(clave="pedidos", valor=str(stats["n_pedidos"]),
             etiqueta="pedidos y hallazgos recogidos, cada uno con su entidad competente", fuente="Registro de la Semana"),
        c3,
        dict(clave="entidades", valor=str(stats["n_entidades"]),
             etiqueta="entidades e instancias competentes identificadas", fuente="Registro de la Semana"),
    ]
    propias = inf.get("cifras") or {}
    for c in lista:
        p = propias.get(c["clave"]) or {}
        c["etiqueta_auto"], c["fuente_auto"] = c["etiqueta"], c["fuente"]
        c["etiqueta"] = str(p.get("etiqueta") or "").strip() or c["etiqueta"]
        c["fuente"] = str(p.get("fuente") or "").strip() or c["fuente"]
    return lista


def balance_dato(stats: dict) -> str:
    """El párrafo de datos del balance, con la concordancia de número («1 fue visita», «1 pedido es urgente»)."""
    n_ped, n_act = stats["n_pedidos"], stats["n_actividades"]
    if not (n_ped and stats["entidades"]):
        return f"Esta semana no registró pedidos: {_n(n_act, 'actividad', 'actividades')} sin pedidos individualizados."
    sector, k = (stats["pedidos_por_sector"].most_common(1) or [("", 0)])[0]
    entidad, m = stats["entidades"][0]
    pct = round(100 * k / n_ped)
    n_ie = stats["n_ie"]
    ie = ("ninguna fue visita de trabajo a una institución educativa" if n_ie == 0 else
          "1 fue visita de trabajo a una institución educativa" if n_ie == 1 else
          f"{n_ie} fueron visitas de trabajo a instituciones educativas")
    urg, alta = stats["por_prioridad"].get("urgente", 0), stats["por_prioridad"].get("alta", 0)
    urgentes = "ningún pedido es urgente" if urg == 0 else "1 pedido es urgente" if urg == 1 else f"{urg} pedidos son urgentes"
    if n_ped == 1:
        inicio = f"El único pedido recogido corresponde al sector {str(sector).lower()}"
        figura = "que figura como entidad requerida en ese pedido"
    else:
        inicio = (f"De los {n_ped} pedidos recogidos, {k} (el {pct} %) {'corresponde' if k == 1 else 'corresponden'} "
                  f"al sector {str(sector).lower()}")
        figura = f"que figura como entidad requerida en {m} de los {n_ped} pedidos registrados"
    actividades = "de la única actividad registrada" if n_act == 1 else f"de las {n_act} actividades registradas"
    return (f"{inicio}, y {actividades}, {ie}. La entidad más requerida es {entidad}, {figura}; {urgentes} "
            f"y {alta}, de prioridad alta.")


def ruta(dias: list[dict], mes_nombre: str) -> list[dict]:
    return [dict(dia=f"{d['fecha_obj'].day} de {mes_nombre.lower()}", ambito=str(d.get("ambito") or ""),
                 detalle=f"{_n(d['n_actividades'], 'actividad', 'actividades')}; {_n(d['n_pedidos'], 'pedido', 'pedidos')}.")
            for d in dias]


def urgentes(pedidos: list[dict]) -> list[dict]:
    return [dict(id=p.get("id"), pedido=str(p.get("pedido") or ""), entidades="; ".join(p.get("entidades") or []))
            for p in pedidos if p.get("prioridad_propuesta") == "urgente"]


def grafico(inf: dict, stats: dict, mes_nombre: str) -> dict:
    clave = inf.get("grafico_balance") or "pedidos_sector"
    titulo_auto = GRAFICOS.get(clave, GRAFICOS["pedidos_sector"])
    fuente_auto = f"Registro de la Semana de Representación, {mes_nombre.lower()} de {inf.get('anio')}. {stats['n_pedidos']} pedidos."
    return dict(clave=clave, titulo_auto=titulo_auto, fuente_auto=fuente_auto,
                titulo=str(inf.get("grafico_balance_titulo") or "").strip() or titulo_auto,
                fuente=str(inf.get("grafico_balance_fuente") or "").strip() or fuente_auto)


def control(inf: dict, stats: dict, dias: list[dict], pedidos: list[dict], mes_nombre: str) -> dict:
    """Lo que las plantillas leen como `ctl` (y el editor como automaticos.json)."""
    lineas = [str(x).strip() for x in (inf.get("titulo_portada") or []) if str(x).strip()]
    return dict(
        titulo_portada=lineas or TITULO_PORTADA,
        titulos=titulos(inf), ocultos=sorted(ocultos(inf)), cifras=cifras(inf, stats),
        balance_dato_auto=balance_dato(stats),
        balance_dato=str(inf.get("balance_dato") or "").strip() or balance_dato(stats),
        registro_auto=REGISTRO, registro=str(inf.get("registro_fotografico") or "").strip() or REGISTRO,
        ruta=ruta(dias, mes_nombre), urgentes=urgentes(pedidos), grafico=grafico(inf, stats, mes_nombre),
    )


def automaticos(ctl: dict, dias: list[dict]) -> dict:
    """Para el editor: lo calculado, los valores por defecto y, por día, el titular y la galería que salen solos."""
    return dict(ctl, titulos_auto=TITULOS, ocultables=list(OCULTABLES), dias={
        str(d["fecha"]): dict(titular_auto=d["titulo"],
                              galeria=[f["id"] for f in (d.get("cronica") or {}).get("galeria") or []])
        for d in dias})
