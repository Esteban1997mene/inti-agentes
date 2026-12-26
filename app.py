"""INTI Agentes: especialistas con IA para Intiled."""

import hmac
import importlib
import os
import re
from types import SimpleNamespace

import streamlit as st

import automatico
import compras
import conocimiento as base
import cotizador
import entregables
import ia
import libros
import motor
import normas
import perfiles
import proveedores
import retie
import solar
import taller

# Al actualizar en GitHub, Streamlit puede conservar en memoria la versión anterior de
# estos archivos. Si alguno cambió desde que se cargó, se vuelve a cargar.
for modulo in (perfiles, normas, motor, base, ia, solar, retie, automatico, libros, entregables, compras, cotizador, taller, proveedores):
    fecha = os.stat(modulo.__file__).st_mtime_ns
    if getattr(modulo, "FECHA_CARGA", None) != fecha:
        importlib.reload(modulo)
        modulo.FECHA_CARGA = fecha

crear_word, leer_documento = motor.crear_word, motor.leer_documento
PERFILES, REGLAS_COMUNES = perfiles.PERFILES, perfiles.REGLAS_COMUNES

st.set_page_config(page_title="INTI Agentes", page_icon=":material/wb_sunny:", layout="centered")

FORMATOS = ["pdf", "docx", "xlsx", "csv", "txt", "md"]
VEREDICTOS = {
    "CONFIRMADA": ("green", ":material/verified:", "Sin errores detectados"),
    "CON OBSERVACIONES": ("orange", ":material/rule:", "Con observaciones"),
    "NO CONFIABLE": ("red", ":material/report:", "No confiable"),
    "SIN VEREDICTO": ("gray", ":material/help:", "Sin veredicto claro"),
}

INTI = "inti"
ACUERDOS = {
    "ALTO": ("green", ":material/verified:", "Las IA coinciden"),
    "MEDIO": ("orange", ":material/rule:", "Las IA coinciden en parte"),
    "BAJO": ("red", ":material/report:", "Las IA no están de acuerdo"),
}

st.html("""<style>
  [data-testid="stMainBlockContainer"] { max-width: 54rem; padding-top: 3.5rem; }
  h1 { letter-spacing: -0.02em; text-wrap: balance; }
  [class*="st-key-tarjeta_"] { background: #fff; transition: border-color .15s, box-shadow .15s; }
  [class*="st-key-tarjeta_"]:hover { border-color: #0E6B5C; box-shadow: 0 4px 16px rgba(15,59,52,.08); }
  [data-testid="stChatMessage"] { background: transparent; padding-inline: 0; }
  [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) { background: #EDF3F0; padding-inline: 1rem; }
  [class*="st-key-tarjeta_"] > [data-testid="stElementContainer"]:last-child { margin-top: auto; }
</style>""")


LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="190" height="36" viewBox="0 0 190 36">
<circle cx="16" cy="18" r="6.5" fill="{sol}"/>
<g stroke="{sol}" stroke-width="2.4" stroke-linecap="round"><path d="M16 3v4M16 29v4M1 18h4M27 18h4M5.4 7.4l2.8 2.8M23.8 25.8l2.8 2.8M5.4 28.6l2.8-2.8M23.8 10.2l2.8-2.8"/></g>
<text x="42" y="25" font-family="Figtree, Helvetica, Arial, sans-serif" font-size="20" font-weight="700" fill="{texto}">INTI Agentes</text></svg>"""
st.logo(LOGO.format(sol="#F2B53C", texto="#FFFFFF"), size="large",
        icon_image=LOGO.format(sol="#D9971A", texto="#16302B"))


# ---------- Configuración ----------

def secreto(nombre, defecto=""):
    try:
        return str(st.secrets.get(nombre, defecto)).strip()
    except FileNotFoundError:
        return defecto


CLAVE_ACCESO = secreto("CLAVE_ACCESO")
TOKEN = secreto("GITHUB_TOKEN")
REPO = secreto("REPO_CONOCIMIENTO").removeprefix("https://github.com/").strip("/")
CLAVES = {i: secreto(d["secreto"]) for i, d in ia.IAS.items()}
MODELOS = {i: secreto(d["ajuste"], d["modelo"]) for i, d in ia.IAS.items()}
MODELO_BUSQUEDA = secreto("MODELO_BUSQUEDA", ia.MODELO_BUSQUEDA)
DISPONIBLES = [i for i in ia.IAS if CLAVES[i]]
PERMANENTE = bool(TOKEN and REPO)
SECCIONES = {base.GENERAL: "Toda la empresa", **{c: p["nombre"] for c, p in PERFILES.items()}}

estado = st.session_state
estado.setdefault("chats", {p: [] for p in PERFILES})
estado.setdefault("adjuntos", {p: {} for p in PERFILES})
estado.setdefault("pendiente", {})
estado.setdefault("temporal", {s: [] for s in SECCIONES})


def nombre_ia(i):
    return "INTI (todas las IA)" if i == INTI else ia.IAS[i]["nombre"]


def ias_que_exponen():
    """IA conectadas que podrían usar lo que se les envía. "siempre": también en su plan de pago."""
    pagadas = {"gemini"} if secreto("GEMINI_PLAN").lower() == "pago" else set()
    pagadas |= {i.strip().lower() for i in secreto("IA_CON_PLAN_PAGO").split(",")}
    return [i for i in DISPONIBLES if (e := ia.IAS[i].get("expone_datos")) and (e == "siempre" or i not in pagadas)]


def mostrar(texto):
    """Oculta la línea de traspaso y evita que Streamlit confunda los pesos con fórmulas."""
    texto = ia.separar_derivacion(texto, PERFILES)[0]
    return motor.sin_html(texto).replace("$", "\\$")


def avisar(texto):
    """Mensaje breve que sobrevive a la recarga de la pantalla."""
    estado.aviso = texto


def pedir_acceso():
    if not (DISPONIBLES or PERMANENTE) or estado.get("autorizado"):
        return
    if not CLAVE_ACCESO:
        st.error("Falta CLAVE_ACCESO en los Secrets. Sin ella, cualquiera con el enlace podría "
                 "ver tus documentos y gastar tu cupo.")
        st.stop()
    st.title("INTI Agentes")
    with st.form("acceso"):
        clave = st.text_input("Clave de acceso", type="password")
        if st.form_submit_button("Entrar", type="primary"):
            if hmac.compare_digest(clave.encode(), CLAVE_ACCESO.encode()):
                estado.autorizado = True
                st.rerun()
            st.error("La clave no es correcta.")
    st.stop()


# ---------- Base de conocimiento ----------

@st.cache_data(ttl=600, show_spinner=False)
def _comprobar(token, repo):
    base.comprobar(token, repo)


@st.cache_data(ttl=300, show_spinner="Leyendo la base de conocimiento…")
def _listar(token, repo, seccion):
    return base.listar(token, repo, seccion)


def leer_base(seccion):
    if not PERMANENTE:
        return estado.temporal[seccion]
    _comprobar(TOKEN, REPO)
    return _listar(TOKEN, REPO, seccion)


def guardar_en_base(seccion, tipo, nombre, texto):
    """Guarda un elemento. Un documento con el mismo nombre se reemplaza."""
    elemento = base.nuevo(tipo, nombre, texto)
    anterior = next((e for e in leer_base(seccion)
                     if tipo == "doc" and e["tipo"] == "doc" and e["nombre"] == nombre), None)
    if PERMANENTE:
        base.guardar(TOKEN, REPO, seccion, elemento, anterior)
        _listar.clear(TOKEN, REPO, seccion)
    else:
        if anterior:
            estado.temporal[seccion].remove(anterior)
        estado.temporal[seccion].append(elemento)


def borrar_de_base(seccion, elemento):
    if PERMANENTE:
        base.eliminar(TOKEN, REPO, elemento)
        _listar.clear(TOKEN, REPO, seccion)
    else:
        estado.temporal[seccion].remove(elemento)


def conocimiento_de(perfil):
    """Documentos y lecciones que usa un especialista: los suyos y los de toda la empresa."""
    elementos = leer_base(perfil) + leer_base(base.GENERAL)
    documentos = [(e["nombre"], e["texto"]) for e in elementos if e["tipo"] == "doc"] + normas.GUIAS.get(perfil, [])
    lecciones = [e["texto"] for e in sorted(elementos, key=lambda e: e["fecha"], reverse=True)
                 if e["tipo"] == "lec"]
    return documentos, lecciones


def contar(elementos):
    d = sum(e["tipo"] == "doc" for e in elementos)
    n = len(elementos) - d
    return f"{d} documento{'s' * (d != 1)} · {n} {'lección' if n == 1 else 'lecciones'}"


def pedir_texto(i, instrucciones, texto, buscar=False, fuentes=None):
    """Respuesta completa de una IA. No usa la pantalla, así que sirve en hilos aparte."""
    modelo = MODELO_BUSQUEDA if buscar and i == "gemini" else MODELOS[i]
    return "".join(ia.generar(i, CLAVES[i], modelo, instrucciones, [{"rol": "user", "texto": texto}], buscar, fuentes))


def buscadoras():
    """IA conectadas que pueden buscar direcciones en internet: {nombre: función(texto)}."""
    modelos = {"gemini": MODELO_BUSQUEDA, "groq": MODELOS["groq"]}
    return {nombre_ia(i): lambda t, i=i, m=m: ia.descubrir(i, CLAVES[i], m, compras.DESCUBRIR, t)
            for i, m in modelos.items() if i in DISPONIBLES}


def leer_archivo(archivo):
    """Devuelve el texto del archivo, o None si no se puede usar (y explica por qué)."""
    try:
        texto = leer_documento(archivo.name, archivo.getvalue())
    except Exception:
        st.error(f"No se pudo abrir {archivo.name}. Puede estar dañado o protegido.")
        return None
    if not texto.strip():
        st.warning(f"{archivo.name} no tiene texto legible. Si es un escaneo, primero pásalo por OCR.")
        return None
    return texto


# ---------- Página: inicio ----------

def pagina_inicio():
    st.title("¿Con quién trabajamos hoy?", anchor=False)
    st.write("Cada especialista conoce su área y consulta los documentos y lecciones que le cargues.")
    claves = list(PERFILES)
    for inicio in range(0, len(claves), 2):
        for columna, clave in zip(st.columns(2, gap="medium"), claves[inicio:inicio + 2]):
            p = PERFILES[clave]
            with columna.container(border=True, height="stretch", key=f"tarjeta_{clave}"):
                st.subheader(f":primary[{p['icono']}] {p['nombre']}", anchor=False)
                st.write(p["descripcion"])
                try:
                    st.caption(contar(leer_base(clave)))
                except base.ErrorConocimiento:
                    st.caption("Base de conocimiento sin conexión")
                texto = "Continuar conversación" if estado.chats[clave] else "Consultar"
                if st.button(texto, key=f"abrir_{clave}", width="stretch"):
                    st.switch_page(PAGINAS[clave])
    st.subheader("¿Necesitas un entregable?", anchor=False)
    with st.container(horizontal=True):
        for pagina in CREAR:
            st.page_link(pagina)


# ---------- Página: conversación ----------

def pintar_revision(r):
    color, icono, titulo = VEREDICTOS[r["veredicto"]]
    with st.expander(f":{color}[{icono} {titulo}] según {nombre_ia(r['ia'])}",
                     expanded=r["veredicto"] in ("CON OBSERVACIONES", "NO CONFIABLE")):
        st.markdown(mostrar(r["texto"] or "No encontró nada que corregir."))
        if r["parcial"]:
            st.caption("Esta IA revisó con fragmentos de los documentos, no con el texto completo.")


def pintar_proceso(m):
    """Muestra cuánto coincidieron las IA y qué propuso cada una."""
    if m.get("acuerdo") in ACUERDOS:
        color, icono, titulo = ACUERDOS[m["acuerdo"]]
        if m["diferencias"]:
            with st.expander(f":{color}[{icono} {titulo}]", expanded=m["acuerdo"] == "BAJO"):
                st.markdown(mostrar(m["diferencias"]))
        else:
            st.markdown(f":{color}[{icono} {titulo}]")
    if m.get("objeciones"):
        with st.expander(":material/swords: Objeciones que INTI revisó antes de responder"):
            st.markdown(mostrar(m["objeciones"]))
    if m.get("propuestas"):
        with st.expander(f":material/hub: Qué propuso cada IA ({len(m['propuestas'])})"):
            for pestana, (i, texto) in zip(st.tabs(
                    [f"{nombre_ia(i)} · {m['tiempos'][i]} s" for i in m["propuestas"]]),
                                           m["propuestas"].items()):
                pestana.markdown(mostrar(texto))
    if m.get("nota"):
        st.caption(m["nota"])


def traspasar(perfil, destino, texto, consulta="", luego=""):
    """Lleva la consulta al especialista que corresponde, con lo último que se habló aquí, y abre su chat."""
    chat, nombre = estado.chats[perfil], PERFILES[destino]["nombre"]
    previos = [m for m in chat if "traspaso" not in m][-2:]
    contexto = "\n\n".join(f"{'Usuario' if m['rol'] == 'user' else 'Respuesta'}: {m['texto'][:4000]}" for m in previos if m["texto"] != texto)
    if not consulta:  # el traspaso automático deja constancia; con el botón ya se ve la respuesta
        chat += [{"rol": "user", "texto": texto, "traspaso": destino},
                 {"rol": "assistant", "traspaso": destino, "texto": f"Esto le corresponde a **{nombre}**. Ya le pasé tu consulta."}]
    ultimas = [m["texto"] for m in estado.chats[destino] if m["rol"] == "user" and "traspaso" not in m][-1:]
    if not consulta and not luego and ultimas == [texto]:
        avisar(f"{nombre} ya respondió esta consulta.")
    else:
        avisar(f"{PERFILES[perfil]['nombre']} le pasó tu consulta a {nombre}.")
        estado.pendiente[destino] = {"texto": consulta or texto, "origen": perfil, "contexto": contexto, **({"luego": luego} if luego else {})}
        estado.adjuntos[destino].update(estado.adjuntos[perfil])
    st.switch_page(PAGINAS[destino])


def pintar_mensaje(perfil, m, n, ultimo):
    es_ia = m["rol"] == "assistant"
    with st.chat_message(m["rol"], avatar=PERFILES[perfil]["icono"] if es_ia else ":material/person:"):
        st.markdown(mostrar(m["texto"]))
        if not es_ia:
            if m.get("origen"):
                st.caption(f"Viene de {PERFILES[m['origen']]['nombre']}")
            return
        if m.get("traspaso"):
            if st.button(f"Ver la respuesta en {PERFILES[m['traspaso']]['nombre']}", key=f"ir_{perfil}_{n}", icon=":material/arrow_forward:"):
                st.switch_page(PAGINAS[m["traspaso"]])
            return
        if m.get("diseno"):
            if m["diseno"] == estado.get("solar", {}).get("id"):
                taller.mostrar_solar(CTX, estado.solar)
            else:
                st.caption("Los planos de este mensaje se reemplazaron por un diseño posterior.")
        if m.get("cotizacion") and m["cotizacion"] == estado.get("cotizacion", {}).get("id"):
            with st.container(horizontal=True):
                if st.button("Completar y descargar", key=f"cot_{perfil}_{n}", type="primary", icon=":material/table_view:"):
                    st.switch_page(next(x for x in CREAR if x.url_path == "excel"))
                if st.button("Ver ofertas y pedir lo que falta", key=f"cotc_{perfil}_{n}", icon=":material/storefront:"):
                    st.switch_page(CREAR[0])
        if m.get("compra"):
            if m["compra"] == estado.get("compra", {}).get("id"):
                proveedores.mostrar(CTX, estado.compra, editable=False)
                if st.button("Comparar, ajustar y pedir cotización", key=f"compra_{perfil}_{n}", type="primary", icon=":material/request_quote:"):
                    st.switch_page(CREAR[0])
            else:
                st.caption("Esta búsqueda se reemplazó por una posterior.")
        pintar_proceso(m)
        if ultimo and m.get("derivar"):
            destino = m["derivar"]
            if st.button(f"Pasar a {PERFILES[destino]['nombre']}", key=f"derivar_{perfil}_{n}", type="primary",
                         icon=PERFILES[destino]["icono"], help=m["consulta"]):
                traspasar(perfil, destino, "", m["consulta"])
        for r in m.get("revisiones", []):
            pintar_revision(r)
        if m.get("internas") or m.get("web"):
            with st.expander(":material/menu_book: Material consultado"):
                for f in m.get("internas", []):
                    st.markdown(f"- {mostrar(f)}")
                for url, titulo in m.get("web", {}).items():
                    st.markdown(f"- [{titulo}]({url})")
        with st.container(horizontal=True, vertical_alignment="center"):
            st.download_button("Word", crear_word(ia.separar_derivacion(m["texto"], PERFILES)[0]), f"{perfil}_{n}.docx",
                               key=f"word_{perfil}_{n}", icon=":material/download:")
            with st.popover("Enseñar", icon=":material/school:"):
                with st.form(f"ensenar_{perfil}_{n}", border=False, clear_on_submit=True):
                    leccion = st.text_area(
                        "¿Qué debe hacer distinto la próxima vez?",
                        placeholder="Ejemplo: en nuestros informes el avance siempre va en porcentaje y en valor.")
                    if st.form_submit_button("Guardar lección", type="primary") and leccion.strip():
                        try:
                            guardar_en_base(perfil, "lec", leccion.strip()[:60], leccion.strip())
                            avisar("Lección guardada. Se aplicará desde la próxima respuesta.")
                            st.rerun()
                        except base.ErrorConocimiento as error:
                            st.error(str(error))
            con_problemas = [r for r in m.get("revisiones", []) if r["veredicto"] != "CONFIRMADA" and r["texto"]]
            if ultimo and con_problemas and st.button("Corregir", key=f"corregir_{perfil}_{n}",
                                                      icon=":material/auto_fix_high:", type="primary"):
                estado.pendiente[perfil] = {
                    "texto": "Corrige tu respuesta con las observaciones de la revisión.",
                    "detalle": "Evalúa cada observación. Aplica las que sean correctas, explica brevemente "
                               "las que no, y entrega la respuesta completa corregida.\n\n"
                               + "\n\n".join(r["texto"] for r in con_problemas),
                }
                st.rerun()
            if m.get("ia"):
                quien = f"INTI con {len(m['propuestas'])} IA" if m["ia"] == INTI else nombre_ia(m["ia"])
                st.caption(f"Respondió {quien}")


def opciones_chat(perfil):
    """Opciones en la barra lateral. Devuelve (quién responde, acompañantes, buscar en internet).

    Con INTI, las acompañantes son las IA que la integran; con una sola IA, las que verifican.
    """
    with st.sidebar:
        principal, companeras, buscar = None, [], False
        if DISPONIBLES:
            principal = st.selectbox("Responde", [INTI, *DISPONIBLES], format_func=nombre_ia, key="principal")
            if principal == INTI:
                companeras = st.pills("IA que integran INTI", DISPONIBLES, selection_mode="multi",
                                      format_func=nombre_ia, default=DISPONIBLES, key="integrantes") or DISPONIBLES
                if len(DISPONIBLES) == 1:
                    st.caption("INTI necesita al menos dos IA para comparar. Agrégalas en Conexiones.")
                reservadas = [i for i in companeras if i not in ias_que_exponen()]
                if len(reservadas) < len(companeras) and st.toggle(
                        "Consulta confidencial", key="confidencial",
                        help="Deja por fuera a las IA que podrían guardar o usar lo que envías para entrenar sus modelos."):
                    if reservadas:
                        companeras = reservadas
                        st.caption(f"Solo responden: {', '.join(map(nombre_ia, reservadas))}.")
                    else:
                        st.warning("Ninguna de las IA elegidas sirve para datos confidenciales. Agrega Claude, ChatGPT o Groq.")
            elif len(DISPONIBLES) > 1:
                otras = [i for i in DISPONIBLES if i != principal]
                companeras = st.pills("Verifican la respuesta", otras, selection_mode="multi",
                                      format_func=nombre_ia, default=otras[:1], key=f"revisoras_{principal}")
            if sin_saldo := [i for i in DISPONIBLES if ia.en_pausa(i, "saldo")]:
                st.caption(f":material/pause_circle: Sin saldo, en pausa: {', '.join(map(nombre_ia, sin_saldo))}.")
                if st.button("Ya recargué, probar de nuevo", key="reactivar", type="tertiary"):
                    ia.PAUSA.clear()
                    st.rerun()
            if "gemini" in (principal, *(companeras if principal == INTI else [])):
                buscar = st.toggle("Buscar en internet", key="buscar")
            st.toggle("Análisis profundo", key="profundo",
                      help="Las IA razonan más y después una de ellas ataca la respuesta para que INTI la corrija. Tarda más: úsalo en consultas difíciles.")
        if estado.adjuntos[perfil]:
            st.caption("Adjuntos de esta conversación")
            for nombre in list(estado.adjuntos[perfil]):
                if st.button(nombre, key=f"quitar_{perfil}_{nombre}", icon=":material/close:",
                             width="stretch", help="Quitar de la conversación"):
                    del estado.adjuntos[perfil][nombre]
                    st.rerun()
        if estado.chats[perfil] and st.button("Nueva conversación", icon=":material/edit_square:", width="stretch"):
            estado.chats[perfil], estado.adjuntos[perfil] = [], {}
            if perfil == "tecnico":
                estado.pop("pedido", None), estado.pop("espera_dato", None)
            st.rerun()
    return principal, companeras, buscar


def responder(perfil, entrada, principal, companeras, buscar):
    """Genera la respuesta, la muestra mientras se escribe y la guarda en la conversación."""
    p, chat = PERFILES[perfil], estado.chats[perfil]
    try:
        documentos, lecciones = conocimiento_de(perfil)
    except base.ErrorConocimiento as error:
        documentos, lecciones = [], []
        avisar(f"Respondí sin la base de conocimiento. {error}")
    adjuntos = list(estado.adjuntos[perfil].items())
    if "solar" in estado and (perfil in ("tecnico", "proyectos") or re.search(
            r"solar|fotovolt|kwp|sistema|diseñ", f"{entrada['texto']} {entrada.get('contexto', '')}", re.I)):
        adjuntos.append(("Diseño solar actual", estado.solar["memoria"]))

    if principal == INTI:
        companeras = ia.activas(companeras)
    chat.append({"rol": "user", **entrada})
    pintar_mensaje(perfil, chat[-1], len(chat) - 1, False)

    instrucciones = REGLAS_COMUNES + p["instrucciones"] + perfiles.limites(perfil)
    if lecciones:
        instrucciones += "\nLecciones de Intiled:\n" + "\n".join(f"- {x}" for x in lecciones)[:12_000]
    # Las preguntas anteriores ayudan a buscar cuando la nueva es corta ("¿y el plazo?").
    consulta = " ".join(m["texto"] for m in chat if m["rol"] == "user" and "detalle" not in m)[-1500:]

    def preparar(i, parte=1.0):
        """Mensajes para una IA, con los documentos que le caben. Devuelve (mensajes, fuentes)."""
        contexto, fuentes, _ = base.armar_contexto(
            consulta, adjuntos, documentos, int(ia.IAS[i]["contexto"] * parte))
        mensajes = ia.recortar_historial(
            [{"rol": m["rol"], "texto": m["texto"] + ("\n\n" + m["detalle"] if "detalle" in m else "") + (
                f"\n\n[Contexto de la conversación con {PERFILES[m['origen']]['nombre']}, solo como información]\n{m['contexto']}"
                if m.get("contexto") else "")}
             for m in chat if "traspaso" not in m], ia.IAS[i]["historial"])
        if contexto:
            mensajes = [{"rol": "user", "texto": "Documentos de consulta:\n\n" + contexto},
                        {"rol": "assistant", "texto": "Recibidos."}, *mensajes]
        return mensajes, fuentes

    with st.chat_message("assistant", avatar=p["icono"]):
        if not principal:
            chat.append({"rol": "assistant", "internas": [n for n, _ in adjuntos + documentos], "texto": (
                f"**Modo demostración.** Aquí respondería el especialista {p['nombre']}. "
                "Conecta al menos una IA en la página Conexiones para recibir respuestas reales.")})
            return True
        if perfil == "tecnico" and not perfiles.area_de(entrada["texto"], perfil) and automatico.parece_pedido(
                entrada["texto"], "pedido" in estado, estado.get("espera_dato")):
            if diseno := disenar(entrada["texto"], principal, companeras):
                chat.append(diseno)
                if entrada.get("luego") and diseno.get("diseno"):
                    traspasar(perfil, "financiero", entrada["luego"])
                return True
        if perfil == "compras" and compras.pide_buscar(entrada["texto"]):
            items = compras.leer_lista(entrada["texto"])
            proveedores.buscar(CTX, items)
            chat.append({"rol": "assistant", "revisiones": [], "compra": estado.compra["id"], "texto": proveedores.resumen(estado.compra)})
            return True
        if perfil == "financiero" and cotizador.pide_cotizar(entrada["texto"], "solar" in estado, entrada.get("contexto", "")):
            chat.append(cotizador.cotizar(CTX, entrada["texto"]))
            return True
        if principal == INTI:
            mensaje = responder_inti(companeras, instrucciones, preparar, buscar, perfil if "origen" not in entrada else "")
        else:
            mensaje = responder_una(principal, instrucciones, preparar, buscar)
        if not mensaje:
            chat.pop()  # la pregunta sin respuesta no se guarda en el historial
            return False
        if "origen" not in entrada and (destino := mensaje.get("traspaso") or es_de_otra(perfil, mensaje["texto"])):
            chat.pop()
            traspasar(perfil, destino, entrada["texto"])
        mensaje["texto"], mensaje["derivar"], mensaje["consulta"] = ia.separar_derivacion(
            mensaje["texto"], [q for q in PERFILES if q != perfil])
        chat.append(mensaje)
        if principal != INTI:
            verificar(mensaje, companeras, entrada["texto"], consulta, adjuntos, documentos)
    return True


def disenar(texto, principal, companeras):
    """Diseño solar pedido en el chat. Devuelve el mensaje, o None si la persona pedía otra cosa."""
    candidatas = [i for i in ia.ORDEN_DIRECTORA if i in (companeras if principal == INTI else [principal])]
    leido = "\n".join([texto] + [f"[{n}]\n{t[:12_000]}" for n, t in estado.adjuntos["tecnico"].items()])
    anterior, espera, habia = estado.get("pedido"), estado.pop("espera_dato", False), "solar" in estado
    with st.status("Leyendo los datos del diseño…") as avance:
        # Un pedido claro se lee sin IA, en un instante. Con archivos adjuntos siempre lee la IA.
        directa = None if estado.adjuntos["tecnico"] else automatico.lectura_directa(texto, bool(anterior), espera)
        datos, entendido, sin_leer = directa, directa is not None, []
        if not entendido:
            contexto = ("La persona responde con un dato que se le pidió para el diseño: disenar es true.\n" if espera else
                        "Ya existe un diseño; la persona puede estar pidiendo un cambio.\n" if anterior else "")
            partes = {i: leido[:min(ia.IAS[i]["contexto"], 30_000)] for i in candidatas}
            # De a dos, para no gastar el cupo de todas en un paso previo.
            for pareja in (candidatas[n:n + 2] for n in range(0, len(candidatas), 2)):
                consultas = ia.consultar_en_paralelo(
                    {i: lambda i=i: pedir_texto(i, automatico.EXTRAER, f"{contexto}TEXTO:\n{partes[i]}") for i in pareja}, maximo=15)
                for i, salida, error, _ in consultas:  # vale la primera que lea bien los datos
                    try:
                        if error:
                            raise error
                        datos, entendido = automatico.interpretar(salida, partes[i]), True
                        break
                    except Exception as fallo:
                        avance.write(f":material/close: {ia.explicar_error(fallo, nombre_ia(i))}")
                consultas.close()
                if entendido:
                    break
        if not entendido and (rescate := automatico.lectura_de_emergencia(texto)):
            datos, sin_leer = rescate
            entendido = True
        if not entendido or datos is None:
            avance.update(label="Consulta técnica", state="complete")
            return None
        ajuste = bool(anterior) and (espera or automatico.es_cambio(texto, datos))
        if ajuste:
            datos = automatico.combinar(anterior, datos)
        estado.pedido = datos
        try:
            avance.update(label="Eligiendo los parámetros que faltan…")
            d, origen = automatico.completar(datos)
            avance.update(label="Calculando y dibujando seis planos. Tarda menos de un minuto…")
            taller.disenar_solar(d)
        except automatico.FaltaDato as falta:
            avance.update(label="Falta un dato", state="complete")
            estado.espera_dato = True
            return {"rol": "assistant", "texto": str(falta), "revisiones": []}
        except solar.ErrorDiseno as error:
            avance.update(label="El diseño no cumple con esos datos", state="error")
            return {"rol": "assistant", "revisiones": [], "texto": f"No pude cerrar el diseño con esos datos. {error}\n\nDime qué quieres cambiar y lo vuelvo a calcular."}
        avance.update(label="Diseño listo", state="complete")
    s = estado.solar
    return {"rol": "assistant", "revisiones": [], "diseno": s["id"],
            "texto": automatico.resumen(d, s["r"], s["x"], origen, ajuste and habia) + (
                f"\n\n**Ojo:** las IA no contestaron y no pude leer estas cifras de tu mensaje: {', '.join(sin_leer)}. No las tuve en cuenta."
                if sin_leer else "")}


def es_profundo():
    return bool(estado.get("profundo"))


def modelo_de(i, buscar):
    return MODELO_BUSQUEDA if buscar and i == "gemini" else MODELOS[i]


def responder_una(i, instrucciones, preparar, buscar):
    espacio = st.empty()
    espacio.caption(f"{nombre_ia(i)} está preparando la respuesta…")
    mensajes, internas = preparar(i)
    texto, web = "", {}
    try:
        for parte in ia.generar(i, CLAVES[i], modelo_de(i, buscar), instrucciones, mensajes, buscar, web,
                                es_profundo()):
            texto += parte
            espacio.markdown(mostrar(texto))
        if not texto.strip():
            raise ValueError("respuesta vacía")
    except Exception as error:
        espacio.empty()
        st.error(ia.explicar_error(error, nombre_ia(i)))
        return None
    return {"rol": "assistant", "texto": texto, "ia": i, "internas": internas, "web": web, "revisiones": []}


def es_de_otra(perfil, texto):
    """Área a la que remite una respuesta que solo dice "esto no me corresponde"; "" si sí respondió algo."""
    limpio, area, _ = ia.separar_derivacion(ia.separar_acuerdo(texto)[0], [q for q in PERFILES if q != perfil])
    return area if len(limpio) < 450 else ""


def debatir(respuesta, directora, orden, instrucciones, preparar, avance, espacio):
    """Otra IA ataca la respuesta y la directora la corrige. Devuelve (respuesta final, objeciones).

    Si algo falla, la respuesta queda como estaba: el debate mejora, nunca bloquea.
    """
    def pedir(i, sistema, agregado):
        mensajes, _ = preparar(i, 0.6)
        return mensajes[:-1] + [{**mensajes[-1], "texto": f"{mensajes[-1]['texto']}\n\n{agregado}"}], sistema

    objeciones = ""
    for i in (x for x in orden if x != directora):
        avance.update(label=f"{nombre_ia(i)} está atacando la respuesta para probarla…", state="running")
        mensajes, sistema = pedir(i, ia.OPONENTE, f"RESPUESTA QUE DEBES ATACAR:\n{respuesta}")
        tarea = {i: lambda i=i, m=mensajes: "".join(ia.generar(i, CLAVES[i], MODELOS[i], sistema, m))}
        _, objeciones, error, _ = next(iter(ia.consultar_en_paralelo(tarea, maximo=50)))
        if not error:
            break
    avance.update(label="Consulta terminada", state="complete")
    if not objeciones:
        return respuesta, ""
    if "SIN OBJECIONES" in objeciones.upper()[:60]:
        return respuesta, "El contradictor no encontró fallas de fondo."
    avance.update(label="INTI está corrigiendo y reforzando la respuesta…", state="running")
    mensajes, sistema = pedir(directora, instrucciones + ia.CORREGIR, f"TU RESPUESTA:\n{respuesta}\n\nOBJECIONES:\n{objeciones}")
    texto = ""
    try:
        for parte in ia.generar(directora, CLAVES[directora], MODELOS[directora], sistema, mensajes, profundo=True):
            texto += parte
            espacio.markdown(mostrar(texto))
    except Exception:
        texto = ""
    avance.update(label="Consulta terminada", state="complete")
    # Una corrección cortada a la mitad es peor que la respuesta original.
    if len(texto.strip()) < len(respuesta) * 0.5:
        return respuesta, objeciones + "\n\n**INTI no alcanzó a corregir la respuesta con estas objeciones: tenlas en cuenta.**"
    return ia.separar_acuerdo(texto)[0], objeciones


def responder_inti(integrantes, instrucciones, preparar, buscar, perfil=""):
    """Consulta a todas las IA a la vez y une sus propuestas en una sola respuesta.

    Con `perfil`, si dos IA coinciden en que la consulta es de otra área, no espera ni une: devuelve el traspaso.
    """
    web, internas, trabajos, propuestas, fallas = {}, [], {}, {}, []
    for i in integrantes:
        mensajes, fuentes = preparar(i)
        internas += fuentes
        busca = buscar and i == "gemini"
        # Los datos se fijan aquí porque cada consulta corre en un hilo aparte.
        trabajos[i] = lambda i=i, m=mensajes, b=busca, modelo=modelo_de(i, buscar), hondo=es_profundo(): "".join(
            ia.generar(i, CLAVES[i], modelo, instrucciones, m, b, web, hondo))

    tiempos, espera = {}, {"maximo": 110, "gracia": 40} if es_profundo() else {"extra": 60}
    avance = st.status(f"INTI está consultando {len(trabajos)} IA…")
    espacio = st.empty()
    for i, texto, error, segundos in ia.consultar_en_paralelo(trabajos, **espera):
        if error:
            fallas.append(ia.explicar_error(error, nombre_ia(i)))
            avance.write(f":material/close: {fallas[-1]}")
            continue
        propuestas[i], tiempos[i] = texto, round(segundos)
        avance.write(f":material/check: {nombre_ia(i)} respondió en {tiempos[i]} s")
        if perfil:
            votos = [es_de_otra(perfil, x) for x in propuestas.values()]
            if destino := next((v for v in votos if v and votos.count(v) > 1), ""):
                avance.update(label=f"Le corresponde a {PERFILES[destino]['nombre']}")
                return {"rol": "assistant", "traspaso": destino, "texto": ""}
        if len(propuestas) == 1:  # se puede ir leyendo mientras llegan las demás
            espacio.markdown(f":gray[Respuesta preliminar de {nombre_ia(i)}. INTI la está comparando…]\n\n"
                             + mostrar(texto))
    avance.update(label="INTI está uniendo las respuestas…" if len(propuestas) > 1 else "Consulta terminada")
    if not propuestas:
        st.error("Ninguna IA pudo responder. " + " ".join(fallas))
        avance.update(label="Sin respuesta", state="error")
        return None

    mensaje = {"rol": "assistant", "ia": INTI, "propuestas": propuestas, "web": web, "acuerdo": "",
               "diferencias": "", "tiempos": tiempos, "internas": list(dict.fromkeys(internas))}
    notas = ["No participaron todas. " + " ".join(fallas)] if fallas else []
    orden = sorted(propuestas, key=ia.ORDEN_DIRECTORA.index)
    if len(propuestas) == 1:
        notas.append("Respondió una sola IA, así que no hubo comparación.")
        return {**mensaje, "texto": propuestas[orden[0]], "nota": " ".join(notas)}

    for directora in orden:
        limite = ia.IAS[directora]["contexto"]
        mensajes, _ = preparar(directora, 0.6)
        ultimo = mensajes[-1]
        mensajes = mensajes[:-1] + [{**ultimo, "texto": (
            f"{ultimo['texto']}\n\nPROPUESTAS PARA UNIR:\n"
            + ia.unir_propuestas(list(propuestas.values()), int(limite * 0.4)))}]
        texto = ""
        try:
            for parte in ia.generar(directora, CLAVES[directora], MODELOS[directora],
                                    instrucciones + ia.DIRECTORA, mensajes, profundo=es_profundo()):
                texto += parte
                espacio.markdown(mostrar(ia.separar_acuerdo(texto)[0]))
            respuesta, acuerdo, diferencias = ia.separar_acuerdo(texto)
            if not respuesta:
                raise ValueError("respuesta vacía")
            objeciones = ""
            if es_profundo():
                respuesta, objeciones = debatir(respuesta, directora, orden, instrucciones, preparar, avance, espacio)
            return {**mensaje, "texto": respuesta, "acuerdo": acuerdo, "diferencias": diferencias, "objeciones": objeciones,
                    "nota": " ".join(notas)}
        except Exception:
            espacio.empty()  # prueba con la siguiente directora
    notas.append("INTI no pudo unir las respuestas: esta es la de una sola IA. Compárala con las demás.")
    return {**mensaje, "texto": propuestas[orden[0]], "nota": " ".join(notas)}


def verificar(mensaje, revisoras, pregunta, consulta, adjuntos, documentos):
    """Manda la respuesta de una IA a que otras la revisen."""
    fallas = []
    for revisora in revisoras:
        with st.spinner(f"{nombre_ia(revisora)} está verificando la respuesta…"):
            contexto, _, completo = base.armar_contexto(
                consulta + " " + mensaje["texto"][:1500], adjuntos, documentos, ia.IAS[revisora]["contexto"])
            try:
                veredicto, observaciones = ia.revisar(
                    revisora, CLAVES[revisora], MODELOS[revisora], pregunta, mensaje["texto"], contexto)
                mensaje["revisiones"].append({"ia": revisora, "veredicto": veredicto,
                                              "texto": observaciones, "parcial": not completo})
            except Exception as error:
                fallas.append("Respuesta sin verificar. " + ia.explicar_error(error, nombre_ia(revisora)))
    if fallas:
        avisar(" ".join(fallas))


def pagina_chat(perfil):
    p, chat = PERFILES[perfil], estado.chats[perfil]
    principal, companeras, buscar = opciones_chat(perfil)

    st.title(f":primary[{p['icono']}] {p['nombre']}", anchor=False)
    if ficha := perfiles.ficha(perfil):
        with st.expander(f"Objetivo, funciones y actividades de {p['nombre']}", icon=":material/badge:"):
            st.markdown(ficha)
    escrito = st.chat_input(f"Escribe tu consulta o adjunta documentos para {p['nombre']}",
                            accept_file="multiple", file_type=FORMATOS, key=f"entrada_{perfil}")
    entrada = estado.pendiente.pop(perfil, None)
    if escrito:
        for archivo in escrito.files:
            if (texto := leer_archivo(archivo)) is not None:
                estado.adjuntos[perfil][archivo.name] = texto
        if escrito.text and escrito.text.strip():
            entrada = {"texto": escrito.text.strip()}
        elif estado.adjuntos[perfil]:
            entrada = {"texto": "Revisa lo que adjunté: resume lo esencial y señala lo que requiere atención."}

    # Si la consulta es de otra área, pasa de inmediato, sin poner a pensar a este especialista.
    if entrada and "origen" not in entrada and "detalle" not in entrada:
        if partes := cotizador.partir(entrada["texto"]):  # primero diseña Técnico y luego cotiza Financiero
            entrada = {**entrada, "texto": partes[0], "luego": partes[1]}
            if perfil != "tecnico":
                traspasar(perfil, "tecnico", partes[0], luego=partes[1])
        destino = "" if partes else perfiles.area_de(entrada["texto"], perfil)
        if destino:
            traspasar(perfil, destino, entrada["texto"])

    # Espacio fijo, para que los ejemplos desaparezcan al preguntar.
    bienvenida = st.empty()
    if not chat and not entrada:
        with bienvenida.container():
            st.write(p["descripcion"])
            st.caption("Las respuestas son borradores. Revísalas antes de firmarlas, enviarlas o comprometer dinero.")
            st.write("")
            for i, ejemplo in enumerate(p["ejemplos"]):
                if st.button(ejemplo, key=f"ejemplo_{perfil}_{i}", icon=":material/arrow_forward:", width="stretch"):
                    estado.pendiente[perfil] = {"texto": ejemplo}
                    st.rerun()
    for n, m in enumerate(chat):
        pintar_mensaje(perfil, m, n, n == len(chat) - 1 and not entrada)
    if entrada and responder(perfil, entrada, principal, companeras, buscar):
        st.rerun()


# ---------- Página: conocimiento ----------

def pagina_conocimiento():
    st.title("Conocimiento", anchor=False)
    st.write("Enséñales a los especialistas cómo trabaja Intiled. Ellos consultan este material en cada respuesta.")
    if not PERMANENTE:
        st.info("Lo que cargues ahora se borra al recargar la página. En Conexiones se activa el guardado permanente.",
                icon=":material/info:")
    if expuestas := ias_que_exponen():
        st.warning(f"Según su plan, {', '.join(map(nombre_ia, expuestas))} podría usar lo que envías para "
                   "mejorar sus productos. No cargues contratos, datos personales ni información confidencial.",
                   icon=":material/lock_open:")

    seccion = st.segmented_control("¿Quién lo usará?", list(SECCIONES), format_func=SECCIONES.get,
                                   default=base.GENERAL, required=True, key="seccion")
    try:
        elementos = leer_base(seccion)
    except base.ErrorConocimiento as error:
        st.error(str(error))
        return

    documentos = [e for e in elementos if e["tipo"] == "doc"]
    lecciones = [e for e in elementos if e["tipo"] == "lec"]
    pestana_doc, pestana_lec, pestana_prueba = st.tabs(
        [f"Documentos ({len(documentos)})", f"Lecciones ({len(lecciones)})", "Probar"])

    with pestana_doc:
        with st.form(f"subir_{seccion}", clear_on_submit=True, border=False):
            archivos = st.file_uploader("Contratos, informes, formatos, manuales o presupuestos",
                                        type=FORMATOS, accept_multiple_files=True)
            if st.form_submit_button("Guardar documentos", type="primary") and archivos:
                guardados = 0
                try:
                    for archivo in archivos:
                        if (texto := leer_archivo(archivo)) is not None:
                            with st.spinner(f"Guardando {archivo.name}…"):
                                guardar_en_base(seccion, "doc", archivo.name, texto)
                            guardados += 1
                except base.ErrorConocimiento as error:
                    st.error(str(error))
                if guardados == len(archivos):
                    avisar(f"{guardados} documento{'s' * (guardados != 1)} en la base de conocimiento.")
                    st.rerun()
                elif guardados:
                    st.success(f"Se guardaron {guardados} de {len(archivos)} documentos.")
        lista_elementos(seccion, documentos, "Todavía no hay documentos aquí.")

    with pestana_lec:
        with st.form(f"leccion_{seccion}", clear_on_submit=True, border=False):
            texto = st.text_area("Escribe un criterio, una regla o una corrección",
                                 placeholder="Ejemplo: todo oficio lleva el número de contrato en el asunto.")
            if st.form_submit_button("Guardar lección", type="primary") and texto.strip():
                try:
                    guardar_en_base(seccion, "lec", texto.strip()[:60], texto.strip())
                    avisar("Lección guardada.")
                    st.rerun()
                except base.ErrorConocimiento as error:
                    st.error(str(error))
        lista_elementos(seccion, lecciones, "Todavía no hay lecciones aquí.")

    with pestana_prueba:
        consulta = st.text_input("Escribe una pregunta para ver qué encontraría el especialista",
                                 key=f"prueba_{seccion}")
        if consulta:
            hallados = base.buscar(consulta, [(d["nombre"], d["texto"]) for d in documentos], 6000)
            for nombre, lugar, cuerpo in hallados[:4]:
                with st.container(border=True):
                    st.markdown(f"**{mostrar(nombre)}**" + (f" · {lugar}" if lugar else ""))
                    st.text(cuerpo[:500] + ("…" if len(cuerpo) > 500 else ""))
            if not hallados:
                st.write("No encontró nada relacionado en estos documentos. Prueba con otras palabras o carga más material.")


def lista_elementos(seccion, elementos, vacio):
    if not elementos:
        st.caption(vacio)
    for e in sorted(elementos, key=lambda e: e["fecha"], reverse=True):
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            texto = e["nombre"] if e["tipo"] == "doc" else e["texto"]
            st.markdown(f"{mostrar(texto)}  \n:small[:gray[Actualizado el {e['fecha']}]]", width="stretch")
            with st.popover("", icon=":material/delete:", help="Eliminar"):
                st.write("¿Eliminar este elemento? Los especialistas dejarán de usarlo.")
                if st.button("Eliminar", key=f"eliminar_{seccion}_{e['id']}", type="primary"):
                    try:
                        borrar_de_base(seccion, e)
                        avisar("Elemento eliminado.")
                        st.rerun()
                    except base.ErrorConocimiento as error:
                        st.error(str(error))


# ---------- Página: conexiones ----------

def pagina_conexiones():
    st.title("Conexiones", anchor=False)
    st.write("INTI consulta a la vez todas las IA que conectes aquí y une sus respuestas en una sola. "
             "Necesita al menos dos.")
    for i, d in ia.IAS.items():
        with st.container(border=True, horizontal=True, vertical_alignment="center"):
            situacion = ":green[Conectada]" if CLAVES[i] else ":gray[Sin conectar]"
            st.markdown(f"**{d['nombre']}** · {situacion}  \n:small[{d['costo']} · {MODELOS[i]}]", width="stretch")
            if not CLAVES[i]:
                st.link_button("Obtener clave", d["pagina"])
            elif st.button("Probar", key=f"probar_{i}"):
                try:
                    with st.spinner("Probando…"):
                        "".join(ia.generar(i, CLAVES[i], MODELOS[i], "Responde solo: listo",
                                           [{"rol": "user", "texto": "Prueba de conexión"}]))
                    avisar(f"{d['nombre']} responde correctamente.")
                    st.rerun()
                except Exception as error:
                    st.error(ia.explicar_error(error, d["nombre"]))

    st.subheader("Guardado permanente", anchor=False)
    if PERMANENTE:
        try:
            _comprobar(TOKEN, REPO)
            st.success(f"Activo en el repositorio privado {REPO}.")
        except base.ErrorConocimiento as error:
            st.error(str(error))
    else:
        st.markdown(
            "1. En GitHub, crea un repositorio **privado** llamado `inti-conocimiento`.\n"
            "2. Ve a **Settings > Developer settings > Personal access tokens > Fine-grained tokens** y genera uno.\n"
            "3. Dale acceso solo a ese repositorio, con permiso **Contents: Read and write**.\n"
            "4. Copia el token en los Secrets.")
    st.subheader("Dónde van las claves", anchor=False)
    st.write("En Streamlit, abre **Manage app > ⋮ > Settings > Secrets**. Agrega solo las que uses y nunca las subas a GitHub.")
    st.code('CLAVE_ACCESO = "una-clave-para-tu-equipo"\n'
            'GEMINI_API_KEY = "..."\nGROQ_API_KEY = "..."\n'
            'DEEPSEEK_API_KEY = "..."\nZAI_API_KEY = "..."\n'
            'MISTRAL_API_KEY = "..."\nOPENROUTER_API_KEY = "..."\n'
            'OPENAI_API_KEY = "..."\nANTHROPIC_API_KEY = "..."\n'
            'GITHUB_TOKEN = "..."\nREPO_CONOCIMIENTO = "tu-usuario/inti-conocimiento"', language="toml")


# ---------- Navegación ----------

def crear_pagina_chat(perfil):
    return st.Page(lambda: pagina_chat(perfil), title=PERFILES[perfil]["nombre"],
                   icon=PERFILES[perfil]["icono"], url_path=perfil)


PAGINAS = {p: crear_pagina_chat(p) for p in PERFILES}
INICIO = st.Page(pagina_inicio, title="Inicio", icon=":material/home:", default=True)
CTX = SimpleNamespace(disponibles=DISPONIBLES, formatos=FORMATOS, generar=pedir_texto, nombre_ia=nombre_ia, mostrar=mostrar,
                      avisar=avisar, buscadoras=buscadoras, leer_archivo=leer_archivo, conocimiento_de=conocimiento_de, guardar=guardar_en_base)
CREAR = [
    st.Page(lambda: proveedores.pagina(CTX), title="Proveedores", icon=":material/storefront:", url_path="proveedores"),
    st.Page(lambda: taller.pagina_documentos(CTX), title="Documentos", icon=":material/description:", url_path="documentos"),
    st.Page(lambda: taller.pagina_solar(CTX), title="Diseño solar", icon=":material/architecture:", url_path="diseno-solar"),
    st.Page(lambda: taller.pagina_excel(CTX), title="Excel", icon=":material/table_chart:", url_path="excel"),
    st.Page(lambda: taller.pagina_fichas(CTX), title="Fichas técnicas", icon=":material/find_in_page:", url_path="fichas"),
]
AJUSTES = [
    st.Page(pagina_conocimiento, title="Conocimiento", icon=":material/library_books:", url_path="conocimiento"),
    st.Page(pagina_conexiones, title="Conexiones", icon=":material/hub:", url_path="conexiones"),
]

pedir_acceso()
actual = st.navigation({"": [INICIO], "Especialistas": list(PAGINAS.values()), "Crear": CREAR,
                        "Configuración": AJUSTES}, expanded=True)
if aviso := estado.pop("aviso", None):
    st.toast(aviso, duration="long")
if not DISPONIBLES:
    st.sidebar.caption("Modo demostración: todavía no hay ninguna IA conectada.")
actual.run()
