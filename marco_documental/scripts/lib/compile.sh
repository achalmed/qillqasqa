#!/usr/bin/env bash
# =====================================================================
#  lib/compile.sh  --  Invocacion del motor (una responsabilidad)
# ---------------------------------------------------------------------
#  Ejecuta CFG_PASADAS de CFG_MOTOR dentro del directorio del maestro.
#  El PDF queda junto al maestro (mismo contrato que el AWF).
# =====================================================================

# Firma de lo que una pasada deja para la siguiente (referencias, lastpage, indice).
_firma_aux() {
  (cd "$ENV_JOBDIR" && { cat "$ENV_JOB.aux" "$ENV_JOB.toc" 2>/dev/null || true; } | md5sum)
}

compile_master() {
  # Al menos CFG_PASADAS; despues, mientras .aux o .toc cambien (indice, lastpage), hasta CFG_PASADAS_MAX.
  # Compilacion TIBIA (2026-11-12, el informe de la Semana tardaba ~90 s): con los auxiliares de la compilacion
  # anterior (cache_aux_restaurar), si la primera pasada los deja iguales ya estan convergidos y el PDF es el mismo
  # que daria la compilacion en frio: basta UNA pasada. Si esa pasada falla, se repite en frio sin ellos.
  local pasada firma firma_prev="" max="${CFG_PASADAS_MAX:-$CFG_PASADAS}" minimo="$CFG_PASADAS" tibia=false
  if [[ -n "${MDD_CACHE_AUX:-}" && -f "$ENV_JOBDIR/$ENV_JOB.aux" ]]; then
    tibia=true
    minimo=1
    firma_prev="$(_firma_aux)"
  fi
  for ((pasada = 1; pasada <= max; pasada++)); do
    log_info "Pasada $pasada/$max: $CFG_MOTOR $ENV_JOB.tex"
    if ! (cd "$ENV_JOBDIR" && "$CFG_MOTOR" "${CFG_OPCIONES[@]}" "$ENV_JOB.tex" >/dev/null); then
      if [[ "$tibia" == true ]]; then
        log_warn "Los auxiliares guardados no sirvieron; se compila en frio."
        clean_aux_files "$ENV_JOBDIR" "$ENV_JOB" >/dev/null
        tibia=false; minimo="$CFG_PASADAS"; firma_prev=""; pasada=0
        continue
      fi
      log_error "Fallo la compilacion. Revisa: $ENV_JOBDIR/$ENV_JOB.log"
      return 1
    fi
    firma="$(_firma_aux)"
    if (( pasada >= minimo )) && [[ "$firma" == "$firma_prev" ]]; then
      break
    fi
    firma_prev="$firma"
  done
  log_ok "PDF generado: $ENV_JOBDIR/$ENV_JOB.pdf ($pasada pasada$( ((pasada == 1)) || echo s))"
}

# La cache de auxiliares (MDD_CACHE_AUX, una carpeta por documento): fuera de la carpeta del maestro, que no los
# conserva (NORMATIVA §5). Solo la pide quien recompila el mismo documento muchas veces (generadores/informe-sr).
cache_aux_restaurar() {
  [[ -n "${MDD_CACHE_AUX:-}" && -d "$MDD_CACHE_AUX" ]] || return 0
  local ext
  for ext in aux toc out; do
    [[ -f "$MDD_CACHE_AUX/$ENV_JOB.$ext" ]] && cp -f "$MDD_CACHE_AUX/$ENV_JOB.$ext" "$ENV_JOBDIR/"
  done
  return 0
}

cache_aux_guardar() {
  [[ -n "${MDD_CACHE_AUX:-}" ]] || return 0
  mkdir -p "$MDD_CACHE_AUX"
  local ext
  for ext in aux toc out; do
    [[ -f "$ENV_JOBDIR/$ENV_JOB.$ext" ]] && cp -f "$ENV_JOBDIR/$ENV_JOB.$ext" "$MDD_CACHE_AUX/"
  done
  return 0
}
