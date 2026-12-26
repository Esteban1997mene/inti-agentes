"""Libros de Excel con fórmulas vivas: cotización, nómina y evaluación financiera."""

import io
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L

VERDE, CLARO, ENTRADA = "1F448B", "EEF3FB", "FFF6DC"
PESOS, PORC = '"$"#,##0;[Red]-"$"#,##0', "0.0%"
LINEA = Border(*[Side(style="thin", color="D5E0DB")] * 4)

# Valores legales por año. Verificados el 24 de diciembre de 2026 (Decretos 1985 y 1986 de 2026).
LEGALES = {2027: {"smmlv": 1_927_746, "transporte": 294_254}, 2026: {"smmlv": 1_750_905, "transporte": 249_095}}
RIESGOS = {"I": .00522, "II": .01044, "III": .02436, "IV": .04350, "V": .06960}


def _hoja(libro, nombre, anchos, primera=False):
    h = libro.active if primera else libro.create_sheet()
    h.title = nombre
    h.sheet_view.showGridLines = False
    for i, a in enumerate(anchos, 1):
        h.column_dimensions[L(i)].width = a
    h.page_setup.orientation = "landscape"
    h.page_setup.fitToWidth, h.page_setup.fitToHeight = 1, 0
    h.sheet_properties.pageSetUpPr.fitToPage = True
    return h


def _titulo(h, texto, detalle=""):
    h["A1"] = texto
    h["A1"].font = Font(size=16, bold=True, color=VERDE)
    h["A2"] = detalle
    h["A2"].font = Font(size=10, color="5B6B8C")


def _encabezado(h, fila, textos):
    for i, t in enumerate(textos, 1):
        c = h.cell(fila, i, t)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor=VERDE)
        c.alignment, c.border = Alignment(horizontal="center", vertical="center", wrap_text=True), LINEA
    h.row_dimensions[fila].height = 34


def _celda(h, ref, valor, formato=None, entrada=False, negrita=False):
    c = h[ref]
    c.value, c.border = valor, LINEA
    if formato:
        c.number_format = formato
    if entrada:
        c.fill = PatternFill("solid", fgColor=ENTRADA)
    if negrita:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor=CLARO)
    if isinstance(valor, str) and not valor.startswith("="):
        c.alignment = Alignment(wrap_text=True, vertical="center")
    return c


def _bytes(libro):
    b = io.BytesIO()
    libro.save(b)
    return b.getvalue()


def _limpio(texto):
    """Evita que un texto escrito por el usuario se interprete como fórmula."""
    texto = str(texto or "")
    return "'" + texto if texto[:1] in "=+-@" else texto


# ---------- Cotización ----------

