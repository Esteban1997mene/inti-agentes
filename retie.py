"""Diseño detallado según el RETIE: cálculos complementarios, planos E-01 a E-06 y matriz.

Fuente: Libro 3 de la Resolución 40284 del 23 de junio de 2026 (artículos 3.3.1.1, 3.12,
3.17.14, 3.17.21, 3.17.23, 3.18.2 y 3.18.3, y tablas 3.5.a, 3.5.b y 3.12.1.a) y NTC 2050.
Lo que exige datos de campo o del operador de red queda marcado como pendiente.
"""

import math
import textwrap

import ezdxf
from ezdxf.enums import TextEntityAlignment as Al

from solar import (CALIBRES, COBRE, K_COBRE, REDES, SECCION, T_DESPEJE, ErrorDiseno, _breaker, _dps, _n, _nuevo, _rect,
                   _rotulo, _seccionador, _texto, plano_planta)

# Área exterior del conductor THHN/THWN-2 y área interior de tubería EMT (NTC 2050, capítulo 9), en mm²
AREA_CABLE = dict(zip(COBRE, (8.58, 13.61, 23.61, 32.71, 53.16, 74.71, 119.7, 143.4, 172.8, 208.8, 256.1, 297.3, 338.2,
                              378.3, 456.3)))
AREA_FV = {"10 AWG": 38, "8 AWG": 50, "6 AWG": 64, "4 AWG": 90, "2 AWG": 125}
TUBERIA = [('3/4"', 343), ('1"', 556), ('1 1/4"', 968), ('1 1/2"', 1314), ('2"', 2165), ('2 1/2"', 3783), ('3"', 5701),
           ('3 1/2"', 7451), ('4"', 9521)]
MULTIPLES = {1: 1, 2: 1.16, 3: 1.29, 4: 1.36, 6: 1.52, 8: 1.68, 12: 1.80, 16: 1.92, 20: 2.0, 24: 2.16}
COLORES = {
    208: ("Amarillo, azul y rojo", "Blanco", "Tabla 3.5.a, 208/120 V"),
    240: ("Negro y color de la otra fase", "Blanco", "Tabla 3.5.a, 240/120 V"),
    220: ("Amarillo, azul y rojo", "Blanco", "Criterio 208/120 V; confirmar con el OR"),
    440: ("Café, naranja y amarillo", "Blanco o gris", "Tabla 3.5.a, 480-440 V"),
    480: ("Café, naranja y amarillo", "Blanco o gris", "Tabla 3.5.a, 480/277 V"),
}
CONTACTO = [("Mayor a 2 s", 50), ("1 s", 55), ("500 ms", 80), ("400 ms", 130), ("200 ms", 270), ("100 ms", 320), ("50 ms", 345)]


def _red(d):
    return d["red"][0].lower() + d["red"][1:]


def _tuberia(area):
    for nombre, interior in TUBERIA:
        if area <= .4 * interior:
            return nombre, 100 * area / interior
    raise ErrorDiseno("Los conductores no caben en una sola tubería de 4 pulgadas. Usa bandeja o divide el circuito.")


def ampliar(d, r):
    """Cálculos que completan el diseño. Devuelve un diccionario."""
    red, x = REDES[d["red"]], {}
    fases = 3 if red["fases"] == 3 else 2
    # Tubería: hasta tres cadenas por tubo en DC; fases, neutro y tierra en AC
    x["cadenas_tubo"] = min(r["paralelo_mppt"], 3)
    x["tubo_dc"] = _tuberia(2 * x["cadenas_tubo"] * AREA_FV.get(r["dc"]["calibre"], 160) + AREA_CABLE["10 AWG"])
    for clave in ("ac_inv", "ac_gen"):
        c = r[clave]
        x["tubo_" + clave] = _tuberia((fases + 1) * AREA_CABLE[c["calibre"]] + AREA_CABLE[c["tierra"]])

    # Puesta a tierra: varillas de 2,40 m x 5/8" en línea, separadas al menos una longitud
    largo, diametro, rho = 2.4, .0159, d["resistividad"]
    x["r1"] = rho / (2 * math.pi * largo) * (math.log(8 * largo / diametro) - 1)
    x["varillas"], x["r_tierra"] = next(((n, x["r1"] * f / n) for n, f in MULTIPLES.items() if x["r1"] * f / n <= 10),
                                        (24, x["r1"] * MULTIPLES[24] / 24))
    acometida = CALIBRES.index(d["cal_acometida"])
    x["cond_electrodo"] = next(c for limite, c in (("2 AWG", "8 AWG"), ("1/0 AWG", "6 AWG"), ("3/0 AWG", "4 AWG"),
                                                   ("350 kcmil", "2 AWG"), ("500 kcmil", "1/0 AWG"))
                               if acometida <= CALIBRES.index(limite))

    # Rayos: frecuencia de impactos (IEC 62305-2) y longitud crítica para DPS en DC (IEC 60364-7-712)
    a, b, h = d["techo_largo"], d["techo_ancho"], d["altura"]
    x["area_rayo"] = a * b + 6 * h * (a + b) + math.pi * (3 * h) ** 2
    x["nd"] = d["ng"] * x["area_rayo"] * 1e-6
    x["l_critica"] = 200 / d["ng"]

    # Pérdidas y conductor siguiente (el perfil solar equivale a cerca de 0,75 de las horas pico)
    horas = 365 * d["hsp"] * .75
    def perdida(calibre, corriente, longitud, hilos, circuitos):
        return corriente ** 2 * COBRE[calibre][2] * longitud / 1000 * hilos * circuitos * horas / 1000
    x["perdidas"] = []
    for nombre, c, corriente, longitud, hilos, circuitos in (
            ("Cadenas DC", r["dc"], d["mod_imp"], d["long_dc"], 2, r["cadenas"]),
            ("Salidas de inversor", r["ac_inv"], r["ac_inv"]["corriente"], d["long_ac_inv"], fases, r["inversores"]),
            ("Acometida FV", r["ac_gen"], r["ac_gen"]["corriente"], d["long_ac"], fases, 1)):
        actual = perdida(c["calibre"], corriente, longitud, hilos, circuitos)
        i = CALIBRES.index(c["calibre"])
        mayor = CALIBRES[min(i + 1, len(CALIBRES) - 1)]
        x["perdidas"].append((nombre, c["calibre"], actual, mayor, actual - perdida(mayor, corriente, longitud, hilos, circuitos)))
    x["perdida_total"] = sum(p[2] for p in x["perdidas"])
    x["perdida_pct"] = 100 * x["perdida_total"] / (r["kwh_mes"] * 12)
    x["caida_ac"] = r["ac_inv"]["caida"] + r["ac_gen"]["caida"]
    x["seccion_min"] = r["icc"]["total"] * 1000 * math.sqrt(T_DESPEJE) / K_COBRE

    # Conexión al tablero general: regla del 120 % del barraje (NTC 2050, 705.12)
    x["barraje_uso"] = d["principal"] + r["ac_gen"]["diseno"]
    x["barraje_max"] = 1.2 * d["barraje"]
    x["barraje_ok"] = x["barraje_uso"] <= x["barraje_max"] + 1e-9
    # Energía de arco a 45 cm con la ecuación de Lee y despeje de 0,1 s. Es conservadora.
    x["arco"] = 2.142e6 * red["tension"] / 1000 * r["icc"]["total"] * .1 / 455 ** 2 / 4.184
    x["selectividad"] = r["ac_gen"]["proteccion"] / r["ac_inv"]["proteccion"]
    x["carga"] = r["peso"] / r["area"]
    x["i_dc_max"] = r["paralelo_mppt"] * 1.25 * d["mod_isc"]
    x["aislamiento_dc"] = 600 if r["voc_cadena"] <= 600 else 1000 if r["voc_cadena"] <= 1000 else 1500
    x["frente"] = .9 if red["tension"] <= 240 else 1.07

    avisos = []
    if not x["barraje_ok"]:
        avisos.append(f"El tablero general no cumple la regla del 120 %: {x['barraje_uso']:.0f} A frente a {x['barraje_max']:.0f} A. "
                      "Cambia el barraje, reduce el totalizador o conéctate antes de él.")
    if x["r_tierra"] > 10:
        avisos.append(f"Con {x['varillas']} varillas la resistencia queda en {x['r_tierra']:.0f} ohmios. Estudia una malla o mejorar el suelo.")
    if r["inversores"] > 1 and x["selectividad"] < 1.6:
        avisos.append("El interruptor general y el de cada inversor son muy parecidos: puede no haber selectividad.")
    if r["kw_ac"] > d["trafo_kva"]:
        avisos.append("La potencia solar supera la del transformador. Consulta la capacidad con el operador de red.")
    x["avisos"] = avisos
    return x


