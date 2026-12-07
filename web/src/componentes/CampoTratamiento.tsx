/**
 * EL TRATAMIENTO del destinatario («Señor:», «Doctora:», «Ingeniero:»…), con la lista del tipo y la posibilidad de
 * escribir otro (2026-10-26, Edison: «hay que ampliar el tratamiento, incluso con capacidad de poner otro»). Lo usan la
 * fila del destinatario del formulario y la hoja del Formato Word. Lo escrito a mano lleva los dos puntos de la casa
 * («Monseñor» → «Monseñor:»), como las opciones de la lista.
 */
import Autocomplete from '@mui/material/Autocomplete'
import InputBase from '@mui/material/InputBase'
import TextField from '@mui/material/TextField'

/** «Doctor» → «Doctor:»; vacío queda vacío. Pura. */
export const conDosPuntos = (t: string): string => {
  const limpio = t.trim().replace(/\s*:+\s*$/, '')
  return limpio ? `${limpio}:` : ''
}

export default function CampoTratamiento({ valor, opciones, alCambiar, hoja = false, deshabilitado = false, letra, alEnfocar }: {
  valor: string
  opciones: string[]
  alCambiar: (v: string) => void
  /** En la hoja de Word: sin caja, como texto de la página. */
  hoja?: boolean
  deshabilitado?: boolean
  letra?: number
  alEnfocar?: () => void
}) {
  const fijar = (v: string | null) => {
    const nuevo = conDosPuntos(v ?? '')
    if (nuevo !== valor) alCambiar(nuevo)
  }
  return (
    <Autocomplete
      freeSolo
      autoSelect
      disableClearable
      size="small"
      options={opciones}
      value={valor}
      disabled={deshabilitado}
      onChange={(_, v) => fijar(typeof v === 'string' ? v : '')}
      onBlur={(e) => fijar((e.target as HTMLInputElement).value)}
      onFocus={alEnfocar}
      sx={hoja ? { minWidth: 120, display: 'inline-flex' } : { width: 140, flex: '0 0 auto' }}
      renderInput={(params) =>
        hoja ? (
          <InputBase ref={params.InputProps.ref} inputProps={{ ...params.inputProps, 'aria-label': 'Tratamiento' }}
            placeholder="Tratamiento" sx={{ fontSize: letra, fontStyle: valor ? 'normal' : 'italic' }} />
        ) : (
          // La etiqueta siempre arriba: el valor «Señor:» no siempre la empujaba y en el celular se montaban (2026-10-28).
          <TextField {...params} label="Trat." placeholder="Señor:" InputLabelProps={{ ...params.InputLabelProps, shrink: true }} />
        )
      }
    />
  )
}
