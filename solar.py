"""Diseño de sistemas solares conectados a la red: cálculo, memoria y planos DXF.

Todo se calcula con fórmulas, sin IA. Las tablas de conductores corresponden a cobre
(NTC 2050, tablas 310.15(B)(16), 250.122 y tabla 8 del capítulo 9). El diseño es una
base de ingeniería: lo revisa y firma un profesional con matrícula.
"""

import io
import math
import os
from datetime import date

import ezdxf
from ezdxf.enums import TextEntityAlignment as Al

# calibre: (ampacidad 75 °C, ampacidad 90 °C, resistencia ohm/km)
COBRE = {
    "12 AWG": (25, 30, 6.50), "10 AWG": (35, 40, 4.07), "8 AWG": (50, 55, 2.551), "6 AWG": (65, 75, 1.608),
    "4 AWG": (85, 95, 1.010), "2 AWG": (115, 130, 0.634), "1/0 AWG": (150, 170, 0.399),
    "2/0 AWG": (175, 195, 0.317), "3/0 AWG": (200, 225, 0.2512), "4/0 AWG": (230, 260, 0.1996),
    "250 kcmil": (255, 290, 0.1687), "300 kcmil": (285, 320, 0.1409), "350 kcmil": (310, 350, 0.1205),
    "400 kcmil": (335, 380, 0.1053), "500 kcmil": (380, 430, 0.0845),
}
CALIBRES = list(COBRE)
SECCION = dict(zip(COBRE, (3.31, 5.26, 8.37, 13.3, 21.15, 33.62, 53.49, 67.43, 85.01, 107.2, 126.7, 152.0, 177.3, 202.7, 253.4)))
CAPACIDADES = [10, 14, 18, 22, 25, 35, 42, 50, 65, 100]  # kA normalizados
T_DESPEJE, K_COBRE = 0.02, 115  # disparo magnético y aislamiento termoplástico, IEC 60364-5-54
MAX_PROTECCION = {"12 AWG": 20, "10 AWG": 30}  # NTC 2050, 240.4(D)
PROTECCIONES = [15, 20, 25, 30, 35, 40, 45, 50, 60, 70, 80, 90, 100, 110, 125, 150, 175, 200, 225, 250,
                300, 350, 400, 450, 500, 600, 700, 800, 1000]
TIERRA = [(20, "12 AWG"), (60, "10 AWG"), (100, "8 AWG"), (200, "6 AWG"), (300, "4 AWG"), (500, "2 AWG"),
          (800, "1/0 AWG"), (1000, "2/0 AWG")]
CORRECCION_90 = [(30, 1), (35, .96), (40, .91), (45, .87), (50, .82), (55, .76), (60, .71), (65, .65), (70, .58)]

REDES = {
    "Monofásica 120/240 V": {"tension": 240, "fases": 1, "hilos": "2F+N+T"},
    "Bifásica 120/208 V": {"tension": 208, "fases": 1, "hilos": "2F+N+T"},
    "Trifásica 208/120 V": {"tension": 208, "fases": 3, "hilos": "3F+N+T"},
    "Trifásica 220/127 V": {"tension": 220, "fases": 3, "hilos": "3F+N+T"},
    "Trifásica 440/254 V": {"tension": 440, "fases": 3, "hilos": "3F+N+T"},
    "Trifásica 480/277 V": {"tension": 480, "fases": 3, "hilos": "3F+N+T"},
}


class ErrorDiseno(Exception):
    """El diseño no es posible con esos datos. El mensaje dice qué cambiar."""


def _proteccion(corriente):
    for p in PROTECCIONES:
        if p >= corriente - 1e-9:
            return p
    raise ErrorDiseno(f"La corriente ({corriente:.0f} A) supera 1.000 A. Divide el sistema o usa mayor tensión.")


def _tierra(proteccion):
    return next(c for limite, c in TIERRA if proteccion <= limite)


def _factor_temperatura(ambiente):
    for limite, factor in CORRECCION_90:
        if ambiente <= limite:
            return factor
    raise ErrorDiseno("La temperatura ambiente no puede superar 70 °C.")


def _conductor(continua, maxima, proteccion, longitud, corriente, tension, caida_max, factor, k, minimo, seccion_min=0.0):
    """Menor calibre que cumple ampacidad, protección y caída de tensión."""
    for c in CALIBRES[CALIBRES.index(minimo):]:
        a75, a90, r = COBRE[c]
        corregida = a90 * factor
        if a75 < continua or corregida < maxima or SECCION[c] < seccion_min:
            continue
        if proteccion:
            admisible = min(a75, corregida)
            # 240.4(B): se admite la protección normalizada inmediatamente superior.
            if proteccion > _proteccion(admisible) or proteccion > MAX_PROTECCION.get(c, 10_000):
                continue
        caida = 100 * k * longitud * corriente * r / 1000 / tension
        if caida <= caida_max:
            return {"calibre": c, "ampacidad": a75, "corregida": corregida, "caida": caida}
    raise ErrorDiseno(f"Ningún calibre hasta 500 kcmil cumple en un tramo de {longitud:g} m con {corriente:.0f} A. "
                      "Acorta el recorrido, sube la tensión o divide el sistema.")


