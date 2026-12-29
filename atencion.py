"""Página Bot de WhatsApp: probarlo como si fueras el cliente, ver las solicitudes y corregir lo que sabe."""

import io

import pandas as pd
import streamlit as st

import bot
import conocimiento as base
import ia

estado = st.session_state
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
EJEMPLOS = ["Buenas, quiero poner paneles solares en mi casa", "¿Cuánto cuesta el diagnóstico de energía?", "Necesito hablar con un asesor"]


def informacion(ctx):
    """Lo único que conoce el bot: el texto guardado en Conocimiento o, si no hay, el inicial."""
    try:
        return next((t for n, t in ctx.conocimiento_de("comercial")[0] if n == bot.DOCUMENTO), bot.INFO)
    except base.ErrorConocimiento:
        return bot.INFO


def _generar(ctx):
    """Función que consulta las IA de a dos y devuelve la primera respuesta. Primero las que no usan los datos para entrenar."""
    exponen = set(ctx.exponen())
    orden = ia.activas(sorted(ctx.disponibles, key=lambda i: (i in exponen, ia.ORDEN_DIRECTORA.index(i))))
    if not orden:
        return None

    def generar(instrucciones, texto):
        for pareja in (orden[n:n + 2] for n in range(0, len(orden), 2)):
            consultas = ia.consultar_en_paralelo({i: lambda i=i: ctx.generar(i, instrucciones, texto) for i in pareja}, maximo=20)
            for _, salida, error, _ in consultas:
                if not error and "{" in salida:
                    consultas.close()
                    return salida
        raise TimeoutError("ninguna IA respondió")
    return generar


def _atender(ctx, texto):
    conv = estado.bot
    with st.spinner("INTI está escribiendo…"):
        bot.responder(conv, texto, _generar(ctx), informacion(ctx))
    if conv["autoriza"]:
        estado.clientes_bot[conv["id"]] = conv
    st.rerun()


def _probar(ctx):
    conv = estado.bot
    chat, ficha = st.columns([1.7, 1], gap="medium")
    with chat:
        with st.container(border=True, height=520, key="telefono"):
            if not conv["mensajes"]:
                st.markdown("##### Escríbele como lo haría un cliente")
                for n, ejemplo in enumerate(EJEMPLOS):
                    if st.button(ejemplo, key=f"bot_ej_{n}", width="stretch"):
                        _atender(ctx, ejemplo)
            for m in conv["mensajes"]:
                with st.chat_message("user" if m["rol"] == "cliente" else "assistant",
                                     avatar=":material/person:" if m["rol"] == "cliente" else ":material/support_agent:"):
                    # WhatsApp usa un asterisco para la negrita.
                    st.markdown(ctx.mostrar(m["texto"]).replace("*", "**").replace("****", "**"))
        if escrito := st.chat_input("Mensaje del cliente", key="entrada_bot", max_chars=2000):
            if escrito.strip():
                _atender(ctx, escrito)
    with ficha:
        with st.container(border=True):
            st.markdown("##### Lo que entendió")
            datos = conv["datos"]
            for clave, titulo in bot.CAMPOS.items():
                if datos.get(clave):
                    st.markdown(f":small[:gray[{titulo}]]  \n{ctx.mostrar(bot.valor(clave, datos[clave]))}")
            if not datos:
                st.caption("Aquí aparecen los datos a medida que el cliente los escribe.")
            st.markdown({None: ":gray[:material/hourglass_empty: Falta su autorización]", True: ":green[:material/check_circle: Autorizó guardar sus datos]",
                         False: ":red[:material/block: No autorizó: no se registra]"}[conv["autoriza"]])
            if conv["persona"]:
                st.markdown(f":orange[:material/support_agent: Pasa a un asesor]  \n:small[{conv['persona']}]")
        if conv["mensajes"] and st.button("Nueva conversación", icon=":material/edit_square:", width="stretch"):
            estado.bot = bot.nueva()
            st.rerun()
    if ctx.disponibles and set(ctx.disponibles) & set(ctx.exponen()):
        st.caption("Es una prueba: usa datos inventados, no los de un cliente real.")


def _limpio(texto):
    """Lo que escribe un cliente nunca debe volverse una fórmula en Excel."""
    texto = str(texto)
    return "'" + texto if texto.startswith(("=", "+", "-", "@")) else texto


