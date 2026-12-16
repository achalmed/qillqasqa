// Script de página de la extensión de Qillqa (2026-10-08). Hace dos cosas:
//  1. En Qillqa (la página lleva <meta name="qillqa-app">): avisa que la extensión está instalada
//     y pasa al fondo el documento que Qillqa manda al pulsar «Abrir mesa de partes».
//  2. En cualquier otra página: si el fondo tiene un documento para ella (es la pestaña que abrió
//     Qillqa o la dirección de esa mesa), muestra el PANEL DE APOYO dentro de la página, aislado
//     de su diseño (Shadow DOM): autocompletar, copiar cada dato, acceso, firmado.
// Las reglas del autocompletado son las de frontend/src/autocompletar.ts: mantenerlas a la par.

;(() => {
  if (window.__qillqaMesa) return
  window.__qillqaMesa = true

  // --- 1. En Qillqa: el puente ----------------------------------------------------------
  if (document.querySelector('meta[name="qillqa-app"]')) {
    document.documentElement.dataset.qillqaExtension = chrome.runtime.getManifest().version
    // La sesión de Qillqa (la del navegador de quien lo usa) para el módulo Contraseñas.
    const avisarSesion = () => chrome.runtime.sendMessage({ tipo: 'sesion', token: localStorage.getItem('qillqa_token') || '', api: location.origin })
    avisarSesion()
    window.addEventListener('storage', (e) => { if (e.key === 'qillqa_token') avisarSesion() })
    window.addEventListener('message', (ev) => {
      if (ev.source !== window || ev.origin !== location.origin) return
      const d = ev.data
      if (!d || d.qillqa !== 'mesa' || !d.url || !d.paquete) return
      chrome.runtime.sendMessage({ tipo: 'envio', datos: { url: d.url, paquete: d.paquete, token: d.token, api: d.api } })
    })
    return
  }

  // --- 2. En la mesa de partes: el panel ---------------------------------------------------
  const pedirAlFondo = (msg) => new Promise((res) => chrome.runtime.sendMessage(msg, (r) => res(r || {})))
  let envio = null
  let raiz = null

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.tipo === 'mostrar' && msg.envio) { envio = msg.envio; pintar() }
  })
  pedirAlFondo({ tipo: 'pedir' }).then((r) => {
    if (r.envio) { envio = r.envio; pintar() } else vigilarIngreso()
  })
  vigilarEnvios()

  // --- Aprender de lo que se envía (2026-10-10) ---------------------------------------------
  // Al enviar un formulario: si lleva clave, Qillqa lo compara con lo guardado (una cuenta nueva
  // o una clave cambiada queda pendiente de aprobar en Contraseñas); si es el formulario de una
  // mesa con documento abierto, los campos llenos que Qillqa no llenó se guardan por etiqueta
  // para el próximo autocompletado. Nada se manda dos veces en la misma página.
  const enviados = new Set()
  function vigilarEnvios() {
    const texto = (el) => {
      const propias = []
      if (el.labels) Array.from(el.labels).forEach((l) => propias.push(l.textContent || ''))
      for (const a of ['aria-label', 'placeholder', 'title']) propias.push(el.getAttribute(a) || '')
      if (!propias.join('').trim()) {
        const previo = (el.closest('td') && el.closest('td').previousElementSibling) || el.previousElementSibling || (el.parentElement && el.parentElement.previousElementSibling)
        if (previo) propias.push((previo.textContent || '').slice(0, 80))
      }
      if (!propias.join('').trim()) propias.push(el.getAttribute('name') || el.getAttribute('id') || '')
      return propias.join(' ').replace(/\s+/g, ' ').trim().slice(0, 120)
    }
    const recoger = (form) => {
      const campos = Array.from((form || document).querySelectorAll('input, textarea, select'))
        .filter((el) => !(raiz && raiz.contains(el)) && !/^(hidden|checkbox|radio|file|submit|button|image|reset)$/.test(el.type))
      const clave = campos.find((el) => el.type === 'password' && el.value)
      if (clave) {
        const usuario = campos.filter((el) => el.type !== 'password' && el.value && el.tagName !== 'SELECT').slice(-1)[0]
        const firma = `clave:${usuario ? usuario.value : ''}:${clave.value.length}`
        if (enviados.has(firma)) return
        enviados.add(firma)
        pedirAlFondo({ tipo: 'observado', datos: { host: location.hostname, url: location.href.slice(0, 500), usuario: usuario ? usuario.value : '', clave: clave.value } })
        return
      }
      if (!envio) return
      const propios = new Set(Object.values({ ...envio.paquete.titular, ...envio.paquete.documento }).map((v) => norm(String(v || ''))))
      const aprendidos = []
      for (const el of campos) {
        const v = el.tagName === 'SELECT' ? (el.selectedOptions[0] ? el.selectedOptions[0].text : '') : el.value
        if (!v || !v.trim() || v.length > 200 || propios.has(norm(v))) continue
        const etiqueta = texto(el)
        if (etiqueta.length >= 3) aprendidos.push({ etiqueta, valor: v.trim() })
      }
      if (!aprendidos.length) return
      const firma = `form:${aprendidos.map((a) => a.etiqueta).join('|')}`
      if (enviados.has(firma)) return
      enviados.add(firma)
      pedirAlFondo({ tipo: 'aprendido', datos: { host: location.hostname, campos: aprendidos.slice(0, 80) } })
    }
    document.addEventListener('submit', (e) => recoger(e.target && e.target.tagName === 'FORM' ? e.target : null), true)
    document.addEventListener('click', (e) => {
      const b = e.target && e.target.closest && e.target.closest('button, input[type="submit"], [role="button"]')
      if (!b) return
      const t = norm(b.textContent || b.value || '')
      if (/enviar|ingresar|iniciar|entrar|registrar|acceder|guardar|presentar|login|submit|continuar/.test(t)) setTimeout(() => recoger(b.closest('form')), 150)
    }, true)
  }

  // --- Sin documento: autocompletar el ingreso de un sitio guardado (como Google Contraseñas) ---
  let cuentas = null
  let pastilla = null
  function hayClave() {
    return Array.from(document.querySelectorAll('input[type="password"]')).some((i) => i.offsetWidth || i.offsetHeight)
  }
  async function ofrecerIngreso() {
    if (envio || pastilla || !hayClave()) return
    if (cuentas === null) cuentas = (await pedirAlFondo({ tipo: 'cuentas' })).cuentas || []
    if (!cuentas.length || envio || pastilla) return
    pastilla = document.createElement('qillqa-acceso')
    document.documentElement.appendChild(pastilla)
    const sombra = pastilla.attachShadow({ mode: 'open' })
    const opciones = cuentas.flatMap((c) => ingresosDe(c).map((ing) => ({ c, ing })))
    // Con nodos del DOM, no innerHTML (lo pide Mozilla para firmar la extensión).
    sombra.append(el('style', {}, `
      :host{all:initial} *{box-sizing:border-box;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
      .caja{position:fixed;right:16px;bottom:16px;z-index:2147483647;background:#fff;border-radius:14px;overflow:hidden;width:290px;
        box-shadow:0 12px 40px rgba(36,31,28,.28),0 0 0 1px rgba(36,31,28,.08);color:#241F1C}
      .cab{display:flex;align-items:center;gap:8px;padding:10px 12px;background:#4E0A18;color:#fff;font-size:13px;font-weight:700}
      .cab span{flex:1} .cab button{all:unset;cursor:pointer;padding:2px 6px;border-radius:6px} .cab button:hover{background:rgba(255,255,255,.15)}
      .op{all:unset;box-sizing:border-box;display:block;width:100%;padding:10px 14px;cursor:pointer;border-top:1px solid #E9E2D9}
      .op:hover{background:#F7F5F2} .op b{display:block;font-size:13.5px} .op span{display:block;font-size:12.5px;color:#6E655D}
      .msg{padding:8px 14px;font-size:12.5px;color:#6B4E0B;background:rgba(131,96,13,.07);display:none}`))
    sombra.append(el('div', { class: 'caja' },
      el('div', { class: 'cab' }, el('span', {}, 'Qillqa · Autocompletar acceso'), el('button', { title: 'Cerrar' }, '✕')),
      el('div', { class: 'msg' }),
      opciones.map((o, i) => el('button', { class: 'op', 'data-i': String(i) },
        el('b', {}, o.c.nombre), el('span', {}, `Entrar con ${o.ing.tipo}: ${o.ing.usuario || '—'}`))),
    ))
    const msg = sombra.querySelector('.msg')
    sombra.querySelector('.cab button').addEventListener('click', () => { pastilla.remove() })
    sombra.querySelectorAll('.op').forEach((b) => b.addEventListener('click', async () => {
      const { c, ing } = opciones[Number(b.dataset.i)]
      const r = ing.tiene_clave ? await pedirAlFondo({ tipo: 'clave-sitio', id: c.id, ingreso: ing.id }) : {}
      if (r.error) { msg.textContent = r.error; msg.style.display = 'block'; return }
      const n = rellenarIngreso(ing.usuario, r.clave || '')
      msg.textContent = n ? 'Listo: revise y pulse Ingresar.' : 'No se encontraron los campos de usuario y contraseña.'
      msg.style.display = 'block'
      if (n) setTimeout(() => pastilla && pastilla.remove(), 2500)
    }))
  }
  // El ingreso: la contraseña en el campo de clave y el usuario en el campo de texto visible que
  // está justo antes (muchas mesas lo llaman «DNI», «RUC» o «Correo», no «Usuario»).
  function rellenarIngreso(usuario, clave) {
    const ver = (i) => i.offsetWidth || i.offsetHeight
    const claveEl = Array.from(document.querySelectorAll('input[type="password"]')).find(ver)
    if (!claveEl) return 0
    const poner = (el, v) => { escribir(el, v); el.style.outline = '2px solid #A67B10' }
    let n = 0
    if (clave) { poner(claveEl, clave); n++ }
    if (usuario) {
      const textos = Array.from((claveEl.form || document).querySelectorAll('input')).filter((i) =>
        ver(i) && !i.disabled && /^(text|email|tel|number|)$/.test(i.type))
      const antes = textos.filter((i) => i.compareDocumentPosition(claveEl) & Node.DOCUMENT_POSITION_FOLLOWING)
      const campo = antes[antes.length - 1] || textos[0]
      if (campo) { poner(campo, usuario); n++ }
    }
    return n
  }
  function vigilarIngreso() {
    ofrecerIngreso()
    // Los formularios de ingreso de muchas mesas se dibujan después (Angular, React).
    let veces = 0
    const obs = new MutationObserver(() => {
      if (++veces > 400 || pastilla || envio) return obs.disconnect()
      if (hayClave()) ofrecerIngreso()
    })
    obs.observe(document.documentElement, { childList: true, subtree: true })
  }

  // Formas de ingreso de una cuenta (DNI, correo…); las cuentas de antes traían solo usuario y clave.
  const ingresosDe = (c) => (c.ingresos && c.ingresos.length ? c.ingresos : [{ id: '', tipo: 'Usuario', usuario: c.usuario, tiene_clave: c.tiene_clave }])

  const norm = (s) => (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/\s+/g, ' ')

  async function copiar(texto) {
    try { await navigator.clipboard.writeText(texto); return } catch { /* http o sin foco */ }
    const t = document.createElement('textarea')
    t.value = texto
    t.style.cssText = 'position:fixed;opacity:0'
    document.body.appendChild(t)
    t.select()
    document.execCommand('copy')
    t.remove()
  }

  // Escribe un valor como lo haría una persona (2026-10-22, Edison: «el autocompletado no está enviando bien las
  // tildes»): el texto en NFC (una «é» de un solo carácter; la pegada de Word o de la web trae «e» + tilde suelta,
  // que las mesas en ISO-8859-1 mandan como «e?» y los filtros de letras borran), con el foco puesto y los eventos de
  // teclado y de salida que esperan las máscaras y validaciones (mayúsculas, JSF, jQuery validate, Angular).
  const nfc = (v) => String(v == null ? '' : v).normalize('NFC')
  function escribir(el, valor) {
    const v = nfc(valor)
    try { el.focus({ preventScroll: true }) } catch { /* sin foco */ }
    if (el.isContentEditable) {
      el.textContent = v
    } else {
      const proto = el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : el.tagName === 'SELECT' ? HTMLSelectElement.prototype : HTMLInputElement.prototype
      const desc = Object.getOwnPropertyDescriptor(proto, 'value')
      if (desc && desc.set) desc.set.call(el, v); else el.value = v
    }
    const ultima = v.slice(-1)
    el.dispatchEvent(new KeyboardEvent('keydown', { bubbles: true, key: ultima }))
    el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: v }))
    el.dispatchEvent(new KeyboardEvent('keyup', { bubbles: true, key: ultima }))
    el.dispatchEvent(new Event('change', { bubbles: true }))
    try { el.blur() } catch { /* sin foco */ }
  }
  const marcar = (el) => { el.style.outline = '2px solid #A67B10'; el.style.outlineOffset = '1px' }

  // La opción de una lista que corresponde a un valor: la igual, la que empieza por él y, si no, la más corta que
  // lo contiene («Oficio» elige «OFICIO» y no «OFICIO MÚLTIPLE»). Nunca la opción vacía ni el «Seleccione».
  const esRelleno = (o) => !o || !o.value || /^-*\s*(seleccion|elija|escoja|todos)/.test(norm(o.text))
  function opcionPara(sel, valor) {
    const v = norm(valor).trim()
    if (!v) return null
    const ops = Array.from(sel.options).filter((o) => !esRelleno(o))
    const t = (o) => norm(o.text).trim()
    return ops.find((o) => t(o) === v || norm(o.value) === v)
      || ops.find((o) => t(o).startsWith(v))
      || ops.filter((o) => t(o).includes(v)).sort((a, b) => t(a).length - t(b).length)[0]
      || ops.filter((o) => t(o).length > 2 && v.includes(t(o))).sort((a, b) => t(b).length - t(a).length)[0]
      || null
  }

  // Las personas de una lista múltiple (autores y adherentes de una moción, 2026-10-26). El STD puede escribirlas
  // «APELLIDOS NOMBRES» y Qillqa «Nombres Apellidos»: se casan por palabras, sin orden ni tildes; gana la opción que
  // contiene todas las palabras del nombre o, si ninguna, la que comparte más (al menos dos). Devuelve cuántas marcó.
  const palabras = (s) => norm(s).split(/[^a-z0-9ñ]+/).filter((w) => w.length > 1)
  function opcionPersona(sel, nombre) {
    const buscadas = palabras(nombre)
    if (!buscadas.length) return null
    let mejor = null, puntos = 1
    for (const o of Array.from(sel.options)) {
      if (esRelleno(o)) continue
      const tiene = new Set(palabras(o.text))
      const comunes = buscadas.filter((w) => tiene.has(w)).length
      const p = comunes === buscadas.length ? 100 + comunes : comunes
      if (p > puntos) { mejor = o; puntos = p }
    }
    return mejor
  }
  function elegirVarios(sel, nombres) {
    let n = 0
    for (const nombre of nombres) {
      const o = opcionPersona(sel, nombre)
      if (o && !o.selected) { o.selected = true; n++ }
    }
    if (!n) return 0
    // Las librerías (Select2, bootstrap-select, Chosen) se repintan con «change»; Chosen además con su propio evento.
    sel.dispatchEvent(new Event('input', { bubbles: true }))
    sel.dispatchEvent(new Event('change', { bubbles: true }))
    sel.dispatchEvent(new Event('chosen:updated', { bubbles: true }))
    return n
  }

  // Adjuntar el PDF firmado en el campo de archivo de la página (2026-10-26, la pestaña «Adjuntar Documentos» del STD):
  // el «Archivo principal» si se reconoce, si no el primer campo de archivo visible. La página no lo sube hasta que la
  // persona pulse su botón. Devuelve el nombre del archivo o '' si no hubo dónde ponerlo.
  async function adjuntarFirmado() {
    const campos = Array.from(document.querySelectorAll('input[type="file"]')).filter((i) => !(raiz && raiz.contains(i)) && !i.disabled)
    if (!campos.length) return ''
    const contexto = (i) => norm(`${i.labels && i.labels[0] ? i.labels[0].textContent : ''} ${(i.closest('tr, .form-group, .row, div') || {}).textContent || ''} ${i.name || ''} ${i.id || ''}`)
    const campo = campos.find((i) => /principal/.test(contexto(i))) || campos.find((i) => visible(i) || visible(i.parentElement)) || campos[0]
    const r = await pedirAlFondo({ tipo: 'firmado' })
    if (r.error) throw new Error(r.error)
    const bytes = Uint8Array.from(atob(r.base64), (ch) => ch.charCodeAt(0))
    const dt = new DataTransfer()
    dt.items.add(new File([bytes], r.nombre, { type: 'application/pdf' }))
    campo.files = dt.files
    campo.dispatchEvent(new Event('input', { bubbles: true }))
    campo.dispatchEvent(new Event('change', { bubbles: true }))
    marcar(campo.parentElement || campo)
    return r.nombre
  }

  // Una lista oculta por Select2, Chosen o bootstrap-select se ve por su reemplazo: también se llena (el cambio
  // nativo lo recogen esas librerías, que escuchan «change»).
  const visible = (el) => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length)
  const visibleOEnvuelta = (el) => {
    if (visible(el)) return true
    if (el.tagName !== 'SELECT') return false
    const vecino = el.nextElementSibling
    return Boolean((vecino && /select2|chosen|bootstrap-select|dropdown|ui-select/.test(vecino.className || '') && visible(vecino))
      || (el.parentElement && /bootstrap-select|ui-selectonemenu/.test(el.parentElement.className || '') && visible(el.parentElement)))
  }

  // Llena los campos VACÍOS que reconoce; devuelve cuántos. Mismas reglas que autocompletar.ts. Hace dos pasadas
  // más (a los 0,7 y 1,6 s): las listas en cascada (departamento → provincia → distrito) y los bloques que la mesa
  // dibuja al elegir una opción recién existen después del primer cambio.
  // Los valores que el autocompletado puso en la página, para marcarlos en el panel (2026-12-14, Edison: «las que se
  // completaron automáticamente ya deberían estar marcadas»).
  const valoresLlenos = new Set()
  const anotarLleno = (d, clave, valor) => {
    const vs = clave === 'apellidos' ? [d.apellido_paterno, d.apellido_materno] : Array.isArray(valor) ? valor : [valor]
    vs.filter(Boolean).forEach((v) => valoresLlenos.add(norm(String(v)).trim()))
  }
  function rellenar(d, alTerminar) {
    valoresLlenos.clear()
    document.querySelectorAll('[data-qillqa-lleno]').forEach((e) => { delete e.dataset.qillqaLleno })
    let total = rellenarUnaVez(d)
    let pendientes = 2
    const otra = () => {
      total += rellenarUnaVez(d)
      if (--pendientes === 0 && alTerminar) alTerminar(total)
    }
    setTimeout(otra, 700)
    setTimeout(otra, 1600)
    return total
  }
  function rellenarUnaVez(d) {
    if (!d.apellidos) d.apellidos = [d.apellido_paterno, d.apellido_materno].filter(Boolean).join(' ')
    const pideIdentidad = Array.from(document.querySelectorAll('select')).some((s) =>
      Array.from(s.options).some((o) => /\bdni\b|identidad/.test(norm(o.text))))
    const reglas = [
      // La moción en el STD de la Cámara (2026-10-26): «Tipo Moción», «Título», «Autor(es)», «Adherentes» y
      // «Firmantes» van antes que las reglas comunes («Tipo Moción» no es el «Tipo Doc.»).
      ...(d.mocion ? [
        [/tipo (de )?mocion/, 'tipo_mocion'],
        [/\btitulo\b/, 'titulo'],
        [/adherente/, 'adherentes'],
        [/autor/, 'autores'],
        [/firmante/, 'firmantes'],
      ] : []),
      // Consultar el estado de un trámite (modo «seguimiento»): el código que dio la entidad va primero.
      ...(d.modo === 'seguimiento' && d.seguimiento ? [[/codigo|seguimiento|expediente|hoja de ruta|tramite|registro|\bcut\b|\bnro\b|numero/, 'seguimiento']] : []),
      [/apellido paterno|primer apellido|ap\.? paterno/, 'apellido_paterno'],
      [/apellido materno|segundo apellido|ap\.? materno/, 'apellido_materno'],
      [/razon social|nombre completo|nombres? y apellidos|apellidos y nombres|remitente|solicitante/, 'nombre_completo'],
      // «Apellidos» a secas (2026-12-14, la mesa del INIA): los dos juntos.
      [/\bapellidos?\b/, 'apellidos'],
      [/tipo de documento de identidad|tipo de doc.*identidad/, 'tipo_documento'],
      [/digito|verificador/, 'digito_verificador'],
      [/emision/, 'fecha_emision'],
      [/caducidad|vencimiento/, 'fecha_caducidad'],
      [/nacimiento/, 'fecha_nacimiento'],
      [/ubigeo/, 'ubigeo'],
      [/\bdni\b|d\.n\.i|documento de identidad|numero de identidad/, 'dni'],
      [/\bruc\b/, 'ruc_entidad'],
      [/correo|e-?mail/, 'correo'],
      [/celular|movil|telefono|\btel\b/, 'celular'],
      [/direccion|domicilio/, 'direccion'],
      [/departamento|region/, 'departamento'],
      [/provincia/, 'provincia'],
      [/distrito/, 'distrito'],
      [/folio/, 'folios'],
      [/asunto|sumilla/, 'asunto'],
      // La descripción o el detalle de la solicitud (2026-10-22): el asunto, si la mesa no pide otra cosa.
      [/descripcion|detalle|contenido|resumen|mensaje|fundamento|peticion/, 'descripcion'],
      [/referencia/, 'referencia'],
      [/motivo/, 'motivo'],
      [/clase de documento|tipo de tramite/, 'tipo'],
      [/tipo de documento|tipo doc\b|tipo de doc\b/, 'tipo_segun_opciones'],
      [/\b(nro|numero|n)\b\.? ?[°º]? ?(de |del )?(documento|doc\b|oficio|expediente)/, pideIdentidad ? 'dni' : 'numero'],
      [/fecha/, 'fecha'],
      [/cargo/, 'cargo'],
      [/entidad|institucion|organizacion/, 'entidad'],
      [/^(?!.*apellido).*\bnombres?\b/, 'nombres'],
      [/usuario|user|login|cuenta/, 'usuario'],
    ]
    const descripcion = (el) => {
      const propias = []
      if (el.labels) Array.from(el.labels).forEach((l) => propias.push(l.textContent || ''))
      for (const a of ['aria-label', 'placeholder', 'title', 'data-placeholder']) propias.push(el.getAttribute(a) || '')
      const etiquetada = el.getAttribute('aria-labelledby')
      if (etiquetada) etiquetada.split(' ').forEach((i) => propias.push((document.getElementById(i) || {}).textContent || ''))
      const tecnicas = ['name', 'id', 'formcontrolname', 'ng-model'].map((a) => el.getAttribute(a) || '')
      if (!propias.join('').trim()) {
        const previo = (el.closest('td') && el.closest('td').previousElementSibling) || el.previousElementSibling || (el.parentElement && el.parentElement.previousElementSibling)
        if (previo) propias.push((previo.textContent || '').slice(0, 80))
      }
      // Una lista envuelta por su librería (Select2, bootstrap-select) no tiene vecino propio: la etiqueta de su fila
      // (2026-10-26, «Autor(es)» y «Adherentes» del STD).
      if (!propias.join('').trim() && el.tagName === 'SELECT') {
        const fila = el.closest('.form-group, .form-row, .row, tr')
        const etiqueta = fila && fila.querySelector('label')
        if (etiqueta) propias.push((etiqueta.textContent || '').slice(0, 80))
      }
      // «solicitante.correo», «remitente_direccion»: el prefijo dice de quién es el campo, no qué es; con él, todo el
      // formulario del INIA se llenaba con el nombre completo (2026-12-14).
      const tec = tecnicas.join(' ').replace(/([a-z])([A-Z])/g, '$1 $2').replace(/[_.-]/g, ' ').replace(/\b(solicitante|remitente|administrado)\b(?=\s+\S)/gi, ' ')
      return norm(`${propias.join(' ')} ${tec}`)
    }
    const fechaEn = (valor, actual) => (/^\d{2}-\d{2}-\d{4}$/.test(actual || '') ? String(valor).replace(/\//g, '-') : valor)
    let llenos = 0
    const campos = [...document.querySelectorAll('input, textarea, select'), ...document.querySelectorAll('[contenteditable="true"], [contenteditable=""]')]
    campos.forEach((el) => {
      if (raiz && raiz.contains(el)) return
      if (el.dataset.qillqaLleno) return
      if (el.disabled || el.readOnly || !visibleOEnvuelta(el)) return
      if (/^(hidden|checkbox|radio|file|submit|button|image|reset)$/.test(el.type)) return
      let clave = ''
      if (el.type === 'password') clave = 'clave'
      else { const t = descripcion(el); for (const [re, k] of reglas) if (re.test(t)) { clave = k; break } }
      if (clave === 'tipo_segun_opciones') {
        const ops = el.tagName === 'SELECT' ? Array.from(el.options).map((o) => norm(o.text)).join(' ') : ''
        clave = /\bdni\b|identidad|extranjeria|pasaporte/.test(ops) ? 'tipo_documento' : pideIdentidad && el.tagName !== 'SELECT' ? 'tipo_documento' : 'tipo'
      }
      if (el.isContentEditable && !/^(asunto|descripcion|referencia)$/.test(clave)) return
      let valor = clave ? d[clave] : ''
      if (clave === 'descripcion' && !valor) valor = d.asunto
      // Sin regla (o sin dato): lo aprendido de formularios anteriores de esta mesa, por etiqueta.
      if (!valor && d.aprendido) {
        const t = descripcion(el)
        for (const [etiqueta, v] of Object.entries(d.aprendido)) {
          const e = norm(etiqueta)
          if (e && (t === e || t.includes(e) || e.includes(t.slice(0, 40)) && t.length > 6)) { valor = v; break }
        }
      }
      if (!valor || (Array.isArray(valor) && !valor.length)) return
      if (el.tagName === 'SELECT' && el.multiple) {
        // Autores y adherentes: una lista de selección múltiple (la que dice «Seleccione una o más opciones»).
        if (!elegirVarios(el, Array.isArray(valor) ? valor : [valor])) return
      } else if (Array.isArray(valor)) {
        if (el.value || el.isContentEditable) return
        escribir(el, valor.join(', '))
      } else if (el.tagName === 'SELECT') {
        const op = opcionPara(el, valor)
        if (!op || el.value === op.value) return
        escribir(el, op.value)
      } else if (el.isContentEditable) {
        if ((el.textContent || '').trim()) return
        escribir(el, valor)
      } else {
        // La fecha que la mesa ya trae puesta (hoy) se reemplaza por la del documento, en su mismo formato.
        const fecha = clave === 'fecha' && el.value && /^\d{2}[/-]\d{2}[/-]\d{4}$/.test(el.value)
        if (el.value && !fecha) return
        const v = fecha ? fechaEn(valor, el.value) : valor
        if (fecha && el.value === v) return
        escribir(el, v)
      }
      el.dataset.qillqaLleno = '1'
      marcar(el)
      anotarLleno(d, clave, valor)
      llenos++
    })
    // En el STD del Congreso, un documento a otra entidad se dirige como «Externo · Entidad»: se marca esa opción
    // (la entidad misma se busca en su lista, que no es un campo común).
    if (d.modo === 'std' && d.externo) {
      const radio = Array.from(document.querySelectorAll('input[type="radio"]')).find((r) => {
        const txt = norm(((r.labels && r.labels[0]) ? r.labels[0].textContent : '') || (r.parentElement ? r.parentElement.textContent : '') || r.value)
        return /^\s*entidad\s*$/.test(txt) && visible(r)
      })
      if (radio && !radio.checked) { radio.click(); marcar(radio.parentElement || radio); llenos++ }
    }
    return llenos
  }

  // --- El panel ------------------------------------------------------------------------------
  // --- El panel (2026-10-08, Edison: «limpio, con su botón Copiar, sin muchos elementos visuales;
  // agrupado, pero todo a la vista»): fondo blanco, una fila por dato con «Copiar», sin tarjetas ni
  // íconos; arriba las acciones; luego el acceso a la mesa, el documento y el remitente.
  const ESTILO = `
    :host { all: initial; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; margin: 0; }
    .panel { position: fixed; top: 16px; right: 16px; z-index: 2147483647; width: 330px; max-height: calc(100vh - 32px);
      display: flex; flex-direction: column; background: #fff; color: #241F1C; border-radius: 14px; overflow: hidden;
      box-shadow: 0 12px 40px rgba(36,31,28,.28), 0 0 0 1px rgba(36,31,28,.08); font-size: 13.5px; }
    .cab { display: flex; align-items: center; gap: 8px; padding: 12px 10px 12px 16px; background: #4E0A18; color: #fff; cursor: move; user-select: none; }
    .cab .t { flex: 1; min-width: 0; }
    .cab small { display: block; font-size: 11px; letter-spacing: .08em; text-transform: uppercase; opacity: .8; font-weight: 600; }
    .cab strong { display: block; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .cab button { all: unset; cursor: pointer; width: 28px; height: 28px; display: grid; place-items: center; border-radius: 8px; color: #fff; font-size: 16px; }
    .cab button:hover { background: rgba(255,255,255,.14); }
    .cuerpo { overflow-y: auto; padding: 12px 12px 16px; }
    .acciones { display: grid; gap: 8px; margin-bottom: 4px; }
    .btn { all: unset; box-sizing: border-box; cursor: pointer; display: flex; align-items: center; justify-content: center;
      padding: 10px 12px; border-radius: 10px; font-weight: 600; font-size: 13.5px; text-align: center; }
    .btn.pri { background: #4E0A18; color: #fff; } .btn.pri:hover { background: #6B1426; }
    .btn.sec { background: #FBFAF8; color: #4E0A18; border: 1px solid #DCD2C6; } .btn.sec:hover { background: #F5F1EC; }
    .fila2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .aviso { margin: 8px 0 4px; padding: 8px 10px; border-radius: 8px; background: rgba(46,125,79,.07); border: 1px solid rgba(46,125,79,.3); color: #1F5A38; font-size: 12.5px; }
    .aviso.mal { background: rgba(131,96,13,.07); border-color: rgba(131,96,13,.3); color: #6B4E0B; }
    .grupo { margin-top: 12px; padding: 2px 4px 6px; border: 1px solid #EFE9E1; border-radius: 12px; }
    .sec-t { margin: 10px 6px 2px; font-size: 11px; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: #83600D; }
    .sec-s { margin: 0 6px 4px; font-size: 12px; color: #6E655D; }
    .dato { display: flex; align-items: center; gap: 8px; padding: 7px 8px; border-radius: 8px; cursor: pointer; }
    .dato:hover { background: #F7F5F2; }
    .dato .x { flex: 1; min-width: 0; }
    .dato .e { font-size: 11.5px; color: #6E655D; }
    .dato .v { font-size: 13.5px; word-break: break-word; line-height: 1.35; }
    .dato .c { flex-shrink: 0; font-size: 12px; color: #524B45; padding: 4px 8px; border-radius: 6px; border: 1px solid #E9E2D9; background: #fff; }
    .dato.ok .c { color: #2E7D4F; border-color: rgba(46,125,79,.4); background: rgba(46,125,79,.07); }
    .entrar { margin: 4px 4px 2px; width: calc(100% - 8px); }
    .pie { padding: 8px 14px; font-size: 11.5px; color: #6E655D; border-top: 1px solid #E9E2D9; background: #FBFAF8; }
    .pastilla { all: unset; position: fixed; right: 16px; bottom: 16px; z-index: 2147483647; cursor: pointer; background: #4E0A18; color: #fff;
      padding: 10px 16px; border-radius: 999px; font-weight: 700; font-size: 13px; box-shadow: 0 6px 20px rgba(36,31,28,.3); font-family: system-ui, sans-serif; }
  `
  const DOC = [['tipo', 'Tipo de documento'], ['numero', 'Número'], ['numero_simple', 'Número (solo cifras)'], ['asunto', 'Asunto'],
    ['fecha', 'Fecha'], ['folios', 'Folios'], ['destinatario', 'Destinatario'], ['cargo_destinatario', 'Cargo del destinatario'],
    ['institucion_destino', 'Institución de destino'], ['referencia', 'Referencia']]
  const TIT = [['nombre_completo', 'Nombre completo'], ['apellido_paterno', 'Apellido paterno'], ['apellido_materno', 'Apellido materno'],
    ['nombres', 'Nombres'], ['tipo_documento', 'Documento de identidad'], ['dni', 'DNI'], ['digito_verificador', 'Dígito verificador'],
    ['fecha_emision', 'Fecha de emisión'], ['fecha_caducidad', 'Fecha de caducidad'], ['fecha_nacimiento', 'Fecha de nacimiento'],
    ['ubigeo', 'Ubigeo'], ['sexo', 'Sexo'], ['cargo', 'Cargo'], ['entidad', 'Entidad'], ['ruc_entidad', 'RUC de la entidad'],
    ['direccion', 'Dirección'], ['distrito', 'Distrito'], ['provincia', 'Provincia'], ['departamento', 'Departamento'],
    ['correo', 'Correo'], ['celular', 'Celular'], ['telefono', 'Teléfono']]

  const el = (tag, attrs = {}, ...hijos) => {
    const n = document.createElement(tag)
    for (const [k, v] of Object.entries(attrs)) {
      if (k === 'on') Object.entries(v).forEach(([e, f]) => n.addEventListener(e, f))
      else if (k === 'class') n.className = v
      else n.setAttribute(k, v)
    }
    hijos.flat().forEach((h) => h != null && h !== false && n.append(h.nodeType ? h : String(h)))
    return n
  }

  function pintar() {
    if (!envio) return
    const p = envio.paquete
    if (!raiz) {
      raiz = document.createElement('qillqa-mesa-partes')
      document.documentElement.appendChild(raiz)
      raiz.attachShadow({ mode: 'open' })
    }
    const sombra = raiz.shadowRoot
    sombra.replaceChildren(el('style', {}, ESTILO))
    if (sessionStorage.getItem('qillqa-mesa-min') === '1') {
      sombra.append(el('button', { class: 'pastilla', on: { click: () => { sessionStorage.removeItem('qillqa-mesa-min'); pintar() } } }, 'Qillqa · ' + (p.documento.numero || 'datos')))
      return
    }
    const aviso = el('div', { class: 'aviso', style: 'display:none' })
    const decir = (t, mal) => {
      aviso.textContent = t
      aviso.className = mal ? 'aviso mal' : 'aviso'
      aviso.style.display = 'block'
      clearTimeout(decir.t)
      decir.t = setTimeout(() => { aviso.style.display = 'none' }, 5000)
    }
    // Una fila: etiqueta arriba, valor abajo y «Copiar» a la derecha; un clic copia.
    // Lo copiado queda marcado en verde mientras dure la sesión de esta mesa (por documento),
    // para saber qué datos ya se pegaron aunque el panel se vuelva a pintar.
    const claveCopiados = 'qillqa-copiados-' + (p.documento.id || '')
    const copiados = new Set(JSON.parse(sessionStorage.getItem(claveCopiados) || '[]'))
    // Lo que el autocompletado ya puso en la página queda marcado «Llenado», igual que lo copiado a mano.
    const llenados = new Set(JSON.parse(sessionStorage.getItem(claveCopiados + '-llenos') || '[]'))
    const filas = []
    const marcarLlenados = () => {
      filas.forEach((f) => {
        if (!valoresLlenos.has(norm(String(f.valor)).trim()) || copiados.has(f.etiqueta)) return
        f.fila.classList.add('ok'); f.c.textContent = 'Llenado'
        llenados.add(f.etiqueta)
      })
      sessionStorage.setItem(claveCopiados + '-llenos', JSON.stringify([...llenados]))
    }
    const dato = (etiqueta, valor, obtener) => {
      const ya = copiados.has(etiqueta)
      const lleno = !ya && !obtener && llenados.has(etiqueta)
      const c = el('span', { class: 'c' }, ya ? 'Copiado' : lleno ? 'Llenado' : 'Copiar')
      const fila = el('div', { class: ya || lleno ? 'dato ok' : 'dato', title: 'Copiar', on: { click: async () => {
        try {
          await copiar(obtener ? await obtener() : valor)
          fila.classList.add('ok'); c.textContent = 'Copiado'
          copiados.add(etiqueta)
          sessionStorage.setItem(claveCopiados, JSON.stringify([...copiados]))
        } catch (e) { decir(e.message, true) }
      } } }, el('div', { class: 'x' }, el('div', { class: 'e' }, etiqueta), el('div', { class: 'v' }, valor)), c)
      if (!obtener) filas.push({ etiqueta, valor, fila, c })
      return fila
    }
    const revelar = async (cred, ing) => {
      const r = await pedirAlFondo({ tipo: 'revelar', id: cred.id, ingreso: ing ? ing.id : '' })
      if (r.error) throw new Error(r.error)
      return r.clave
    }
    // Modos (2026-10-22): «mesa» (presentar en la mesa de partes de la entidad), «std» (registrar en el STD del
    // Congreso: tipo y número como los pide su formulario) y «seguimiento» (consultar el trámite con su código).
    const modo = p.modo || 'mesa'
    const datos = { ...p.titular, ...p.documento, entidad: p.titular.entidad, cargo: p.titular.cargo, aprendido: p.aprendido || {}, modo,
      ...(modo === 'std' && p.std ? p.std : {}) }
    const creds = p.credenciales || []
    const nAprendidos = Object.keys(p.aprendido || {}).length

    const cuerpo = el('div', { class: 'cuerpo' },
      el('div', { class: 'acciones' },
        el('button', { class: 'btn pri', on: { click: () => {
          const contar = (n) => { marcarLlenados(); decir(n ? `${n} campo(s) llenados, con borde dorado. Revíselos antes de ${modo === 'seguimiento' ? 'consultar' : 'enviar'}.` : 'No se reconoció ningún campo vacío en esta página.', !n) }
          contar(rellenar(datos, contar))
        } } }, modo === 'std' ? 'Autocompletar el STD' : modo === 'seguimiento' ? 'Autocompletar la consulta' : nAprendidos ? `Autocompletar formulario (+${nAprendidos} aprendidos)` : 'Autocompletar formulario'),
        el('div', { class: 'fila2' },
          p.firmado ? el('button', { class: 'btn sec', on: { click: async () => {
            const r = await pedirAlFondo({ tipo: 'firmado' })
            if (r.error) return decir(r.error, true)
            const bytes = Uint8Array.from(atob(r.base64), (ch) => ch.charCodeAt(0))
            el('a', { href: URL.createObjectURL(new Blob([bytes], { type: 'application/pdf' })), download: r.nombre }).click()
            decir(`Descargado: ${r.nombre}. Adjúntelo desde Descargas.`)
          } } }, 'Firmado') : null,
          el('button', { class: 'btn sec', title: 'Abre la carpeta en la computadora donde corre Qillqa', on: { click: async () => {
            const r = await pedirAlFondo({ tipo: 'ubicacion' })
            decir(r.error || 'Carpeta abierta en la computadora de Qillqa.', Boolean(r.error))
          } } }, 'Ubicación'),
        ),
      ),
      aviso,
    )

    // El acceso a la mesa: cada forma de ingreso con su usuario, su contraseña y «Entrar».
    // Cada sección, en una tarjeta sutil (borde fino, sin fondo): «tarjetas, pero sutiles».
    const grupo = (titulo, sub) => {
      const g = el('div', { class: 'grupo' }, el('div', { class: 'sec-t' }, titulo), sub ? el('div', { class: 'sec-s' }, sub) : null)
      cuerpo.append(g)
      return g
    }
    for (const cred of creds) {
      const g = grupo('Acceso a la mesa', cred.notas ? cred.notas.split('\n')[0] : '')
      ingresosDe(cred).forEach((ing) => {
        if (ing.usuario) g.append(dato(ing.tipo, ing.usuario))
        if (ing.tiene_clave) g.append(dato('Contraseña', '••••••••', () => revelar(cred, ing)))
        g.append(el('button', { class: 'btn sec entrar', on: { click: async () => {
          try {
            const n = rellenarIngreso(ing.usuario, ing.tiene_clave ? await revelar(cred, ing) : '')
            decir(n ? 'Usuario y contraseña puestos: pulse «Ingresar» en la página.' : 'Esta página no tiene campos de ingreso. ¿Ya entró?', !n)
          } catch (e) { decir(e.message, true) }
        } } }, `Entrar con ${ing.tipo}`))
      })
    }

    // El código de seguimiento (2026-10-22, Edison: «que la extensión me muestre el código de seguimiento, así no
    // pierdo tiempo buscándolo en el cargo»): el n.º de expediente que dio la entidad y el del STD, primero.
    const seg = [['seguimiento', 'Código de seguimiento en la entidad'], ['std_numero', 'Expediente STD']].filter(([k]) => p.documento[k])
    if (seg.length) {
      const gs = grupo('Seguimiento')
      seg.forEach(([k, e]) => gs.append(dato(e, p.documento[k])))
    } else if (modo === 'seguimiento') {
      grupo('Seguimiento', 'Aún no hay código: se lee del cargo de recepción al subirlo, o se escribe en el seguimiento del documento.')
    }
    if (modo === 'std' && p.std && p.std.mocion) {
      // La moción (2026-10-26): los campos del «Registro Documento Enviado» en su orden; autores y adherentes, uno por
      // fila para copiarlos si la lista no se deja llenar. Luego, en «Adjuntar Documentos», el firmado.
      const gstd = grupo('Moción para el STD', 'Dirigido a: fijo en el STD (Área de Trámite Documentario)')
      ;[['tipo', 'Tipo Doc.'], ['tipo_mocion', 'Tipo Moción'], ['fecha', 'Fecha Doc.'], ['titulo', 'Título'], ['firmantes', 'Firmantes']]
        .filter(([k]) => p.std[k]).forEach(([k, e]) => gstd.append(dato(e, p.std[k])))
      ;(p.std.autores || []).forEach((a, i) => gstd.append(dato(i ? 'Autor' : 'Autor principal', a)))
      ;(p.std.adherentes || []).forEach((a) => gstd.append(dato('Adherente', a)))
      if (p.firmado) gstd.append(el('button', { class: 'btn sec', on: { click: async () => {
        try {
          const nombre = await adjuntarFirmado()
          decir(nombre ? `Adjuntado: ${nombre}. Revise «Firmar digitalmente» (el PDF ya va firmado) y pulse el botón de la página.`
            : 'Esta página no tiene campo de archivo: grabe primero y abra «Adjuntar Documentos».', !nombre)
        } catch (e) { decir(e.message, true) }
      } } }, 'Adjuntar el firmado aquí'))
    } else if (modo === 'std' && p.std) {
      const gstd = grupo('Para el STD', 'Tipo, número y fecha como los pide su formulario')
      ;[['tipo', 'Tipo Doc.'], ['numero', 'Nro. Doc.'], ['fecha', 'Fecha Doc.'], ['motivo', 'Motivo'], ['dirigido', 'Dirigido a']]
        .filter(([k]) => p.std[k]).forEach(([k, e]) => gstd.append(dato(e, p.std[k])))
    }

    const gd = grupo('Documento')
    DOC.filter(([k]) => p.documento[k]).forEach(([k, e]) => gd.append(dato(e, p.documento[k])))
    if (p.firmado) gd.append(dato('Archivo firmado', p.firmado.nombre))
    if (TIT.some(([k]) => p.titular[k])) {
      const gr = grupo('Remitente')
      TIT.filter(([k]) => p.titular[k]).forEach(([k, e]) => gr.append(dato(e, p.titular[k])))
    }

    const cab = el('div', { class: 'cab' },
      el('div', { class: 't' }, el('small', {}, modo === 'std' ? 'Qillqa · STD' : modo === 'seguimiento' ? 'Qillqa · Seguimiento' : 'Qillqa · Mesa de partes'),
        el('strong', { title: p.documento.numero }, modo === 'seguimiento' && p.documento.seguimiento ? p.documento.seguimiento : p.documento.numero)),
      el('button', { title: 'Minimizar', on: { click: () => { sessionStorage.setItem('qillqa-mesa-min', '1'); pintar() } } }, '—'),
      el('button', { title: 'Cerrar en esta pestaña', on: { click: () => { pedirAlFondo({ tipo: 'ocultar' }); raiz.remove(); raiz = null } } }, '✕'),
    )
    const panel = el('div', { class: 'panel' }, cab, cuerpo, el('div', { class: 'pie' }, 'Pulse un dato para copiarlo · lo llenado solo queda marcado · nada se envía'))
    sombra.append(panel)

    // Arrastrar por la cabecera.
    let dx = 0, dy = 0, moviendo = false
    cab.addEventListener('mousedown', (e) => {
      if (e.target.closest('button')) return
      moviendo = true
      const r = panel.getBoundingClientRect()
      dx = e.clientX - r.left; dy = e.clientY - r.top
      e.preventDefault()
    })
    window.addEventListener('mousemove', (e) => {
      if (!moviendo) return
      panel.style.left = `${Math.max(0, Math.min(window.innerWidth - 120, e.clientX - dx))}px`
      panel.style.top = `${Math.max(0, Math.min(window.innerHeight - 60, e.clientY - dy))}px`
      panel.style.right = 'auto'
    })
    window.addEventListener('mouseup', () => { moviendo = false })
  }
})()