def _cortocircuito(d, r, red):
    """Corriente de cortocircuito trifásica o entre fases en el tablero general, en kA."""
    v, s = red["tension"], d["trafo_kva"] * 1000
    trifasico = red["fases"] == 3 or v == 208
    z_trafo = v ** 2 / s * d["trafo_z"] / 100
    r_cable = COBRE[d["cal_acometida"]][2] * d["long_acometida"] / 1000 * (1 if trifasico else 2)
    red_ka = v / ((math.sqrt(3) if trifasico else 1) * math.hypot(z_trafo, r_cable)) / 1000
    aporte = 1.2 * r["kw_ac"] / ((math.sqrt(3) if red["fases"] == 3 else 1) * v)
    total = red_ka + aporte
    capacidad = next((c for c in CAPACIDADES if c >= total), None)
    if capacidad is None:
        raise ErrorDiseno(f"El cortocircuito calculado ({total:.0f} kA) supera 100 kA. Revisa el transformador y su impedancia.")
    return {"red": red_ka, "aporte": aporte, "total": total, "capacidad": capacidad}


def dimensionar(d):
    """d: datos de entrada (ver DATOS_EJEMPLO). Devuelve un diccionario con los resultados."""
    if min(d["consumo"], d["hsp"], d["pr"], d["cobertura"]) <= 0:
        raise ErrorDiseno("El consumo, las horas de sol, el rendimiento y la cobertura deben ser mayores que cero.")
    r = {"avisos": []}
    r["kwp_requerido"] = d["consumo"] * d["cobertura"] / 100 / (30.4 * d["hsp"] * d["pr"])
    modulos_min = math.ceil(r["kwp_requerido"] * 1000 / d["mod_wp"] - 1e-9)

    # Módulos en serie, con las temperaturas extremas del sitio
    r["voc_frio"] = d["mod_voc"] * (1 + d["mod_coef_voc"] / 100 * (25 - d["t_min"]))
    r["vmp_caliente"] = d["mod_vmp"] * (1 - d["mod_coef_p"] / 100 * (d["t_celda"] - 25))
    serie_max = math.floor(d["inv_vmax"] / r["voc_frio"])
    serie_min = math.ceil(d["inv_mppt_min"] / r["vmp_caliente"])
    if serie_max < serie_min:
        raise ErrorDiseno(f"Módulo e inversor no son compatibles: se necesitan mínimo {serie_min} módulos en serie "
                          f"y el máximo seguro es {serie_max}.")
    r["serie_min"], r["serie_max"] = serie_min, serie_max

    # Cantidad de inversores y arreglo con menos módulos sobrantes
    kwp = modulos_min * d["mod_wp"] / 1000
    entradas = d["inv_mppt"] * d["inv_cadenas_mppt"]
    n_inv = max(1, math.ceil(kwp / (d["inv_kw"] * d["dc_ac_max"]) - 1e-9))
    mejor = None
    for inversores in range(n_inv, n_inv + 30):
        for serie in range(serie_max, serie_min - 1, -1):
            for por_inv in range(1, entradas + 1):
                total = serie * por_inv * inversores
                if total >= modulos_min and total * d["mod_wp"] / 1000 <= inversores * d["inv_kw"] * d["dc_ac_max"] * 1.02:
                    if mejor is None or total < mejor[0]:
                        mejor = (total, serie, por_inv, inversores)
        if mejor:
            break
    if not mejor:
        raise ErrorDiseno("No hay un arreglo de cadenas que cumpla con ese inversor. Prueba otra potencia de "
                          "inversor o más entradas MPPT.")
    r["modulos"], r["serie"], r["cadenas_inv"], r["inversores"] = mejor
    r["cadenas"] = r["cadenas_inv"] * r["inversores"]
    r["kwp"] = r["modulos"] * d["mod_wp"] / 1000
    r["kw_ac"] = r["inversores"] * d["inv_kw"]
    r["dc_ac"] = r["kwp"] / r["kw_ac"]
    r["voc_cadena"] = r["serie"] * r["voc_frio"]
    r["vmp_cadena"] = r["serie"] * d["mod_vmp"]
    r["paralelo_mppt"] = math.ceil(r["cadenas_inv"] / d["inv_mppt"])
    r["isc_mppt"] = r["paralelo_mppt"] * d["mod_isc"]
    if r["isc_mppt"] > d["inv_isc_mppt"]:
        raise ErrorDiseno(f"La corriente de cortocircuito por MPPT ({r['isc_mppt']:.1f} A) supera la del inversor "
                          f"({d['inv_isc_mppt']:g} A). Usa un inversor con más MPPT o mayor corriente.")

    # Circuito de corriente continua (NTC 2050, sección 690)
    factor = _factor_temperatura(d["t_ambiente"])
    i_max = 1.25 * d["mod_isc"]
    r["i_dc_diseno"] = 1.25 * i_max
    agrupamiento = 1 if r["paralelo_mppt"] == 1 else .8 if r["paralelo_mppt"] <= 3 else .7
    r["dc"] = _conductor(r["i_dc_diseno"], i_max, None, d["long_dc"], d["mod_imp"], r["vmp_cadena"],
                         d["caida_dc"], factor * agrupamiento, 2, "10 AWG")
    r["fusible"] = None
    if r["paralelo_mppt"] > 2:
        r["fusible"] = _proteccion(r["i_dc_diseno"])
        if r["fusible"] > d["mod_fusible"]:
            raise ErrorDiseno(f"El fusible de cadena ({r['fusible']} A) supera el máximo del módulo "
                              f"({d['mod_fusible']:g} A).")

    # Circuitos de corriente alterna
    red = REDES[d["red"]]
    r["icc"] = _cortocircuito(d, r, red)
    seccion_min = r["icc"]["total"] * 1000 * math.sqrt(T_DESPEJE) / K_COBRE
    raiz, k = (math.sqrt(3), math.sqrt(3)) if red["fases"] == 3 else (1, 2)
    for nombre, potencia, longitud in (("ac_inv", d["inv_kw"], d["long_ac_inv"]), ("ac_gen", r["kw_ac"], d["long_ac"])):
        corriente = potencia * 1000 / (raiz * red["tension"])
        proteccion = _proteccion(1.25 * corriente)
        # RETIE 3.17.21: máximo 3 % entre el inversor y el punto de conexión
        limite = min(d["caida_ac"], 3 - r["ac_inv"]["caida"]) if nombre == "ac_gen" else d["caida_ac"]
        c = _conductor(1.25 * corriente, corriente, proteccion, longitud, corriente, red["tension"],
                       limite, factor, k, "12 AWG", seccion_min)
        r[nombre] = {**c, "corriente": corriente, "diseno": 1.25 * corriente, "proteccion": proteccion,
                     "tierra": _tierra(proteccion)}

    # Energía y área
    r["kwh_mes"] = r["kwp"] * d["hsp"] * d["pr"] * 30.4
    r["cobertura"] = 100 * r["kwh_mes"] / d["consumo"]
    r["peso"] = r["modulos"] * d["mod_peso"]
    r["area"] = r["modulos"] * d["mod_largo"] * d["mod_ancho"]
    r["planta"] = _acomodar(r["modulos"], d)
    if r["planta"]["caben"] < r["modulos"]:
        r["avisos"].append(f"En la cubierta de {d['techo_largo']:g} × {d['techo_ancho']:g} m caben "
                           f"{r['planta']['caben']} de {r['modulos']} módulos. Se necesita más área.")
    if r["kw_ac"] > 100:
        r["avisos"].append("Supera 100 kW: revisa los requisitos adicionales de conexión y protecciones "
                           "de la Resolución CREG 174 de 2021.")
    if r["kw_ac"] > 1000:
        r["avisos"].append("Supera 1 MW: deja de ser autogeneración a pequeña escala.")
    if r["serie"] == serie_min:
        r["avisos"].append("La cadena está en el mínimo de tensión MPPT: con mucho calor puede perder producción.")

    # Respaldo con baterías
    r["bateria"] = None
    if d["carga_critica"] > 0:
        necesaria = d["carga_critica"] * d["autonomia"] / 24 / (d["bat_dod"] / 100 * d["bat_eficiencia"] / 100)
        unidades = math.ceil(necesaria / d["bat_kwh"] - 1e-9)
        r["bateria"] = {"necesaria": necesaria, "unidades": unidades, "instalada": unidades * d["bat_kwh"]}
        r["avisos"].append("El respaldo exige inversor híbrido y tablero de cargas críticas. Confirma que el modelo "
                           "elegido sea compatible con la batería.")
    return r


