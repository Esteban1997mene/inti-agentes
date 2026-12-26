"""Páginas de la sección Crear: documentos, diseño solar, Excel y fichas técnicas.

app.py entrega en `ctx` las funciones y datos compartidos (IA, conocimiento y avisos).
"""

import io
import re
import uuid
import zipfile
from datetime import date

import pandas as pd
import streamlit as st
from pypdf import PdfWriter

import conocimiento as base
import entregables
import ia
import libros
import retie
import solar
from motor import crear_word
from perfiles import PERFILES, REGLAS_COMUNES

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
estado = st.session_state


def _nombre(texto):
    return re.sub(r"[^\w -]+", "", texto).strip()[:60] or "documento"


def _con_respaldo(ctx, instrucciones, texto, orden=None, **opciones):
    """Pide un texto a la mejor IA disponible y, si falla, a la siguiente."""
    fallas = []
    for i in ia.activas(orden or [x for x in ia.ORDEN_DIRECTORA if x in ctx.disponibles]):
        try:
            limite = ia.IAS[i]["contexto"] + 4000
            salida = ctx.generar(i, instrucciones, texto[:limite], **opciones).strip()
            if salida:
                return salida, i
        except Exception as error:
            fallas.append(ia.explicar_error(error, ctx.nombre_ia(i)))
    raise RuntimeError(" ".join(fallas) or "Ninguna IA respondió.")


# ---------- Documentos ----------

def pagina_documentos(ctx):
    st.title("Documentos", anchor=False)
    st.write("INTI investiga el caso, reparte las secciones entre las IA y arma un solo documento en Word.")
    if not ctx.disponibles:
        st.info("Conecta al menos una IA en Conexiones para crear documentos.")
        return
    areas = [p for p in PERFILES if ctx.puede(p) and any(d["perfil"] == p for d in entregables.DOCUMENTOS.values())]
    area = st.segmented_control("Área", areas, format_func=lambda p: PERFILES[p]["nombre"], default=areas[0], required=True, key="doc_area")
    tipos = [k for k, d in entregables.DOCUMENTOS.items() if d["perfil"] == area]
    tipo = st.selectbox("Documento", tipos, format_func=lambda k: entregables.DOCUMENTOS[k]["nombre"], key="doc_tipo")
    plan = entregables.DOCUMENTOS[tipo]
    with st.expander(f"Qué incluye ({len(plan['secciones'])} secciones)" if len(plan["secciones"]) > 1 else "Qué incluye"):
        for titulo, guia in plan["secciones"]:
            st.markdown(f"**{titulo}.** {guia}")
    if tipo == "demanda":
        st.warning("Una demanda tiene un término corto para responder. Entrégasela hoy mismo a un abogado: este borrador "
                   "le adelanta trabajo, pero no lo reemplaza.", icon=":material/gavel:")

    with st.form("crear_documento", border=False):
        titulo = st.text_input("Título del proyecto o asunto")
        cliente = st.text_input("Cliente o destinatario")
        datos = st.text_area("Datos del caso", height=200, placeholder=plan["pide"],
                             help="Mientras más datos reales des, menos quedará por confirmar.")
        archivos = st.file_uploader("Documentos de soporte", type=ctx.formatos, accept_multiple_files=True)
        usar_solar = "solar" in estado and st.checkbox("Usar el último diseño solar que calculé", value=area != "juridico")
        participan = st.multiselect("IA que participan", ctx.disponibles, default=ctx.disponibles, format_func=ctx.nombre_ia,
                                    help="Para un documento confidencial, deja solo las que tengan un plan que no use tus datos.")
        investigar = "gemini" in ctx.disponibles and st.checkbox(
            "Investigar en internet", value=tipo in ("mercado", "propuesta", "formulacion", "memoria"))
        enviar = st.form_submit_button("Crear documento", type="primary")
    if enviar:
        if len(datos.strip()) < 40 and not archivos:
            st.error("Cuéntame un poco más del caso o adjunta un documento. Sin datos, el resultado sería genérico.")
        elif not participan:
            st.error("Elige al menos una IA.")
        else:
            adjuntos = [(a.name, t) for a in archivos if (t := ctx.leer_archivo(a)) is not None]
            if usar_solar:
                adjuntos.append(("Memoria del diseño solar", estado.solar["memoria"]))
            _crear(ctx, tipo, titulo.strip() or plan["nombre"], cliente.strip() or "[POR CONFIRMAR]", datos, adjuntos,
                   investigar and "gemini" in participan, participan)
    if doc := estado.get("documento"):
        _mostrar_documento(ctx, doc)


