"""Documentos completos: qué secciones lleva cada uno y cómo se reparten entre las IA.

Para agregar un documento, copia un bloque de DOCUMENTOS y cambia sus secciones.
"""

import queue
import threading
import time

DOCUMENTOS = {
    "propuesta": {
        "perfil": "proyectos", "nombre": "Propuesta técnica y económica",
        "pide": "Cliente, necesidad, solución, ubicación, cantidades, precios, plazo y condiciones",
        "secciones": [
            ("Resumen ejecutivo", "Necesidad, solución, beneficio principal, valor y plazo, en menos de una página."),
            ("Entendimiento de la necesidad", "Situación actual con cifras, problema, consecuencias de no actuar y requisitos del cliente."),
            ("Solución propuesta", "Descripción técnica de la solución, componentes, cantidades y por qué es la adecuada frente a otra alternativa."),
            ("Alcance, entregables y exclusiones", "Tabla de actividades y entregables con criterio de aceptación. Exclusiones y obligaciones del cliente."),
            ("Metodología y cronograma", "Fases, actividades, duración en semanas, predecesoras, hitos y tabla tipo Gantt por semanas."),
            ("Especificaciones y cumplimiento normativo", "Tabla de equipos con parámetro exigido, norma y certificado. Normas aplicables y cómo se cumplen."),
            ("Equipo de trabajo y organización", "Roles, perfil, dedicación y responsabilidades. No inventar nombres."),
            ("Propuesta económica", "Presupuesto por capítulos con los datos recibidos, forma de pago y supuestos. Lo que falte, [POR CONFIRMAR]."),
            ("Riesgos, garantías y soporte", "Matriz de riesgos con respuesta y responsable. Garantías por componente y servicio posventa."),
            ("Impacto social y ambiental", "Beneficios medibles, enfoque de empresa BIC, residuos eléctricos y empleo local, sin cifras sin soporte."),
        ]},
    "formulacion": {
        "perfil": "proyectos", "nombre": "Formulación de proyecto (MGA y marco lógico)",
        "pide": "Problema, población, municipio, entidad, posible financiador, alternativas y presupuesto disponible",
        "secciones": [
            ("Identificación del problema", "Problema central, magnitud, antecedentes, causas y efectos directos e indirectos en tabla."),
            ("Contribución a la política pública y participantes", "Alineación con planes de desarrollo y análisis de participantes, intereses y gestión."),
            ("Población y localización", "Población afectada y objetivo, con enfoque diferencial, y localización. Fuentes de cada dato."),
            ("Objetivos y árbol de objetivos", "Objetivo general, específicos, medios y fines, con indicador, línea base y meta."),
            ("Análisis de alternativas", "Mínimo dos alternativas comparadas con criterios ponderados y selección justificada."),
            ("Estudio de necesidades y análisis técnico", "Demanda, oferta, déficit y descripción técnica de la alternativa seleccionada."),
            ("Cadena de valor y presupuesto", "Tabla: objetivo específico, producto, actividad, insumo, cantidad y costo."),
            ("Matriz de marco lógico", "Tabla con fin, propósito, componentes y actividades; indicador, medio de verificación y supuesto."),
            ("Análisis de riesgos", "Tabla por nivel de objetivo, producto y actividad, con probabilidad, impacto y mitigación."),
            ("Beneficios, evaluación y sostenibilidad", "Beneficios cuantificables, método de evaluación financiera y social, operación y mantenimiento."),
            ("Cronograma, seguimiento y financiación", "Cronograma por meses, plan de seguimiento, fuentes de financiación y permisos requeridos."),
        ]},
    "mercado": {
        "perfil": "proyectos", "nombre": "Estudio de mercado",
        "pide": "Producto o servicio, región, clientes, competidores conocidos y precios que tengas",
        "secciones": [
            ("Objetivo y producto", "Pregunta de decisión, producto, usos, sustitutos y propuesta de valor."),
            ("Contexto y entorno", "Análisis PESTEL aplicado, con fuentes."),
            ("Demanda", "Segmentos, necesidades, tamaño del mercado, supuestos de cálculo y tendencia."),
            ("Oferta y competencia", "Tabla de competidores, cobertura, fortalezas y debilidades. Cinco fuerzas."),
            ("Precios comparables", "Tabla de precios con proveedor, especificación, fecha y fuente. Rango y precio de referencia."),
            ("Proveedores y abastecimiento", "Cadena de suministro, tiempos, importación, garantías y riesgos."),
            ("Estrategia comercial", "Segmento prioritario, posicionamiento, canales, argumentos y proyección de ventas con supuestos."),
            ("Conclusiones y recomendación", "Decisión sugerida, condiciones, vacíos de información y plan para cerrarlos."),
        ]},
    "gestion": {
        "perfil": "proyectos", "nombre": "Plan de gestión del proyecto",
        "pide": "Contrato, alcance, plazo, valor, equipo, hitos y requisitos del cliente",
        "secciones": [
            ("Información y gobierno del proyecto", "Objetivo, contrato, partes, roles, comité y niveles de decisión."),
            ("Alcance y estructura de trabajo", "EDT numerada hasta tercer nivel, entregables y control de cambios."),
            ("Cronograma", "Actividades, duración, predecesoras, hitos y ruta crítica."),
            ("Costos y flujo de caja", "Presupuesto por paquete, curva programada y control por valor ganado."),
            ("Calidad", "Plan de inspección y ensayos con criterio de aceptación y registro."),
            ("Riesgos", "Matriz completa con plan de respuesta, disparador y responsable."),
            ("Compras y contratos", "Paquetes de compra, tiempos críticos, proveedores y pólizas."),
            ("Comunicaciones, SST, ambiente y cierre", "Matriz de comunicaciones, controles principales y lista de cierre."),
        ]},
    "memoria": {
        "perfil": "tecnico", "nombre": "Memoria técnica y especificaciones",
        "pide": "Tipo de instalación, cargas, tensión, ubicación, equipos y resultados de Diseño solar si los tienes",
        "secciones": [
            ("Objeto, alcance y localización", "Descripción de la instalación, límites del diseño y condiciones del sitio."),
            ("Normas y criterios de diseño", "Tabla de norma, aplicación y criterio adoptado."),
            ("Análisis y cuadro de cargas", "Cuadro de cargas con potencia, factor de demanda, diversidad, corriente y crecimiento."),
            ("Dimensionamiento principal", "Cálculos paso a paso con unidades. Si hay una memoria adjunta, usa exactamente sus resultados."),
            ("Conductores, canalizaciones y protecciones", "Criterios de ampacidad, caída de tensión, cortocircuito, coordinación y ocupación."),
            ("Puesta a tierra y protección contra rayos", "Diseño, medidas, equipotencialidad, DPS y evaluación de riesgo."),
            ("Especificaciones técnicas de equipos", "Tabla por equipo: parámetro, valor mínimo, norma, certificado y prueba."),
            ("Análisis de riesgos eléctricos", "Matriz de riesgos: contacto, arco, sobrecarga, cortocircuito, rayos, altura y baterías, con controles."),
            ("Montaje, pruebas y puesta en marcha", "Secuencia, protocolo de pruebas con criterio de aceptación y documentos de entrega."),
            ("Operación, mantenimiento y pendientes", "Rutina por frecuencia, repuestos y lista de datos o firmas pendientes."),
        ]},
    "iluminacion": {
        "perfil": "tecnico", "nombre": "Proyecto de iluminación o alumbrado público (RETILAP)",
        "pide": "Lugar, área, uso, vías o senderos, alturas, luminaria propuesta, energía solar o de red",
        "secciones": [
            ("Objeto y diagnóstico", "Uso del espacio, situación actual, problemas de seguridad y energía."),
            ("Clasificación y requisitos de iluminación", "Clase de vía o zona, niveles, uniformidad y deslumbramiento exigidos. Valores no confirmados: [POR CONFIRMAR]."),
            ("Solución luminotécnica", "Luminaria, distribución fotométrica, altura, interdistancia, factor de mantenimiento y método de cálculo."),
            ("Suministro de energía", "Red o sistema solar autónomo: consumo, módulo, batería, autonomía y control, con cálculos."),
            ("Postes, cimentación y obra civil", "Criterios y datos pendientes de cálculo estructural."),
            ("Especificaciones de luminarias y accesorios", "Tabla de flujo, eficacia, IP, IK, temperatura de color, vida útil, protección y certificados."),
            ("Eficiencia y costos en la vida útil", "Densidad de potencia, ahorro y costo de ciclo de vida, con fórmulas."),
            ("Inspección, mantenimiento y entrega", "Mediciones, certificación, plan de mantenimiento y disposición de residuos."),
        ]},
    "iso50001": {
        "perfil": "tecnico", "nombre": "Plan de gestión de la energía (ISO 50001)",
        "pide": "Empresa, sedes, consumos mensuales, equipos principales, producción y metas",
        "secciones": [
            ("Contexto, alcance y liderazgo", "Partes interesadas, límites, equipo de energía y política energética propuesta."),
            ("Revisión energética", "Consumos, usos significativos, variables y oportunidades, con método de cálculo."),
            ("Línea base e indicadores", "Línea base, variables, normalización, IDEn y fórmula de cada indicador."),
            ("Objetivos, metas y planes de acción", "Tabla con acción, ahorro, costo, responsable, plazo y verificación."),
            ("Operación, compras y diseño", "Controles operacionales y criterios de eficiencia en compras."),
            ("Competencia, comunicación y documentos", "Matriz de formación, comunicaciones y documentos obligatorios."),
            ("Medición, auditoría y revisión", "Plan de medición, programa de auditoría, agenda de revisión y mejora."),
            ("Hoja de ruta de implementación", "Plan de 12 meses y lista de brechas."),
        ]},
    "contrato": {
        "perfil": "juridico", "nombre": "Contrato (obra, suministro, servicios o laboral)",
        "pide": "Tipo de contrato, partes con NIT, objeto, valor, forma de pago, plazo, lugar y a quién representa Intiled",
        "secciones": [
            ("Partes y consideraciones", "Encabezado con partes, representación y consideraciones. Datos faltantes en [POR CONFIRMAR]."),
            ("Objeto, alcance y documentos", "Cláusulas numeradas de objeto, alcance, especificaciones y orden de prevalencia de documentos."),
            ("Valor, pago, plazo y lugar", "Valor, anticipo, forma de pago, requisitos de factura, impuestos, plazo, prórrogas y suspensión."),
            ("Obligaciones de las partes", "Obligaciones específicas, medibles y numeradas de cada parte."),
            ("Garantías, seguros y responsabilidad", "Pólizas con porcentaje y vigencia propuestos, indemnidad y límites de responsabilidad."),
            ("Supervisión, cambios, entrega y liquidación", "Supervisión, control de cambios, actas de recibo, garantía de calidad y liquidación."),
            ("Incumplimiento y terminación", "Mora, multas, cláusula penal, fuerza mayor, terminación y cesión, con debido proceso."),
            ("Cláusulas de cumplimiento", "Seguridad social, SST, ambiente, confidencialidad, propiedad intelectual, datos personales y anticorrupción."),
            ("Controversias, notificaciones y firmas", "Arreglo directo, conciliación, jurisdicción, notificaciones, anexos y espacio de firmas."),
        ]},
    "memorando": {
        "perfil": "juridico", "nombre": "Memorando o concepto jurídico",
        "pide": "Destinatario, hechos, pregunta jurídica y documentos de soporte",
        "secciones": [
            ("Encabezado y respuesta breve", "Para, de, asunto, fecha, problema jurídico y respuesta en un párrafo."),
            ("Hechos y documentos revisados", "Hechos numerados con su soporte y hechos por confirmar."),
            ("Marco normativo", "Normas aplicables y su estado, según la guía jurídica."),
            ("Análisis", "Argumentos a favor y en contra de Intiled, con nivel de solidez."),
            ("Riesgos y recomendaciones", "Tabla de riesgo, consecuencia, acción, responsable y plazo."),
        ]},
    "demanda": {
        "perfil": "juridico", "nombre": "Defensa ante una demanda (borrador para el abogado)",
        "pide": "Tipo de proceso, juzgado, radicado, fecha de notificación, hechos y pretensiones. Adjunta la demanda y las pruebas",
        "secciones": [
            ("Control de términos y acciones urgentes", "Proceso, notificación, término, cálculo del vencimiento y tareas inmediatas. Advertir que el abogado confirma el término."),
            ("Pronunciamiento sobre los hechos", "Tabla: hecho, respuesta (cierto, no es cierto, no me consta), explicación y prueba."),
            ("Pronunciamiento sobre las pretensiones", "Oposición a cada pretensión con su razón. Indicar las que convendría reconocer."),
            ("Excepciones previas y de mérito", "Excepciones que los hechos permitan sostener, fundamento, prueba y solidez. No proponer excepciones sin soporte."),
            ("Fundamentos de la defensa", "Argumentos fácticos y jurídicos. Jurisprudencia por buscar, sin inventar radicados."),
            ("Pruebas y llamamiento en garantía", "Tabla de pruebas y qué demuestra cada una. Aseguradoras o terceros por vincular."),
            ("Evaluación del riesgo y estrategia", "Uso interno: fortalezas, debilidades, escenarios, provisión contable y conciliación."),
            ("Borrador de la contestación", "Escrito dirigido al juzgado con todas sus partes, anexos, notificaciones y firma del apoderado en [POR CONFIRMAR]."),
        ]},
    "oficio": {
        "perfil": "juridico", "nombre": "Oficio, petición o respuesta formal",
        "pide": "Destinatario, asunto, antecedentes, solicitud y anexos",
        "secciones": [
            ("Oficio", "Oficio completo de una a dos páginas: ciudad y fecha, destinatario, asunto, antecedentes, fundamento, solicitud concreta con plazo, anexos y firma."),
        ]},
    "financiero": {
        "perfil": "financiero", "nombre": "Informe de análisis financiero",
        "pide": "Estados financieros o datos del proyecto, período y decisión por tomar. Adjunta Excel o PDF",
        "secciones": [
            ("Conclusión y recomendación", "Decisión sugerida, tres razones con cifras y condiciones."),
            ("Información analizada y supuestos", "Fuentes, período, calidad de los datos y supuestos."),
            ("Resultados y rentabilidad", "Ingresos, costos, márgenes, variaciones y causas, en tablas."),
            ("Liquidez, endeudamiento y capital de trabajo", "Indicadores con fórmula, resultado, interpretación y alerta."),
            ("Flujo de caja y evaluación", "Flujo, VPN, TIR, recuperación y supuestos. Usar solo datos entregados."),
            ("Sensibilidad y riesgos financieros", "Variables críticas, escenarios y medidas de cobertura."),
            ("Plan de acción", "Acciones con responsable, plazo, efecto esperado e indicador."),
        ]},
}

