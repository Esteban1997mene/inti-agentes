"""Usuarios de INTI: quién entra y qué puede usar.

Se guardan en el mismo repositorio PRIVADO del conocimiento. Las contraseñas nunca se guardan:
solo una huella (scrypt con sal) que no permite recuperarlas.
"""

import base64
import hashlib
import hmac
import json
import re
import secrets
import time

import conocimiento as base

CARPETA = "usuarios"
ARCHIVO = f"{CARPETA}/usuarios.json"
PRINCIPAL = "admin"  # entra con la clave de los Secrets y siempre es administrador
ROLES = {"usuario": "Usuario", "admin": "Administrador"}
INTENTOS, ESPERA = 5, 300
_fallos = {}


class ErrorUsuario(Exception):
    """Mensaje listo para mostrar."""


def huella(clave, sal=None):
    sal = sal or secrets.token_bytes(16)
    return f"scrypt${sal.hex()}${hashlib.scrypt(clave.encode(), salt=sal, n=2**14, r=8, p=1).hex()}"


_FALSA = huella(secrets.token_hex(8))


def coincide(clave, guardada):
    try:
        return hmac.compare_digest(huella(clave, bytes.fromhex(guardada.split("$")[1])), guardada)
    except (IndexError, ValueError):
        return False


def clave_temporal():
    """Contraseña fácil de dictar, sin letras que se confundan."""
    return "-".join("".join(secrets.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(4)) for _ in range(3))


def leer(token, repo):
    """(usuarios, versión del archivo). usuarios: {usuario: {nombre, rol, areas, ensena, activo, clave, cambiar}}."""
    for a in base._pedir("GET", token, f"{repo}/contents/{CARPETA}") or []:
        if a["path"] == ARCHIVO:
            return json.loads(base._leer(token, repo, a["sha"])), a["sha"]
    return {}, None


def cambiar(token, repo, accion):
    """Lee la versión más reciente, aplica accion(usuarios) y guarda."""
    base.comprobar(token, repo)  # nunca en un repositorio público
    usuarios, version = leer(token, repo)
    accion(usuarios)
    cuerpo = {"message": "Usuarios de INTI: actualizar", "content": base64.b64encode(json.dumps(usuarios, ensure_ascii=False, indent=1).encode()).decode()}
    if version:
        cuerpo["sha"] = version
    if base._pedir("PUT", token, f"{repo}/contents/{ARCHIVO}", json=cuerpo) is None:
        raise base.ErrorConocimiento("El token de GitHub no tiene permiso para guardar en ese repositorio.")


def revisar_clave(clave):
    if len(clave) < 8:
        raise ErrorUsuario("La contraseña debe tener al menos 8 caracteres.")


def preparar(usuario, nombre, rol, areas, ensena, areas_validas):
    """Valida los datos escritos en el formulario y los devuelve limpios."""
    usuario, nombre = usuario.strip().lower(), nombre.strip()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,29}", usuario):
        raise ErrorUsuario("El usuario debe tener de 3 a 30 letras sin tildes, números, punto o guion. Ejemplo: juan.perez")
    if usuario == PRINCIPAL:
        raise ErrorUsuario(f'"{PRINCIPAL}" está reservado para el administrador principal.')
    if not nombre:
        raise ErrorUsuario("Escribe el nombre de la persona.")
    if rol not in ROLES:
        raise ErrorUsuario("Elige un rol.")
    areas = [a for a in areas_validas if a in areas]
    if rol == "usuario" and not areas:
        raise ErrorUsuario("Elige al menos un especialista que esta persona pueda usar.")
    return usuario, {"nombre": nombre[:60], "rol": rol, "areas": areas, "ensena": bool(ensena)}


def bloqueado(usuario):
    """Segundos que faltan para volver a intentar, o 0."""
    n, desde = _fallos.get(usuario, (0, 0))
    return max(int(desde + ESPERA - time.time()), 0) if n >= INTENTOS else 0


def verificar(usuario, clave, usuarios, clave_principal):
    """Devuelve la sesión {usuario, nombre, rol, areas, ensena, sello, cambiar} o lanza ErrorUsuario."""
    usuario = usuario.strip().lower()[:40]
    if falta := bloqueado(usuario):
        raise ErrorUsuario(f"Demasiados intentos. Espera {falta // 60 + 1} minutos y vuelve a probar.")
    if usuario == PRINCIPAL:
        valido, datos = hmac.compare_digest(clave.encode(), clave_principal.encode()), None
    else:
        datos = usuarios.get(usuario)
        # También se calcula cuando no existe, para que la demora no revele qué usuarios hay.
        valido = coincide(clave, datos["clave"] if datos else _FALSA) and bool(datos) and datos.get("activo", True)
    if not valido:
        n, desde = _fallos.get(usuario, (0, 0))
        if len(_fallos) > 500:
            _fallos.clear()
        _fallos[usuario] = (1 if time.time() - desde > ESPERA else n + 1, time.time())
        raise ErrorUsuario("El usuario o la contraseña no son correctos.")
    _fallos.pop(usuario, None)
    return sesion(usuario, usuarios, clave_principal)


def sesion(usuario, usuarios, clave_principal):
    """Datos vigentes de quien entró, o None si ya no puede estar adentro."""
    if usuario == PRINCIPAL:
        return {"usuario": usuario, "nombre": "Administrador", "rol": "admin", "areas": None, "ensena": True, "cambiar": False,
                "sello": hashlib.sha256(clave_principal.encode()).hexdigest()[:16]}
    d = usuarios.get(usuario)
    if not d or not d.get("activo", True):
        return None
    admin = d["rol"] == "admin"
    return {"usuario": usuario, "nombre": d["nombre"], "rol": d["rol"], "areas": None if admin else d["areas"], "ensena": admin or d.get("ensena", False),
            "cambiar": d.get("cambiar", False), "sello": d["clave"][-16:]}