def _acomodar(n, d):
    """Distribuye los módulos en la cubierta, en la posición en que quepan más."""
    borde, junta = d["borde"], 0.02
    util_l, util_a = d["techo_largo"] - 2 * borde, d["techo_ancho"] - 2 * borde
    opciones = []
    for x, y in ((d["mod_ancho"], d["mod_largo"]), (d["mod_largo"], d["mod_ancho"])):
        columnas = max(0, math.floor((util_l + junta) / (x + junta)))
        # Un pasillo de mantenimiento cada dos filas
        filas, alto = 0, 0.0
        while alto + y <= util_a + 1e-9:
            filas += 1
            alto += y + (junta if filas % 2 else d["pasillo"])
        opciones.append({"x": x, "y": y, "columnas": columnas, "filas": filas, "caben": columnas * filas})
    return max(opciones, key=lambda o: (min(o["caben"], n), o["y"] > o["x"]))


# ---------- Memoria ----------

def _n(valor, decimales=0):
    return f"{valor:,.{decimales}f}".replace(",", "¿").replace(".", ",").replace("¿", ".")


def memoria(d, r):
    """Memoria de cálculo en Markdown."""
    red = REDES[d["red"]]
    raiz = "√3 × " if red["fases"] == 3 else ""
    filas_ac = "\n".join(
        f"| {nombre} | {_n(c['corriente'], 1)} A | {_n(c['diseno'], 1)} A | {c['proteccion']} A | {c['calibre']} Cu | "
        f"{c['tierra']} Cu | {_n(c['caida'], 2)} % |"
        for nombre, c in (("Salida de cada inversor", r["ac_inv"]), ("Acometida general FV", r["ac_gen"])))
    bateria = "" if not r["bateria"] else f"""
## 8. Respaldo con baterías

Energía requerida = {_n(d['carga_critica'], 1)} kWh/día × {_n(d['autonomia'])} h ÷ 24 ÷ ({_n(d['bat_dod'])} % × {_n(d['bat_eficiencia'])} %) = **{_n(r['bateria']['necesaria'], 1)} kWh**.

Se instalan {r['bateria']['unidades']} baterías de {_n(d['bat_kwh'], 2)} kWh, para {_n(r['bateria']['instalada'], 1)} kWh nominales.
"""
    avisos = "\n".join(f"- {a}" for a in r["avisos"]) or "- Ninguna advertencia automática."
    fusible = (f"Se instalan fusibles gPV de {r['fusible']} A por cadena, porque hay más de dos cadenas en paralelo por MPPT."
               if r["fusible"] else "No se requieren fusibles de cadena, porque hay máximo dos cadenas en paralelo por MPPT.")
    return f"""# Memoria de cálculo del sistema solar fotovoltaico

**Proyecto:** {d['proyecto']}
**Cliente:** {d['cliente']}
**Ubicación:** {d['ubicacion']}
**Fecha:** {date.today().isoformat()}

## 1. Resumen del diseño

| Parámetro | Resultado |
|---|---|
| Potencia del generador | {_n(r['kwp'], 2)} kWp |
| Potencia nominal en AC | {_n(r['kw_ac'], 1)} kW |
| Módulos | {r['modulos']} de {_n(d['mod_wp'])} Wp |
| Inversores | {r['inversores']} de {_n(d['inv_kw'], 1)} kW |
| Configuración | {r['cadenas']} cadenas de {r['serie']} módulos |
| Producción estimada | {_n(r['kwh_mes'])} kWh/mes |
| Cobertura del consumo | {_n(r['cobertura'])} % |
| Red | {d['red']} |

## 2. Datos de entrada

| Dato | Valor |
|---|---|
| Consumo mensual | {_n(d['consumo'])} kWh |
| Cobertura buscada | {_n(d['cobertura'])} % |
| Horas de sol pico | {_n(d['hsp'], 2)} h/día |
| Rendimiento global (PR) | {_n(d['pr'], 2)} |
| Temperatura mínima / de celda / ambiente máxima | {_n(d['t_min'])} / {_n(d['t_celda'])} / {_n(d['t_ambiente'])} °C |
| Módulo: Voc / Vmp / Isc / Imp | {_n(d['mod_voc'], 1)} V / {_n(d['mod_vmp'], 1)} V / {_n(d['mod_isc'], 2)} A / {_n(d['mod_imp'], 2)} A |
| Inversor: tensión máxima / MPPT mínima | {_n(d['inv_vmax'])} V / {_n(d['inv_mppt_min'])} V |

Las horas de sol pico y los datos de los equipos deben confirmarse con una base de radiación y con las fichas técnicas definitivas.

## 3. Potencia requerida

P = consumo × cobertura ÷ (30,4 × HSP × PR)

P = {_n(d['consumo'])} × {_n(d['cobertura'] / 100, 2)} ÷ (30,4 × {_n(d['hsp'], 2)} × {_n(d['pr'], 2)}) = **{_n(r['kwp_requerido'], 2)} kWp**

## 4. Módulos en serie

- Voc con la temperatura mínima: {_n(d['mod_voc'], 1)} × [1 + {_n(d['mod_coef_voc'], 3)} % × (25 − {_n(d['t_min'])})] = {_n(r['voc_frio'], 2)} V.
- Máximo en serie: {_n(d['inv_vmax'])} ÷ {_n(r['voc_frio'], 2)} = {r['serie_max']} módulos.
- Vmp con la celda caliente: {_n(r['vmp_caliente'], 2)} V. Mínimo en serie: {r['serie_min']} módulos.
- Se adoptan **{r['serie']} módulos en serie**. Tensión máxima de la cadena: {_n(r['voc_cadena'], 1)} V.
- Relación DC/AC: {_n(r['dc_ac'], 2)}.
- Corriente de cortocircuito por MPPT: {_n(r['isc_mppt'], 1)} A, frente a {_n(d['inv_isc_mppt'], 1)} A admisibles.

## 5. Circuitos de corriente continua

- Corriente de diseño: 1,25 × 1,25 × {_n(d['mod_isc'], 2)} = {_n(r['i_dc_diseno'], 1)} A.
- Conductor: **{r['dc']['calibre']} Cu tipo fotovoltaico, 90 °C**, con ampacidad corregida de {_n(r['dc']['corregida'], 1)} A.
- Caída de tensión en {_n(d['long_dc'])} m: {_n(r['dc']['caida'], 2)} % (límite adoptado: {_n(d['caida_dc'], 1)} %).
- {fusible}
- Seccionador DC y DPS tipo 2 para una tensión no inferior a {_n(r['voc_cadena'])} V.

## 6. Circuitos de corriente alterna

I = P ÷ ({raiz}{red['tension']} V). La protección y el conductor se calculan para 1,25 × I.

| Circuito | Corriente | Diseño | Protección | Fases | Tierra | Caída |
|---|---|---|---|---|---|---|
{filas_ac}

Límite adoptado de caída de tensión en AC: {_n(d['caida_ac'], 1)} % por tramo.

## 7. Área y cargas sobre la cubierta

- Área de módulos: {_n(r['area'], 1)} m². Peso de módulos: {_n(r['peso'])} kg, sin estructura.
- Cubierta disponible: {_n(d['techo_largo'], 1)} × {_n(d['techo_ancho'], 1)} m. Capacidad estimada: {r['planta']['caben']} módulos.
- La estructura de la cubierta debe verificarla un ingeniero civil según la NSR-10.
{bateria}
## Advertencias

{avisos}

## Verificaciones pendientes antes de construir

- Dato de cortocircuito del operador de red, para confirmar la capacidad interruptiva.
- Coordinación de protecciones, sistema de puesta a tierra y evaluación de riesgo por rayos.
- Sombras, estado de la cubierta y recorrido real de canalizaciones.
- Disponibilidad de red y trámite de conexión con el operador, según la Resolución CREG 174 de 2021 y sus modificaciones.
- Certificación de producto de cada equipo y lista de los 24 puntos del RETIE, al final de esta memoria.
- Revisión y firma de un ingeniero con matrícula profesional.
"""


