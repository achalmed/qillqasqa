/**
 * MI ÁREA DE TRABAJO (2026-10-29). Edison: «una área propia donde cada usuario ve solo lo que está haciendo y desde ahí
 * enciende o apaga la visibilidad de cada uno»; y después, «que sea como una versión resumida de la bandeja, con sus
 * botones». Es la bandeja misma (`Bandeja area`): los documentos sin número que la cuenta creó o tiene a su cargo,
 * con la búsqueda, los filtros, la selección y el menú de cada fila de siempre, y la pastilla «Todos / Solo usted»
 * que cambia quién lo ve (`PUT /api/documentos/{id}/privado`; servicios/visibilidad.py).
 */
import Bandeja from './Bandeja'

export default function MiArea() {
  return <Bandeja area />
}
