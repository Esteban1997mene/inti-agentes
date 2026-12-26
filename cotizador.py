"""Cotización al cliente con los materiales del diseño y los precios reales que consigue Compras.

Ningún valor se inventa. Cada uno sale de una oferta publicada, de una cotización recibida o de la
lista de precios de Intiled; lo demás queda por cotizar.
"""

import re
import uuid
from datetime import date

import streamlit as st

import automatico
import compras
import conocimiento as base
import proveedores
import retie

estado = st.session_state
LISTA = "Lista de precios de Intiled"


def clave(texto):
    return re.sub(r"[^a-z0-9/]+", " ", compras.plano(texto)).strip()


def pide_cotizar(texto, hay_diseno, contexto=""):
    """True si pide armar la cotización de un sistema o de una lista de equipos."""
    t = compras.plano(texto)
    if not re.search(r"\bcotiza\w*|\bcotice\w*|\bpresupuesto", t) or re.search(
            r"\b(adjunt\w*|revis\w*|compar\w*|explic\w*|estructura|formato|plantilla|que es|que falta|como se|redact\w*|correo|carta)\b", t):
        return False
    if not re.search(r"\b(haz\w*|haga\w*|hacer|elabor\w*|prepar\w*|gener\w*|dame|deme|necesito|quiero|arma\w*|actualiz\w*|cotiza|cotizame|cotice|calcul\w*|saca\w*|entrega\w*)\b", t):
        return False
    if _equipos(texto):
        return True
    return hay_diseno and bool(re.search(r"sistema|diseno|solar|fotovolt|kwp|\bes[ea]\b|anterior|proyecto|actualiz", t))


def partir(texto):
    """Separa "diseña… y haz la cotización…" en (diseño, cotización). None si el mensaje no trae las dos cosas."""
    trozos = [t.strip() for t in re.split(r"\n+|(?<=[a-záéíóú0-9)])\.\s+(?=[A-ZÁÉÍÓÚ¿])|(?:,?\s+y|,|;)\s+(?:luego |después |tambi[eé]n )?(?=(?:haz|hazme|dame|prepara|cot[ií]za\w*|elabora|genera|calcula|entrega\w*)\b[^,.;\n]*(?:cotiza|presupuest))", texto, flags=re.I) if t.strip()]
    cotiza = [t for t in trozos if pide_cotizar(t + " del sistema", True)]
    diseno = " ".join(t for t in trozos if t not in cotiza).strip()
    if not cotiza or not re.search(automatico._PIDE, compras.plano(diseno)) or not automatico.parece_pedido(diseno, False):
        return None
    return diseno, " ".join(cotiza)


def _equipos(texto):
    """Equipos escritos en el mensaje: solo si traen cantidad y son de una familia conocida."""
    limpio = re.sub(r"\b(?:para|al|a) (?:el|un|la|mi) cliente\b|\bcon aiu.*$|\baiu\b.*$|\bpresupuesto\b", " ", texto, flags=re.I)
    return [i for i in compras.leer_lista(limpio) if compras.familia(i["equipo"]) and compras.medidas(i["equipo"])
            and re.search(rf"\b{i['cantidad']}\b|\bun[ao]?\b|\bdos\b|\btres\b", limpio)] if re.search(r"\d+\s+[a-záéíóú]{4,}", limpio, re.I) else []


def leer_aiu(texto):
    m = re.search(r"aiu\D{0,12}(\d{1,2}(?:[.,]\d)?)\s*%?\s*[-/, y]+\s*(\d{1,2}(?:[.,]\d)?)\s*%?\s*[-/, y]+\s*(\d{1,2}(?:[.,]\d)?)", compras.plano(texto))
    return tuple(float(x.replace(",", ".")) for x in m.groups()) if m else (10.0, 5.0, 5.0) if re.search(r"\baiu\b", compras.plano(texto)) else None


def del_diseno(s):
    """Partidas del diseño: [{descripcion, unidad, cantidad, busca}]. `busca` es None si no hay un precio público comparable."""
    d, r, x = s["d"], s["r"], s["x"]
    fases = "trifásico" if "Trif" in d["red"] else "monofásico"
    salida = []
    for nombre, detalle, cantidad, unidad in retie.materiales(d, r, x):
        busca = None
        if nombre == "Módulo fotovoltaico":
            busca = f"panel solar {d['mod_wp']:g} W"
        elif nombre.startswith("Inversor de"):
            busca = f"inversor on grid {fases} {d['inv_kw']:g} kW {proveedores.tension(d)}"
        elif nombre == "Cable fotovoltaico Cu":
            busca = f"cable solar {detalle.split(',')[0]}"
        elif nombre.startswith("Cable Cu"):
            busca = f"cable cobre THHN {detalle.split(' (')[0]}"
        elif nombre.startswith("Interruptor"):
            busca = f"breaker {fases if fases == 'trifásico' else 'bipolar'} {detalle.split(', ')[1]}"
        elif nombre.startswith("Rótulos"):
            detalle = "según plano E-05"
        salida.append({"descripcion": f"{nombre}, {detalle}", "unidad": unidad, "cantidad": cantidad, "busca": busca})
    if r.get("bateria"):
        salida.append({"descripcion": "Banco de baterías, según memoria de cálculo", "unidad": "gl", "cantidad": 1, "busca": None})
    ciudad = d.get("ubicacion") or "la obra"
    salida += [{"descripcion": t, "unidad": "gl", "cantidad": 1, "busca": None, "servicio": True} for t in (
        f"Estructura de soporte para {r['modulos']} módulos, con anclajes", "Mano de obra de instalación, pruebas y puesta en marcha",
        f"Transporte de equipos a {ciudad}", "Certificación RETIE e inspección", "Trámite de conexión ante el operador de red")]
    salida[-5]["servicio"] = False  # la estructura sí se le pide al proveedor
    return salida