def matriz(d, r, x):
    """Los 24 literales del artículo 3.3.1.1: (literal, requisito, estado, cómo se atiende)."""
    return [
        ("a", "Riesgos de origen eléctrico", "Incluido", "Matriz de riesgos en la memoria. La valida el diseñador."),
        ("b", "Riesgo por rayos y protección", "Preliminar", f"{_n(x['nd'], 4)} impactos/año estimados. Falta IEC 62305-2 e IEC TR 63227."),
        ("c", "Cargas, factor de potencia y armónicos", "Preliminar", "Circuitos FV en E-04. Faltan el cuadro de cargas del predio y la medición."),
        ("d", "Coordinación de aislamiento", "Incluido", f"Equipos DC de {x['aislamiento_dc']} V o más y AC de 600 V. DPS tipo 2."),
        ("e", "Cortocircuito, arco y falla a tierra", "Preliminar", f"{_n(r['icc']['total'], 1)} kA. Confirmar con el dato del operador de red."),
        ("f", "Nivel de tensión requerido", "Incluido", f"Baja tensión, {_red(d)}."),
        ("g", "Campos electromagnéticos", "No aplica", "Baja tensión y corrientes menores a 1.000 A. Confirmar entorno."),
        ("h", "Transformadores", "Pendiente", f"Transformador existente de {_n(d['trafo_kva'], 1)} kVA: verificar cargabilidad y armónicos."),
        ("i", "Sistema de puesta a tierra", "Preliminar", f"{x['varillas']} varilla(s), {_n(x['r_tierra'], 1)} ohm calculados. Medir resistividad."),
        ("j", "Cálculo económico de conductores", "Incluido", f"Pérdidas de {_n(x['perdida_total'])} kWh/año y calibre siguiente comparado."),
        ("k", "Especificación de conductores", "Incluido", f"Verificados por ampacidad, caída y cortocircuito ({_n(x['seccion_min'], 1)} mm² mínimo en AC)."),
        ("l", "Cálculo mecánico de estructuras", "Pendiente", f"Módulos: {_n(x['carga'], 1)} kg/m² sin estructura. Lo calcula un ingeniero civil."),
        ("m", "Coordinación de protecciones", "Preliminar", f"Relación general/inversor: {_n(x['selectividad'], 1)}. Faltan las curvas del fabricante."),
        ("n", "Canalizaciones y encerramientos", "Incluido", "Tubería metálica con ocupación máxima del 40 %. Ver E-04."),
        ("o", "Pérdidas de energía", "Incluido", f"{_n(x['perdida_pct'], 2)} % de la producción anual."),
        ("p", "Regulación de tensión", "Incluido", f"DC {_n(r['dc']['caida'], 2)} %. AC total {_n(x['caida_ac'], 2)} %, límite 3 %."),
        ("q", "Clasificación de áreas", "No aplica", "Sin atmósferas peligrosas declaradas. Confirmar en la visita."),
        ("r", "Diagramas unifilares", "Incluido", "Plano E-01."),
        ("s", "Planos para construcción", "Incluido", "Planos E-02 a E-05, sujetos a medidas en sitio."),
        ("t", "Especificaciones de equipos", "Incluido", "Tabla en la memoria y lista de materiales en E-04."),
        ("u", "Distancias de seguridad", "Preliminar", f"Espacio de trabajo de {_n(x['frente'], 2)} m en E-05. Verificar redes aéreas cercanas."),
        ("v", "Desviaciones técnicas", "No aplica", "No se propone ninguna desviación."),
        ("w", "Otros estudios", "Pendiente", "Sismorresistencia y viento de la estructura y de la cubierta."),
        ("x", "Selección de equipos de generación", "Incluido", f"{r['modulos']} módulos y {r['inversores']} inversor(es), con ventana MPPT verificada."),
    ]


RIESGOS = [
    ("Contacto directo", "Bornes o conectores DC energizados con sol", "Alto", "Encerramientos, trabajo sin tensión, EPP y rótulos", "Bajo"),
    ("Contacto indirecto", "Falla de aislamiento en marcos o estructura", "Alto", "Equipotencialidad, tierra y detección de falla a tierra", "Bajo"),
    ("Arco eléctrico", "Conectores flojos o abiertos bajo carga", "Alto", "Protección contra arco DC, MC4 iguales y torque registrado", "Medio"),
    ("Cortocircuito", "Daño de aislamiento o error de conexión", "Alto", "Interruptores con capacidad interruptiva y prueba de aislamiento", "Bajo"),
    ("Sobrecarga", "Conductores o conexiones mal dimensionados", "Medio", "Diseño al 125 % y termografía", "Bajo"),
    ("Rayos y sobretensiones", "Impacto directo o cercano", "Medio", "DPS coordinados, equipotencialidad y análisis IEC 62305", "Bajo"),
    ("Retorno de energía", "Red sin tensión e inversor encendido", "Alto", "Protección anti-isla, bloqueo y directorio de desconexión", "Bajo"),
    ("Caída de altura", "Trabajo en cubierta", "Alto", "Permiso, línea de vida, personal certificado y rescate", "Medio"),
    ("Incendio", "Punto caliente o falla en cubierta", "Alto", "Paro rápido, accesos, extintor y mantenimiento", "Medio"),
]


