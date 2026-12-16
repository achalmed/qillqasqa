import { useEffect, useState } from 'react'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import LinearProgress from '@mui/material/LinearProgress'
import Collapse from '@mui/material/Collapse'
import Snackbar from '@mui/material/Snackbar'
import CloudSyncIcon from '@mui/icons-material/CloudSync'
import LaptopOutlinedIcon from '@mui/icons-material/LaptopOutlined'
import UsbOutlinedIcon from '@mui/icons-material/UsbOutlined'
import { carpetaDisponible, contarPendientes } from '../sync/sincronizador'
import { DESTINOS, ORDEN_DESTINOS, leerCarpeta, sincronizarEn, textoResumen, type Destino } from '../sync/destinos'
import { avisoDeProblemas, hayProblemas } from '../sync/pendientes'

interface Estado {
  dir: FileSystemDirectoryHandle
  /** null: no se pudo contar (falta el permiso de esta sesión). */
  pendientes: number | null
  /** false: la carpeta no responde (el USB no está conectado). */
  disponible: boolean
}

/**
 * Aviso automático en la bandeja: si el dispositivo ya tiene carpetas de sincronización elegidas (mismo origen),
 * invita a copiar lo nuevo sin salir de la lista. Desde el 2026-10-26, una línea por destino, la laptop y el USB, con
 * su carpeta y su botón: quien copia ve dónde (antes un solo «Sincronizar ahora» copiaba a la carpeta que hubiera,
 * sin decir cuál). Cuenta los pendientes SIN pedir permiso (si ya está concedido); sin él, la línea se muestra sin
 * número. No aparece en navegadores sin soporte ni si no hay carpetas.
 */
export default function AvisoSync() {
  const soportado = typeof window !== 'undefined' && 'showDirectoryPicker' in window
  const [destinos, setDestinos] = useState<Partial<Record<Destino, Estado>>>({})
  const [sincronizando, setSincronizando] = useState<Destino | null>(null)
  const [prog, setProg] = useState<{ hecho: number; total: number } | null>(null)
  // Qué se está haciendo mientras no hay archivos que contar (la revisión de cada semana, sobre todo).
  const [paso, setPaso] = useState('')
  const [aviso, setAviso] = useState<{ texto: string; tipo: 'success' | 'error' } | null>(null)
  const [oculto, setOculto] = useState(false)

  useEffect(() => {
    if (!soportado) return
    let vivo = true
    for (const d of ORDEN_DESTINOS) {
      void leerCarpeta(d).then(async (dir) => {
        if (!dir || !vivo) return
        let estado: Estado = { dir, pendientes: null, disponible: true }
        try {
          // queryPermission NO requiere gesto: si ya está concedido, se mira la carpeta y se cuenta.
          if ((await dir.queryPermission?.({ mode: 'readwrite' })) === 'granted') {
            const disponible = await carpetaDisponible(dir)
            estado = { dir, disponible, pendientes: disponible ? await contarPendientes(dir) : null }
          }
        } catch {
          /* la carpeta pudo moverse o borrarse: se ofrece igual y, al copiar, se dice qué pasó */
        }
        if (vivo) setDestinos((x) => ({ ...x, [d]: estado }))
      })
    }
    return () => {
      vivo = false
    }
  }, [soportado])

  const correr = async (d: Destino) => {
    const estado = destinos[d]
    if (!estado) return
    setSincronizando(d)
    setProg({ hecho: 0, total: 0 })
    setPaso('')
    try {
      const { resumen, firmados } = await sincronizarEn(d, estado.dir, (hecho, total) => setProg({ hecho, total }), setPaso)
      setDestinos((x) => ({ ...x, [d]: { ...estado, pendientes: resumen.errores, disponible: true } }))
      // Lo que no se copió y los firmados que no entraron se dicen aquí también (2026-12-11): quien sincroniza desde
      // la bandeja no veía nada de esto y seguía con el PDF o el firmado de antes.
      const problemas = avisoDeProblemas(resumen.fallos, firmados)
      setAviso({ texto: `Copiado ${DESTINOS[d].en} «${estado.dir.name}»: ${textoResumen(resumen)}.${problemas ? ` ${problemas}` : ''}`, tipo: hayProblemas(resumen.fallos, firmados) || resumen.errores ? 'error' : 'success' })
    } catch (e) {
      setAviso({ texto: e instanceof Error ? e.message : 'Error al sincronizar.', tipo: 'error' })
    } finally {
      setSincronizando(null)
      setProg(null)
      setPaso('')
    }
  }

  // Una línea por destino que tenga algo que hacer (o que no se pudo contar); el aviso, si queda alguna.
  const lineas = ORDEN_DESTINOS.filter((d) => {
    const e = destinos[d]
    return e && (sincronizando === d || e.pendientes === null || e.pendientes > 0)
  })
  const mostrar = soportado && !oculto && lineas.length > 0
  const pct = prog && prog.total ? Math.round((prog.hecho / prog.total) * 100) : 0

  return (
    <>
      <Collapse in={mostrar}>
        <Alert severity="info" icon={<CloudSyncIcon />} onClose={sincronizando ? undefined : () => setOculto(true)}
          sx={{ mb: 2, '& .MuiAlert-message': { flex: 1, minWidth: 0 } }}>
          <Box sx={{ display: 'flex', flexDirection: 'column', gap: 0.75 }}>
            {lineas.map((d) => {
              const e = destinos[d]!
              const Icono = d === 'laptop' ? LaptopOutlinedIcon : UsbOutlinedIcon
              const lugar = `${d === 'usb' ? 'USB' : 'Laptop'} «${e.dir.name}»`
              const texto = sincronizando === d && prog
                ? prog.total === 0
                  ? paso || `Revisando ${DESTINOS[d].en} «${e.dir.name}»…`
                  : `Copiando ${DESTINOS[d].en} «${e.dir.name}»: ${prog.hecho} de ${prog.total}`
                : !e.disponible
                  ? `${lugar}: no está conectado`
                  : e.pendientes === null
                    ? `${lugar}: hay documentos para copiar`
                    : `${lugar}: ${e.pendientes} nuevo${e.pendientes === 1 ? '' : 's'} o actualizado${e.pendientes === 1 ? '' : 's'}`
              return (
                <Box key={d}>
                  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
                    <Icono fontSize="small" sx={{ color: 'text.secondary' }} />
                    <Box component="span" sx={{ flex: 1, minWidth: 160 }}>{texto}</Box>
                    <Button color="inherit" size="small" variant="outlined" onClick={() => void correr(d)} disabled={sincronizando !== null}>
                      {sincronizando === d ? 'Copiando…' : DESTINOS[d].boton}
                    </Button>
                  </Box>
                  {sincronizando === d && prog && (
                    <LinearProgress variant={prog.total ? 'determinate' : 'indeterminate'} value={pct} sx={{ mt: 0.75, borderRadius: 1 }} />
                  )}
                </Box>
              )
            })}
          </Box>
        </Alert>
      </Collapse>
      <Snackbar
        open={aviso !== null}
        // Un problema no se esconde solo: se queda hasta que la persona lo cierra.
        autoHideDuration={aviso?.tipo === 'error' ? null : 6000}
        onClose={() => setAviso(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'center' }}
      >
        <Alert severity={aviso?.tipo ?? 'success'} onClose={() => setAviso(null)}>
          {aviso?.texto}
        </Alert>
      </Snackbar>
    </>
  )
}
