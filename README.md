# INTI Agentes

Prototipo de especialistas con IA para INTILED S.A.S. BIC. Se elige un perfil
(Proyectos, Técnico, Jurídico o Financiero) y se conversa con él, con documentos
adjuntos y descarga de respuestas en Word.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `app.py` | Pantallas de la aplicación |
| `perfiles.py` | Instrucciones de cada especialista; es el que más vas a editar |
| `motor.py` | Conexión con Gemini, lectura de documentos y Word |
| `requirements.txt` | Librerías que instala Streamlit |

## Secrets

En Streamlit: **Settings > Secrets**. Nunca los escribas en GitHub.

```toml
GEMINI_API_KEY = "tu-clave-de-gemini"
CLAVE_ACCESO = "una-clave-para-tu-equipo"
```

Opcionales: `MODELO` (por defecto `gemini-3.8-flash`) y `MODELO_BUSQUEDA`
(por defecto `gemini-2.5-flash-lite`, que se usa al activar "Buscar en internet").

Sin `GEMINI_API_KEY`, la aplicación abre en modo demostración.

## Límites del prototipo

- Las conversaciones y los documentos se pierden al recargar la página.
- Hay una sola clave de acceso para todo el equipo, sin usuarios individuales.
- No lee documentos escaneados sin OCR.
- En el plan gratuito, Google usa el contenido para mejorar sus productos: no
  subas contratos, datos personales ni información confidencial.