def _crear(ctx, tipo, titulo, cliente, datos, adjuntos, investigar, participan):
    plan = entregables.DOCUMENTOS[tipo]
    perfil = plan["perfil"]
    try:
        documentos, lecciones = ctx.conocimiento_de(perfil)
    except base.ErrorConocimiento as error:
        documentos, lecciones = [], []
        st.warning(f"Trabajo sin la base de conocimiento. {error}")
    reglas = REGLAS_COMUNES + PERFILES[perfil]["instrucciones"]
    if lecciones:
        reglas += "\nLecciones de Intiled:\n" + "\n".join(f"- {x}" for x in lecciones)[:6000]
    caso = f"DOCUMENTO: {plan['nombre']}\nTÍTULO: {titulo}\nCLIENTE O DESTINATARIO: {cliente}\nFECHA: {date.today()}\n\nDATOS DEL USUARIO:\n{datos}"
    fuentes, notas = {}, ""
    total = len(plan["secciones"])
    with st.status("Organizando los datos del caso…", expanded=True) as avance:
        if investigar:
            avance.update(label="Investigando en internet…")
            try:
                notas = ctx.generar("gemini", reglas, (
                    f"{caso[:6000]}\n\nInvestiga en internet lo que este documento necesita: datos del sector y del lugar, precios de "
                    "referencia, equipos y normas. Entrega notas breves con cifra, fecha y nombre de la fuente. Solo lo que encuentres."),
                    buscar=True, fuentes=fuentes).strip()
                avance.write(f":material/check: Investigación con {len(fuentes)} fuentes")
            except Exception as error:
                avance.write(f":material/close: Sin investigación. {ia.explicar_error(error, 'Gemini')}")
        avance.update(label="Organizando los datos del caso…")
        contexto, _, _ = base.armar_contexto(caso[-1500:], adjuntos, documentos, 40_000)
        try:
            ficha, _ = _con_respaldo(ctx, reglas + "\n" + entregables.FICHA,
                                     f"{caso}\n\nNOTAS DE INVESTIGACIÓN:\n{notas or '(ninguna)'}\n\nDOCUMENTOS:\n{contexto}",
                                     ia.activas(i for i in ia.ORDEN_DIRECTORA if i in participan))
        except RuntimeError as error:
            avance.update(label="No se pudo crear el documento", state="error")
            st.error(str(error))
            return
        avance.write(":material/check: Ficha del caso lista")
        avance.update(label=f"Redactando {total} secciones…")
        indice = "; ".join(t for t, _ in plan["secciones"])

        def redactar(i, n):
            seccion, guia = plan["secciones"][n]
            orden = entregables.SECCION.format(documento=plan["nombre"], indice=indice, titulo=seccion, guia=guia)
            limite = min(ia.IAS[i]["contexto"], 40_000) - (3000 if i == "groq" else 0)
            textos, _, _ = base.armar_contexto(f"{seccion} {guia} {titulo} {datos[:600]}", adjuntos, documentos, limite)
            investigado = notas[:1200 if i == "groq" else 8000]
            return ctx.generar(i, reglas + "\n" + orden, (
                f"FICHA DEL CASO:\n{ficha[:5000]}\n\nNOTAS DE INVESTIGACIÓN:\n{investigado or '(ninguna)'}\n\n"
                f"DOCUMENTOS DE CONSULTA:\n{textos or '(ninguno)'}\n\nEscribe ahora la sección \"{seccion}\"."))

        def avisar(n, hechas):
            avance.write(f":material/check: {plan['secciones'][n][0]}")
            avance.update(label=f"Redactando: {hechas} de {total} secciones listas…")

        hechas, errores = entregables.repartir(list(range(total)), participan, redactar, avisar)
        if not hechas:
            avance.update(label="No se pudo crear el documento", state="error")
            st.error("Ninguna IA pudo redactar. " + " ".join(ia.explicar_error(e, ctx.nombre_ia(i)) for i, e in errores.items()))
            return
        partes = []
        for n, (seccion, _) in enumerate(plan["secciones"]):
            texto = hechas[n][0] if n in hechas else "[POR CONFIRMAR] Esta sección no se pudo redactar. Vuelve a crear el documento más tarde."
            texto = re.sub(rf"^#+\s*(\d+\.?\s*)?{re.escape(seccion)}\s*\n", "", texto)
            texto = re.sub(r"^#{1,2}\s", "### ", texto, flags=re.M)
            partes.append(f"# {n + 1}. {seccion}\n\n{texto}" if total > 1 else texto)
        cuerpo = "\n\n".join(partes)
        if fuentes:
            cuerpo += "\n\n# Fuentes consultadas en internet\n\n" + "\n".join(f"- {t}: {u}" for u, t in fuentes.items())
        control = ""
        if total > 1:
            avance.update(label="Revisando la coherencia…")
            try:
                control, _ = _con_respaldo(ctx, entregables.CONTROL, f"FICHA:\n{ficha}\n\nDOCUMENTO:\n{cuerpo}",
                                           ia.activas(i for i in ia.ORDEN_DIRECTORA if i in participan))
            except RuntimeError:
                control = "- No se pudo hacer la revisión automática. Léelo completo antes de usarlo."
        avance.update(label="Documento listo", state="complete", expanded=False)
    estado.documento = {
        "nombre": plan["nombre"], "titulo": titulo, "perfil": perfil, "texto": cuerpo, "control": control,
        "faltan": total - len(hechas), "pendientes": cuerpo.count("[POR CONFIRMAR"),
        "word": crear_word(cuerpo, {"titulo": plan["nombre"], "subtitulo": titulo, "datos": [
            ("Cliente o destinatario", cliente), ("Preparado por", "INTILED S.A.S. BIC, Pasto, Nariño"),
            ("Fecha", date.today().isoformat()), ("Estado", "Borrador para revisión")]} if total > 1 else None),
    }