# ---------- Planos ----------

def _nuevo(unidades):
    doc = ezdxf.new("R2010", setup=True)
    doc.units = unidades
    for nombre, color, grosor in (("MARCO", 7, 50), ("EQUIPOS", 5, 35), ("CIRCUITO_DC", 1, 35), ("CIRCUITO_AC", 3, 35),
                                  ("TIERRA", 94, 25), ("TEXTO", 7, 18), ("MODULOS", 5, 25), ("CUBIERTA", 8, 50),
                                  ("COTAS", 6, 18)):
        doc.layers.add(nombre, color=color, lineweight=grosor)
    doc.styles.add("INTI", font="arial.ttf")
    return doc


def _texto(msp, texto, x, y, alto, al=Al.LEFT, capa="TEXTO"):
    msp.add_text(texto, height=alto, dxfattribs={"layer": capa, "style": "INTI"}).set_placement((x, y), align=al)


def _rect(msp, x, y, ancho, alto, capa):
    msp.add_lwpolyline([(x, y), (x + ancho, y), (x + ancho, y + alto), (x, y + alto)], close=True,
                       dxfattribs={"layer": capa})


def _rotulo(msp, d, titulo, numero, escala, e=1.0, x0=0.0, y0=0.0):
    """Marco A3 horizontal con rótulo. e: unidades del dibujo por milímetro de papel."""
    def p(v):
        return v * e
    _rect(msp, x0 + p(5), y0 + p(5), p(410), p(287), "MARCO")
    x, y = x0 + p(255), y0 + p(5)
    _rect(msp, x, y, p(160), p(40), "MARCO")
    for alto in (10, 20, 30):
        msp.add_line((x, y + p(alto)), (x + p(160), y + p(alto)), dxfattribs={"layer": "MARCO"})
    msp.add_line((x + p(105), y), (x + p(105), y + p(20)), dxfattribs={"layer": "MARCO"})
    izquierda = (f"INTILED S.A.S. BIC - {titulo}", f"PROYECTO: {d['proyecto']}"[:72],
                 f"CLIENTE: {d['cliente']}"[:46], f"UBICACIÓN: {d['ubicacion']}"[:46])
    for i, t in enumerate(izquierda):
        _texto(msp, t, x + p(3), y + p(33.5 - 10 * i), p(3.4 if i == 0 else 2.6))
    _texto(msp, f"PLANO: {numero}   ESC: {escala}", x + p(108), y + p(13.5), p(2.4))
    _texto(msp, f"FECHA: {date.today().isoformat()}", x + p(108), y + p(3.5), p(2.4))
    _texto(msp, "PRELIMINAR - NO APTO PARA CONSTRUCCIÓN. Requiere revisión y firma de ingeniero con matrícula.",
           x0 + p(10), y0 + p(8), p(2.6))