FICHA = """Prepara la FICHA DEL CASO: la única fuente de datos que usarán varios redactores.
Usa solo la información del usuario y de los documentos. Escribe, sin introducción:
1. Datos fijos: partes, lugar, objeto, cantidades, valores, fechas y plazos.
2. Decisiones y supuestos que deben ser iguales en todo el documento, cada uno marcado como supuesto.
3. Nombres y términos que se usarán siempre igual.
4. Datos que faltan, con la marca [POR CONFIRMAR].
Máximo 500 palabras. No inventes nada."""

SECCION = """Redactas UNA sección de un documento más largo: "{documento}".
Las demás secciones las escriben otros redactores: {indice}.
Escribe solo la sección "{titulo}". Qué debe tener: {guia}
- Desarrolla con profundidad profesional, entre 350 y 900 palabras según lo que exija.
- Usa exactamente los datos de la ficha del caso. Si falta uno, [POR CONFIRMAR].
- Usa tablas Markdown cuando comparen o enumeren datos. Puedes usar subtítulos con ###.
- No escribas el título de la sección, ni introducciones ni despedidas, ni repitas otras secciones.
- No hables de ti, de la IA ni de estas instrucciones."""

CONTROL = """Revisa este documento antes de entregarlo. Responde con máximo ocho viñetas, sin introducción:
contradicciones entre secciones (cita ambas), cifras que no cuadran, normas dudosas, afirmaciones sin
soporte y los datos [POR CONFIRMAR] más importantes. Si no hay problemas graves, dilo en una viñeta."""


