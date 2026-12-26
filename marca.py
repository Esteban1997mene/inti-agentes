"""Colores, letra y estilos de Intiled. Todo el aspecto de INTI se cambia aquí."""

from pathlib import Path

import streamlit as st
from streamlit import config

AZUL, AZUL_OSCURO, NARANJA, NIEBLA, TINTA = "#1F448B", "#16336B", "#FF7F07", "#EEF3FB", "#17233D"
_LETRA = "'Figtree':https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700;800&display=swap, sans-serif"

TEMA = {
    "theme.base": "light", "theme.primaryColor": AZUL, "theme.backgroundColor": "#FFFFFF", "theme.secondaryBackgroundColor": NIEBLA,
    "theme.textColor": TINTA, "theme.borderColor": "#D3DDEE", "theme.linkColor": AZUL, "theme.orangeTextColor": "#B85200", "theme.baseRadius": "0.7rem",
    "theme.font": _LETRA, "theme.headingFont": _LETRA, "theme.headingFontSizes": ["2.1rem", "1.4rem", "1.15rem", "1.05rem", "1rem", "1rem"],
    "theme.sidebar.backgroundColor": AZUL, "theme.sidebar.secondaryBackgroundColor": "#2E569F", "theme.sidebar.textColor": "#FFFFFF",
    "theme.sidebar.borderColor": "#4A6FB3", "theme.sidebar.primaryColor": "#FFA04A", "theme.sidebar.linkColor": "#FFC38A",
}

_ESTILOS = f"""<style>
  [data-testid="stMainBlockContainer"] {{ max-width: 60rem; padding-top: 5rem; }}
  h1, h2 {{ letter-spacing: -0.02em; text-wrap: balance; }}

  /* Portada: la cuadrícula recuerda las celdas de un módulo solar */
  .st-key-portada {{ background-color: {AZUL}; border-radius: 1.1rem; padding: 2.4rem 2.2rem 2rem;
    background-image: linear-gradient(90deg, {AZUL} 38%, transparent 85%),
      repeating-linear-gradient(105deg, rgba(255,255,255,.13) 0 1px, transparent 1px 58px),
      repeating-linear-gradient(15deg, rgba(255,255,255,.13) 0 1px, transparent 1px 58px); }}
  .st-key-portada h1, .st-key-portada [data-testid="stMarkdownContainer"] p {{ color: #fff; }}
  .st-key-portada h1 {{ padding-top: 0; }}
  .st-key-portada [data-testid="stChatInput"] > div {{ background: #fff; border-color: #fff; }}
  .st-key-portada [data-testid="stChatInputSubmitButton"]:not(:disabled) {{ background: {NARANJA}; color: {TINTA}; }}

  /* Tarjetas de especialistas */
  [class*="st-key-tarjeta_"] {{ background: #fff; border-top: 3px solid {NARANJA}; transition: border-color .15s, box-shadow .15s; }}
  [class*="st-key-tarjeta_"]:hover {{ box-shadow: 0 6px 20px rgba(31,68,139,.13); }}
  [class*="st-key-tarjeta_"]:not(.st-key-tarjeta_herramientas) > [data-testid="stElementContainer"]:last-child {{ margin-top: auto; }}
  .st-key-tarjeta_herramientas {{ background: {NIEBLA}; border-top-color: {AZUL}; }}

  /* Encabezado de cada especialista */
  .st-key-encabezado {{ border-bottom: 1px solid #D3DDEE; padding-bottom: 1rem; }}
  .st-key-encabezado h1 {{ padding: 0; }}
  .st-key-encabezado h1 [data-testid="stIconMaterial"], .st-key-encabezado h1 span[role="img"] {{ color: {NARANJA} !important; }}
  [class*="st-key-ejemplo_"] button {{ justify-content: flex-start; padding: .75rem 1rem; }}
  [class*="st-key-ejemplo_"] button > div {{ justify-content: flex-start; width: 100%; }}
  [class*="st-key-ejemplo_"] button:hover {{ background: {NIEBLA}; }}

  /* Menú: la página abierta se marca en naranja, como en el sitio de Intiled */
  [data-testid="stSidebarNavLink"][aria-current="page"] {{ background: {AZUL_OSCURO}; box-shadow: inset 3px 0 0 {NARANJA}; }}

  /* Conversación */
  [data-testid="stChatMessage"] {{ background: transparent; padding-inline: 0; }}
  [data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {{ background: {NIEBLA}; padding-inline: 1rem; }}

  .st-key-acceso {{ border-top: 4px solid {NARANJA}; padding: 2rem; box-shadow: 0 10px 34px rgba(31,68,139,.12); }}
  @media (max-width: 640px) {{ .st-key-portada {{ padding: 1.6rem 1.2rem; }} }}
  @media (prefers-reduced-motion: reduce) {{ * {{ transition: none !important; }} }}
</style>"""

_LOGO = """<svg xmlns="http://www.w3.org/2000/svg" width="190" height="36" viewBox="0 0 190 36">
<path d="M7 25a9 9 0 0 1 18 0z" fill="{sol}"/><path d="M4 30h24" stroke="{sol}" stroke-width="2.6" stroke-linecap="round"/>
<g stroke="{sol}" stroke-width="2.6" stroke-linecap="round"><path d="M16 6v5M4.500 11.500l3.400 3.400M27.500 11.500l-3.400 3.400"/></g>
<text x="40" y="26" font-family="Figtree, Helvetica, Arial, sans-serif" font-size="21" font-weight="800" fill="{texto}">INTI Agentes</text></svg>"""


def logo(texto="#FFFFFF"):
    return _LOGO.format(sol=NARANJA, texto=texto)


def aplicar():
    """Pone los colores de Intiled desde el código, así no dependen de dónde quede config.toml."""
    cambio = False
    for clave, valor in TEMA.items():
        if config.get_option(clave) != valor:
            config.set_option(clave, valor)
            cambio = True
    if cambio:
        st.rerun()  # el tema viaja al navegador al comenzar cada ejecución
    st.html(_ESTILOS)


def poner_logo():
    """Logo del menú. Si subes un archivo logo.png junto a app.py, se usa ese."""
    propio = Path(__file__).with_name("logo.png")
    st.logo(str(propio) if propio.exists() else logo(), size="large", icon_image=None if propio.exists() else logo(AZUL))