def _breaker(msp, x, y, capa):
    msp.add_line((x - 5, y), (x - 3, y), dxfattribs={"layer": capa})
    msp.add_arc((x, y), 3, 20, 160, dxfattribs={"layer": capa})
    msp.add_line((x + 3, y), (x + 5, y), dxfattribs={"layer": capa})
    for s in (-3, 3):
        msp.add_circle((x + s, y), .5, dxfattribs={"layer": capa})


def _seccionador(msp, x, y, capa):
    msp.add_line((x - 5, y), (x - 3, y), dxfattribs={"layer": capa})
    msp.add_line((x - 3, y), (x + 2.4, y + 3.2), dxfattribs={"layer": capa})
    msp.add_line((x + 3, y), (x + 5, y), dxfattribs={"layer": capa})
    for s in (-3, 3):
        msp.add_circle((x + s, y), .5, dxfattribs={"layer": capa})


def _dps(msp, x, y, capa):
    """Protección contra sobretensiones, derivada hacia abajo a tierra."""
    msp.add_line((x, y), (x, y - 5), dxfattribs={"layer": capa})
    _rect(msp, x - 2, y - 11, 4, 6, "EQUIPOS")
    msp.add_line((x - 2, y - 11), (x + 2, y - 5), dxfattribs={"layer": "EQUIPOS"})
    msp.add_line((x, y - 11), (x, y - 14), dxfattribs={"layer": "TIERRA"})
    for i, w in enumerate((3, 2, 1)):
        msp.add_line((x - w, y - 14 - i), (x + w, y - 14 - i), dxfattribs={"layer": "TIERRA"})