# ---------- Lista propia ----------

def escribir_lista(precios):
    return "# Lista de precios de Intiled\n\nFormato: descripción | unidad | valor unitario | fecha\n\n" + "\n".join(
        f"{str(d).replace('|', '/')} | {u} | {v:.0f} | {f}" for d, u, v, f in precios.values())


def lista_propia(ctx):
    """{clave: (descripción, unidad, valor, fecha)} de la lista guardada en Conocimiento."""
    precios = {}
    try:
        documentos = ctx.conocimiento_de("financiero")[0]
    except base.ErrorConocimiento:
        return precios
    for nombre, texto in documentos:
        if nombre.startswith(LISTA):
            for linea in texto.splitlines():
                if m := re.fullmatch(r"\s*(.+?)\s*\|\s*(.*?)\s*\|\s*(\d+(?:\.\d+)?)\s*\|\s*(\d{4}-\d\d-\d\d)\s*", linea):
                    precios[clave(m[1])] = (m[1], m[2], float(m[3]), m[4])
    return precios


# ---------- Precio de cada partida ----------

def precio_unitario(oferta, unidad, con_aiu):
    """(valor por unidad, aclaración) o (None, motivo). Cuida que un rollo no se cotice como un metro."""
    valor, notas = oferta["precio"], []
    if unidad == "m":
        t = compras.plano(oferta["producto"])
        rollo = re.search(r"(?:rollo|carrete|bobina|x|por)\D{0,8}(\d{2,4})\s*(?:m\b|mts?\b|metros)", t)
        if rollo and int(rollo[1]) >= 10:
            valor /= int(rollo[1])
            notas.append(f"rollo de {rollo[1]} m")
        elif re.search(r"rollo|carrete|bobina", t):
            return None, "se vende por rollo y no dice cuántos metros"
        elif not re.search(r"\b(?:x|por) metro\b|\bmetro\b", t):
            if valor > 25_000:
                return None, "no dice si el precio es por metro o por rollo"
            notas.append("se asume por metro: confírmalo")
    if oferta["iva"] == "Más IVA" and con_aiu:
        valor *= 1.19
        notas.append("incluye el IVA del proveedor")
    elif oferta["iva"] == "Más IVA":
        notas.append("sin IVA")
    elif oferta["iva"] == "Por confirmar":
        notas.append("IVA por confirmar")
    return round(valor), ", ".join(notas)