def cotizacion(datos, items):
    """items: [{descripcion, unidad, cantidad, valor}]. Los importes se calculan en Excel."""
    libro = Workbook()
    h = _hoja(libro, "Cotización", [7, 58, 11, 12, 18, 20], True)
    _titulo(h, f"Cotización {_limpio(datos['numero'])}", "INTILED S.A.S. BIC · Pasto, Nariño")
    for i, (a, b) in enumerate((("Cliente", datos["cliente"]), ("Proyecto", datos["proyecto"]),
                                ("Fecha", date.today()), ("Validez de la oferta (días)", datos["validez"]),
                                ("Forma de pago", datos["pago"]), ("Plazo de entrega", datos["plazo"]))):
        h.cell(4 + i, 1, a).font = Font(bold=True)
        c = h.cell(4 + i, 3, _limpio(b) if isinstance(b, str) else b)
        c.alignment = Alignment(horizontal="left")
        if a == "Fecha":
            c.number_format = "yyyy-mm-dd"
    _encabezado(h, 11, ["Ítem", "Descripción", "Unidad", "Cantidad", "Valor unitario", "Valor total"])
    f = 12
    for n, it in enumerate(items, 1):
        _celda(h, f"A{f}", n)
        _celda(h, f"B{f}", _limpio(it["descripcion"]))
        _celda(h, f"C{f}", _limpio(it["unidad"]))
        _celda(h, f"D{f}", it["cantidad"], "#,##0.00", True)
        _celda(h, f"E{f}", it["valor"], PESOS, True)
        _celda(h, f"F{f}", f"=ROUND(D{f}*E{f},0)", PESOS)
        f += 1
    fin = f - 1
    f += 1
    filas = [("Costo directo", None, f"=SUM(F12:F{fin})")]
    directo = f
    if datos["aiu"]:
        filas += [("Administración", datos["a"] / 100, f"=ROUND(F{directo}*E{{f}},0)"),
                  ("Imprevistos", datos["i"] / 100, f"=ROUND(F{directo}*E{{f}},0)"),
                  ("Utilidad", datos["u"] / 100, f"=ROUND(F{directo}*E{{f}},0)")]
    base = {"Sobre toda la venta": f"SUM(F{directo}:F{directo + len(filas) - 1})",
            "Solo sobre la utilidad": f"F{directo + 3}", "Sin IVA": "0"}[datos["iva_modo"]]
    filas.append(("IVA", datos["iva"] / 100 if datos["iva_modo"] != "Sin IVA" else 0, f"=ROUND({base}*E{{f}},0)"))
    for nombre, porcentaje, formula in filas:
        _celda(h, f"D{f}", nombre)
        _celda(h, f"E{f}", porcentaje, PORC, porcentaje is not None)
        _celda(h, f"F{f}", formula.replace("{f}", str(f)), PESOS)
        f += 1
    _celda(h, f"D{f}", "TOTAL", negrita=True)
    _celda(h, f"E{f}", None, negrita=True)
    _celda(h, f"F{f}", f"=SUM(F{directo}:F{f - 1})", PESOS, negrita=True)
    f += 2
    for t in ("Condiciones", *[_limpio(x) for x in datos["condiciones"].splitlines() if x.strip()]):
        h.cell(f, 1, t).font = Font(bold=t == "Condiciones")
        f += 1
    h.freeze_panes = "A12"
    return _bytes(libro)


# ---------- Comparativo de compras ----------

def comparativo(items, resultados, iva):
    """Una hoja por equipo. resultados: listas ya evaluadas por compras.evaluar. El total se calcula en Excel."""
    libro = Workbook()
    for n, (item, ofertas) in enumerate(zip(items, resultados), 1):
        h = _hoja(libro, f"Equipo {n}", [6, 26, 46, 16, 18, 16, 10, 11, 20, 11, 34, 28, 18, 46], n == 1)
        _titulo(h, _limpio(item["equipo"]), f"Comparativo de proveedores · INTILED S.A.S. BIC · {date.today().isoformat()}")
        for fila, (a, v, f) in enumerate((("Cantidad", item["cantidad"], "#,##0"), ("Tarifa de IVA", iva / 100, PORC)), 4):
            h.cell(fila, 1, a).font = Font(bold=True)
            _celda(h, f"D{fila}", v, f, True)
        _encabezado(h, 7, ["Orden", "Proveedor", "Producto", "Valor unitario", "IVA", "Envío", "Días", "Garantía", "Costo total", "Puntaje",
                           "Estado", "Correo", "Teléfono", "Página"])
        for i, o in enumerate(ofertas):
            f = 8 + i
            pesos = (o["moneda"] or "COP") == "COP"
            valores = [i + 1, _limpio(o["proveedor"]), _limpio(o["producto"]), o["precio"], o["iva"], o["flete"], o["dias"], o["garantia"],
                       f'=IF(D{f}="","",D{f}*$D$4*IF(E{f}="Más IVA",1+$D$5,1)+F{f})' if pesos else "", o["puntaje"],
                       f"{o['estado']}. Existencias: {o['existencias']}", _limpio(o["correo"]), _limpio(o["whatsapp"] or o["telefono"]), _limpio(o["url"])]
            for col, v in zip("ABCDEFGHIJKLMN", valores):
                _celda(h, f"{col}{f}", v, PESOS if col in "DFI" and pesos else '#,##0.00' if col == "D" else None, col in "DEFGH")
        h.cell(9 + len(ofertas), 1, "Las celdas amarillas se pueden cambiar. El puntaje es el que calculó INTI y no cambia en Excel.").font = Font(italic=True, size=9)
        h.freeze_panes = "D8"
    return _bytes(libro)


