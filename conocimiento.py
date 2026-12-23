"""Base de conocimiento: guarda documentos y lecciones, y busca en ellos.

Se guarda en un repositorio PRIVADO de GitHub, aparte del repositorio de la aplicación.
Cada elemento es un archivo JSON dentro de la carpeta de su especialista.
"""

import base64
import json
import math
import re
import unicodedata
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

import requests

API = "https://api.github.com"
GENERAL = "general"  # lo que consultan todos los especialistas


class ErrorConocimiento(Exception):
    """Error con un mensaje listo para mostrar al usuario."""


def nuevo(tipo, nombre, texto):
    """tipo: "doc" (documento) o "lec" (lección)."""
    return {
        "id": uuid.uuid4().hex[:10], "tipo": tipo, "nombre": nombre, "texto": texto,
        "fecha": datetime.now(ZoneInfo("America/Bogota")).strftime("%Y-%m-%d"),
    }


# ---------- Almacenamiento en GitHub ----------

def _pedir(metodo, token, ruta, **opciones):
    try:
        r = requests.request(
            metodo, f"{API}/repos/{ruta}", timeout=30,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
            **opciones,
        )
    except requests.RequestException as error:
        raise ErrorConocimiento("No hay conexión con GitHub. Intenta de nuevo.") from error
    if r.status_code == 404:
        return None
    if r.status_code == 401:
        raise ErrorConocimiento("GitHub rechazó GITHUB_TOKEN. Puede estar vencido o mal copiado.")
    if r.status_code == 403:
        raise ErrorConocimiento("El token de GitHub no tiene permiso. Debe permitir Contents: Read and write.")
    if r.status_code in (409, 422):
        raise ErrorConocimiento("GitHub estaba guardando otro cambio. Intenta de nuevo.")
    if not r.ok:
        raise ErrorConocimiento(f"GitHub respondió con un error ({r.status_code}). Intenta de nuevo.")
    return r.json()


def comprobar(token, repo):
    """Verifica que el repositorio exista y sea privado."""
    datos = _pedir("GET", token, repo)
    if datos is None:
        raise ErrorConocimiento(f"No encuentro el repositorio {repo}, o el token no tiene acceso a él.")
    if not datos.get("private"):
        raise ErrorConocimiento(f"El repositorio {repo} es público. Hazlo privado antes de guardar información.")


@lru_cache(maxsize=2000)
def _leer(token, repo, sha):
    datos = _pedir("GET", token, f"{repo}/git/blobs/{sha}")
    if datos is None:
        raise ErrorConocimiento("Un elemento cambió mientras se leía. Recarga la página.")
    return base64.b64decode(datos["content"]).decode("utf-8")


def listar(token, repo, seccion):
    archivos = _pedir("GET", token, f"{repo}/contents/{seccion}") or []
    archivos = [a for a in archivos if a["name"].endswith(".json")]

    def abrir(a):
        return {**json.loads(_leer(token, repo, a["sha"])), "ruta": a["path"], "sha": a["sha"]}

    with ThreadPoolExecutor(8) as grupo:
        return list(grupo.map(abrir, archivos))


def guardar(token, repo, seccion, elemento, anterior=None):
    """Guarda un elemento. Si se pasa `anterior`, lo reemplaza."""
    cuerpo = {
        "message": f"Conocimiento {seccion}: guardar {elemento['nombre']}"[:200],
        "content": base64.b64encode(json.dumps(elemento, ensure_ascii=False).encode()).decode(),
    }
    ruta = f"{seccion}/{elemento['tipo']}-{elemento['id']}.json"
    if anterior:
        ruta, cuerpo["sha"] = anterior["ruta"], anterior["sha"]
    if _pedir("PUT", token, f"{repo}/contents/{ruta}", json=cuerpo) is None:
        raise ErrorConocimiento("El token de GitHub no tiene permiso para guardar en ese repositorio.")


def eliminar(token, repo, elemento):
    _pedir("DELETE", token, f"{repo}/contents/{elemento['ruta']}", json={
        "message": f"Conocimiento: eliminar {elemento['nombre']}"[:200], "sha": elemento["sha"],
    })


# ---------- Búsqueda ----------

VACIAS = set("a al ante con como cual cuales de del donde el ella en entre es esta este esto fue ha hay la las le lo "
             "los mas me mi muy no nos o para pero por que se segun ser si sin sobre son su sus te tu un una uno y ya "
             "dame dime haz hacer quiero necesito favor".split())


