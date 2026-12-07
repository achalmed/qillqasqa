#!/usr/bin/env bash
# =====================================================================
#  lib/env.sh  --  Entorno de compilacion (una responsabilidad: rutas)
# ---------------------------------------------------------------------
#  Detecta la raiz del framework, resuelve el maestro y exporta las
#  variables kpathsea para que LuaLaTeX encuentre TODO el framework:
#
#    TEXINPUTS      -> clases, nucleo, membretes, estructuras, logos
#    TTFONTS        -> fuentes .ttf vendorizadas (assets/fonts/)
#    OPENTYPEFONTS  -> idem .otf (por si se agregan)
#
#  OJO: la ruta del despacho contiene ESPACIOS; kpathsea los tolera
#  (verificado con LuaLaTeX), por eso NO se citan dentro del valor.
#
#  Sale: ENV_FW, ENV_MASTER_ABS, ENV_JOBDIR, ENV_JOB.
# =====================================================================

env_resolve() {
  local script_dir="$1" master="$2"

  local up="$script_dir" i
  for ((i = 0; i < CFG_FW_LEVELS; i++)); do
    up="$up/.."
  done
  ENV_FW="$(cd "$up" && pwd)"

  [[ -f "$master" ]] || { log_error "No existe: $master"; return 1; }
  ENV_MASTER_ABS="$(cd "$(dirname "$master")" && pwd)/$(basename "$master")"
  ENV_JOBDIR="$(dirname "$ENV_MASTER_ABS")"
  ENV_JOB="$(basename "$ENV_MASTER_ABS" .tex)"
  return 0
}

env_export_rutas() {
  # El esquema documental (core/esquema/) y los esquemas (esquemas/*.tex) viven en
  # el Academic Writing Framework y se comparten, no se copian. Se localiza POR
  # NOMBRE con core/env.sh del workspace (WRITING_DIR), nunca por ruta relativa,
  # y va al FINAL: lo propio del MDD (core/lib/metadata.tex...) gana siempre.
  local awf="${WRITING_DIR:-}"
  if [[ -z "$awf" ]]; then
    local up="$ENV_FW"
    while [[ "$up" != / && ! -f "$up/core/env.sh" ]]; do up="$(dirname "$up")"; done
    [[ -f "$up/core/env.sh" ]] && awf="$(source "$up/core/env.sh" >/dev/null && printf '%s' "$WRITING_DIR")"
  fi
  local awf_paths=""
  [[ -n "$awf" && -d "$awf/core/esquema" ]] && awf_paths="${awf}:"
  # El perfil del despacho (MDD_PERFIL) va PRIMERO: sus archivos ganan a los de
  # core/perfil-defecto/ con el mismo nombre (perfil-despacho.tex, retratos, sello).
  local perfil_paths=""
  [[ -n "${MDD_PERFIL:-}" && -d "${MDD_PERFIL}" ]] && perfil_paths="${MDD_PERFIL}//:"
  # Los logotipos y retratos del despacho viven en la Mediateca central (2026-10-19, qillqa
  # docs/plataforma/mediateca-central.md): MEDIATECA_DIR/marca/{logo,retrato}, con los nombres que el
  # marco busca (sello-consigna.png, puno-guinda.pdf…). Van tras el perfil y antes de perfil-defecto.
  local marca_paths=""
  if [[ -n "${MDD_PERFIL:-}" ]]; then
    local mediateca="${MEDIATECA_DIR:-}"
    if [[ -z "$mediateca" ]]; then
      local up2="$ENV_FW"
      while [[ "$up2" != / && ! -f "$up2/core/env.sh" ]]; do up2="$(dirname "$up2")"; done
      [[ -f "$up2/core/env.sh" ]] && mediateca="$(source "$up2/core/env.sh" >/dev/null && printf '%s' "${MEDIATECA_DIR:-}")"
    fi
    local cat
    for cat in logo retrato; do
      [[ -n "$mediateca" && -d "$mediateca/marca/$cat" ]] && marca_paths="${marca_paths}${mediateca}/marca/${cat}:"
    done
  fi
  # El diccionario compartido del ecosistema (2026-11-29): ahi Qillqa escribe siglas-diccionario.tex, cada
  # sigla del despacho con su significado, que core/config/siglas.tex carga si lo encuentra. Es la misma
  # carpeta que lee LaTeX Studio para el corrector; si no existe, no se agrega nada.
  local dicc_paths=""
  local dicc="${XDG_DATA_HOME:-$HOME/.local/share}/qillqa/diccionario"
  [[ -d "$dicc" ]] && dicc_paths="${dicc}:"
  export TEXINPUTS=".:${perfil_paths}${marca_paths}${dicc_paths}${ENV_FW}:${ENV_FW}//:${awf_paths}${TEXINPUTS:-}"
  export TTFONTS=".:${ENV_FW}//:${TTFONTS:-}"
  export OPENTYPEFONTS=".:${ENV_FW}//:${OPENTYPEFONTS:-}"
}