# ---------- Nómina ----------

def nomina(anio, periodo, empleados, exonerada, tope_exoneracion, dominical):
    """empleados: [{nombre, documento, cargo, salario, dias, riesgo, hed, hen, rn, dom, bonos, retencion, otras}]."""
    libro = Workbook()
    h = _hoja(libro, "Nómina", [5, 28, 16, 20, 15, 8] + [14] * 22, True)
    p = _hoja(libro, "Parámetros", [58, 18, 60])
    _titulo(p, "Parámetros de la nómina", "Cambia aquí los valores amarillos y todo el libro se recalcula.")
    _encabezado(p, 4, ["Concepto", "Valor", "Soporte"])
    legal = LEGALES[anio]
    parametros = [
        ("Salario mínimo mensual", legal["smmlv"], PESOS, "Decreto 1985 de 2026" if anio == 2027 else "Valor vigente en 2026"),
        ("Auxilio de transporte", legal["transporte"], PESOS, "Decreto 1986 de 2026" if anio == 2027 else "Valor vigente en 2026"),
        ("Horas ordinarias al mes", 210, "0", "Jornada de 42 horas semanales (Ley 2101 de 2021)"),
        ("Hora extra diurna", 1.25, "0.00", "Artículo 168 del Código Sustantivo del Trabajo"),
        ("Hora extra nocturna", 1.75, "0.00", "Artículo 168 del Código Sustantivo del Trabajo"),
        ("Recargo nocturno", .35, "0.00", "Desde las 7:00 p. m. (Ley 2466 de 2025)"),
        ("Hora dominical o festiva trabajada", 1 + dominical / 100, "0.00", "90 % hasta junio de 2027 y 100 % desde julio de 2027 (Ley 2466 de 2025)"),
        ("Salud, trabajador", .04, PORC, "Revisar: la reforma tributaria de diciembre de 2026 cambiaría esta tarifa por tramos"),
        ("Pensión, trabajador", .04, PORC, "Ley 100 de 1993"),
        ("Salud, empresa", .085, PORC, "No se paga si aplica la exoneración"),
        ("Pensión, empresa", .12, PORC, "Ley 100 de 1993"),
        ("Caja de compensación", .04, PORC, "Ley 21 de 1982"),
        ("ICBF", .03, PORC, "No se paga si aplica la exoneración"),
        ("SENA", .02, PORC, "No se paga si aplica la exoneración"),
        ("¿Empresa exonerada? (1 = sí, 0 = no)", int(exonerada), "0", "Artículo 114-1 del Estatuto Tributario"),
        ("Tope de la exoneración, en salarios mínimos", tope_exoneracion, "0", "Hoy 10. Una reforma pendiente de sanción lo bajaría a 3: confirmar con contabilidad"),
        ("Cesantías", 1 / 12, "0.00%", "Artículo 249 del Código Sustantivo del Trabajo"),
        ("Intereses a las cesantías (sobre la provisión)", .12, PORC, "Ley 52 de 1975"),
        ("Prima de servicios", 1 / 12, "0.00%", "Artículo 306 del Código Sustantivo del Trabajo"),
        ("Vacaciones", 1 / 24, "0.00%", "Artículo 186 del Código Sustantivo del Trabajo"),
    ]
    nombres = ["SM", "AT", "HM", "HED", "HEN", "RN", "DOM", "ST", "PT", "SE", "PE", "CC", "IC", "SN", "EX", "TX",
               "CE", "IN", "PR", "VA"]
    P = {}
    for i, ((a, v, fmt, s), clave) in enumerate(zip(parametros, nombres), 5):
        _celda(p, f"A{i}", a)
        _celda(p, f"B{i}", v, fmt, True)
        _celda(p, f"C{i}", s)
        P[clave] = f"Parámetros!$B${i}"

    _titulo(h, f"Nómina {_limpio(periodo)}", "INTILED S.A.S. BIC · Borrador para revisión de contabilidad")
    _encabezado(h, 4, [
        "N.º", "Empleado", "Documento", "Cargo", "Salario mensual", "Días", "Horas extra diurnas", "Horas extra nocturnas",
        "Horas con recargo nocturno", "Horas dominicales", "Bonos salariales", "Salario devengado", "Extras y recargos",
        "Auxilio de transporte", "Total devengado", "Base de aportes (IBC)", "Salud", "Pensión", "Fondo de solidaridad",
        "Retención y otras", "Neto a pagar", "Salud y parafiscales empresa", "Pensión empresa", "ARL", "Caja",
        "Prestaciones sociales", "Vacaciones", "Costo total empresa"])
    f = 5
    for n, e in enumerate(empleados, 1):
        for col, v, fmt in (("A", n, None), ("B", _limpio(e["nombre"]), None), ("C", _limpio(e["documento"]), None),
                            ("D", _limpio(e["cargo"]), None), ("E", e["salario"], PESOS), ("F", e["dias"], "0"),
                            ("G", e["hed"], "0.0"), ("H", e["hen"], "0.0"), ("I", e["rn"], "0.0"), ("J", e["dom"], "0.0"),
                            ("K", e["bonos"], PESOS), ("T", e["retencion"], PESOS)):
            _celda(h, f"{col}{f}", v, fmt, col not in "ABCD")
        ibc_mes = f"(E{f}+M{f}+K{f})"
        exonera = f"AND({P['EX']}=1,{ibc_mes}<{P['TX']}*{P['SM']})"
        formulas = {
            "L": f"=ROUND(E{f}/30*F{f},0)",
            "M": f"=ROUND(E{f}/{P['HM']}*(G{f}*{P['HED']}+H{f}*{P['HEN']}+I{f}*{P['RN']}+J{f}*{P['DOM']}),0)",
            "N": f"=IF({ibc_mes}<=2*{P['SM']},ROUND({P['AT']}/30*F{f},0),0)",
            "O": f"=L{f}+M{f}+K{f}+N{f}",
            "P": f"=IF(F{f}=0,0,MIN(MAX(L{f}+M{f}+K{f},ROUND({P['SM']}/30*F{f},0)),25*{P['SM']}))",
            "Q": f"=ROUND(P{f}*{P['ST']},0)",
            "R": f"=ROUND(P{f}*{P['PT']},0)",
            "S": f"=ROUND(P{f}*IF(P{f}<4*{P['SM']},0,IF(P{f}<16*{P['SM']},0.01,IF(P{f}<17*{P['SM']},0.012,"
                 f"IF(P{f}<18*{P['SM']},0.014,IF(P{f}<19*{P['SM']},0.016,IF(P{f}<=20*{P['SM']},0.018,0.02)))))),0)",
            "U": f"=O{f}-Q{f}-R{f}-S{f}-T{f}",
            "V": f"=IF({exonera},0,ROUND(P{f}*({P['SE']}+{P['IC']}+{P['SN']}),0))",
            "W": f"=ROUND(P{f}*{P['PE']},0)",
            "X": f"=ROUND(P{f}*{RIESGOS[e['riesgo']]},0)",
            "Y": f"=ROUND((L{f}+M{f}+K{f})*{P['CC']},0)",
            "Z": f"=ROUND(O{f}*({P['CE']}*(1+{P['IN']})+{P['PR']}),0)",
            "AA": f"=ROUND(L{f}*{P['VA']},0)",
            "AB": f"=O{f}+SUM(V{f}:AA{f})",
        }
        for col, formula in formulas.items():
            _celda(h, f"{col}{f}", formula, PESOS)
        f += 1
    _celda(h, f"B{f}", "TOTAL", negrita=True)
    for i in range(11, 29):
        _celda(h, f"{L(i)}{f}", f"=SUM({L(i)}5:{L(i)}{f - 1})", PESOS, negrita=True)
    h.cell(f + 2, 2, "No aplica a salario integral. La retención en la fuente se escribe a mano, porque depende de las "
                     "deducciones de cada persona. Los aportes definitivos los liquida la PILA.")
    h.freeze_panes = "C5"
    return _bytes(libro)


