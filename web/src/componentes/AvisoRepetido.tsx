/**
 * AvisoRepetido — «¿este oficio ya se hizo?» (2026-10-22, Edison: «a veces, sin darse cuenta, hacen el mismo oficio dos
 * veces»). Mientras se redacta, con lo que hay en pantalla (asunto, destinatario, institución), pregunta al servidor
 * por documentos que parecen el mismo (POST /api/documentos/{id}/parecidos; servicios/duplicados.py) y lo dice en una
 * línea, con «Abrir» y «No es el mismo». Avisa; nunca impide. «No es el mismo» se recuerda en este navegador.
 */
import { useEffect, useMemo, useState } from 'react'
import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import { useNavigate } from 'react-router'
import { api } from '@qillqa/tiqsi'

interface Parecido { id: number; numero_completo: string; asunto: string; fecha: string; estado: string; parecido: number }

const claveDescarte = (id: number | string) => `qillqa_no_repetido_${id}`
const leerDescartes = (id: number | string): number[] => {
  try { return JSON.parse(localStorage.getItem(claveDescarte(id)) || '[]') as number[] } catch { return [] }
}

export default function AvisoRepetido({ documentoId, campos, numerado }: {
  documentoId: number | string
  campos: Record<string, string>
  /** Ya numerado: el aviso sigue sirviendo (para archivar el repetido), pero no se busca al escribir. */
  numerado: boolean
}) {
  const navegar = useNavigate()
  const [lista, setLista] = useState<Parecido[]>([])
  const [descartados, setDescartados] = useState<number[]>(() => leerDescartes(documentoId))
  // Solo lo que decide si es el mismo: el asunto y a quién va.
  const huella = useMemo(() => JSON.stringify([campos.asunto, campos.destinatario_nombre, campos.destinatario_institucion]),
    [campos.asunto, campos.destinatario_nombre, campos.destinatario_institucion])
  useEffect(() => {
    if (!(campos.asunto || '').trim()) { setLista([]); return }
    const t = window.setTimeout(() => {
      api<Parecido[]>(`/api/documentos/${documentoId}/parecidos`, {
        method: 'POST',
        body: JSON.stringify({ campos: numerado ? {} : { asunto: campos.asunto, destinatario_nombre: campos.destinatario_nombre, destinatario_institucion: campos.destinatario_institucion } }),
      }).then(setLista).catch(() => setLista([]))
    }, 900)
    return () => window.clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [documentoId, huella, numerado])
  const vigentes = lista.filter((p) => !descartados.includes(p.id))
  if (!vigentes.length) return null
  const p = vigentes[0]
  const fecha = p.fecha ? ` del ${String(p.fecha).slice(8, 10)}/${String(p.fecha).slice(5, 7)}/${String(p.fecha).slice(0, 4)}` : ''
  const descartar = () => {
    const nuevos = [...descartados, ...vigentes.map((x) => x.id)]
    setDescartados(nuevos)
    try { localStorage.setItem(claveDescarte(documentoId), JSON.stringify(nuevos)) } catch { /* sin almacenamiento */ }
  }
  return (
    <Alert
      severity="warning"
      variant="outlined"
      sx={{ mb: 1.5, borderRadius: 2, '& .MuiAlert-message': { flex: 1 } }}
      action={(
        <>
          <Button size="small" color="inherit" data-ruta={`/documentos/${p.id}`} onClick={() => navegar(`/documentos/${p.id}`)}>Abrir</Button>
          <Button size="small" color="inherit" onClick={descartar}>No es el mismo</Button>
        </>
      )}
    >
      Parece el mismo que el {p.numero_completo}{fecha}: «{p.asunto.slice(0, 110)}{p.asunto.length > 110 ? '…' : ''}», al mismo destinatario.
      {vigentes.length > 1 ? ` Y ${vigentes.length - 1} más.` : ''}
    </Alert>
  )
}
