"""La lista de semanas sale de la base, no de los `expediente.yaml` de disco (auditoría SR-08, 2026-11-14): provincias y
distritos del ámbito y los pedidos contados por su estado. Pruebas puras: la base es de mentira."""
import asyncio
from types import SimpleNamespace as N

from qillqasqa.api import semanas_sr as api
from qillqasqa.servicios import semanas_sr as sr


def test_las_etapas_de_los_pedidos_se_cuentan_sin_las_vacias():
    assert sr.etapas_pedidos({"registrado": 3, "derivado": 0, "respondido": 2, "inventado": 1, "": 4}) == {
        "registrados": 3, "respondidos": 2}
    assert sr.etapas_pedidos({}) == {}


class _Resultado:
    def __init__(self, filas):
        self._filas = filas

    def scalars(self):
        return iter(self._filas)

    def all(self):
        return self._filas


class _Sesion:
    """Responde, en orden, las consultas de `listar`: semanas, pedidos por semana, pedidos por estado, actividades."""

    def __init__(self, *respuestas):
        self.respuestas = list(respuestas)

    async def execute(self, _consulta):
        return _Resultado(self.respuestas.pop(0))


def test_la_semana_sin_carpeta_ni_yaml_al_dia_sale_igual_con_sus_pedidos(monkeypatch, tmp_path):
    # La SR-02 no tiene carpeta en disco: antes desaparecía de la lista; la SR-04 tenía el YAML sin pedidos.
    monkeypatch.setattr(api, "raiz_informes_sr", lambda: tmp_path)
    s = N(id=2, codigo="SR-02", carpeta="2026-09_SR-02_salud", estado="activo", numero=2, documento_id=None,
          informe={"version": "1.0", "estado": "aprobado"},
          expediente={"tema": "Salud", "periodo": {"inicio": "2026-09-14", "fin": "2026-09-18"},
                      "ambito": {"provincias": ["Huanta", "La Mar"], "distritos": ["Luricocha"]}})
    r = asyncio.run(api.listar(N(rol="asesor"), _Sesion([s], [(2, 57)], [(2, "registrado", 50), (2, "derivado", 7)], [(2, 9)])))
    (fila,) = r["semanas"]
    assert fila["codigo"] == "SR-02" and fila["pedidos"] == 57 and fila["actividades"] == 9
    assert fila["provincias"] == ["Huanta", "La Mar"] and fila["distritos"] == ["Luricocha"]
    assert fila["pedidos_estado"] == {"registrados": 50, "derivados": 7}
    assert fila["pdfs"] == [] and fila["borrador"] == [] and r["sin_importar"] == []