def _mostrar_documento(ctx, doc):
    st.divider()
    st.subheader(doc["nombre"], anchor=False)
    st.caption(f"{doc['titulo']} · {len(doc['texto'].split()):,} palabras · {doc['pendientes']} datos por confirmar".replace(",", "."))
    if doc["faltan"]:
        st.warning(f"Faltaron {doc['faltan']} secciones porque las IA llegaron a su límite. Espera un minuto y créalo otra vez.")
    with st.container(horizontal=True):
        st.download_button("Descargar en Word", doc["word"], f"{_nombre(doc['nombre'] + ' - ' + doc['titulo'])}.docx", DOCX,
                           type="primary", icon=":material/download:")
        if st.button("Guardar en Conocimiento", icon=":material/library_add:"):
            try:
                ctx.guardar(doc["perfil"], "doc", f"{doc['nombre']} - {doc['titulo']}"[:120], doc["texto"])
                ctx.avisar("Guardado. El especialista lo consultará desde ahora.")
                st.rerun()
            except base.ErrorConocimiento as error:
                st.error(str(error))
    if doc["control"]:
        with st.expander(":material/rule: Qué revisar antes de usarlo", expanded=True):
            st.markdown(ctx.mostrar(doc["control"]))
    with st.expander("Ver el documento"):
        st.markdown(ctx.mostrar(doc["texto"]))


# ---------- Diseño solar ----------

CAMPOS = [
    ("Consumo y sitio", True, [
        ("consumo", "Consumo mensual (kWh)", 50.0), ("cobertura", "Cobertura buscada (%)", 5.0),
        ("hsp", "Horas de sol pico al día", 0.1), ("pr", "Rendimiento global (PR)", 0.01),
        ("t_min", "Temperatura mínima (°C)", 1.0), ("t_ambiente", "Temperatura en canalización (°C)", 1.0),
        ("t_celda", "Temperatura de la celda (°C)", 1.0)]),
    ("Módulo solar", False, [
        ("mod_wp", "Potencia (Wp)", 5.0), ("mod_voc", "Voc (V)", 0.1), ("mod_vmp", "Vmp (V)", 0.1), ("mod_isc", "Isc (A)", 0.1),
        ("mod_imp", "Imp (A)", 0.1), ("mod_coef_voc", "Pérdida de Voc (% por °C)", 0.01), ("mod_coef_p", "Pérdida de Pmáx (% por °C)", 0.01),
        ("mod_fusible", "Fusible máximo (A)", 5.0), ("mod_largo", "Largo (m)", 0.01), ("mod_ancho", "Ancho (m)", 0.01), ("mod_peso", "Peso (kg)", 0.5)]),
    ("Inversor", False, [
        ("inv_kw", "Potencia AC (kW)", 0.5), ("inv_vmax", "Tensión DC máxima (V)", 50.0), ("inv_mppt_min", "Tensión MPPT mínima (V)", 10.0),
        ("inv_mppt", "Cantidad de MPPT", 1), ("inv_cadenas_mppt", "Cadenas por MPPT", 1), ("inv_isc_mppt", "Isc máxima por MPPT (A)", 1.0),
        ("dc_ac_max", "Relación DC/AC máxima", 0.05)]),
    ("Recorridos y caída de tensión", False, [
        ("long_dc", "Módulos a inversor (m)", 1.0), ("long_ac_inv", "Inversor a tablero FV (m)", 1.0), ("long_ac", "Tablero FV a tablero general (m)", 1.0),
        ("caida_dc", "Caída máxima DC (%)", 0.5), ("caida_ac", "Caída máxima AC por tramo (%)", 0.5)]),
    ("Red eléctrica existente", False, [
        ("trafo_kva", "Transformador (kVA)", 5.0), ("trafo_z", "Impedancia del transformador (%)", 0.1), ("long_acometida", "Acometida existente (m)", 1.0),
        ("barraje", "Barraje del tablero general (A)", 25.0), ("principal", "Totalizador del tablero general (A)", 5.0)]),
    ("Puesta a tierra y rayos", False, [
        ("resistividad", "Resistividad del suelo (ohm·m)", 10.0), ("ng", "Descargas a tierra por km² al año", 0.1), ("altura", "Altura del edificio (m)", 0.5)]),
    ("Cubierta", True, [
        ("techo_largo", "Largo (m)", 0.5), ("techo_ancho", "Ancho (m)", 0.5), ("borde", "Retiro del borde (m)", 0.1), ("pasillo", "Pasillo de mantenimiento (m)", 0.1)]),
    ("Baterías (opcional)", False, [
        ("carga_critica", "Cargas críticas (kWh/día)", 1.0), ("autonomia", "Autonomía (horas)", 1.0), ("bat_kwh", "Capacidad por batería (kWh)", 0.1),
        ("bat_dod", "Profundidad de descarga (%)", 5.0), ("bat_eficiencia", "Eficiencia (%)", 1.0)]),
]


