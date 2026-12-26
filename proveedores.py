"""Página Proveedores: buscar, comparar, pedir cotización y guardar."""

import re
import uuid
from datetime import date
from urllib.parse import quote

import pandas as pd
import streamlit as st

import compras
import conocimiento as base
import ia
import libros
from motor import crear_word
from taller import DOCX, XLSX, _nombre

estado = st.session_state
DOCUMENTO = "Directorio de proveedores"


def tension(d):
    """Voltaje de línea de la red del diseño: "Trifásica 440/254 V" -> "440 V"."""
    return max(re.findall(r"\d{3}", d["red"]), key=int) + " V"


def pesos(valor):
    return f"$ {valor:,.0f}".replace(",", ".")


def directorio(ctx):
    """Tiendas que se consultan: las guardadas en Conocimiento o, si no hay, las iniciales."""
    if "directorio" not in estado:
        estado.directorio = list(compras.DIRECTORIO)
        try:
            for nombre, texto in ctx.conocimiento_de("compras")[0]:
                if nombre.startswith(DOCUMENTO):
                    estado.directorio = [d for d in map(compras.dominio, texto.split()) if "." in d] or estado.directorio
        except base.ErrorConocimiento:
            pass
    return estado.directorio


def buscar(ctx, items, requisitos="", ciudad="Pasto", fecha=""):
    """Hace la búsqueda y la deja en estado.compra, para el chat y para la página."""
    with st.status("Buscando proveedores…") as avance:
        ofertas, notas = compras.buscar(items, directorio(ctx), ctx.buscadoras(), lambda t: avance.update(label=t))
        avance.update(label="Búsqueda terminada", state="complete")
    estado.compra = {"id": uuid.uuid4().hex[:8], "items": items, "ofertas": ofertas, "notas": notas, "requisitos": requisitos,
                     "ciudad": ciudad, "fecha": fecha, "iva": 19.0, "dia": date.today().isoformat()}


def resumen(c):
    """Texto corto con la mejor opción de cada equipo."""
    partes = []
    for item, ofertas in zip(c["items"], c["ofertas"]):
        evaluadas = compras.evaluar(ofertas, item["cantidad"], c["iva"], equipo=item["equipo"])
        aptas = [o for o in evaluadas if o["puntaje"] is not None]
        titulo = f"**{item['cantidad']} × {item['equipo']}**"
        if not aptas:
            partes.append(f"{titulo}: encontré {len(evaluadas)} proveedores, pero ninguno con precio y existencias para comparar." if evaluadas else
                          f"{titulo}: no encontré ofertas publicadas. Prueba con una descripción más corta o pide cotización directa.")
            continue
        m = aptas[0]
        partes.append(f"{titulo}: va adelante **{m['proveedor']}**, a {pesos(m['precio'])} por unidad ({pesos(m['total'])} en total). "
                      f"Comparé {len(aptas)} de {len(evaluadas)} ofertas." + (f" Falta confirmar: {', '.join(m['pendiente'])}." if m["pendiente"] else ""))
    return "\n\n".join(partes + ["Son precios publicados hoy. **Confírmalos con una cotización formal antes de comprar.**"])


COLUMNAS = {"proveedor": "Proveedor", "producto": "Producto", "precio": "Valor unitario", "iva": "IVA", "existencias": "Existencias", "unidades": "Unidades",
            "flete": "Envío total", "dias": "Días de entrega", "garantia": "Garantía (años)", "correo": "Correo", "whatsapp": "WhatsApp", "url": "Página"}


def _config(editable):
    c = st.column_config
    return {"proveedor": c.TextColumn("Proveedor", required=editable), "producto": c.TextColumn("Producto", width="medium"),
            "precio": c.NumberColumn("Valor unitario", min_value=0.0, format="localized"), "iva": c.SelectboxColumn("IVA", options=compras.IVAS),
            "existencias": c.SelectboxColumn("Existencias", options=compras.EXISTENCIAS), "unidades": c.NumberColumn("Unidades", min_value=0),
            "flete": c.NumberColumn("Envío total", min_value=0.0, format="localized"), "dias": c.NumberColumn("Días de entrega", min_value=0),
            "garantia": c.NumberColumn("Garantía (años)", min_value=0), "correo": c.TextColumn("Correo"), "whatsapp": c.TextColumn("WhatsApp"),
            "url": c.LinkColumn("Página", display_text="Abrir")}


def _limpiar(valor):
    return None if valor is None or (not isinstance(valor, str) and pd.isna(valor)) else valor