def materiales(d, r, x):
    red = REDES[d["red"]]
    fases = 3 if red["fases"] == 3 else 2
    holgura = 1.1
    tubos = math.ceil(r["cadenas"] / x["cadenas_tubo"])
    filas = [
        ("Módulo fotovoltaico", f"{_n(d['mod_wp'])} Wp, IEC 61215 y 61730", r["modulos"], "un"),
        ("Inversor de conexión a red", f"{_n(d['inv_kw'], 1)} kW, {_red(d)}, anti-isla, AFCI", r["inversores"], "un"),
        ("Cable fotovoltaico Cu", f"{r['dc']['calibre']}, 90 °C, {x['aislamiento_dc']} V", math.ceil(r["cadenas"] * 2 * d["long_dc"] * holgura), "m"),
        ("Conectores", "Par tipo MC4, mismo fabricante", r["cadenas"] * 2, "par"),
        ("Seccionador DC", f"≥ {_n(r['voc_cadena'])} V, ≥ {_n(1.25 * x['i_dc_max'], 1)} A", r["inversores"] * min(d["inv_mppt"], r["cadenas_inv"]), "un"),
        ("DPS DC tipo 2", f"Ucpv ≥ {_n(r['voc_cadena'])} V", r["inversores"] * min(d["inv_mppt"], r["cadenas_inv"]), "un"),
        ("Interruptor de inversor", f"{fases}P, {r['ac_inv']['proteccion']} A, {r['icc']['capacidad']} kA", r["inversores"], "un"),
        ("Interruptor general FV", f"{fases}P, {r['ac_gen']['proteccion']} A, {r['icc']['capacidad']} kA", 1, "un"),
        ("DPS AC tipo 2", f"{_red(d)}", 1, "jgo"),
        ("Cable Cu THHN/THWN-2 (inversor)", r["ac_inv"]["calibre"], math.ceil((fases + 1) * d["long_ac_inv"] * r["inversores"] * holgura), "m"),
        ("Cable Cu THHN/THWN-2 (acometida)", r["ac_gen"]["calibre"], math.ceil((fases + 1) * d["long_ac"] * holgura), "m"),
        ("Cable Cu de tierra", f"{r['ac_gen']['tierra']} (acometida FV)", math.ceil(d["long_ac"] * holgura), "m"),
        ("Tubería metálica DC", f"EMT/IMC {x['tubo_dc'][0]}", math.ceil(tubos * d["long_dc"] * holgura), "m"),
        ("Tubería metálica AC", f"{x['tubo_ac_inv'][0]} y {x['tubo_ac_gen'][0]}", math.ceil((d["long_ac_inv"] * r["inversores"] + d["long_ac"]) * holgura), "m"),
        ("Varilla de puesta a tierra", '5/8" x 2,40 m, certificada', x["varillas"], "un"),
        ("Rótulos y directorio", "Ver E-05", 1, "jgo"),
    ]
    if r["fusible"]:
        filas.insert(4, ("Fusible gPV y portafusible", f"{r['fusible']} A, ≥ {_n(r['voc_cadena'])} V DC", 2 * r["cadenas"], "un"))
    return filas


# ---------- Dibujo ----------

def _cuadro(msp, x, y, titulo, filas, anchos, alto=5.4, letra=2.1):
    """Tabla con texto que baja de línea. (x, y) es la esquina superior izquierda. Devuelve la y final."""
    if titulo:
        _texto(msp, titulo, x, y + 1.8, 2.8)
    arriba = y
    for n, fila in enumerate(filas):
        celdas = [textwrap.wrap(str(t), max(int((w - 2) / (letra * .74)), 3)) or [""] for t, w in zip(fila, anchos)]
        h = max(alto, max(map(len, celdas)) * letra * 1.55 + 1.6)
        _rect(msp, x, y - h, sum(anchos), h, "MARCO")
        xx = x
        for lineas, w in zip(celdas, anchos):
            bloque = len(lineas) * letra * 1.55 - letra * .55
            base = y - (h - bloque) / 2 - letra
            for i, linea in enumerate(lineas):
                _texto(msp, linea, xx + 1.2, base - i * letra * 1.55, letra)
            xx += w
        if n == 0:
            msp.add_line((x, y - h + .5), (x + sum(anchos), y - h + .5), dxfattribs={"layer": "MARCO"})
        y -= h
    xx = x
    for w in anchos[:-1]:
        xx += w
        msp.add_line((xx, arriba), (xx, y), dxfattribs={"layer": "MARCO"})
    return y


def _tierra(msp, x, y):
    for i, w in enumerate((3, 2, 1)):
        msp.add_line((x - w, y - i), (x + w, y - i), dxfattribs={"layer": "TIERRA"})


def _linea(msp, puntos, capa, tipo=None):
    atributos = {"layer": capa}
    if tipo:
        atributos |= {"linetype": tipo, "ltscale": 4}
    msp.add_lwpolyline(puntos, dxfattribs=atributos)