def _palabras(texto):
    plano = unicodedata.normalize("NFD", texto.lower())
    plano = "".join(c for c in plano if not unicodedata.combining(c))
    salida = []
    for p in re.findall(r"[a-z0-9]+", plano):
        if p in VACIAS:
            continue
        if len(p) > 4 and p.endswith("es"):
            p = p[:-2]
        elif len(p) > 3 and p[-1] in "aeos":
            p = p[:-1]
        salida.append(p)
    return salida


@lru_cache(maxsize=500)
def _fragmentos(nombre, texto, tamano=1200):
    """Parte un texto en fragmentos que recuerdan su página u hoja."""
    salida, lugar, actual = [], "", ""

    def cerrar():
        nonlocal actual
        if actual.strip():
            cuerpo = actual.strip()
            salida.append((nombre, lugar, cuerpo, Counter(_palabras(f"{nombre} {cuerpo}"))))
        actual = ""

    for linea in texto.splitlines():
        if m := re.fullmatch(r"\[((?:Página|Hoja) .+)\]", linea.strip()):
            cerrar()
            lugar = m[1]
            continue
        for i in range(0, len(linea) or 1, tamano):
            trozo = linea[i:i + tamano]
            if len(actual) + len(trozo) > tamano:
                cerrar()
            actual += trozo + "\n"
    cerrar()
    return salida


def buscar(consulta, documentos, limite):
    """Devuelve los fragmentos más relacionados (BM25) sin pasar de `limite` caracteres.

    documentos: lista de (nombre, texto). Devuelve [(nombre, lugar, cuerpo)] en orden de relevancia.
    """
    todos = [f for nombre, texto in documentos for f in _fragmentos(nombre, texto)]
    if not todos:
        return []
    buscadas = set(_palabras(consulta))
    largo_medio = sum(sum(f[3].values()) for f in todos) / len(todos) or 1
    peso = {}
    for p in buscadas:
        n = sum(1 for f in todos if p in f[3])
        peso[p] = math.log(1 + (len(todos) - n + 0.5) / (n + 0.5))
    puntuados = []
    for orden, (nombre, lugar, cuerpo, cuenta) in enumerate(todos):
        largo = sum(cuenta.values())
        puntos = sum(
            peso[p] * cuenta[p] * 2.5 / (cuenta[p] + 1.5 * (0.25 + 0.75 * largo / largo_medio))
            for p in buscadas if p in cuenta
        )
        if puntos:
            puntuados.append((-puntos, orden, nombre, lugar, cuerpo))
    elegidos, usado = [], 0
    for _, _, nombre, lugar, cuerpo in sorted(puntuados):
        costo = len(cuerpo) + len(nombre) + len(lugar) + 20
        if usado + costo > limite:
            break
        elegidos.append((nombre, lugar, cuerpo))
        usado += costo
    return elegidos


def armar_contexto(consulta, adjuntos, base, limite):
    """Prepara los documentos para una IA. Devuelve (texto, fuentes, completo).

    Lo adjunto en el chat tiene prioridad. Lo que cabe va entero; lo demás, por fragmentos.
    """
    partes, fuentes, completo = [], [], True
    disponible = limite
    for titulo, documentos in (("ADJUNTO", adjuntos), ("BASE DE CONOCIMIENTO", base)):
        if not documentos:
            continue
        cupo = disponible
        if titulo == "ADJUNTO" and base:
            cupo = int(limite * 0.7)
        if sum(len(t) + len(n) + 40 for n, t in documentos) <= cupo:
            nuevas = [f"=== {titulo}: {n} ===\n{t}" for n, t in documentos]
            fuentes += [n for n, _ in documentos]
        else:
            completo = False
            hallados = buscar(consulta, documentos, cupo)
            if not hallados and titulo == "ADJUNTO":  # p. ej. "resume esto": va el comienzo
                parte = cupo // len(documentos)
                hallados = [(n, "comienzo", t[:parte]) for n, t in documentos]
            nuevas = [f"=== {titulo}: {n}{', ' + l if l else ''} (fragmento) ===\n{c}" for n, l, c in hallados]
            fuentes += [f"{n}, {l}" if l else n for n, l, _ in hallados]
        partes += nuevas
        disponible -= sum(len(p) + 2 for p in nuevas)
    return "\n\n".join(partes), list(dict.fromkeys(fuentes)), completo