def _editar(c, n):
    """Tabla editable. Lo que se cambia queda guardado en las ofertas."""
    # La tabla de partida no cambia mientras se edita; si cambiara, Streamlit perdería lo escrito.
    clave, partida = f"ofertas_{c['id']}_{n}_{c.get('version', 0)}", c.setdefault("partida", {})
    if clave not in estado:
        partida[n] = list(c["ofertas"][n])
    originales = partida[n]
    tabla = pd.DataFrame([{**{k: o[k] for k in COLUMNAS}, "precio": o["precio"] if o["moneda"] == "COP" else None} for o in originales], columns=list(COLUMNAS))
    for k in ("precio", "unidades", "flete", "dias", "garantia"):
        tabla[k] = pd.to_numeric(tabla[k], errors="coerce").astype("float")
    for k in ("proveedor", "producto", "iva", "existencias", "correo", "whatsapp", "url"):
        tabla[k] = tabla[k].astype("str")
    nueva = st.data_editor(tabla, num_rows="dynamic", hide_index=True, width="stretch", column_config=_config(True), key=clave)
    salida = []
    for i, fila in nueva.iterrows():
        d = {k: _limpiar(v) for k, v in fila.items()}
        if not d["proveedor"]:
            continue
        previa = originales[i] if isinstance(i, int) and i < len(originales) else compras._oferta("", "", "", None, origen="Escrito a mano")
        for k in ("unidades", "dias", "garantia"):
            d[k] = int(d[k]) if d[k] is not None else None
        if d["precio"] is None and previa["moneda"] != "COP":
            d["precio"] = previa["precio"]  # sigue en otra moneda hasta que lo escriban en pesos
        elif previa["moneda"] != "COP":
            previa = {**previa, "moneda": "COP"}
        salida.append({**previa, **d, "iva": d["iva"] or "Por confirmar", "existencias": d["existencias"] or "Por confirmar",
                       **{k: d[k] or "" for k in ("producto", "correo", "whatsapp", "url")}})
    return salida


def _ranking(evaluadas):
    aptas = [o for o in evaluadas if o["puntaje"] is not None]
    if aptas:
        m = aptas[0]
        barata = min(aptas, key=lambda o: o["total"])
        with st.container(border=True):
            st.markdown(f":green[:material/trophy: **Mejor opción por ahora: {m['proveedor']}**]  \n{m['producto']}".replace("$", "\\$"))
            a, b, d = st.columns(3)
            a.metric("Costo total", pesos(m["total"]))
            b.metric("Puntaje", f"{m['puntaje']:g} / 100")
            d.metric("Existencias", m["existencias"])
            if barata is not m:
                st.caption(f"La más barata es {barata['proveedor']} ({pesos(barata['total'])}), pero pierde por entrega, existencias o garantía.".replace("$", "\\$"))
            if m["pendiente"]:
                st.warning("Antes de comprar falta confirmar: " + ", ".join(m["pendiente"]) + ".", icon=":material/help:")
    if evaluadas:
        st.dataframe(pd.DataFrame([{"Orden": i, "Proveedor": o["proveedor"], "Valor unitario": o["precio"] if o["moneda"] == "COP" else None, "Costo total": o["total"],
                                    "Estado": o["estado"], "Existencias": o["existencias"], "Puntaje": o["puntaje"], "IVA": o["iva"], "Producto": o["producto"], "Página": o["url"] or None} for i, o in enumerate(evaluadas, 1)]),
                     hide_index=True, width="stretch", column_config={
                         "Valor unitario": st.column_config.NumberColumn(format="localized"), "Costo total": st.column_config.NumberColumn(format="localized"),
                         "Página": st.column_config.LinkColumn(display_text="Abrir")})


def mostrar(ctx, c, editable=True):
    """Resultados de una búsqueda. Devuelve las ofertas evaluadas por equipo."""
    evaluadas = []
    nombres = [f"{i['cantidad']} × {i['equipo'][:28]}" for i in c["items"]]
    for n, (pestana, item) in enumerate(zip(st.tabs(nombres), c["items"])):
        with pestana:
            if editable:
                st.caption("Cambia o agrega lo que te confirme cada proveedor. El orden se recalcula solo.")
                c["ofertas"][n] = _editar(c, n)
            evaluadas.append(compras.evaluar(c["ofertas"][n], item["cantidad"], c["iva"], equipo=item["equipo"]))
            _ranking(evaluadas[-1])
            if not evaluadas[-1]:
                st.info("No hay ofertas publicadas para este equipo. Prueba con una descripción más corta o agrega proveedores al directorio.")
    for nota in c["notas"]:
        st.caption(nota)
    return evaluadas


