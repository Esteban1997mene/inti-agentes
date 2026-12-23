# INTI Agentes

Especialistas con IA para INTILED S.A.S. BIC: Proyectos, Técnico, Jurídico y Financiero.
Cada uno consulta los documentos y las lecciones que se le cargan.

INTI pregunta a la vez a todas las IA conectadas, compara sus propuestas con los
documentos y entrega una sola respuesta, con el nivel de acuerdo entre ellas.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `perfiles.py` | Instrucciones de cada especialista; es el que más vas a editar |
| `app.py` | Pantallas de la aplicación |
| `ia.py` | Conexión con cada IA y motor INTI, que las une |
| `conocimiento.py` | Guarda los documentos y lecciones, y busca en ellos |
| `motor.py` | Lee PDF, Word y Excel, y crea los archivos Word |
| `requirements.txt` | Librerías que instala Streamlit |
| `.streamlit/config.toml` | Colores y letra |

## Secrets

En Streamlit: **Manage app > ⋮ > Settings > Secrets**. Nunca los escribas en GitHub.
Agrega solo los que uses.

```toml
CLAVE_ACCESO = "una-clave-para-tu-equipo"   # obligatoria al conectar cualquier servicio

GEMINI_API_KEY = "..."
GROQ_API_KEY = "..."
MISTRAL_API_KEY = "..."
OPENROUTER_API_KEY = "..."
OPENAI_API_KEY = "..."        # de pago por uso
ANTHROPIC_API_KEY = "..."     # de pago por uso

GITHUB_TOKEN = "..."          # permiso Contents: Read and write, solo en ese repositorio
REPO_CONOCIMIENTO = "tu-usuario/inti-conocimiento"   # debe ser privado
```

Opcionales:
- `IA_CON_PLAN_PAGO = "gemini, mistral"` quita el aviso de confidencialidad de las IA cuya
  cuenta sea de pago y no use tus datos para entrenar.
- `MODELO`, `MODELO_BUSQUEDA`, `MODELO_GROQ`, `MODELO_MISTRAL`, `MODELO_OPENROUTER`,
  `MODELO_OPENAI` y `MODELO_CLAUDE` cambian el modelo de cada IA.

## Límites

- "Enseñar" no modifica la IA: guarda material que ella consulta al responder.
- INTI reduce errores, pero varias IA pueden equivocarse en lo mismo.
- Cada consulta a INTI gasta cupo de todas las IA y una llamada más para unir.
- Las conversaciones se pierden al recargar la página. El conocimiento no, si está
  activo el guardado permanente.
- Hay una sola clave de acceso para todo el equipo, sin usuarios individuales.
- No lee documentos escaneados sin OCR.