def disenar_solar(d):
    """Calcula, dibuja y deja listo el diseño para el chat Técnico y para esta página."""
    r = solar.dimensionar(d)
    x = retie.ampliar(d, r)
    memoria = solar.memoria(d, r) + retie.memoria(d, r, x)
    planos = {c: (t, solar.exportar(dibujar(d, r, x))) for c, t, dibujar in retie.PLANOS}
    word = crear_word(memoria)
    juego, pdf, paquete = PdfWriter(), io.BytesIO(), io.BytesIO()
    for _, plano in planos.values():
        juego.append(io.BytesIO(plano["pdf"]))
    juego.write(pdf)
    with zipfile.ZipFile(paquete, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Memoria de calculo.docx", word)
        z.writestr("Planos E-01 a E-06.pdf", pdf.getvalue())
        for codigo, (titulo, plano) in planos.items():
            z.writestr(f"DXF/{codigo} {titulo}.dxf", plano["dxf"])
    estado.solar = {"id": uuid.uuid4().hex[:8], "d": d, "r": r, "x": x, "memoria": memoria, "planos": planos,
                    "word": word, "pdf": pdf.getvalue(), "zip": paquete.getvalue()}


def pagina_solar(ctx):
    st.title("Diseño solar", anchor=False)
    st.write("Dimensiona un sistema conectado a la red y entrega la memoria y seis planos para AutoCAD, organizados según el diseño detallado del RETIE.")
    if "solar" in estado:
        st.caption("Estos son los datos del último diseño, también si lo pediste en el chat Técnico. Cambia lo que necesites y vuelve a calcular.")
    else:
        st.caption("Los valores que aparecen son de referencia. Reemplázalos por los de las fichas técnicas, tu tablero y las mediciones del sitio.")
    # La versión cambia con cada diseño, para que los campos muestren los datos nuevos.
    d = dict(estado.solar["d"]) if "solar" in estado else dict(solar.DATOS_EJEMPLO)
    v = estado.solar["id"] if "solar" in estado else "inicial"
    with st.form(f"diseno_{v}", border=False):
        a, b = st.columns(2)
        d["proyecto"] = a.text_input("Proyecto", d["proyecto"], key=f"proyecto_{v}")
        d["cliente"] = b.text_input("Cliente", d["cliente"], key=f"cliente_{v}") or "[POR CONFIRMAR]"
        d["ubicacion"] = a.text_input("Ubicación", d["ubicacion"], key=f"ubicacion_{v}")
        d["red"] = b.selectbox("Red eléctrica", list(solar.REDES), index=list(solar.REDES).index(d["red"]), key=f"red_{v}")
        for titulo, abierto, campos in CAMPOS:
            with st.expander(titulo, expanded=abierto):
                columnas = st.columns(3)
                for n, (clave, etiqueta, paso) in enumerate(campos):
                    entero = isinstance(paso, int)
                    minimo = None if clave == "t_min" else 1 if entero else 0.0 if clave in ("carga_critica", "borde", "pasillo", "mod_peso") else 0.01
                    d[clave] = columnas[n % 3].number_input(
                        etiqueta, value=int(d[clave]) if entero else float(d[clave]), step=paso, key=f"{clave}_{v}", min_value=minimo)
        d["cal_acometida"] = st.selectbox("Calibre de la acometida existente (cobre, por fase)", solar.CALIBRES,
                                          index=solar.CALIBRES.index(d["cal_acometida"]), key=f"cal_{v}")
        calcular = st.form_submit_button("Calcular y dibujar", type="primary")
    if calcular:
        try:
            with st.spinner("Calculando y dibujando seis planos. Tarda menos de un minuto…"):
                disenar_solar(d)
            # Si luego se pide un cambio en el chat, parte de estos mismos datos.
            estado.pedido = {**{k: val for k, val in d.items() if k != "carga_critica" or val > 0}, "baterias": d["carga_critica"] > 0}
            st.rerun()
        except solar.ErrorDiseno as error:
            st.error(str(error))
            return
    if "solar" in estado:
        mostrar_solar(ctx, estado.solar)


def mostrar_solar(ctx, s):
    d, r, x = s["d"], s["r"], s["x"]
    for columna, (etiqueta, valor) in zip(st.columns(4), (
            ("Potencia", f"{r['kwp']:.1f} kWp".replace(".", ",")), ("Módulos", r["modulos"]),
            ("Inversores", f"{r['inversores']} × {d['inv_kw']:g} kW".replace(".", ",")),
            ("Producción (kWh/mes)", f"{r['kwh_mes']:,.0f}".replace(",", ".")))):
        columna.metric(etiqueta, valor)
    for aviso in r["avisos"] + x["avisos"]:
        st.warning(aviso)
    nombre = _nombre(d["proyecto"])
    with st.container(horizontal=True):
        st.download_button("Descargar todo", s["zip"], f"{nombre}.zip", "application/zip", type="primary", icon=":material/folder_zip:")
        st.download_button("Memoria en Word", s["word"], f"Memoria - {nombre}.docx", DOCX, icon=":material/download:")
        st.download_button("Planos en PDF", s["pdf"], f"Planos - {nombre}.pdf", "application/pdf", icon=":material/download:")
    st.caption("El archivo completo trae los seis planos en DXF, que AutoCAD abre directamente. Para obtener DWG, usa Guardar como en AutoCAD.")
    pestanas = st.tabs([f"{c} {t}" for c, (t, _) in s["planos"].items()] + ["Memoria"])
    for pestana, (codigo, (titulo, plano)) in zip(pestanas, s["planos"].items()):
        pestana.image(plano["png"], width="stretch")
        pestana.download_button(f"{codigo} en DXF", plano["dxf"], f"{codigo} {titulo} - {nombre}.dxf", "application/dxf",
                                key=f"dxf_{codigo}", icon=":material/download:")
    pestanas[-1].markdown(ctx.mostrar(s["memoria"]))
    estados = [f[2] for f in retie.matriz(d, r, x)]
    st.info(f"De los 24 puntos del diseño detallado: {estados.count('Incluido')} incluidos, {estados.count('Preliminar')} preliminares, "
            f"{estados.count('Pendiente')} pendientes y {estados.count('No aplica')} no aplican. El plano E-06 dice qué falta en cada uno. "
            "Un ingeniero con matrícula debe completarlo, revisarlo y firmarlo.", icon=":material/engineering:")


# ---------- Excel ----------

def pagina_excel(ctx):
    st.title("Excel", anchor=False)
    st.write("Libros con fórmulas: cambias un dato en Excel y todo se recalcula.")
    cotizacion, nomina, evaluacion = st.tabs(["Cotización", "Nómina", "Evaluación financiera"])
    with cotizacion:
        _cotizacion(ctx)
    with nomina:
        _nomina()
    with evaluacion:
        _evaluacion()


def _filas(tabla, obligatorios, vacios):
    """Limpia la tabla editable. Devuelve (filas completas, cantidad de filas incompletas)."""
    completas, incompletas = [], 0
    for fila in tabla.to_dict("records"):
        fila = {k: (vacios.get(k) if v is None or (not isinstance(v, str) and pd.isna(v)) else v) for k, v in fila.items()}
        if all(fila.get(k) not in (None, "") for k in obligatorios):
            completas.append(fila)
        elif any(fila.get(k) not in (None, "") for k in obligatorios):
            incompletas += 1
    return completas, incompletas


def _tabla_cotizada(lista):
    """Tabla con lo que armó el especialista Financiero. Lo que se edita se conserva al cambiar de página."""
    clave = f"cot_items_{lista['id']}"
    if clave not in estado:
        lista["partida"] = [dict(i) for i in lista["items"]]
    st.info("Esta lista viene de tu diseño y de los precios de Compras. Completa los valores vacíos.", icon=":material/link:")
    if st.button("Empezar una cotización en blanco", icon=":material/restart_alt:"):
        del estado.cotizacion
        st.rerun()
    df = pd.DataFrame(lista["partida"], columns=["descripcion", "unidad", "cantidad", "valor", "soporte"])
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce").astype("float")
    df["cantidad"] = df["cantidad"].astype("float")
    tabla = st.data_editor(df, num_rows="dynamic", width="stretch", hide_index=True, key=clave, column_config={
        "descripcion": st.column_config.TextColumn("Descripción", width="large"), "unidad": st.column_config.TextColumn("Unidad", width="small"),
        "cantidad": st.column_config.NumberColumn("Cantidad", min_value=0.0), "valor": st.column_config.NumberColumn("Valor unitario", min_value=0.0, format="localized"),
        "soporte": st.column_config.TextColumn("De dónde sale (interno, no va en el archivo)", disabled=True, width="medium")})
    return tabla.astype({"descripcion": "object", "unidad": "object", "soporte": "object"}).where(tabla.notna(), None)


def _guardar_precios(ctx, items):
    import cotizador  # aquí y no arriba: cotizador usa esta página a través de proveedores

    if st.button("Recordar estos precios para próximas cotizaciones", icon=":material/bookmark_add:", disabled=not items,
                 help="Quedan en la lista de precios de Intiled. INTI la usa cuando Compras no encuentra un valor."):
        previos = cotizador.lista_propia(ctx)
        hoy = date.today().isoformat()
        previos.update({cotizador.clave(i["descripcion"]): (i["descripcion"], i["unidad"], float(i["valor"]), hoy) for i in items
                        if not str(i.get("soporte") or "").startswith("Compras")})
        try:
            ctx.guardar("financiero", "doc", cotizador.LISTA, cotizador.escribir_lista(previos))
            ctx.avisar("Precios guardados en la lista de Intiled.")
        except Exception as error:
            st.error(str(error))


def _cotizacion(ctx):
    a, b = st.columns(2)
    d = {"numero": a.text_input("Número", "001"), "cliente": b.text_input("Cliente", key="cot_cliente"),
         "proyecto": a.text_input("Proyecto", key="cot_proyecto"), "validez": b.number_input("Validez (días)", 1, 365, 30),
         "pago": a.text_input("Forma de pago", "50 % anticipo y 50 % contra entrega"), "plazo": b.text_input("Plazo de entrega", "[POR CONFIRMAR]")}
    lista = estado.get("cotizacion")
    if lista:
        tabla = _tabla_cotizada(lista)
    else:
        tabla = st.data_editor(
            pd.DataFrame({"descripcion": pd.Series([""] * 3, dtype="str"), "unidad": pd.Series(["un"] * 3, dtype="str"),
                          "cantidad": pd.Series([None] * 3, dtype="float"), "valor": pd.Series([None] * 3, dtype="float")}),
            num_rows="dynamic", width="stretch", hide_index=True, key="cot_items",
            column_config={"descripcion": st.column_config.TextColumn("Descripción", width="large"),
                           "unidad": st.column_config.TextColumn("Unidad", width="small"),
                           "cantidad": st.column_config.NumberColumn("Cantidad", min_value=0.0),
                           "valor": st.column_config.NumberColumn("Valor unitario", min_value=0.0, format="$ %d")})
    aiu = (lista or {}).get("aiu") or ()
    version = (lista or {}).get("id", "")
    d["aiu"] = st.toggle("Incluir AIU (administración, imprevistos y utilidad)", bool(aiu), key=f"cot_aiu_{version}")
    if d["aiu"]:
        c = st.columns(3)
        d["a"], d["i"], d["u"] = (c[n].number_input(t, 0.0, 100.0, v) for n, (t, v) in enumerate(
            zip(("Administración (%)", "Imprevistos (%)", "Utilidad (%)"), aiu or (10.0, 5.0, 5.0))))
    c = st.columns(2)
    modos = ["Sobre toda la venta", "Solo sobre la utilidad", "Sin IVA"] if d["aiu"] else ["Sobre toda la venta", "Sin IVA"]
    d["iva_modo"] = c[0].selectbox("IVA", modos, index=1 if aiu and d["aiu"] else 0, key=f"cot_iva_{version}_{d['aiu']}", help="Los equipos con certificado UPME pueden estar excluidos. Confírmalo con contabilidad.")
    d["iva"] = c[1].number_input("Tarifa de IVA (%)", 0.0, 100.0, 19.0)
    d["condiciones"] = st.text_area("Condiciones", "Precios en pesos colombianos.\nLa garantía de los equipos es la del fabricante.\n"
                                                   "No incluye obras ni trámites que no estén descritos.")
    items, incompletas = _filas(tabla, ("descripcion", "cantidad", "valor"), {"unidad": ""})
    if incompletas:
        st.warning(f"Hay {incompletas} ítems sin descripción, cantidad o valor. No entrarán en el archivo, así que el total está incompleto: "
                   "no lo envíes al cliente hasta llenarlos.", icon=":material/warning:")
    if lista:
        antes = {i["descripcion"]: i["valor"] for i in lista["partida"]}
        lista["items"] = [{**i, "valor": i["valor"] or None, "soporte": i["soporte"] if antes.get(i["descripcion"]) == (i["valor"] or None) else "Escrito a mano"}
                          for i in tabla.to_dict("records") if i["descripcion"]]
        _guardar_precios(ctx, [i for i in lista["items"] if i["valor"] and i["cantidad"]])
    if incompletas:
        faltan = [str(i["descripcion"]) for i in tabla.to_dict("records") if i.get("descripcion") and not (i.get("valor") or 0) > 0]
        d["condiciones"] = "BORRADOR INCOMPLETO: el total no incluye las partidas sin valor.\n" + "\n".join(f"Falta el valor de: {x}" for x in faltan) + "\n" + d["condiciones"]
    if items:
        st.metric("Costo directo", f"$ {sum(round(i['cantidad'] * i['valor']) for i in items):,.0f}".replace(",", "."))
        st.download_button("Descargar borrador incompleto" if incompletas else "Descargar cotización", libros.cotizacion(d, items),
                           f"Cotizacion {_nombre(d['numero'])}{' BORRADOR INCOMPLETO' if incompletas else ''}.xlsx", XLSX,
                           type="primary", icon=":material/download:")
    else:
        st.caption("Completa al menos un ítem para descargar el archivo.")


def _nomina():
    c = st.columns(2)
    anio = c[0].selectbox("Año", list(libros.LEGALES))
    periodo = c[1].text_input("Período", f"Enero de {anio}")
    legal = libros.LEGALES[anio]
    st.caption(f"Salario mínimo $ {legal['smmlv']:,} · Auxilio de transporte $ {legal['transporte']:,}".replace(",", "."))
    columnas = {"nombre": ("Empleado", "str"), "documento": ("Documento", "str"), "cargo": ("Cargo", "str"), "salario": ("Salario mensual", "float"),
                "dias": ("Días", "float"), "riesgo": ("Riesgo ARL", "str"), "hed": ("Horas extra diurnas", "float"), "hen": ("Horas extra nocturnas", "float"),
                "rn": ("Horas con recargo nocturno", "float"), "dom": ("Horas dominicales", "float"), "bonos": ("Bonos salariales", "float"),
                "retencion": ("Retención y otras", "float")}
    vacios = {"documento": "", "cargo": "", "dias": 30.0, "riesgo": "I", "hed": 0.0, "hen": 0.0, "rn": 0.0, "dom": 0.0, "bonos": 0.0, "retencion": 0.0}
    ejemplo = pd.DataFrame({k: pd.Series([vacios.get(k, "" if tipo == "str" else None)] * 2, dtype=tipo) for k, (_, tipo) in columnas.items()})
    config = {k: (st.column_config.TextColumn(t) if tipo == "str" else st.column_config.NumberColumn(t, min_value=0.0))
              for k, (t, tipo) in columnas.items()}
    config["salario"] = st.column_config.NumberColumn("Salario mensual", min_value=0.0, format="$ %d")
    config["dias"] = st.column_config.NumberColumn("Días", min_value=0.0, max_value=30.0)
    config["riesgo"] = st.column_config.SelectboxColumn("Riesgo ARL", options=list(libros.RIESGOS))
    tabla = st.data_editor(ejemplo, num_rows="dynamic", width="stretch", hide_index=True, key="nom_empleados", column_config=config)
    c = st.columns(3)
    exonerada = c[0].checkbox("Empresa exonerada", True, help="Artículo 114-1 del Estatuto Tributario: salud, SENA e ICBF.")
    tope = c[1].number_input("Tope de exoneración (salarios mínimos)", 1, 25, 10)
    dominical = c[2].number_input("Recargo dominical (%)", 0, 200, 90, help="90 % hasta junio de 2027 y 100 % desde julio de 2027.")
    st.warning("Una reforma tributaria pendiente de sanción cambiaría en 2027 el tope de exoneración, de 10 a 3 salarios mínimos, y el "
               "aporte de salud. Confírmalo con contabilidad antes de pagar.", icon=":material/update:")
    empleados, incompletas = _filas(tabla, ("nombre", "salario"), vacios)
    if incompletas:
        st.warning(f"Hay {incompletas} empleados sin nombre o salario. No entrarán en el archivo.")
    bajos = [e["nombre"] for e in empleados if e["salario"] < legal["smmlv"]]
    if bajos:
        st.warning(f"Salario inferior al mínimo: {', '.join(bajos)}. Solo es válido en jornada parcial.")
    if empleados:
        st.download_button("Descargar nómina", libros.nomina(anio, periodo, empleados, exonerada, tope, dominical),
                           f"Nomina {_nombre(periodo)}.xlsx", XLSX, type="primary", icon=":material/download:")
    else:
        st.caption("Escribe al menos un empleado con su salario para descargar el archivo.")


def _evaluacion():
    s = estado.get("solar")
    if s:
        st.caption("La energía anual viene de tu último diseño solar.")
    c = st.columns(3)
    d = {"proyecto": c[0].text_input("Proyecto", s["d"]["proyecto"] if s else "", key="eva_proyecto"),
         "inversion": c[1].number_input("Inversión ($)", 0.0, value=None, step=1e6, format="%.0f", placeholder="Total del proyecto"),
         "energia": c[2].number_input("Energía del primer año (kWh)", 0.0, value=float(round(s["r"]["kwh_mes"] * 12)) if s else None, step=100.0, format="%.0f"),
         "tarifa": c[0].number_input("Tarifa ($/kWh)", 0.0, value=None, step=10.0, placeholder="De la última factura"),
         "alza": c[1].number_input("Aumento anual de la tarifa (%)", 0.0, 50.0, 6.0), "inflacion": c[2].number_input("Aumento anual de operación (%)", 0.0, 50.0, 5.0),
         "om": c[0].number_input("Operación y mantenimiento al año ($)", 0.0, value=0.0, step=1e5, format="%.0f"),
         "reposicion": c[1].number_input("Reposición de inversores ($)", 0.0, value=0.0, step=1e6, format="%.0f"),
         "beneficio": c[2].number_input("Beneficio tributario total ($)", 0.0, value=0.0, step=1e6, format="%.0f", help="Calcúlalo con contabilidad. Exige certificado UPME."),
         "tasa": c[0].number_input("Tasa de descuento (%)", 0.1, 60.0, 12.0), "anios": c[1].number_input("Horizonte (años)", 5, 30, 25)}
    if d["inversion"] and d["energia"] and d["tarifa"]:
        st.download_button("Descargar evaluación", libros.evaluacion(d), f"Evaluacion {_nombre(d['proyecto'] or 'proyecto')}.xlsx", XLSX,
                           type="primary", icon=":material/download:")
        st.caption("Incluye VPN, TIR, recuperación y costo nivelado en tres escenarios. Abre el archivo en Excel para ver los resultados.")
    else:
        st.caption("Completa la inversión, la energía y la tarifa para descargar el archivo.")


# ---------- Fichas técnicas ----------

FICHAS = """Busca en internet fichas técnicas oficiales de fabricantes. Entrega en Markdown:
## Comparación
Una tabla con hasta cuatro modelos reales que cumplan lo pedido. Filas: fabricante y modelo, los parámetros
técnicos importantes de ese equipo con su unidad, garantías y certificados. Columnas: los modelos.
## Cumplimiento
Qué requisito cumple y cuál no cumple cada modelo.
## Especificación para compra
Tabla sin marcas: parámetro, valor mínimo exigido, norma o certificado y cómo se verifica.
## Por confirmar
Lo que no encontraste. Solo valores que hayas leído en las páginas; lo demás es [POR CONFIRMAR]."""


def pagina_fichas(ctx):
    st.title("Fichas técnicas", anchor=False)
    st.write("Busca equipos reales, compara sus datos y redacta la especificación para comprar.")
    if "gemini" not in ctx.disponibles:
        st.info("Esta búsqueda usa Gemini. Conéctalo en Conexiones.")
        return
    with st.form("buscar_fichas", border=False):
        equipo = st.text_input("Equipo", placeholder="Ejemplo: luminaria LED solar integrada para parque")
        requisitos = st.text_area("Requisitos", placeholder="Potencia, tensión, IP, IK, autonomía, certificados, presupuesto…")
        buscar = st.form_submit_button("Buscar", type="primary")
    if buscar and not equipo.strip():
        st.error("Escribe qué equipo necesitas.")
    elif buscar:
        fuentes = {}
        try:
            with st.spinner("Buscando fichas de fabricantes…"):
                texto = ctx.generar("gemini", REGLAS_COMUNES + PERFILES["tecnico"]["instrucciones"] + "\n" + FICHAS,
                                    f"Equipo: {equipo}\nRequisitos: {requisitos or 'no indicados'}\nPaís: Colombia", buscar=True, fuentes=fuentes)
            if not texto.strip():
                raise ValueError("respuesta vacía")
            estado.fichas = {"equipo": equipo.strip(), "texto": texto, "fuentes": fuentes}
        except Exception as error:
            st.error(ia.explicar_error(error, "Gemini"))
    if f := estado.get("fichas"):
        st.divider()
        st.markdown(ctx.mostrar(f["texto"]))
        if f["fuentes"]:
            st.subheader("Dónde están las fichas", anchor=False)
            for url, titulo in f["fuentes"].items():
                st.markdown(f"- [{titulo}]({url})")
        else:
            st.warning("La búsqueda no devolvió páginas de soporte. Trata estos valores como no confirmados.")
        enlaces = "\n".join(f"- {t}: {u}" for u, t in f["fuentes"].items())
        completo = f"# Ficha técnica: {f['equipo']}\n\n{f['texto']}\n\n## Fuentes\n\n{enlaces or 'Sin fuentes.'}"
        with st.container(horizontal=True):
            st.download_button("Descargar en Word", crear_word(completo), f"Ficha - {_nombre(f['equipo'])}.docx", DOCX, type="primary", icon=":material/download:")
            if st.button("Guardar en Conocimiento", icon=":material/library_add:"):
                try:
                    ctx.guardar("tecnico", "doc", f"Ficha técnica - {f['equipo']}"[:120], completo)
                    ctx.avisar("Ficha guardada para el especialista Técnico.")
                    st.rerun()
                except base.ErrorConocimiento as error:
                    st.error(str(error))
        st.caption("Compara estos datos con el PDF oficial del fabricante antes de comprar.")