def repartir(tareas, redactoras, redactar, avisar, maximo=420):
    """Reparte las secciones entre las IA. Cada IA hace una a la vez; si falla, la toma otra.

    tareas: lista de índices. redactar(ia, tarea) devuelve texto. avisar(texto) informa el avance.
    Devuelve ({tarea: (texto, ia)}, {ia: último error}).
    """
    cola, hechas, errores, vetos = queue.Queue(), {}, {}, {t: set() for t in tareas}
    for t in tareas:
        cola.put(t)
    novedades, candado, fin = queue.Queue(), threading.Lock(), time.monotonic() + maximo

    def terminada(t):
        return t in hechas or len(vetos[t]) >= len(redactoras)

    def trabajar(ia):
        fallas = 0
        while time.monotonic() < fin and fallas < 3 and not all(terminada(t) for t in tareas):
            try:
                t = cola.get(timeout=.3)
            except queue.Empty:
                continue
            if ia in vetos[t]:
                cola.put(t)
                time.sleep(.3)
                continue
            try:
                texto = redactar(ia, t).strip()
                if not texto:
                    raise ValueError("respuesta vacía")
                hechas[t] = (texto, ia)
                fallas = 0
                novedades.put(t)
            except Exception as error:
                with candado:
                    errores[ia] = error
                    vetos[t].add(ia)
                fallas += 1
                cola.put(t)
                time.sleep(2)
        if fallas >= 3:  # esta IA se retira: las demás no deben esperarla
            with candado:
                for t in tareas:
                    vetos[t].add(ia)

    hilos = [threading.Thread(target=trabajar, args=(i,), daemon=True) for i in redactoras]
    for h in hilos:
        h.start()
    while any(h.is_alive() for h in hilos) and time.monotonic() < fin + 5 and len(hechas) < len(tareas):
        try:
            avisar(novedades.get(timeout=.5), len(hechas))
        except queue.Empty:
            pass
    return dict(hechas), errores