def plano_planta(d, r):
    """Distribución de módulos, rutas de cable y equipos, en metros."""
    doc = _nuevo(ezdxf.units.M)
    msp = doc.modelspace()
    largo, ancho, p = d["techo_largo"], d["techo_ancho"], r["planta"]
    escala = next((e for e in (20, 25, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500, 750, 1000, 1500, 2000, 5000)
                   if largo * 1000 / e <= 340 and ancho * 1000 / e <= 155), 10000)
    e = escala / 1000  # metros por milímetro de papel
    x0 = -(420 * e - largo) / 2
    y0 = -(108 * e + (155 * e - ancho) / 2)
    _rotulo(msp, d, "PLANTA DE CUBIERTA Y RUTAS", "E-02", f"1:{escala} (A3)", e, x0, y0)
    _rect(msp, 0, 0, largo, ancho, "CUBIERTA")
    borde = d["borde"]
    ruta_dc, ruta_t = (borde * .6, borde * .3) if borde >= .2 else (-3 * e, -5 * e)
    puestos, y, filas = 0, borde, []
    for fila in range(p["filas"]):
        en_fila = min(p["columnas"], r["modulos"] - puestos)
        if en_fila <= 0:
            break
        for col in range(en_fila):
            x = borde + col * (p["x"] + .02)
            _rect(msp, x, y, p["x"], p["y"], "MODULOS")
            cadena, posicion = divmod(puestos, r["serie"])
            alto = min(min(p["x"], p["y"]) * .2, p["x"] / 5.6, 3 * e)
            _texto(msp, f"C{cadena + 1}-{posicion + 1}", x + p["x"] / 2, y + p["y"] * .6, alto, Al.CENTER)
            puestos += 1
        fin = borde + en_fila * (p["x"] + .02)
        filas.append(y)
        for capa, xr, dy in (("CIRCUITO_DC", ruta_dc, .3), ("TIERRA", ruta_t, .2)):
            msp.add_line((xr, y + p["y"] * dy), (fin, y + p["y"] * dy), dxfattribs={"layer": capa})
        y += p["y"] + (.02 if fila % 2 == 0 else d["pasillo"])

    # Bajada a los equipos, dibujados debajo de la cubierta
    base = -9 * e
    ultimo = filas[-1] + p["y"]
    for capa, xr, dy in (("CIRCUITO_DC", ruta_dc, .3), ("TIERRA", ruta_t, .2)):
        msp.add_line((xr, filas[-1] + p["y"] * dy), (xr, base), dxfattribs={"layer": capa})
    equipos = [f"CAJA DC ({r['inversores']})", f"INVERSOR ({r['inversores']})", "TABLERO FV", "TABLERO GENERAL"]
    xe = ruta_t - 4 * e
    for i, nombre in enumerate(equipos):
        _rect(msp, xe + 62 * e * i, base - 11 * e, 40 * e, 11 * e, "EQUIPOS")
        _texto(msp, nombre, xe + (62 * i + 20) * e, base - 6.6 * e, 2.4 * e, Al.CENTER)
        if i < 3:
            capa = "CIRCUITO_DC" if i == 0 else "CIRCUITO_AC"
            msp.add_line((xe + (62 * i + 40) * e, base - 5.5 * e), (xe + 62 * (i + 1) * e, base - 5.5 * e), dxfattribs={"layer": capa})
            largo_tramo = (d["long_dc"], d["long_ac_inv"], d["long_ac"])[i]
            _texto(msp, f"{largo_tramo:g} m".replace(".", ",") + (" desde módulos" if i == 0 else ""), xe + (62 * i + 51) * e, base - 4 * e, (1.7 if i == 0 else 2.1) * e, Al.CENTER)

    estilo = doc.dimstyles.duplicate_entry("EZDXF", "INTI_COTA")
    estilo.dxf.dimtxt, estilo.dxf.dimasz, estilo.dxf.dimexe = 2.6 * e, 2 * e, 1.2 * e
    estilo.dxf.dimexo, estilo.dxf.dimgap, estilo.dxf.dimscale = 1 * e, .8 * e, 1
    estilo.dxf.dimlfac, estilo.dxf.dimdec, estilo.dxf.dimzin, estilo.dxf.dimdsep = 1, 2, 0, ord(",")
    fin_x = borde + p["columnas"] * (p["x"] + .02) - .02
    cotas = [((0, ancho + 13 * e), (0, ancho), (largo, ancho), 0), ((-13 * e, 0), (0, 0), (0, ancho), 90),
             ((0, ancho + 6 * e), (borde, ultimo), (min(fin_x, borde + r["modulos"] * (p["x"] + .02) - .02), ultimo), 0),
             ((largo + 7 * e, 0), (largo, filas[0]), (largo, filas[0] + p["y"]), 90)]
    if len(filas) > 2:
        cotas.append(((largo + 7 * e, 0), (largo, filas[1] + p["y"]), (largo, filas[2]), 90))
    for base_cota, p1, p2, angulo in cotas:
        msp.add_linear_dim(base=base_cota, p1=p1, p2=p2, angle=angulo, dimstyle="INTI_COTA", dxfattribs={"layer": "COTAS"}).render()

    # Norte y convenciones
    xn, yn = x0 + 398 * e, y0 + 262 * e
    msp.add_line((xn, yn), (xn, yn + 16 * e), dxfattribs={"layer": "TEXTO"})
    msp.add_lwpolyline([(xn - 2.5 * e, yn + 10 * e), (xn, yn + 16 * e), (xn + 2.5 * e, yn + 10 * e)], dxfattribs={"layer": "TEXTO"})
    _texto(msp, "N", xn, yn + 18 * e, 3.4 * e, Al.CENTER)
    _texto(msp, "por confirmar", xn, yn - 4 * e, 2 * e, Al.CENTER)
    for i, (capa, t) in enumerate((("CIRCUITO_DC", "Ruta de conductores DC en canalización metálica"),
                                   ("TIERRA", "Conductor de tierra de marcos y estructura"), ("CIRCUITO_AC", "Circuitos en corriente alterna"))):
        yy = y0 + (70 - 5.5 * i) * e
        msp.add_line((x0 + 12 * e, yy), (x0 + 26 * e, yy), dxfattribs={"layer": capa})
        _texto(msp, t, x0 + 29 * e, yy - .9 * e, 2.4 * e)
    lineas = [f"{puestos} módulos dibujados de {r['modulos']} requeridos ({_n(d['mod_wp'])} Wp, "
              f"{_n(d['mod_largo'], 3)} x {_n(d['mod_ancho'], 3)} m). C1-1: cadena 1, módulo 1.",
              f"Retiro del borde: {_n(borde, 2)} m. Pasillo de mantenimiento cada dos filas: {_n(d['pasillo'], 2)} m.",
              f"Carga de módulos: {_n(r['peso'] / r['area'], 1)} kg/m², sin estructura. La cubierta la verifica un ingeniero civil.",
              "Equipos y rutas son esquemáticos. Verificar en sitio medidas, orientación, sombras y obstáculos."]
    for i, t in enumerate(lineas):
        _texto(msp, t, x0 + 12 * e, y0 + (50 - 6 * i) * e, 2.5 * e)
    return doc


