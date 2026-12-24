"""Lectura de documentos y creación de archivos Word."""

import io
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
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

VERDE = RGBColor(0x0E, 0x6B, 0x5C)


def _con_negritas(parrafo, texto, color=None):
    for i, trozo in enumerate(re.split(r"\*\*(.+?)\*\*", texto)):
        if trozo:
            corrida = parrafo.add_run(trozo.replace("\u2028", "\n"))
            corrida.bold = i % 2 == 1
            if color:
                corrida.font.color.rgb = color


def _campo(parrafo, codigo):
    """Inserta un campo de Word, por ejemplo el número de página."""
    for tipo, texto in (("begin", None), (None, codigo), ("end", None)):
        corrida = parrafo.add_run()
        corrida.font.size = Pt(9)
        if tipo:
            nodo = OxmlElement("w:fldChar")
            nodo.set(qn("w:fldCharType"), tipo)
        else:
            nodo = OxmlElement("w:instrText")
            nodo.set(qn("xml:space"), "preserve")
            nodo.text = texto
        corrida._r.append(nodo)


def _sombrear(celda, color):
    nodo = OxmlElement("w:shd")
    nodo.set(qn("w:val"), "clear")
    nodo.set(qn("w:fill"), color)
    celda._tc.get_or_add_tcPr().append(nodo)


def sin_html(texto, salto=" · "):
    """Las IA escriben <br> para saltar de línea en las tablas. En la pantalla no funciona: se cambia por `salto`."""
    if not re.search(r"<\s*/?\s*br", texto, re.I):
        return texto
    lineas = []
    for linea in texto.split("\n"):
        if linea.lstrip().startswith("|"):
            linea = re.sub(r"(\|\s*)(?:<\s*/?\s*br\s*/?\s*>\s*)+", r"\1", linea, flags=re.I)
            linea = re.sub(r"(?:\s*<\s*/?\s*br\s*/?\s*>)+(\s*\|)", r"\1", linea, flags=re.I)
            linea = re.sub(r"(?:\s*<\s*/?\s*br\s*/?\s*>)+\s*(?:[•–-]\s+)?", salto, linea, flags=re.I)
            linea = re.sub(r"(\|\s*)•\s*", r"\1", linea)
        else:
            linea = re.sub(r"\s*<\s*/?\s*br\s*/?\s*>\s*", "  \n", linea, flags=re.I)
        lineas.append(linea)
    return "\n".join(lineas)


def crear_word(texto, portada=None):
    """Convierte Markdown sencillo en Word. portada: {"titulo", "subtitulo", "datos": [(a, b)]}."""
    doc = Document()
    hoja = doc.sections[0]
    hoja.page_width, hoja.page_height = Cm(21.59), Cm(27.94)
    hoja.left_margin = hoja.right_margin = hoja.top_margin = hoja.bottom_margin = Cm(2.5)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    for nivel, tamano in ((1, 16), (2, 13), (3, 11.5), (4, 11)):
        estilo = doc.styles[f"Heading {nivel}"]
        estilo.font.name, estilo.font.size, estilo.font.color.rgb = "Calibri", Pt(tamano), VERDE
        estilo.element.rPr.rFonts.set(qn("w:asciiTheme"), "")
        del estilo.element.rPr.rFonts.attrib[qn("w:asciiTheme")]
    pie = hoja.footer.paragraphs[0]
    pie.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pie.add_run("INTILED S.A.S. BIC  ·  Página ").font.size = Pt(9)
    _campo(pie, "PAGE")
    pie.add_run(" de ").font.size = Pt(9)
    _campo(pie, "NUMPAGES")

    if portada:
        for _ in range(7):
            doc.add_paragraph()
        for t, tamano, color in ((portada["titulo"], 28, VERDE), (portada.get("subtitulo", ""), 15, None)):
            corrida = doc.add_paragraph().add_run(t)
            corrida.bold, corrida.font.size = tamano > 20, Pt(tamano)
            if color:
                corrida.font.color.rgb = color
        doc.add_paragraph()
        for a, b in portada.get("datos", []):
            _con_negritas(doc.add_paragraph(), f"**{a}:** {b}")
        doc.add_page_break()

    lineas = sin_html(texto, "\u2028").split("\n")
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
                        parrafo = celda.paragraphs[0]
                        parrafo.paragraph_format.space_after = Pt(2)
                        if n == 0:
                            valor = f"**{valor.replace('**', '')}**"
                        _con_negritas(parrafo, valor, RGBColor(255, 255, 255) if n == 0 else None)
                        for corrida in parrafo.runs:
                            corrida.font.size = Pt(9.5)
                    if n == 0:
                        for celda in destino:
                            _sombrear(celda, "0F3B34")
                        repetir = OxmlElement("w:tblHeader")
                        tabla.rows[0]._tr.get_or_add_trPr().append(repetir)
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