def cotizar(ctx, texto):
    """Arma la cotización, la deja en estado.cotizacion y devuelve el mensaje para el chat."""
    aiu, escritos = leer_aiu(texto), _equipos(texto)
    s = estado.get("solar")
    if escritos:
        partidas = [{"descripcion": i["equipo"][:1].upper() + i["equipo"][1:], "unidad": "m" if compras.familia(i["equipo"])[0] == "cable" else "un",
                     "cantidad": i["cantidad"], "busca": i["equipo"]} for i in escritos]
        titulo = "de los equipos que pediste"
    else:
        partidas, titulo = del_diseno(s), f"del sistema de {s['r']['kwp']:.2f} kWp".replace(".", ",")
    # Lo que Compras ya consultó, o las cotizaciones que recibió, no se vuelve a buscar.
    previa = estado.get("compra")
    ofertas = {i["equipo"]: o for i, o in zip(previa["items"], previa["ofertas"]) if o} if previa else {}
    buscar = {}
    for p in partidas:
        if p["busca"]:
            buscar[p["busca"]] = buscar.get(p["busca"], 0) + p["cantidad"]
    nuevos = [{"equipo": e, "cantidad": c} for e, c in buscar.items() if e not in ofertas]
    notas = list(previa["notas"]) if previa and not nuevos else []
    if nuevos:
        with st.status("Compras está buscando precios reales…") as avance:
            halladas, notas = compras.buscar(nuevos, proveedores.directorio(ctx), ctx.buscadoras(), lambda t: avance.update(label=f"Compras: {t[:1].lower()}{t[1:]}"), 2)
            avance.update(label="Compras terminó la búsqueda", state="complete")
        ofertas.update({i["equipo"]: o for i, o in zip(nuevos, halladas)})
    estado.compra = {"id": uuid.uuid4().hex[:8], "items": [{"equipo": e, "cantidad": c} for e, c in buscar.items()], "ofertas": [ofertas[e] for e in buscar],
                     "notas": notas, "requisitos": "", "ciudad": (s["d"]["ubicacion"] if s and not escritos else "") or "Pasto", "fecha": "", "iva": 19.0,
                     "dia": date.today().isoformat()}
    propios, items = lista_propia(ctx), []
    for p in partidas:
        valor, soporte = None, ""
        if p["busca"]:
            motivo = "ninguna tienda publica precio con existencias"
            for o in compras.evaluar(ofertas[p["busca"]], buscar[p["busca"]], equipo=p["busca"]):
                if o["puntaje"] is None:
                    continue
                valor, detalle = precio_unitario(o, p["unidad"], bool(aiu))
                if valor:
                    dudas = [x for x in o["pendiente"] if x == "voltaje de la red" or x.startswith("precio muy bajo")]
                    soporte = f"Compras: {o['proveedor']}" + (f" ({detalle})" if detalle else "") + (f". Verifica: {'; '.join(dudas)}" if dudas else "")
                    break
                motivo = f"{o['proveedor']} {detalle}"
            if not valor:
                soporte = f"Por cotizar: {motivo}"
        if not valor and (propio := propios.get(clave(p["descripcion"]))):
            valor, soporte = propio[2], f"Lista de Intiled, {propio[3]}" + (". Valor global: ajústalo a este proyecto" if p["unidad"] == "gl" else "")
        items.append({"descripcion": p["descripcion"], "unidad": p["unidad"], "cantidad": float(p["cantidad"]), "valor": valor,
                      "soporte": soporte or "Por cotizar: escríbelo o pídelo a un proveedor"})
    estado.compra["adicionales"] = [{"equipo": p["descripcion"], "cantidad": f"{p['cantidad']} {p['unidad']}"} for p, i in zip(partidas, items)
                                    if not i["valor"] and not p["busca"] and not p.get("servicio")]
    estado.cotizacion = {"id": uuid.uuid4().hex[:8], "items": items, "aiu": aiu}
    return {"rol": "assistant", "revisiones": [], "cotizacion": estado.cotizacion["id"], "texto": _mensaje(titulo, items, aiu, notas)}


def _mensaje(titulo, items, aiu, notas):
    pesos = proveedores.pesos
    listos = [i for i in items if i["valor"]]
    faltan = [i for i in items if not i["valor"]]
    n = lambda v: f"{v:g}".replace(".", ",")
    partes = [f"Preparé la cotización {titulo} con precios de hoy. **{len(listos)} de {len(items)} partidas ya tienen valor.**"]
    if listos:
        partes.append("| Partida | Cantidad | Valor unitario | Subtotal | De dónde sale |\n|---|---|---|---|---|\n" + "\n".join(
            f"| {i['descripcion']} | {n(i['cantidad'])} {i['unidad']} | {pesos(i['valor'])} | {pesos(i['cantidad'] * i['valor'])} | {i['soporte']} |" for i in listos))
    directo = sum(round(i["cantidad"] * i["valor"]) for i in listos)
    if faltan:
        partes.append(f"**Suma parcial: {pesos(directo)}.** No es el total: falta el valor de estas partidas.")
        partes.append("\n".join(f"- {i['descripcion']} ({n(i['cantidad'])} {i['unidad']})" + (f": {i['soporte'].removeprefix('Por cotizar: ')}" if "escríbelo" not in i["soporte"] else "") for i in faltan))
    elif aiu:
        a, im, u = (round(directo * p / 100) for p in aiu)
        iva = round(u * .19)
        partes.append(f"| Resumen | Valor |\n|---|---|\n| Costo directo | {pesos(directo)} |\n| Administración ({n(aiu[0])} %) | {pesos(a)} |\n| Imprevistos ({n(aiu[1])} %) | {pesos(im)} |\n"
                      f"| Utilidad ({n(aiu[2])} %) | {pesos(u)} |\n| IVA del 19 % sobre la utilidad | {pesos(iva)} |\n| **Total** | **{pesos(directo + a + im + u + iva)}** |")
    else:
        partes.append(f"**Costo directo: {pesos(directo)}**, sin AIU ni el IVA de la venta.")
    partes.append("Los precios son los publicados por cada proveedor y **no incluyen envío**. Confírmalos con una cotización formal antes de ofrecerle un valor al cliente."
                  + (" Escribe los que falten en Excel: INTI puede recordarlos para la próxima." if faltan else ""))
    return "\n\n".join(partes + [f":gray[{x}]" for x in notas[:2]])
