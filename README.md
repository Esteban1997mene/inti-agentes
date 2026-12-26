# INTI Agentes

Especialistas con IA para INTILED S.A.S. BIC: Proyectos, Técnico, Jurídico y Financiero.
Cada uno consulta los documentos y las lecciones que se le cargan.

INTI pregunta a la vez a todas las IA conectadas, compara sus propuestas con los
documentos y entrega una sola respuesta, con el nivel de acuerdo entre ellas.

## Archivos

| Archivo | Para qué sirve |
|---|---|
| `perfiles.py` | Instrucciones y límites de cada especialista; es el que más vas a editar |
| `app.py` | Pantallas de la aplicación |
| `taller.py` | Páginas para crear documentos, diseños, Excel y fichas |
| `entregables.py` | Documentos disponibles y sus secciones; aquí agregas otros |
| `normas.py` | Guía normativa; actualízala cuando cambie una norma |
| `solar.py` | Cálculo solar y planta, sin IA |
| `automatico.py` | Lee el pedido del chat Técnico y elige los parámetros del diseño |
| `compras.py` | Busca proveedores, lee precio y existencias, compara y redacta la solicitud |
| `proveedores.py` | Página Proveedores |
| `cotizador.py` | Une diseño, precios de Compras y lista propia en una cotización |
| `marca.py` | Colores, letra y estilos de Intiled |
| `usuarios.py` | Usuarios, contraseñas y permisos |
| `retie.py` | Cálculos, planos y matriz de los 24 puntos del RETIE, sin IA |
| `libros.py` | Cotización, nómina y evaluación en Excel, sin IA |
| `ia.py` | Conexión con cada IA y motor INTI, que las une |
| `conocimiento.py` | Guarda los documentos y lecciones, y busca en ellos |
| `motor.py` | Lee PDF, Word y Excel, y crea los archivos Word |
| `requirements.txt` | Librerías que instala Streamlit |

## Secrets

En Streamlit: **Manage app > ⋮ > Settings > Secrets**. Nunca los escribas en GitHub.
Agrega solo los que uses.

```toml
CLAVE_ADMIN = "contraseña-del-administrador"   # obligatoria: entra con el usuario admin

GEMINI_API_KEY = "..."
GROQ_API_KEY = "..."
MISTRAL_API_KEY = "..."
OPENROUTER_API_KEY = "..."
DEEPSEEK_API_KEY = "..."      # de pago por uso; guarda los datos en China
ZAI_API_KEY = "..."           # GLM, tiene modelos gratuitos
OPENAI_API_KEY = "..."        # de pago por uso
ANTHROPIC_API_KEY = "..."     # de pago por uso

GITHUB_TOKEN = "..."          # permiso Contents: Read and write, solo en ese repositorio
REPO_CONOCIMIENTO = "tu-usuario/inti-conocimiento"   # debe ser privado
```

Opcionales:
- `IA_CON_PLAN_PAGO = "gemini, mistral"` quita el aviso de confidencialidad de las IA cuya
  cuenta sea de pago y no use tus datos para entrenar.
- `MODELO`, `MODELO_BUSQUEDA`, `MODELO_GROQ`, `MODELO_MISTRAL`, `MODELO_OPENROUTER`,
  `MODELO_DEEPSEEK`, `MODELO_ZAI`,
  `MODELO_OPENAI` y `MODELO_CLAUDE` cambian el modelo de cada IA.

## Límites

- "Enseñar" no modifica la IA: guarda material que ella consulta al responder.
- INTI reduce errores, pero varias IA pueden equivocarse en lo mismo.
- Cada consulta a INTI gasta cupo de todas las IA y una llamada más para unir.
- Las conversaciones se pierden al recargar la página. El conocimiento no, si está
  activo el guardado permanente.
- Hay una sola clave de acceso para todo el equipo, sin usuarios individuales.
- Los planos y cálculos son preliminares: los revisa y firma un ingeniero con matrícula.
- Los documentos jurídicos los revisa un abogado, y la nómina, contabilidad.
- El diseño solar cubre sistemas conectados a la red. El cortocircuito, la tierra y los rayos usan datos supuestos por confirmar. No calcula estructura ni sombras.
- No lee documentos escaneados sin OCR.