# ---------- Evaluación financiera ----------

def evaluacion(d):
    """Flujo de caja, VPN, TIR, recuperación y costo nivelado en tres escenarios."""
    libro = Workbook()
    r = _hoja(libro, "Resumen", [44, 20, 20, 20], True)
    s = _hoja(libro, "Supuestos", [50, 18, 18, 18, 46])
    _titulo(s, "Supuestos", "Cambia los valores amarillos y todo el libro se recalcula.")
    _encabezado(s, 4, ["Variable", "Pesimista", "Base", "Optimista", "Comentario"])
    filas = [
        ("Inversión inicial", [d["inversion"] * 1.1, d["inversion"], d["inversion"] * .95], PESOS, "Incluye equipos, obra, trámites e IVA no recuperable"),
        ("Energía del primer año (kWh)", [d["energia"] * .9, d["energia"], d["energia"] * 1.05], "#,##0", "Tomar del diseño solar × 12"),
        ("Tarifa de energía ($/kWh)", [d["tarifa"]] * 3, PESOS, "Última factura"),
        ("Aumento anual de la tarifa", [max(d["alza"] - 2, 0) / 100, d["alza"] / 100, (d["alza"] + 1) / 100], PORC, "Supuesto"),
        ("Pérdida anual de producción", [.007, .005, .004], "0.00%", "Confirmar con la garantía del módulo"),
        ("Operación y mantenimiento, primer año", [d["om"] * 1.1, d["om"], d["om"]], PESOS, ""),
        ("Aumento anual de operación", [d["inflacion"] / 100] * 3, PORC, "Inflación esperada"),
        ("Reposición de inversores", [d["reposicion"]] * 3, PESOS, ""),
        ("Año de la reposición", [10, 12, 13], "0", "Supuesto"),
        ("Beneficio tributario total", [0, d["beneficio"], d["beneficio"]], PESOS, "Requiere certificado UPME y renta suficiente. Confirmar con contabilidad"),
        ("Años para usar el beneficio", [5, 5, 3], "0", "Supuesto"),
        ("Tasa de descuento", [(d["tasa"] + 2) / 100, d["tasa"] / 100, d["tasa"] / 100], PORC, "Rentabilidad mínima esperada"),
    ]
    for i, (a, valores, fmt, nota) in enumerate(filas, 5):
        _celda(s, f"A{i}", a)
        for col, v in zip("BCD", valores):
            _celda(s, f"{col}{i}", v, fmt, True)
        _celda(s, f"E{i}", nota)
    n = int(d["anios"])
    for nombre, c in (("Pesimista", "B"), ("Base", "C"), ("Optimista", "D")):
        h = _hoja(libro, nombre, [8, 16, 16, 18, 18, 18, 18, 18, 20])
        S = {k: f"Supuestos!${c}${i}" for i, k in enumerate(("inv", "ene", "tar", "alza", "deg", "om", "inf", "rep", "arep",
                                                             "ben", "aben", "tasa"), 5)}
        _titulo(h, f"Flujo de caja, escenario {nombre.lower()}", "Pesos corrientes, sin financiación")
        _encabezado(h, 4, ["Año", "Energía (kWh)", "Tarifa ($/kWh)", "Ahorro", "Operación", "Reposición", "Beneficio tributario",
                           "Flujo neto", "Flujo acumulado"])
        _celda(h, "A5", 0)
        for col in "BCDEFG":
            _celda(h, f"{col}5", None)
        _celda(h, "H5", f"=-{S['inv']}", PESOS)
        _celda(h, "I5", "=H5", PESOS)
        for a in range(1, n + 1):
            f = 5 + a
            _celda(h, f"A{f}", a)
            _celda(h, f"B{f}", f"={S['ene']}*(1-{S['deg']})^(A{f}-1)", "#,##0")
            _celda(h, f"C{f}", f"={S['tar']}*(1+{S['alza']})^(A{f}-1)", PESOS)
            _celda(h, f"D{f}", f"=B{f}*C{f}", PESOS)
            _celda(h, f"E{f}", f"=-{S['om']}*(1+{S['inf']})^(A{f}-1)", PESOS)
            _celda(h, f"F{f}", f"=IF(A{f}={S['arep']},-{S['rep']},0)", PESOS)
            _celda(h, f"G{f}", f"=IF(A{f}<={S['aben']},{S['ben']}/{S['aben']},0)", PESOS)
            _celda(h, f"H{f}", f"=SUM(D{f}:G{f})", PESOS)
            _celda(h, f"I{f}", f"=I{f - 1}+H{f}", PESOS)
        h.freeze_panes = "B5"
    fin = 5 + n
    _titulo(r, f"Evaluación financiera: {_limpio(d['proyecto'])}", f"INTILED S.A.S. BIC · {date.today().isoformat()} · Horizonte de {n} años")
    _encabezado(r, 4, ["Indicador", "Pesimista", "Base", "Optimista"])
    indicadores = [
        ("Inversión inicial", "=Supuestos!{c}5", PESOS),
        ("Ahorro del primer año", "={h}!D6", PESOS),
        ("Valor presente neto (VPN)", f"={{h}}!H5+NPV(Supuestos!{{c}}16,{{h}}!H6:H{fin})", PESOS),
        ("Tasa interna de retorno (TIR)", f'=IFERROR(IRR({{h}}!H5:H{fin},0.15),"No recupera")', PORC),
        ("Recuperación de la inversión (años)",
         f'=IF(MAX({{h}}!I6:I{fin})<0,"No recupera",SUMPRODUCT(--({{h}}!I5:I{fin}<0))-1'
         f'-INDEX({{h}}!I5:I{fin},SUMPRODUCT(--({{h}}!I5:I{fin}<0)))/INDEX({{h}}!H5:H{fin},SUMPRODUCT(--({{h}}!I5:I{fin}<0))+1))', "0.0"),
        ("Relación beneficio/costo", f"=NPV(Supuestos!{{c}}16,{{h}}!H6:H{fin})/Supuestos!{{c}}5", "0.00"),
        ("Costo nivelado de la energía ($/kWh)",
         f"=(Supuestos!{{c}}5-NPV(Supuestos!{{c}}16,{{h}}!E6:E{fin})-NPV(Supuestos!{{c}}16,{{h}}!F6:F{fin}))/NPV(Supuestos!{{c}}16,{{h}}!B6:B{fin})", PESOS),
    ]
    for i, (a, formula, fmt) in enumerate(indicadores, 5):
        _celda(r, f"A{i}", a, negrita=True)
        for col, hoja in zip("BCD", ("Pesimista", "Base", "Optimista")):
            _celda(r, f"{col}{i}", formula.format(c=col, h=hoja), fmt)
    for i, t in enumerate(("Lectura: conviene si el VPN es positivo y la TIR supera la tasa de descuento.",
                           "El ahorro supone que toda la energía se aprovecha a la tarifa plena. Los excedentes entregados a la red "
                           "pueden valer menos: ajusta la tarifa si exportas mucha energía.",
                           "Los supuestos y el beneficio tributario deben validarse con contabilidad."), 13):
        r.cell(i, 1, t).font = Font(size=10, color="5B6B8C")
    return _bytes(libro)