def plano_unifilar(d, r, x):
    """E-01. Unifilar completo, en milímetros sobre formato A3."""
    doc = _nuevo(ezdxf.units.MM)
    msp = doc.modelspace()
    _rotulo(msp, d, "DIAGRAMA UNIFILAR", "E-01", "SIN ESC.")
    red = REDES[d["red"]]
    polos = "3P" if red["fases"] == 3 else "2P"
    icu = r["icc"]["capacidad"]
    _texto(msp, f"SISTEMA SOLAR FOTOVOLTAICO DE {_n(r['kwp'], 2)} kWp / {_n(r['kw_ac'], 1)} kW AC", 210, 282, 4.6, Al.CENTER)
    visibles = r["inversores"] if r["inversores"] <= 2 else 1
    centros = [246, 184] if visibles == 2 else [222]
    ac, gen = r["ac_inv"], r["ac_gen"]
    y_tierra = centros[-1] - 36
    x_barra = 264

    def t(texto, px, py, alto=2.0, al=Al.CENTER):
        _texto(msp, texto, px, py, alto, al)

    for i, y in enumerate(centros):
        nombre = f"INV-{i + 1}" if visibles == r["inversores"] else f"INV-1 A INV-{r['inversores']} (TÍPICO)"
        _rect(msp, 14, y - 9, 30, 18, "MODULOS")
        for k in (1, 2):
            msp.add_line((14 + 10 * k, y - 9), (14 + 10 * k, y + 9), dxfattribs={"layer": "MODULOS"})
        msp.add_line((14, y), (44, y), dxfattribs={"layer": "MODULOS"})
        t(f"GENERADOR FV {i + 1}", 29, y + 22, 2.4)
        t(f"{r['cadenas_inv']} cad. x {r['serie']} mód. x {_n(d['mod_wp'])} Wp", 29, y + 18.4)
        t(f"{_n(r['cadenas_inv'] * r['serie'] * d['mod_wp'] / 1000, 2)} kWp", 29, y + 15)
        t(f"Voc máx {_n(r['voc_cadena'])} V  Isc {_n(d['mod_isc'], 1)} A", 29, y + 11.6)
        _linea(msp, [(29, y - 9), (29, y - 14), (10, y - 14), (10, y_tierra)], "TIERRA", "DASHED")
        t(f"T {r['dc']['calibre']} a marcos", 12, y - 18, 1.9, Al.LEFT)
        # Tramo DC con la caja de protección
        for a, b in ((44, 74), (84, 142)):
            msp.add_line((a, y), (b, y), dxfattribs={"layer": "CIRCUITO_DC"})
        _rect(msp, 58, y - 23, 45, 34, "EQUIPOS")
        t(f"CAJA DC-{i + 1}, IP65", 80.5, y + 14.6, 2.2)
        if r["fusible"]:
            _rect(msp, 62, y - 1.5, 8, 3, "CIRCUITO_DC")
            t(f"gPV {r['fusible']} A", 66, y - 5, 1.8)
        _seccionador(msp, 79, y, "CIRCUITO_DC")
        t(f"Secc. {x['aislamiento_dc']} V {_n(1.25 * x['i_dc_max'])} A", 79, y + 6.2, 1.9)
        _dps(msp, 92, y, "CIRCUITO_DC")
        t("DPS DC tipo 2", 80.5, y - 21, 1.9)
        t(f"2x{r['dc']['calibre']} Cu FV + T", 121, y + 5.6)
        t(f"EMT {x['tubo_dc'][0]}, {_n(d['long_dc'])} m", 121, y + 2.2)
        t("(+) rojo  (-) negro*", 121, y - 4.2)
        t(f"ΔV {_n(r['dc']['caida'], 2)} %", 121, y - 7.6)
        # Inversor
        _rect(msp, 142, y - 12, 28, 24, "EQUIPOS")
        msp.add_line((142, y - 12), (170, y + 12), dxfattribs={"layer": "EQUIPOS"})
        t("= DC", 145, y + 6, 2.6, Al.LEFT)
        t("~ AC", 159, y - 9, 2.6, Al.LEFT)
        t(nombre, 156, y + 22, 2.4)
        t(f"{_n(d['inv_kw'], 1)} kW, {_n(ac['corriente'], 1)} A", 156, y + 18.4)
        t("Anti-isla, AFCI, falla a tierra", 156, y + 15)
        _linea(msp, [(149, y - 12), (149, y - 16), (138, y - 16), (138, y_tierra)], "TIERRA", "DASHED")
        t(f"T {ac['tierra']}", 136, y - 19, 1.9, Al.RIGHT)
        # Tramo AC del inversor
        for a, b in ((170, 207), (217, x_barra)):
            msp.add_line((a, y), (b, y), dxfattribs={"layer": "CIRCUITO_AC"})
        _breaker(msp, 212, y, "CIRCUITO_AC")
        t(f"{polos} {ac['proteccion']} A", 212, y + 9)
        t(f"{icu} kA", 212, y + 5.6)
        t(f"{ac['calibre']} Cu, T {ac['tierra']}", 241, y + 9)
        t(f"EMT {x['tubo_ac_inv'][0]}, {_n(d['long_ac_inv'])} m", 241, y + 5.6)
        t(f"ΔV {_n(ac['caida'], 2)} %", 241, y + 2.2)
        if r["bateria"] and i == 0:
            msp.add_line((163, y - 12), (163, y - 18), dxfattribs={"layer": "CIRCUITO_DC"})
            _rect(msp, 152, y - 28, 42, 10, "EQUIPOS")
            t(f"BATERÍAS {r['bateria']['unidades']} x {_n(d['bat_kwh'], 2)} kWh", 173, y - 22.4, 1.8)
            t("Protección y seccionador DC", 173, y - 25.8, 1.8)

    y = centros[0] if visibles == 1 else sum(centros) / 2
    _rect(msp, x_barra - 62, centros[-1] - 12, 108, centros[0] - centros[-1] + 28, "EQUIPOS")
    t(f"TABLERO FV: {_n(red['tension'])} V, {red['hilos']}, {icu} kA, IP según ubicación", x_barra - 60, centros[0] + 18, 2.2, Al.LEFT)
    msp.add_lwpolyline([(x_barra, centros[-1] - 8), (x_barra, centros[0] + 10)], dxfattribs={"layer": "EQUIPOS", "const_width": 1.2})
    for a, b in ((x_barra, 275), (285, 341), (357, 367), (377, 384)):
        msp.add_line((a, y), (b, y), dxfattribs={"layer": "CIRCUITO_AC"})
    _breaker(msp, 280, y, "CIRCUITO_AC")
    t(f"General {polos}", 280, y + 9)
    t(f"{gen['proteccion']} A, {icu} kA", 280, y + 5.6)
    _dps(msp, 303, y, "CIRCUITO_AC")
    t("DPS AC tipo 2", 299, y - 9, 1.9, Al.RIGHT)
    for texto, dy in ((f"{gen['calibre']} Cu", 9), (f"T {gen['tierra']}", 5.6), (f"EMT {x['tubo_ac_gen'][0]}", 2.2),
                      (f"{_n(d['long_ac'])} m", -4.2), (f"ΔV {_n(gen['caida'], 2)} %", -7.6)):
        t(texto, 325.5, y + dy, 1.9)
    _rect(msp, 341, y - 14, 16, 28, "EQUIPOS")
    for texto, dy in (("TABLERO", 9), ("GENERAL", 5.8), ("Barraje", -4), (f"{_n(d['barraje'])} A", -7), (f"Tot. {_n(d['principal'])} A", -11)):
        t(texto, 349, y + dy, 1.8)
    msp.add_line((341, y), (357, y), dxfattribs={"layer": "CIRCUITO_AC"})
    msp.add_line((349, y + 14), (349, y + 21), dxfattribs={"layer": "CIRCUITO_AC"})
    _linea(msp, [(347, y + 18), (349, y + 22), (351, y + 18)], "CIRCUITO_AC")
    t("Cargas del predio", 349, y + 24, 1.9)
    _linea(msp, [(349, y - 14), (349, y_tierra)], "TIERRA", "DASHED")
    t(f"Icc {_n(r['icc']['total'], 1)} kA", 352, y - 18.5, 1.9, Al.LEFT)
    msp.add_circle((372, y), 5, dxfattribs={"layer": "EQUIPOS"})
    t("kWh", 372, y - .9)
    t("Medidor", 372, y + 10.4)
    t("bidireccional", 372, y + 7)
    for cx in (388, 394):
        msp.add_circle((cx, y), 4, dxfattribs={"layer": "EQUIPOS"})
    msp.add_line((398, y), (408, y), dxfattribs={"layer": "CIRCUITO_AC"})
    t("Red del OR", 401, y + 6)
    t(f"Trafo {_n(d['trafo_kva'], 1)} kVA", 393, y - 9)
    t(f"Z {_n(d['trafo_z'], 1)} %", 393, y - 12.4)

    # Barraje de tierra
    msp.add_lwpolyline([(8, y_tierra), (362, y_tierra)], dxfattribs={"layer": "TIERRA", "const_width": .9})
    t("BARRAJE EQUIPOTENCIAL DE TIERRA", 205, y_tierra + 2.2, 2.2)
    msp.add_line((250, y_tierra), (250, y_tierra - 6), dxfattribs={"layer": "TIERRA"})
    _tierra(msp, 250, y_tierra - 6)
    t(f"{x['cond_electrodo']} Cu a {x['varillas']} varilla(s) 5/8\" x 2,40 m, R calculada {_n(x['r_tierra'], 1)} ohm. Ver E-03", 256, y_tierra - 7, 2.0, Al.LEFT)

    colores = COLORES[red["tension"]]
    y0 = min(y_tierra - 17, 122)
    fin = _cuadro(msp, 12, y0, "CUADRO DE CIRCUITOS", [
        ("Circuito", "Cant.", "I operación", "I diseño", "Protección", "Fases Cu", "Neutro", "Tierra", "Tubería (ocup.)", "Long.", "ΔV"),
        ("Cadena DC", r["cadenas"], f"{_n(d['mod_imp'], 1)} A", f"{_n(r['i_dc_diseno'], 1)} A",
         f"gPV {r['fusible']} A" if r["fusible"] else "No requiere", f"2x{r['dc']['calibre']}", "-", r["dc"]["calibre"],
         f"{x['tubo_dc'][0]} ({_n(x['tubo_dc'][1])} %)", f"{_n(d['long_dc'])} m", f"{_n(r['dc']['caida'], 2)} %"),
        ("Salida de inversor", r["inversores"], f"{_n(ac['corriente'], 1)} A", f"{_n(ac['diseno'], 1)} A", f"{polos} {ac['proteccion']} A, {icu} kA",
         ac["calibre"], ac["calibre"], ac["tierra"], f"{x['tubo_ac_inv'][0]} ({_n(x['tubo_ac_inv'][1])} %)", f"{_n(d['long_ac_inv'])} m", f"{_n(ac['caida'], 2)} %"),
        ("Acometida FV", 1, f"{_n(gen['corriente'], 1)} A", f"{_n(gen['diseno'], 1)} A", f"{polos} {gen['proteccion']} A, {icu} kA",
         gen["calibre"], gen["calibre"], gen["tierra"], f"{x['tubo_ac_gen'][0]} ({_n(x['tubo_ac_gen'][1])} %)", f"{_n(d['long_ac'])} m", f"{_n(gen['caida'], 2)} %"),
    ], [32, 11, 21, 19, 31, 23, 20, 18, 28, 14, 15])
    # Notas
    notas = ["NOTAS",
             f"1. Colores AC: fases {colores[0].lower()}; neutro {colores[1].lower()}; tierra verde o desnudo ({colores[2]}).",
             "2. (*) El negativo va negro o blanco según el inversor tenga o no transformador de aislamiento (tabla 3.5.b, nota 2).",
             "3. Seccionadores que abran a la vez los conductores no puestos a tierra (RETIE 3.17.23 f). Paro rápido según NTC 2050, 690.12.",
             "4. Protección contra arco si el sistema DC es de 80 V o más, y contra falla a tierra en DC (RETIE 3.17.23 q y u).",
             "5. Conductores DC en interiores dentro de canalización metálica (RETIE 3.17.23 l), separados de otros circuitos.",
             "6. El inversor deja de energizar la red en máximo 2 s al perder tensión (RETIE 3.17.21). Caída AC máxima: 3 %.",
             "7. Confirmar el cortocircuito con el operador de red antes de comprar los interruptores."]
    for i, linea in enumerate(notas):
        _texto(msp, linea, 12, fin - 7 - 4.6 * i, 2.5 if i == 0 else 2.0)
    return doc