def _leer_cotizacion(ctx, equipo, texto):
    """Prueba con cada IA hasta que una entregue datos que sí estén en el documento."""
    motivo = "Ninguna IA pudo leer la cotización. Escribe los datos en la tabla."
    for i in ia.activas(x for x in ia.ORDEN_DIRECTORA if x in ctx.disponibles):
        try:
            return compras.interpretar_cotizacion(ctx.generar(i, compras.EXTRAER, f"EQUIPO: {equipo}\n\nDOCUMENTO:\n{texto[:24_000]}"), texto)
        except compras.ErrorCompra as error:
            motivo = str(error)
        except Exception:  # sin saldo, sin cupo o respuesta mal escrita: sigue la próxima
            continue
    raise compras.ErrorCompra(motivo)


def _recibida(ctx, c):
    """Agrega una cotización que mandó un proveedor."""
    with st.expander("Agregar una cotización recibida (PDF, Word o Excel)", icon=":material/upload_file:"):
        if not ctx.disponibles:
            st.info("Conecta al menos una IA para leer cotizaciones.")
            return
        with st.form(f"recibida_{c['id']}", border=False, clear_on_submit=True):
            n = st.selectbox("¿Para cuál equipo?", range(len(c["items"])), format_func=lambda i: c["items"][i]["equipo"])
            archivo = st.file_uploader("Cotización", type=ctx.formatos)
            enviar = st.form_submit_button("Leer y agregar")
        if enviar and archivo and (texto := ctx.leer_archivo(archivo)):
            try:
                with st.spinner("Leyendo la cotización…"):
                    nueva = _leer_cotizacion(ctx, c["items"][n]["equipo"], texto)
                c["ofertas"][n].append(nueva)
                c["version"] = c.get("version", 0) + 1
                ctx.avisar(f"Agregué la oferta de {nueva['proveedor']}: {pesos(nueva['precio'])} por unidad. Compárala con el documento.")
                st.rerun()
            except compras.ErrorCompra as error:
                st.error(str(error))


def _pedir(c, evaluadas):
    """Solicitud de cotización lista para enviar."""
    st.subheader("Pedir cotización", anchor=False)
    st.write("INTI prepara el mensaje; tú lo revisas y lo envías desde tu correo o WhatsApp.")
    a, b = st.columns(2)
    c["ciudad"] = a.text_input("Ciudad de entrega", c["ciudad"], key=f"ciudad_{c['id']}")
    c["fecha"] = b.text_input("Fecha límite", c["fecha"], placeholder="Ejemplo: 20 de enero de 2027", key=f"fecha_{c['id']}")
    firma = st.text_input("Firma", "Área de Compras, INTILED S.A.S. BIC", key="firma_compras")
    contactos = {}
    for n, lista in enumerate(evaluadas):
        for o in lista:
            d = contactos.setdefault(o["proveedor"], {"correo": "", "whatsapp": "", "telefono": "", "items": []})
            d["correo"], d["whatsapp"] = d["correo"] or o["correo"], d["whatsapp"] or re.sub(r"\D", "", o["whatsapp"])
            d["telefono"] = d["telefono"] or o["telefono"]
            if n not in d["items"]:
                d["items"].append(n)
    otros = c.get("adicionales", [])  # materiales de la cotización que ninguna tienda publica
    mensaje = compras.solicitud(c["items"] + otros, c["ciudad"] or "Pasto", c["fecha"], c["requisitos"], firma)
    asunto = f"Solicitud de cotización - INTILED S.A.S. BIC - {c['items'][0]['equipo'][:50]}"
    st.code(mensaje, language=None, wrap_lines=True)
    for proveedor, d in contactos.items():
        propio = compras.solicitud([c["items"][n] for n in d["items"]] + otros, c["ciudad"] or "Pasto", c["fecha"], c["requisitos"], firma)
        with st.container(horizontal=True, vertical_alignment="center"):
            st.markdown(f"**{proveedor}**", width="stretch")
            if re.fullmatch(r"[\w.+-]+@[\w.-]+\.\w+", d["correo"]):
                st.link_button("Correo", f"mailto:{d['correo']}?subject={quote(asunto)}&body={quote(propio)}", icon=":material/mail:", help=d["correo"])
            if 10 <= len(d["whatsapp"]) <= 13:
                numero = d["whatsapp"] if len(d["whatsapp"]) > 10 else "57" + d["whatsapp"]
                st.link_button("WhatsApp", f"https://wa.me/{numero}?text={quote(propio)}", icon=":material/chat:", help=numero)
            if not d["correo"] and not d["whatsapp"]:
                st.caption(f"Llama al {d['telefono']}" if d["telefono"] else "Sin contacto publicado: escríbele desde su página")
    st.download_button("Solicitud en Word", crear_word(f"# Solicitud de cotización\n\n{mensaje}"), "Solicitud de cotizacion.docx", DOCX, icon=":material/download:")


