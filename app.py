"""INTI Agentes: elige un especialista y conversa con él."""

import hmac

import streamlit as st

from motor import crear_word, explicar_error, leer_documento, responder, unir_documentos
from perfiles import PERFILES, REGLAS_COMUNES

st.set_page_config(page_title="INTI Agentes", page_icon=":material/solar_power:", layout="centered")


def secreto(nombre, defecto=""):
    try:
        return str(st.secrets.get(nombre, defecto)).strip()
    except FileNotFoundError:
        return defecto


CLAVE_GEMINI = secreto("GEMINI_API_KEY")
CLAVE_ACCESO = secreto("CLAVE_ACCESO")
MODELO = secreto("MODELO", "gemini-3.8-flash")
MODELO_BUSQUEDA = secreto("MODELO_BUSQUEDA", "gemini-2.5-flash-lite")

estado = st.session_state
estado.setdefault("perfil", None)
estado.setdefault("chats", {p: [] for p in PERFILES})


def mostrar(texto):
    """Evita que Streamlit confunda los signos de pesos con fórmulas."""
    return texto.replace("$", "\\$")


def pedir_acceso():
    if not CLAVE_GEMINI or estado.get("autorizado"):
        return
    if not CLAVE_ACCESO:
        st.error("Falta CLAVE_ACCESO en los Secrets. Sin ella, cualquiera con el enlace gastaría tu cupo de Gemini.")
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


def abrir(perfil):
    estado.perfil = perfil


def pantalla_inicio():
    st.title("INTI Agentes")
    st.write("¿Con qué especialista quieres trabajar?")
    claves = list(PERFILES)
    for inicio in range(0, len(claves), 2):
        for columna, clave in zip(st.columns(2), claves[inicio:inicio + 2]):
            p = PERFILES[clave]
            with columna.container(border=True, height="stretch"):
                st.subheader(f"{p['icono']} {p['nombre']}", anchor=False)
                st.write(p["descripcion"])
                texto = "Continuar conversación" if estado.chats[clave] else "Consultar"
                st.button(texto,
                          key=f"abrir_{clave}", on_click=abrir, args=(clave,), width="stretch")


def panel_lateral(clave):
    """Muestra opciones del chat. Devuelve (documentos, buscar)."""
    with st.sidebar:
        st.button("Cambiar de especialista", icon=":material/arrow_back:",
                  on_click=abrir, args=(None,), width="stretch")
        archivos = st.file_uploader(
            "Documentos de consulta", type=["pdf", "docx", "xlsx", "csv", "txt", "md"],
            accept_multiple_files=True, key=f"docs_{clave}",
        )
        documentos = {}
        cache = estado.setdefault("textos", {})
        for a in archivos:
            if a.file_id not in cache:
                try:
                    cache[a.file_id] = leer_documento(a.name, a.getvalue())
                except Exception:
                    cache[a.file_id] = None
            texto = cache[a.file_id]
            if texto is None:
                st.error(f"No se pudo abrir {a.name}. Puede estar dañado o protegido.")
            elif not texto.strip():
                st.warning(f"{a.name} no tiene texto legible. Si es un escaneo, primero pásalo por OCR.")
            else:
                documentos[a.name] = texto
        unido, recortado = unir_documentos(documentos)
        if recortado:
            st.warning("Los documentos son muy largos: solo se leerá la primera parte. Quita alguno.")
        buscar = st.toggle("Buscar en internet", key=f"buscar_{clave}", disabled=not CLAVE_GEMINI)
        if estado.chats[clave] and st.button("Borrar conversación", icon=":material/delete:", width="stretch"):
            estado.chats[clave] = []
            st.rerun()
    return unido, buscar


def respuesta_demo(perfil, documentos):
    leidos = f"\n\nLeí {len(documentos):,} caracteres de tus documentos.".replace(",", ".") if documentos else ""
    yield (f"**Modo demostración.** Aquí respondería el especialista {perfil['nombre']}. "
           "Para recibir respuestas reales, agrega GEMINI_API_KEY y CLAVE_ACCESO "
           f"en los Secrets de Streamlit.{leidos}")


def pintar_mensaje(m, clave, n):
    with st.chat_message(m["rol"], avatar=PERFILES[clave]["icono"] if m["rol"] == "assistant" else None):
        st.markdown(mostrar(m["texto"]))
        if m["rol"] == "assistant":
            if m.get("fuentes"):
                with st.expander("Fuentes consultadas"):
                    for url, titulo in m["fuentes"].items():
                        st.markdown(f"- [{titulo}]({url})")
            st.download_button("Descargar en Word", crear_word(m["texto"]), f"{clave}_{n}.docx",
                               key=f"word_{clave}_{n}", icon=":material/download:")


def pantalla_chat(clave):
    perfil = PERFILES[clave]
    chat = estado.chats[clave]
    documentos, buscar = panel_lateral(clave)

    st.title(f"{perfil['icono']} {perfil['nombre']}", anchor=False)
    st.caption(perfil["descripcion"] + " Las respuestas son borradores: revísalas antes de usarlas.")

    pregunta = st.chat_input(f"Escribe tu consulta para {perfil['nombre']}")
    ejemplos = st.empty()
    if not chat and not pregunta:
        with ejemplos.container():
            for i, ejemplo in enumerate(perfil["ejemplos"]):
                if st.button(ejemplo, key=f"ej_{clave}_{i}", width="stretch"):
                    pregunta = ejemplo
    if pregunta:
        ejemplos.empty()

    for n, m in enumerate(chat):
        pintar_mensaje(m, clave, n)
    if not pregunta:
        return

    chat.append({"rol": "user", "texto": pregunta})
    pintar_mensaje(chat[-1], clave, len(chat) - 1)
    fuentes, texto = {}, ""
    try:
        with st.chat_message("assistant", avatar=perfil["icono"]):
            espacio = st.empty()
            espacio.caption("Pensando…")
            if CLAVE_GEMINI:
                partes = responder(
                    CLAVE_GEMINI, MODELO_BUSQUEDA if buscar else MODELO,
                    REGLAS_COMUNES + perfil["instrucciones"], chat, documentos, buscar, fuentes)
            else:
                partes = respuesta_demo(perfil, documentos)
            for parte in partes:
                texto += parte
                espacio.markdown(mostrar(texto))
            if not texto:
                raise ValueError("respuesta vacía")
    except Exception as error:
        chat.pop()  # la pregunta sin respuesta no se guarda en el historial
        espacio.empty()
        st.error(explicar_error(error))
        return
    chat.append({"rol": "assistant", "texto": texto, "fuentes": fuentes})
    st.rerun()


pedir_acceso()
if estado.perfil:
    pantalla_chat(estado.perfil)
else:
    pantalla_inicio()
if not CLAVE_GEMINI:
    st.sidebar.info("Modo demostración: todavía no hay conexión con Gemini.")