def plano_tierra(d, r, x):
    """E-03. Puesta a tierra y equipotencialidad."""
    doc = _nuevo(ezdxf.units.MM)
    msp = doc.modelspace()
    _rotulo(msp, d, "PUESTA A TIERRA Y EQUIPOTENCIALIDAD", "E-03", "SIN ESC.")
    _texto(msp, "ESQUEMA DE CONEXIÓN EQUIPOTENCIAL", 14, 280, 3.4)
    cajas = [(16, "MÓDULOS Y", "ESTRUCTURA", r["dc"]["calibre"]), (62, "CAJA DC", "Y DPS", r["dc"]["calibre"]),
             (108, "INVERSOR(ES)", f"{r['inversores']} un", r["ac_inv"]["tierra"]), (154, "TABLERO FV", "Y DPS AC", r["ac_gen"]["tierra"]),
             (200, "TABLERO", "GENERAL", r["ac_gen"]["tierra"])]
    for px, a, b, calibre in cajas:
        _rect(msp, px, 246, 36, 20, "EQUIPOS")
        _texto(msp, a, px + 18, 257.5, 2.4, Al.CENTER)
        _texto(msp, b, px + 18, 252.5, 2.4, Al.CENTER)
        msp.add_line((px + 18, 246), (px + 18, 222), dxfattribs={"layer": "TIERRA"})
        _texto(msp, f"{calibre} Cu", px + 20, 233, 2.2)
    msp.add_lwpolyline([(24, 222), (238, 222)], dxfattribs={"layer": "TIERRA", "const_width": 1.4})
    _texto(msp, "BARRAJE EQUIPOTENCIAL PRINCIPAL", 24, 217.4, 2.6)
    _texto(msp, "Única unión neutro-tierra: tablero principal", 236, 269, 2.1, Al.RIGHT)
    dibujadas = min(x["varillas"], 6)
    msp.add_line((130, 222), (130, 196), dxfattribs={"layer": "TIERRA"})
    _texto(msp, f"Conductor del electrodo: {x['cond_electrodo']} Cu (NTC 2050, tabla 250-66)", 133, 206, 2.2)
    _linea(msp, [(14, 200), (240, 200)], "CUBIERTA")
    _texto(msp, "Nivel del terreno", 200, 201.6, 2.0)
    x0 = 130 - 18 * (dibujadas - 1)
    for i in range(dibujadas):
        px = x0 + 36 * i
        msp.add_lwpolyline([(px, 196), (px, 166)], dxfattribs={"layer": "TIERRA", "const_width": .9})
        _rect(msp, px - 4, 192, 8, 8, "EQUIPOS")
    if dibujadas > 1:
        msp.add_line((x0, 195), (x0 + 36 * (dibujadas - 1), 195), dxfattribs={"layer": "TIERRA"})
    _texto(msp, f"{x['varillas']} varilla(s) de 5/8\" x 2,40 m, separadas mínimo 2,40 m" + ("" if dibujadas == x["varillas"] else f" (se dibujan {dibujadas})"), 130, 160, 2.6, Al.CENTER)

    # Detalle de la varilla
    _texto(msp, "DETALLE DE CAJA DE INSPECCIÓN", 300, 280, 3.4)
    _linea(msp, [(292, 250), (405, 250)], "CUBIERTA")
    _rect(msp, 330, 226, 34, 24, "EQUIPOS")
    _rect(msp, 327, 250, 40, 3, "EQUIPOS")
    msp.add_lwpolyline([(347, 236), (347, 172)], dxfattribs={"layer": "TIERRA", "const_width": 1.6})
    msp.add_lwpolyline([(347, 233), (322, 233), (322, 262)], dxfattribs={"layer": "TIERRA", "const_width": .7})
    msp.add_circle((347, 233), 2, dxfattribs={"layer": "CIRCUITO_DC"})
    for texto, py in (("Tapa removible", 255.5), ("Caja mín. 30 x 30 cm", 243), ("Soldadura exotérmica o", 235), ("conector certificado", 231.6),
                      ("Punta visible: máx. 15 cm", 227), ("Varilla 5/8\" x 2,40 m", 200)):
        _texto(msp, texto, 369, py, 2.0)
    _texto(msp, f"A barraje: {x['cond_electrodo']} Cu", 296, 265, 2.0)
    for i in range(6):
        msp.add_line((296 + 5 * i, 247), (292 + 5 * i, 243), dxfattribs={"layer": "CUBIERTA"})

    _cuadro(msp, 14, 146, "CÁLCULO DE LA PUESTA A TIERRA", [
        ("Concepto", "Valor"),
        ("Resistividad supuesta del suelo", f"{_n(d['resistividad'])} ohm·m"),
        ("Una varilla: R = ρ ÷ (2πL) × [ln(8L ÷ d) − 1]", f"{_n(x['r1'], 1)} ohm"),
        (f"{x['varillas']} varilla(s) en línea", f"{_n(x['r_tierra'], 1)} ohm"),
        ("Referencia: neutro de acometida en baja tensión", "10 ohm"),
        ("Resultado", "Cumple en el cálculo" if x["r_tierra"] <= 10 else "NO CUMPLE: rediseñar"),
    ], [92, 40], 6.4, 2.3)
    _cuadro(msp, 165, 146, "TENSIÓN DE CONTACTO MÁXIMA, PÚBLICO GENERAL", [("Tiempo de despeje", "Tensión")] +
            [(a, f"{b} V") for a, b in CONTACTO], [60, 32], 6, 2.3)
    _texto(msp, "Fuente: RETIE, tabla 3.12.1.a", 165, 92, 2.0)
    for i, linea in enumerate(("NOTAS",
                               "1. Medir la resistividad con el método de Wenner y la resistencia final antes de energizar.",
                               "2. La resistencia es una referencia: el criterio de seguridad son las tensiones de contacto y de paso.",
                               "3. Todas las puestas a tierra del edificio, incluida la de rayos, se interconectan (RETIE 3.12.1).",
                               "4. No se permite aluminio en los electrodos. Uniones enterradas soldadas o con conector certificado.",
                               "5. La continuidad de la estructura no debe depender de un solo módulo: al retirarlo, el resto sigue aterrizado.")):
        _texto(msp, linea, 14, 82 - 5.4 * i, 2.7 if i == 0 else 2.2)
    return doc


