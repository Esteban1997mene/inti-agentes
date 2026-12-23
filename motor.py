"""Conexión con Gemini, lectura de documentos y creación de archivos Word."""

import io
import re

from docx import Document
from google import genai
from google.genai import errors, types
from openpyxl import load_workbook
from pypdf import PdfReader

MAX_CARACTERES = 200_000  # límite total de texto de documentos por consulta


# ---------- Lectura de documentos ----------

def leer_documento(nombre, datos):
    """Devuelve el texto de un PDF, Word, Excel, CSV o TXT."""
    ext = nombre.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        paginas = PdfReader(io.BytesIO(datos)).pages
        textos = [(i, (p.extract_text() or "").strip()) for i, p in enumerate(paginas, 1)]
        return "\n\n".join(f"[Página {i}]\n{t}" for i, t in textos if t)
    if ext == "docx":
        partes = []
        for bloque in Document(io.BytesIO(datos)).iter_inner_content():
            if hasattr(bloque, "rows"):
                partes += [" | ".join(c.text.strip() for c in f.cells) for f in bloque.rows]
            elif bloque.text.strip():
                partes.append(bloque.text)
        return "\n".join(partes)
    if ext == "xlsx":
        libro = load_workbook(io.BytesIO(datos), data_only=True, read_only=True)
        partes = []
        for hoja in libro.worksheets:
            filas = [
                " | ".join("" if v is None else str(v) for v in fila)
                for fila in hoja.iter_rows(values_only=True)
                if any(v is not None for v in fila)
            ]
            if filas:
                partes.append(f"[Hoja {hoja.title}]\n" + "\n".join(filas))
        return "\n\n".join(partes)
    try:
        return datos.decode("utf-8-sig")
    except UnicodeDecodeError:
        return datos.decode("latin-1")


def unir_documentos(documentos):
    """Une los textos. Devuelve (texto, True si hubo que recortar)."""
    texto = "\n\n".join(
        f"=== DOCUMENTO: {nombre} ===\n{contenido}" for nombre, contenido in documentos.items()
    )
    return texto[:MAX_CARACTERES], len(texto) > MAX_CARACTERES


# ---------- Gemini ----------

def responder(clave, modelo, instrucciones, mensajes, documentos="", buscar=False, fuentes=None):
    """Entrega la respuesta por partes. Las páginas consultadas quedan en `fuentes`."""
    contenidos = []
    if documentos:
        contenidos += [
            types.Content(role="user", parts=[types.Part(
                text="Documentos de consulta para esta conversación:\n\n" + documentos)]),
            types.Content(role="model", parts=[types.Part(text="Recibidos.")]),
        ]
    contenidos += [
        types.Content(
            role="user" if m["rol"] == "user" else "model",
            parts=[types.Part(text=m["texto"])],
        )
        for m in mensajes
    ]
    config = types.GenerateContentConfig(
        system_instruction=instrucciones,
        tools=[types.Tool(google_search=types.GoogleSearch())] if buscar else None,
    )
    cliente = genai.Client(api_key=clave)
    for parte in cliente.models.generate_content_stream(
        model=modelo, contents=contenidos, config=config
    ):
        if parte.text:
            yield parte.text
        for candidato in parte.candidates or []:
            meta = candidato.grounding_metadata
            for g in (meta.grounding_chunks or []) if meta else []:
                if fuentes is not None and g.web and g.web.uri:
                    fuentes[g.web.uri] = g.web.title or g.web.uri


def explicar_error(error):
    """Convierte un error técnico en una indicación comprensible."""
    codigo = getattr(error, "code", None) if isinstance(error, errors.APIError) else None
    if codigo == 429:
        return "Se alcanzó el límite de uso de Gemini. Espera un minuto; si sigue, se agotó el cupo del día."
    if codigo in (401, 403) or "api key" in str(error).lower():
        return "Gemini rechazó la clave. Revisa GEMINI_API_KEY en los Secrets de Streamlit."
    if codigo == 404:
        return "Ese modelo de Gemini no existe o ya no está disponible. Cambia MODELO en los Secrets."
    if codigo and codigo >= 500:
        return "Gemini está saturado en este momento. Intenta de nuevo en unos segundos."
    return f"No se pudo obtener la respuesta ({type(error).__name__}). Intenta de nuevo."


# ---------- Word ----------

def _con_negritas(parrafo, texto):
    for i, trozo in enumerate(re.split(r"\*\*(.+?)\*\*", texto)):
        if trozo:
            parrafo.add_run(trozo).bold = i % 2 == 1


def crear_word(texto):
    """Convierte la respuesta (Markdown sencillo) en un archivo Word."""
    doc = Document()
    lineas = texto.splitlines()
    i = 0
    while i < len(lineas):
        linea = lineas[i].strip()
        if linea.startswith("|"):
            filas = []
            while i < len(lineas) and lineas[i].strip().startswith("|"):
                celdas = [c.strip() for c in lineas[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-+:?", c) for c in celdas):
                    filas.append(celdas)
                i += 1
            if filas:
                tabla = doc.add_table(rows=0, cols=max(map(len, filas)))
                tabla.style = "Table Grid"
                for n, fila in enumerate(filas):
                    destino = tabla.add_row().cells
                    for celda, valor in zip(destino, fila):
                        valor = re.sub(r"<br\s*/?>", "\n", valor)
                        if n == 0:
                            valor = f"**{valor.replace('**', '')}**"
                        _con_negritas(celda.paragraphs[0], valor)
                doc.add_paragraph()
            continue
        i += 1
        if not linea or re.fullmatch(r"[-*_]{3,}", linea):
            continue
        if m := re.match(r"(#{1,6})\s+(.*)", linea):
            doc.add_heading(m[2].replace("**", ""), level=min(len(m[1]), 4))
        elif m := re.match(r"[-*•]\s+(.*)", linea):
            _con_negritas(doc.add_paragraph(style="List Bullet"), m[1])
        else:  # las listas numeradas conservan su número original
            _con_negritas(doc.add_paragraph(), linea)
    salida = io.BytesIO()
    doc.save(salida)
    return salida.getvalue()