def _preparar_letras():
    """Usa las letras que trae matplotlib: el servidor puede no tener ninguna instalada."""
    global _letras_listas
    if _letras_listas:
        return
    import matplotlib
    from ezdxf.fonts import fonts
    fonts.font_manager.clear()
    fonts.font_manager.build([os.path.join(matplotlib.get_data_path(), "fonts", "ttf")], support_dirs=False)
    _letras_listas = True


_letras_listas = False


def exportar(doc):
    """Devuelve el plano en DXF (para AutoCAD), PDF y PNG."""
    import matplotlib
    matplotlib.use("Agg")
    _preparar_letras()
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.config import BackgroundPolicy, Configuration, LineweightPolicy
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from matplotlib.figure import Figure

    texto = io.StringIO()
    doc.write(texto)
    figura = Figure(figsize=(420 / 25.4, 297 / 25.4))
    ejes = figura.add_axes([0, 0, 1, 1])
    config = Configuration(background_policy=BackgroundPolicy.WHITE, lineweight_policy=LineweightPolicy.ABSOLUTE,
                           lineweight_scaling=1.6)
    contexto, espacio = RenderContext(doc), doc.modelspace()
    contexto.set_current_layout(espacio)
    propiedades = contexto.current_layout_properties
    propiedades.set_colors("#FFFFFF")  # sobre papel blanco, lo "blanco" de AutoCAD sale negro
    Frontend(contexto, MatplotlibBackend(ejes), config=config).draw_layout(
        espacio, finalize=True, layout_properties=propiedades)
    marco = max((p for p in espacio.query('LWPOLYLINE[layer=="MARCO"]')),
                key=lambda p: max(v[0] for v in p) - min(v[0] for v in p))
    xs, ys = [v[0] for v in marco], [v[1] for v in marco]
    margen = (max(xs) - min(xs)) * 5 / 410
    ejes.set_xlim(min(xs) - margen, max(xs) + margen)
    ejes.set_ylim(min(ys) - margen, max(ys) + margen)
    figura.set_size_inches(420 / 25.4, 297 / 25.4)
    salida = {"dxf": texto.getvalue().encode("utf-8")}
    for formato in ("pdf", "png"):
        b = io.BytesIO()
        figura.savefig(b, format=formato, dpi=130)
        salida[formato] = b.getvalue()
    return salida