def plano_circuitos(d, r, x):
    """E-04. Circuitos, cableado, colores y materiales."""
    doc = _nuevo(ezdxf.units.MM)
    msp = doc.modelspace()
    _rotulo(msp, d, "CIRCUITOS Y MATERIALES", "E-04", "SIN ESC.")
    red = REDES[d["red"]]
    ac, gen = r["ac_inv"], r["ac_gen"]
    filas = [("Código", "Desde", "Hasta", "Conductores (Cu)", "Tubería", "Long.")]
    por_mppt = min(d["inv_mppt"], r["cadenas_inv"])
    for i in range(min(r["cadenas"], 12)):
        inv, pos = divmod(i, r["cadenas_inv"])
        filas.append((f"DC-C{i + 1}", f"Cadena C{i + 1}", f"INV-{inv + 1}, MPPT {pos % por_mppt + 1}", f"2x{r['dc']['calibre']} FV + T {r['dc']['calibre']}",
                      f"EMT {x['tubo_dc'][0]}", f"{_n(d['long_dc'])} m"))
    if r["cadenas"] > 12:
        filas.append(("...", f"Hasta C{r['cadenas']}", "Igual a las anteriores", "Igual", "Igual", "Medir"))
    fases = 3 if red["fases"] == 3 else 2
    for i in range(min(r["inversores"], 5)):
        filas.append((f"AC-I{i + 1}", f"INV-{i + 1}", "Tablero FV", f"{fases}F+N {ac['calibre']} + T {ac['tierra']}", f"EMT {x['tubo_ac_inv'][0]}", f"{_n(d['long_ac_inv'])} m"))
    if r["inversores"] > 5:
        filas.append(("...", f"Hasta INV-{r['inversores']}", "Tablero FV", "Igual", "Igual", "Medir"))
    filas.append(("AC-GEN", "Tablero FV", "Tablero general", f"{fases}F+N {gen['calibre']} + T {gen['tierra']}", f"EMT {x['tubo_ac_gen'][0]}", f"{_n(d['long_ac'])} m"))
    y = _cuadro(msp, 14, 276, "LISTA DE CIRCUITOS", filas, [18, 32, 38, 54, 26, 18])
    colores = COLORES[red["tension"]]
    y = _cuadro(msp, 14, y - 12, "CÓDIGO DE COLORES (RETIE, TÍTULO 5)", [
        ("Conductor", "Color", "Referencia"), ("Fases AC", colores[0], colores[2]), ("Neutro", colores[1], "Tabla 3.5.a"),
        ("Tierra de protección", "Verde o desnudo", "Tabla 3.5.a"), ("Positivo DC", "Rojo", "Tabla 3.5.b"),
        ("Negativo DC", "Negro o blanco, según el inversor", "Tabla 3.5.b, nota 2")], [40, 72, 74])
    if y > 62:
        _cuadro(msp, 14, y - 12, "PÉRDIDAS Y CONDUCTOR ECONÓMICO", [("Tramo", "Calibre", "Pérdida al año", "Con el siguiente", "Ahorro al año")] + [
            (n, c, f"{_n(p)} kWh", m, f"{_n(a)} kWh") for n, c, p, m, a in x["perdidas"]], [46, 28, 38, 38, 36])
    fin = _cuadro(msp, 210, 276, "LISTA DE MATERIALES PRINCIPALES", [("Material", "Especificación", "Cant.", "Un.")] + materiales(d, r, x), [66, 96, 22, 16])
    _texto(msp, "Cantidades con 10 % de holgura. No incluye estructura, soportes, cajas de paso ni accesorios.", 210, fin - 5, 2.1)
    return doc


