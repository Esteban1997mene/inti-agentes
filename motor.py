"""Lectura de documentos y creación de archivos Word."""

import io
import re

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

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