DATOS_EJEMPLO = {
    "proyecto": "Sistema solar fotovoltaico", "cliente": "[POR CONFIRMAR]", "ubicacion": "Pasto, Nariño",
    "consumo": 1500.0, "cobertura": 100.0, "hsp": 4.0, "pr": 0.78, "t_min": 2.0, "t_celda": 65.0, "t_ambiente": 40.0,
    "mod_wp": 585.0, "mod_voc": 52.0, "mod_vmp": 43.5, "mod_isc": 14.2, "mod_imp": 13.45, "mod_coef_voc": 0.25,
    "mod_coef_p": 0.30, "mod_largo": 2.278, "mod_ancho": 1.134, "mod_peso": 28.0, "mod_fusible": 30.0,
    "inv_kw": 10.0, "inv_vmax": 600.0, "inv_mppt_min": 120.0, "inv_mppt": 3, "inv_cadenas_mppt": 1,
    "inv_isc_mppt": 20.0, "dc_ac_max": 1.3, "red": "Trifásica 208/120 V",
    "long_dc": 25.0, "long_ac_inv": 5.0, "long_ac": 20.0, "caida_dc": 2.0, "caida_ac": 2.0,
    "techo_largo": 15.0, "techo_ancho": 10.0, "borde": 0.5, "pasillo": 0.6,
    "trafo_kva": 75.0, "trafo_z": 4.0, "cal_acometida": "2/0 AWG", "long_acometida": 15.0,
    "principal": 150.0, "barraje": 225.0, "resistividad": 100.0, "ng": 1.0, "altura": 6.0,
    "carga_critica": 0.0, "autonomia": 12.0, "bat_kwh": 5.12, "bat_dod": 90.0, "bat_eficiencia": 92.0,
}