def _excel(clientes):
    filas = [{"Fecha": c["inicio"][:16].replace("T", " "), "Etapa": "Potencial", **{t: _limpio(bot.valor(k, c["datos"].get(k, ""))) for k, t in bot.CAMPOS.items()},
              "Pasa a un asesor": c["persona"], "Conversación": _limpio("\n".join(f"{'Cliente' if m['rol'] == 'cliente' else 'Bot'}: {m['texto']}" for m in c["mensajes"]))[:30_000]}
             for c in clientes]
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as libro:
        pd.DataFrame(filas).to_excel(libro, index=False, sheet_name="Potenciales")
        for columna in libro.sheets["Potenciales"].columns:
            libro.sheets["Potenciales"].column_dimensions[columna[0].column_letter].width = 24
    return salida.getvalue()


def _clientes(ctx):
    clientes = list(estado.clientes_bot.values())[::-1]
    if not clientes:
        st.write("Aquí llegan las solicitudes de quienes autorizaron guardar sus datos. Haz una prueba en la primera pestaña.")
        return
    st.caption("Por ahora quedan solo en esta sesión. Descárgalas antes de cerrar.")
    st.download_button("Descargar en Excel", _excel(clientes), "Clientes potenciales.xlsx", XLSX, icon=":material/download:")
    for c in clientes:
        d = c["datos"]
        with st.container(border=True):
            nombre = d.get("nombre") if d.get("nombre") not in (None, "Por confirmar") else "Cliente sin nombre"
            st.markdown(f"**{ctx.mostrar(nombre)}** · :blue[Potencial]" + (f" · :orange[{c['persona']}]" if c["persona"] else ""))
            st.write(" · ".join(ctx.mostrar(bot.valor(k, d[k])) + (" kWh al mes" if k == "consumo" and isinstance(d[k], float) else "") for k in bot.CAMPOS if d.get(k) and k != "nombre"))
            with st.container(horizontal=True):
                if (pedido := bot.pedido_solar(d)) and ctx.puede("tecnico"):
                    cotiza = ctx.puede("financiero")
                    if st.button("Diseñar y cotizar" if cotiza else "Diseñar", key=f"dis_{c['id']}", type="primary", icon=":material/solar_power:"):
                        estado.pendiente["tecnico"] = {"texto": pedido + ("\nHaz la cotización del sistema" if cotiza else "")}
                        st.switch_page(ctx.paginas["tecnico"])
                if st.button("Redactar seguimiento", key=f"seg_{c['id']}", icon=":material/edit_note:"):
                    detalle = "; ".join(f"{t.lower()}: {bot.valor(k, d[k])}" for k, t in bot.CAMPOS.items() if d.get(k) and k != "nombre")
                    estado.pendiente["comercial"] = {"texto": f"Redacta un mensaje de seguimiento por WhatsApp para un cliente potencial. Datos: {detalle}. Usa [NOMBRE] donde va su nombre."}
                    st.switch_page(ctx.paginas["comercial"])


def _sabe(ctx):
    st.write("El bot solo conoce este texto. No escribas costos internos, proveedores, contratos ni datos de clientes: lo que pongas aquí se lo puede decir a cualquiera.")
    with st.form("info_bot", border=False):
        texto = st.text_area("Información pública de Intiled", informacion(ctx), height=460, max_chars=20_000)
        if st.form_submit_button("Guardar", type="primary", icon=":material/save:"):
            if len(texto.strip()) < 50:
                st.error("Escribe al menos los servicios y el contacto.")
                return
            try:
                ctx.guardar("comercial", "doc", bot.DOCUMENTO, texto.strip())
                ctx.avisar("Guardado. El bot ya responde con este texto.")
                st.rerun()
            except base.ErrorConocimiento as error:
                st.error(str(error))


def pagina(ctx):
    estado.setdefault("bot", bot.nueva())
    estado.setdefault("clientes_bot", {})
    st.title("Bot de WhatsApp", anchor=False)
    st.write("Prueba cómo atenderá INTI a los clientes. Todavía no está conectado a WhatsApp.")
    probar, clientes, sabe = st.tabs(["Probar", f"Solicitudes ({len(estado.clientes_bot)})", "Qué sabe el bot"])
    with probar:
        _probar(ctx)
    with clientes:
        _clientes(ctx)
    with sabe:
        _sabe(ctx)