def plano_senales(d, r, x):
    """E-05. Señalización, espacio de trabajo y maniobra."""
    doc = _nuevo(ezdxf.units.MM)
    msp = doc.modelspace()
    _rotulo(msp, d, "SEÑALIZACIÓN Y ESPACIOS DE TRABAJO", "E-05", "SIN ESC.")
    red = REDES[d["red"]]
    _texto(msp, "RÓTULOS (material para intemperie, letra legible, fijación permanente)", 14, 280, 3.2)
    rotulos = [
        ("S1", "Canalizaciones, cajas y tubos DC", ["ADVERTENCIA:", "FUENTE DE ALIMENTACIÓN", "FOTOVOLTAICA"]),
        ("S2", "Medio de desconexión DC", ["DESCONEXIÓN FV - DC", f"Tensión máxima: {_n(r['voc_cadena'])} V DC", f"Corriente máxima: {_n(x['i_dc_max'], 1)} A por MPPT"]),
        ("S3", "Medio de desconexión AC", ["DESCONEXIÓN FV - AC", f"Tensión nominal: {red['tension']} V AC", f"Corriente máxima: {_n(r['ac_gen']['corriente'], 1)} A"]),
        ("S4", "Tablero general y medidor", ["ATENCIÓN: DOS FUENTES", "RED PÚBLICA Y SISTEMA SOLAR", "Abra ambas antes de intervenir"]),
        ("S5", "Conectores en cubierta", ["PELIGRO", "NO DESCONECTAR", "BAJO CARGA"]),
        ("S6", "Entrada y punto de desconexión", ["SISTEMA FOTOVOLTAICO", "CON PARO RÁPIDO", "Accionamiento: [ubicación]"]),
    ]
    for i, (codigo, lugar, lineas) in enumerate(rotulos):
        px, py = 14 + 66 * (i % 3), 238 - 46 * (i // 3)
        _rect(msp, px, py, 60, 30, "CIRCUITO_DC")
        _rect(msp, px + 1.2, py + 1.2, 57.6, 27.6, "CIRCUITO_DC")
        for j, linea in enumerate(lineas):
            _texto(msp, linea, px + 30, py + 20.5 - 7 * j, 2.7 if j == 0 else 2.2, Al.CENTER)
        _texto(msp, f"{codigo}. {lugar}", px, py - 4, 2.2)
    if red["tension"] > 380:
        _texto(msp, f"S7. En tableros y puntos accesibles: aviso de {red['tension']} V (RETIE, título 5).", 14, 180, 2.4)

    # Símbolo de riesgo eléctrico
    _texto(msp, "RIESGO ELÉCTRICO", 252, 280, 3.2)
    _linea(msp, [(230, 238), (274, 238), (252, 274), (230, 238)], "EQUIPOS")
    _linea(msp, [(255, 265), (248, 253), (253, 254), (249, 243)], "EQUIPOS")
    _linea(msp, [(247.4, 246), (249, 242), (252, 245)], "EQUIPOS")
    _texto(msp, "Triángulo amarillo, borde y rayo negros,", 226, 232, 2.1)
    _texto(msp, "en tableros, cajas DC e inversores", 226, 228.4, 2.1)

    # Espacio de trabajo
    _texto(msp, "ESPACIO DE TRABAJO", 300, 280, 3.2)
    _linea(msp, [(300, 196), (405, 196)], "CUBIERTA")
    msp.add_line((300, 196), (300, 270), dxfattribs={"layer": "CUBIERTA"})
    _rect(msp, 300, 222, 9, 32, "EQUIPOS")
    _texto(msp, "Tablero", 311, 250, 2.2)
    _linea(msp, [(309, 196), (358, 196), (358, 262), (309, 262), (309, 196)], "COTAS", "DASHED")
    msp.add_line((309, 202), (358, 202), dxfattribs={"layer": "COTAS"})
    _texto(msp, f"Fondo libre {_n(x['frente'], 2)} m", 333.5, 204, 2.4, Al.CENTER)
    _texto(msp, "Alto libre 2,00 m", 361, 232, 2.4)
    _texto(msp, "Ancho mínimo 0,76 m", 361, 226, 2.4)
    _texto(msp, "Sin obstáculos ni", 361, 218, 2.1)
    _texto(msp, "almacenamiento", 361, 214.4, 2.1)
    _texto(msp, "Frente a tableros, cajas DC e inversores. NTC 2050, 110.26.", 300, 190, 2.0)
    _texto(msp, "Aumentar si hay tableros o partes vivas enfrentadas.", 300, 186.4, 2.0)

    y = _cuadro(msp, 14, 168, "DIRECTORIO DE DESCONEXIÓN (RETIE 3.18.3 a)", [
        ("Orden", "Medio de desconexión", "Ubicación", "Qué deja sin energía"),
        ("1", f"Interruptor general FV, {r['ac_gen']['proteccion']} A", "Tablero FV", "Salida solar hacia el predio"),
        ("2", f"Interruptores de inversor, {r['ac_inv']['proteccion']} A", "Tablero FV", "Cada inversor en AC"),
        ("3", "Seccionadores DC", "Caja DC, junto al inversor", "Entrada DC del inversor"),
        ("4", "Paro rápido", "[POR CONFIRMAR]", "Conductores DC en cubierta"),
        ("5", f"Totalizador de red, {_n(d['principal'])} A", "Tablero general", "Red del operador")], [16, 78, 62, 70], 6.4, 2.3)
    _texto(msp, "Los módulos producen tensión siempre que haya luz, aunque todo esté desconectado.", 14, y - 6, 2.5)
    y = _cuadro(msp, 252, 168, "TRABAJO SIN TENSIÓN (RETIE, TÍTULO 15)", [
        ("Paso", "Acción"), ("1", "Corte visible de todas las fuentes, red y solar"), ("2", "Bloqueo y etiquetado de cada medio de corte"),
        ("3", "Verificar ausencia de tensión en AC y DC"), ("4", "Puesta a tierra y en cortocircuito cuando aplique"),
        ("5", "Señalizar y delimitar la zona de trabajo")], [16, 137], 6.4, 2.3)
    _texto(msp, "PRUEBAS ANTES DE ENERGIZAR", 14, 100, 2.9)
    for i, linea in enumerate((
            "[  ] Continuidad de tierra y equipotencialidad", "[  ] Polaridad, Voc e Isc de cada cadena",
            "[  ] Resistencia de aislamiento DC y AC", "[  ] Resistencia de puesta a tierra",
            "[  ] Torque de bornes y termografía", "[  ] Anti-isla: cese en máximo 2 s",
            "[  ] Disparo de protecciones y paro rápido", "[  ] Rótulos, planos finales y manual de operación")):
        _texto(msp, linea, 14 + 118 * (i // 4), 92 - 6.5 * (i % 4), 2.4)
    return doc


def plano_matriz(d, r, x):
    """E-06. Los 24 puntos del diseño detallado y las verificaciones."""
    doc = _nuevo(ezdxf.units.MM)
    msp = doc.modelspace()
    _rotulo(msp, d, "CUMPLIMIENTO DEL DISEÑO DETALLADO", "E-06", "SIN ESC.")
    filas = matriz(d, r, x)
    _texto(msp, "RETIE, LIBRO 3, ARTÍCULO 3.3.1.1 (RESOLUCIÓN 40284 DE 2026)", 14, 281, 3.2)
    encabezado = ("Lit.", "Requisito", "Estado", "Cómo se atiende")
    _cuadro(msp, 14, 274, "", [encabezado] + filas[:12], [9, 56, 23, 106], 9.4, 2.15)
    _cuadro(msp, 212, 274, "", [encabezado] + filas[12:], [9, 56, 23, 106], 9.4, 2.15)
    _cuadro(msp, 14, 126, "VERIFICACIONES NUMÉRICAS", [
        ("Punto", "Resultado", "Límite", "Cumple"),
        ("Tensión DC máxima", f"{_n(r['voc_cadena'])} V", f"{_n(d['inv_vmax'])} V", "Sí"),
        ("Corriente de cortocircuito por MPPT", f"{_n(r['isc_mppt'], 1)} A", f"{_n(d['inv_isc_mppt'], 1)} A", "Sí"),
        ("Caída de tensión AC, total", f"{_n(x['caida_ac'], 2)} %", "3 %", "Sí"),
        ("Capacidad interruptiva", f"{_n(r['icc']['total'], 1)} kA", f"{r['icc']['capacidad']} kA", "Sí"),
        ("Barraje del tablero general, regla del 120 %", f"{_n(x['barraje_uso'])} A", f"{_n(x['barraje_max'])} A", "Sí" if x["barraje_ok"] else "NO"),
        ("Resistencia de puesta a tierra calculada", f"{_n(x['r_tierra'], 1)} ohm", "10 ohm", "Sí" if x["r_tierra"] <= 10 else "NO"),
        ("Módulos en la cubierta", str(r["modulos"]), str(r["planta"]["caben"]), "Sí" if r["planta"]["caben"] >= r["modulos"] else "NO"),
    ], [84, 36, 36, 22], 6.6, 2.3)
    estados = [f[2] for f in filas]
    for i, linea in enumerate((f"Resumen: {estados.count('Incluido')} incluidos, {estados.count('Preliminar')} preliminares, "
                               f"{estados.count('Pendiente')} pendientes y {estados.count('No aplica')} no aplican.",
                               "Preliminar: calculado con supuestos que deben confirmarse en campo o con el operador de red.",
                               "Pendiente: exige otro estudio u otro profesional. El diseño no está completo sin él.",
                               "El diseñador confirma cada estado, justifica lo que no aplica y firma la declaración de cumplimiento.")):
        _texto(msp, linea, 212, 108 - 6 * i, 2.5 if i == 0 else 2.25)
    return doc


PLANOS = [("E-01", "Diagrama unifilar", plano_unifilar), ("E-02", "Planta de módulos", lambda d, r, x: plano_planta(d, r)),
          ("E-03", "Puesta a tierra", plano_tierra), ("E-04", "Circuitos y materiales", plano_circuitos),
          ("E-05", "Señalización y espacios", plano_senales), ("E-06", "Cumplimiento RETIE", plano_matriz)]


# ---------- Memoria ----------

def _tabla(filas):
    filas = [[str(c).replace("|", "/") for c in f] for f in filas]
    return "\n".join(["| " + " | ".join(filas[0]) + " |", "|" + "---|" * len(filas[0])] + ["| " + " | ".join(f) + " |" for f in filas[1:]])


def memoria(d, r, x):
    """Capítulos que completan la memoria de solar.py."""
    red = REDES[d["red"]]
    icc = r["icc"]
    diseno = ("Por tener 10 kVA o más, el sistema debe contar con diseño previo a la construcción (artículo 3.3.1)."
              if r["kw_ac"] >= 10 else "Con menos de 10 kVA, confirma si el conjunto de la instalación exige diseño (artículo 3.3.1).")
    return f"""
# Diseño detallado según el RETIE

Referencia: Libro 3 de la Resolución 40284 del 23 de junio de 2026. {diseno}

## A. Cortocircuito y capacidad interruptiva

- Transformador: {_n(d['trafo_kva'], 1)} kVA, impedancia {_n(d['trafo_z'], 1)} %. Acometida: {d['cal_acometida']}, {_n(d['long_acometida'])} m.
- Aporte de la red en el tablero general: {_n(icc['red'], 2)} kA. Aporte de los inversores (1,2 veces la corriente nominal): {_n(icc['aporte'], 2)} kA.
- Cortocircuito total: **{_n(icc['total'], 2)} kA**. Capacidad interruptiva mínima: **{icc['capacidad']} kA**.
- Sección mínima por calentamiento: S = I × √t ÷ K = {_n(icc['total'] * 1000)} × √{_n(T_DESPEJE, 2)} ÷ {K_COBRE} = {_n(x['seccion_min'], 1)} mm². Secciones usadas: {_n(SECCION[r['ac_inv']['calibre']], 1)} y {_n(SECCION[r['ac_gen']['calibre']], 1)} mm².
- Arco eléctrico: {_n(x['arco'], 1)} cal/cm² a 45 cm, con la ecuación de Lee y un despeje supuesto de 0,1 s. Es orientativo; el estudio definitivo usa IEEE 1584.

## B. Coordinación de protecciones y conexión al tablero

- Interruptor general de {r['ac_gen']['proteccion']} A e interruptor de inversor de {r['ac_inv']['proteccion']} A: relación {_n(x['selectividad'], 1)}. La selectividad se confirma con las curvas del fabricante.
- Regla del 120 % (NTC 2050, 705.12): totalizador de {_n(d['principal'])} A + {_n(r['ac_gen']['diseno'], 1)} A = {_n(x['barraje_uso'])} A, frente a 1,2 × {_n(d['barraje'])} = {_n(x['barraje_max'])} A. **{'Cumple' if x['barraje_ok'] else 'NO CUMPLE'}**. El interruptor solar se ubica en el extremo opuesto al totalizador.
- Protección contra arco DC, falla a tierra DC, anti-isla en máximo 2 s y paro rápido.

## C. Puesta a tierra

- Resistividad supuesta: {_n(d['resistividad'])} ohm·m. Una varilla de 5/8" × 2,40 m: {_n(x['r1'], 1)} ohm.
- Se proponen **{x['varillas']} varilla(s)** en línea, separadas mínimo 2,40 m: {_n(x['r_tierra'], 1)} ohm calculados, frente a 10 ohm de referencia.
- Conductor del electrodo: {x['cond_electrodo']} de cobre (NTC 2050, tabla 250-66).
- La resistencia no reemplaza la verificación de tensiones de contacto y de paso.

## D. Riesgo por rayos

- Área equivalente de captura: {_n(x['area_rayo'])} m², con altura de {_n(d['altura'], 1)} m.
- Densidad supuesta de descargas: {_n(d['ng'], 1)} por km² al año. Impactos esperados: {_n(x['nd'], 4)} al año.
- Longitud crítica para DPS en DC: 200 ÷ Ng = {_n(x['l_critica'])} m. Recorrido DC: {_n(d['long_dc'])} m. Se incluyen DPS en DC y AC por criterio de diseño.
- Falta la evaluación completa según IEC 62305-2 e IEC TR 63227 para decidir si hace falta apantallamiento.

## E. Canalizaciones

{_tabla([("Tramo", "Tubería metálica", "Ocupación", "Máximo"), ("Cadenas DC, hasta " + str(x['cadenas_tubo']) + " por tubo", *[x['tubo_dc'][0], _n(x['tubo_dc'][1]) + ' %'], "40 %"), ("Salida de inversor", x['tubo_ac_inv'][0], _n(x['tubo_ac_inv'][1]) + ' %', "40 %"), ("Acometida FV", x['tubo_ac_gen'][0], _n(x['tubo_ac_gen'][1]) + ' %', "40 %")])}

## F. Pérdidas y conductor económico

{_tabla([("Tramo", "Calibre", "Pérdida al año", "Calibre siguiente", "Ahorro al año")] + [(n, c, _n(p) + " kWh", m, _n(a) + " kWh") for n, c, p, m, a in x['perdidas']])}

Pérdida total: {_n(x['perdida_total'])} kWh al año, el {_n(x['perdida_pct'], 2)} % de la producción. Conviene el calibre siguiente si su ahorro, valorado a la tarifa y en la vida útil, supera el mayor costo del cable.

## G. Matriz de riesgos de origen eléctrico

{_tabla([("Riesgo", "Causa", "Nivel inicial", "Medidas", "Nivel residual")] + RIESGOS)}

Los niveles son una propuesta. El diseñador los valora con la matriz del Libro 1 del RETIE y las condiciones reales del sitio.

## H. Especificaciones mínimas

{_tabla([("Equipo", "Exigencia", "Evidencia"),
         ("Módulos", f"{_n(d['mod_wp'])} Wp; IEC 61215 e IEC 61730; mismo modelo en cada cadena", "Certificado de producto y ficha técnica"),
         ("Inversor", f"{_n(d['inv_kw'], 1)} kW, {_red(d)}; IEC 62109-2; anti-isla; protección contra arco y falla a tierra", "Certificado y ajustes del operador de red"),
         ("Cable DC", f"Cobre {r['dc']['calibre']}, tipo fotovoltaico, 90 °C, mínimo {x['aislamiento_dc']} V, apto para intemperie", "Certificado RETIE"),
         ("Conectores", "Tipo MC4, polarizados, con bloqueo y del mismo fabricante", "Ficha técnica"),
         ("DPS", "Tipo 2; coordinación según IEC 61643-32", "Certificado"),
         ("Interruptores", f"Capacidad mínima de {icc['capacidad']} kA a {red['tension']} V", "Certificado RETIE"),
         ("Tubería", "Metálica en los tramos DC interiores", "Certificado RETIE")])}

## I. Cumplimiento de los 24 puntos del diseño detallado

{_tabla([("Literal", "Requisito", "Estado", "Cómo se atiende")] + matriz(d, r, x))}

"Preliminar" significa calculado con supuestos por confirmar. "Pendiente" exige otro estudio u otro profesional.
"""