def _tiendas(ctx):
    with st.expander("Directorio de tiendas que consulta INTI", icon=":material/contacts:"):
        texto = st.text_area("Una dirección por línea", "\n".join(directorio(ctx)), height=230, key="editar_directorio",
                             help="INTI busca precio y existencias en el catálogo de estas tiendas. Las que no lo publican aparecen en las notas.")
        if st.button("Guardar directorio", icon=":material/save:"):
            validas = list(dict.fromkeys(d for d in map(compras.dominio, texto.split()) if "." in d))[:30]
            if not validas:
                st.error("Escribe al menos una dirección, por ejemplo ineldec.com.")
                return
            estado.directorio = validas
            try:
                ctx.guardar("compras", "doc", DOCUMENTO, "\n".join(validas))
                ctx.avisar("Directorio guardado.")
            except base.ErrorConocimiento as error:
                ctx.avisar(f"Quedó solo para esta sesión. {error}")
            st.rerun()


def pagina(ctx):
    st.title("Proveedores", anchor=False)
    st.write("INTI consulta tiendas y proveedores, compara el costo total y te deja lista la solicitud de cotización.")
    if (s := estado.get("solar")) and st.button("Traer los equipos de mi diseño solar", icon=":material/solar_power:"):
        r, d = s["r"], s["d"]
        fases = "trifásico" if "Trif" in d["red"] else "monofásico"
        estado.lista_compra = f"{r['modulos']} panel solar {d['mod_wp']:g} W\n{r['inversores']} inversor on grid {fases} {d['inv_kw']:g} kW {tension(d)}"
        st.rerun()
    estado.setdefault("lista_compra", "")
    with st.form("buscar_proveedores", border=False):
        texto = st.text_area("¿Qué necesitas comprar? Un equipo por línea, con la cantidad primero", key="lista_compra", placeholder="48 panel solar 585 W\n1 inversor on grid trifásico 25 kW")
        a, b = st.columns(2)
        ciudad, fecha = a.text_input("Ciudad de entrega", "Pasto"), b.text_input("Fecha límite", placeholder="Opcional")
        requisitos = st.text_input("Requisitos", placeholder="Ejemplo: certificado RETIE, marca reconocida, garantía de 10 años")
        enviar = st.form_submit_button("Buscar proveedores", type="primary", icon=":material/search:")
    if enviar:
        items = compras.leer_lista(texto)
        if not items:
            st.error("Escribe al menos un equipo.")
        else:
            buscar(ctx, items, requisitos.strip(), ciudad.strip() or "Pasto", fecha.strip())
    if c := estado.get("compra"):
        st.divider()
        c["iva"] = st.number_input("Tarifa de IVA para precios sin IVA (%)", 0.0, 100.0, float(c["iva"]), key=f"iva_{c['id']}")
        evaluadas = mostrar(ctx, c)
        _recibida(ctx, c)
        with st.container(horizontal=True):
            st.download_button("Comparativo en Excel", libros.comparativo(c["items"], evaluadas, c["iva"]), f"Comparativo {_nombre(c['items'][0]['equipo'])}.xlsx", XLSX,
                               type="primary", icon=":material/download:")
            if st.button("Guardar en Conocimiento", icon=":material/library_add:", help="El especialista de Compras recordará estos proveedores y precios."):
                try:
                    ctx.guardar("compras", "doc", f"Precios {c['dia']} - {c['items'][0]['equipo']}"[:120], _memoria(c, evaluadas))
                    ctx.avisar("Precios guardados para el especialista de Compras.")
                    st.rerun()
                except base.ErrorConocimiento as error:
                    st.error(str(error))
        _pedir(c, evaluadas)
    _tiendas(ctx)


def _memoria(c, evaluadas):
    partes = [f"# Precios de proveedores consultados el {c['dia']}"]
    for item, lista in zip(c["items"], evaluadas):
        partes.append(f"## {item['cantidad']} × {item['equipo']}\n\n| Proveedor | Producto | Valor unitario | IVA | Existencias | Contacto | Página |\n|---|---|---|---|---|---|---|\n" + "\n".join(
            f"| {o['proveedor']} | {o['producto'].replace('|', '/')} | {pesos(o['precio']) if o['precio'] else 'Pedir precio'} | {o['iva']} | {o['existencias']} | "
            f"{o['correo'] or o['whatsapp'] or o['telefono'] or 'Sin dato'} | {o['url']} |" for o in lista))
    return "\n\n".join(partes)
