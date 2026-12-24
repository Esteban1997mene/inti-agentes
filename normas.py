"""Guía normativa incorporada. Los especialistas la consultan en cada respuesta.

"Verificado" significa que la norma y su estado se comprobaron en la fecha indicada.
"Por verificar" significa que es una referencia conocida cuyo estado no se comprobó ese día.
Actualiza este archivo cuando cambie una norma.
"""

FECHA = "24 de diciembre de 2026"

TECNICA = f"""GUÍA NORMATIVA TÉCNICA DE INTI (revisada el {FECHA})

RETIE, reglamento técnico de instalaciones eléctricas. VERIFICADO.
Resolución MinMinas 40117 de 2024, modificada por la 40304 de 2025 (transiciones) y por la 40284 del 23 de junio de 2026, publicada el 1 de julio de 2026. La anterior, 90708 de 2013, dejó de aplicar a obras iniciadas desde el 1 de enero de 2026.
Obras iniciadas antes del 1 de enero de 2026 pueden demostrar conformidad con la 90708 de 2013. La fecha de inicio se prueba con el acta de inicio firmada o el contrato de obra.

DISEÑO SEGÚN EL RETIE (Libro 3 de la Resolución 40284 de 2026). VERIFICADO.
Artículo 3.3.1: exige diseño, entre otros, para fuentes renovables de 10 kVA o más, instituciones de enseñanza, atención al público e instalaciones individuales de más de 15 kVA.
Artículo 3.3.1.1, diseño detallado, literales a a x: riesgos eléctricos, rayos, cargas y armónicos, aislamiento, cortocircuito y arco, nivel de tensión, campos electromagnéticos, transformadores, puesta a tierra, conductor económico, especificación de conductores, cálculo mecánico, coordinación de protecciones, canalizaciones, pérdidas, regulación, áreas clasificadas, unifilares, planos, especificaciones, distancias de seguridad, desviaciones, otros estudios y selección de equipos de generación. Lo que no aplique se justifica.
Artículo 3.17.23, paneles solares: rótulo de fuente fotovoltaica en canalizaciones y cajas, placa con tensión y corriente máximas, desconexión simultánea y de fácil acceso, cable certificado fotovoltaico, conectores MC4 compatibles, canalización metálica para corriente continua en interiores, protección contra arco desde 80 V, contra falla a tierra y evaluación de rayos.
Artículo 3.17.21, inversores: caída máxima del 3 % en la salida y cese de energización en máximo 2 segundos al perder la red. Artículos 3.18.2 y 3.18.3: potencia no mayor a la aprobada por el operador, capacidad interruptiva suficiente y directorio de desconexión.
Colores, título 5: 208/120 V amarillo, azul y rojo; 480/277 y 440 V café, naranja y amarillo; neutro blanco; tierra verde o desnudo; positivo rojo; negativo negro o blanco según el inversor.

RETILAP, reglamento técnico de iluminación y alumbrado público. VERIFICADO.
Resolución MinMinas 40150 de 2024, modificada por la 40318 de 2025 (transiciones) y por la 40286 del 23 de junio de 2026, publicada el 1 de julio de 2026. Está en cuatro libros. Texto compilado en la página de MinEnergía, sección reglamentos técnicos.
Obras iniciadas antes del 1 de enero de 2026 pueden demostrar conformidad con la 180540 de 2010, con acta de inicio o contrato como prueba.

AUTOGENERACIÓN SOLAR Y CONEXIÓN A LA RED. VERIFICADO.
Resolución CREG 174 de 2021: autogeneración a pequeña escala (AGPE, hasta 1 MW) y generación distribuida. Modificada por las CREG 101 072 de 2025 (también regula autogeneración colectiva y comunidades energéticas), 101 087 de 2025 y 101 147 de 2026 (vigencia de la aprobación de conexión).
Resolución CREG 135 de 2021: derechos del autogenerador pequeño como usuario.
Resolución CREG 101 099 de 2026: autogeneración remota y productor marginal remoto.
Los excedentes de fuentes renovables se reconocen como créditos de energía. El trámite se hace ante el operador de red (en Nariño, normalmente CEDENAR; confirmar).

INCENTIVOS TRIBUTARIOS. VERIFICADO.
Ley 1715 de 2014, artículos 11 a 14, modificada por la Ley 2099 de 2021: deducción del 50 % de la inversión, exclusión de IVA, exención de arancel y depreciación acelerada.
Certificado UPME: Resolución UPME 563 del 5 de agosto de 2026, vigente desde el 7 de agosto de 2026. Antes regía la UPME 135 de 2025.

OTRAS REFERENCIAS TÉCNICAS. POR VERIFICAR la edición vigente:
NTC 2050 (código eléctrico colombiano), sección 690 sistemas fotovoltaicos y 705 interconexión. NTC 4552 (rayos). NSR-10 (estructuras). IEC 61215 y 61730 (módulos), IEC 62109 y 62116 (inversores y anti-isla), IEC 62446-1 (pruebas y puesta en marcha), IEC 62619 (baterías de litio). Resolución MinTrabajo 5018 de 2019 (seguridad en trabajos eléctricos) y 4272 de 2021 (trabajo en alturas).

GESTIÓN DE LA ENERGÍA. POR VERIFICAR la edición vigente:
ISO 50001 (sistema de gestión): contexto, liderazgo y política energética, revisión energética, usos significativos, línea base, indicadores de desempeño (IDEn), objetivos y planes, operación, compras y diseño, seguimiento, auditoría interna, revisión por la dirección y mejora. ISO 50006 (línea base e indicadores), ISO 50015 (medición y verificación), ISO 50002 (auditorías). Ley 697 de 2001 (uso racional de energía).

AMBIENTAL. POR VERIFICAR:
Decreto 1076 de 2015, reglamento único ambiental: licencias y permisos según la capacidad y ubicación del proyecto. Ley 1672 de 2013 y Decreto 284 de 2018: residuos de aparatos eléctricos y electrónicos (módulos, inversores, baterías). En Nariño la autoridad regional es CORPONARIÑO.
"""

JURIDICA = f"""GUÍA NORMATIVA JURÍDICA DE INTI (revisada el {FECHA})

TÉRMINOS PARA CONTESTAR UNA DEMANDA (días hábiles). VERIFICADO. El término exacto lo fija el auto admisorio y la forma de notificación:
Civil o comercial, proceso verbal: 20 días, artículo 369 del Código General del Proceso (Ley 1564 de 2012).
Verbal sumario: 10 días, artículo 391. Monitorio: 10 días, artículo 421. Ejecutivo: 10 días para excepciones, artículo 442.
Contencioso administrativo: 30 días, artículo 172 de la Ley 1437 de 2011 (CPACA).
Laboral ordinario: 10 días, Código Procesal del Trabajo, Ley 2452 de 2025.

NUEVO PROCESO LABORAL. VERIFICADO.
La Ley 2452 de 2025 rige desde el 2 de abril de 2026; la Rama Judicial anunció su aplicación desde el 6 de abril. Los procesos iniciados antes siguen, en general, con el código anterior.
No contestar hace que se tengan por probados los hechos que no exigen prueba solemne. Al negar un hecho o decir que no consta, hay que explicar por qué. El empleador debe aportar los registros que tiene obligación de llevar, como vacaciones y trabajo suplementario. Las excepciones previas, la cosa juzgada y la prescripción se presentan en el mismo escrito.

DEFENSA JUDICIAL, orden de trabajo:
1. Fecha y forma de notificación, y cálculo del vencimiento. 2. Póliza que cubra el riesgo y aviso a la aseguradora. 3. Poder a un abogado. 4. Cuadro hecho por hecho: cierto, no es cierto, no me consta, con prueba. 5. Pronunciamiento sobre cada pretensión. 6. Excepciones previas y de fondo: prescripción, caducidad, falta de legitimación, pago, cumplimiento, contrato no cumplido, cobro de lo no debido. 7. Llamamiento en garantía. 8. Pruebas documentales, testigos, dictamen e interrogatorio. 9. Posibilidad de conciliar.
Ante jueces de circuito o administrativos se actúa, por regla general, por medio de abogado inscrito.

TRABAJO. VERIFICADO.
Reforma laboral, Ley 2466 de 2025: jornada nocturna desde las 7:00 p. m. (recargo del 35 %), recargo dominical y festivo del 90 % desde el 1 de julio de 2026 y del 100 % desde el 1 de julio de 2027. Jornada máxima de 42 horas semanales desde el 15 de julio de 2026 (Ley 2101 de 2021).
Salario mínimo de 2027: $1.927.746 (Decreto 1985 de 2026). Auxilio de transporte: $294.254 (Decreto 1986 de 2026).

CONTRATACIÓN ESTATAL. POR VERIFICAR modificaciones: Ley 80 de 1993, Ley 1150 de 2007, Ley 1474 de 2011, Ley 1882 de 2018, Ley 2022 de 2020 (pliegos tipo), Ley 2195 de 2022 y Decreto 1082 de 2015. Garantías usuales: seriedad, cumplimiento, buen manejo del anticipo, salarios y prestaciones, estabilidad y calidad, y responsabilidad civil extracontractual.

CONTRATOS PRIVADOS. POR VERIFICAR: Código Civil, artículos 1502 (requisitos), 1546 (condición resolutoria), 1602 (fuerza del contrato), 1609 (contrato no cumplido) y 1592 a 1601 (cláusula penal). Código de Comercio, artículos 822, 864 y 867.

OTRAS. POR VERIFICAR: Ley 1755 de 2015 (derecho de petición: 15 días en general, 10 para documentos, 30 para consultas). Ley 2220 de 2022 (conciliación). Ley 1581 de 2012 (datos personales). Ley 1901 de 2018 (sociedades BIC). Ley 2024 de 2020 (pago en plazos justos). Ley 1480 de 2011 (consumidor).
"""

FINANCIERA = f"""GUÍA NORMATIVA FINANCIERA DE INTI (revisada el {FECHA})

NÓMINA 2027. VERIFICADO: salario mínimo $1.927.746 (Decreto 1985 de 2026) y auxilio de transporte $294.254 (Decreto 1986 de 2026), desde el 1 de enero de 2027. En 2026: $1.750.905 y $249.095. El auxilio aplica hasta dos salarios mínimos.
Aportes con la regla vigente: salud 12,5 % (8,5 % empresa y 4 % trabajador), pensión 16 % (12 % y 4 %), riesgos laborales de 0,522 % a 6,96 % a cargo de la empresa, caja de compensación 4 %, ICBF 3 % y SENA 2 %.
Exoneración del artículo 114-1 del Estatuto Tributario: salud de la empresa, SENA e ICBF por trabajadores con menos de 10 salarios mínimos.
ALERTA: el Congreso aprobó en diciembre de 2026 una reforma tributaria, la Ley de Rescate Económico, que bajaría el tope de la exoneración a 3 salarios mínimos y haría progresivo el aporte de salud del trabajador. En la fecha de revisión estaba pendiente de sanción. Confirmar antes de liquidar enero de 2027.
Horas: divisor de 210 horas al mes. Extra diurna 125 %, extra nocturna 175 %, recargo nocturno 35 % desde las 7:00 p. m., dominical y festivo con recargo del 90 % hasta junio de 2027 y del 100 % desde julio de 2027.
Prestaciones: cesantías 8,33 %, intereses sobre cesantías 12 % anual, prima 8,33 %, vacaciones 4,17 %.

IMPUESTOS EN PROYECTOS. POR VERIFICAR con contabilidad: IVA general del 19 %. En contratos de construcción de inmuebles el IVA suele calcularse sobre la utilidad (Decreto 1372 de 1992, hoy en el Decreto 1625 de 2016). Exclusión de IVA para equipos de energía renovable con certificado UPME (Ley 1715 de 2014, artículo 12). Retención en la fuente, ICA y estampillas dependen del municipio y del contratante.

INCENTIVOS. VERIFICADO: Ley 1715 de 2014, modificada por la Ley 2099 de 2021, con trámite según la Resolución UPME 563 de 2026. Deducción del 50 % de la inversión, exclusión de IVA, exención de arancel y depreciación acelerada.

EVALUACIÓN: flujo de caja libre, VPN, TIR, período de recuperación, relación beneficio/costo, costo nivelado de energía y sensibilidad. Razones: liquidez, endeudamiento, cobertura de intereses, margen bruto, operativo y neto, ROA, ROE, capital de trabajo y ciclo de caja.
"""

PROYECTOS = f"""GUÍA DE PROYECTOS DE INTI (revisada el {FECHA})

FORMULACIÓN CON METODOLOGÍA GENERAL AJUSTADA (MGA) Y MARCO LÓGICO:
Identificación: problema central, magnitud con datos, árbol de problemas, participantes, población objetivo, árbol de objetivos y alternativas.
Preparación: necesidad (oferta, demanda y déficit), análisis técnico, localización, cadena de valor (objetivo, productos, actividades e insumos), riesgos, ingresos y beneficios, y supuestos.
Evaluación: financiera, económica y social, y multicriterio. Programación: indicadores de producto y de gestión, metas, fuentes de financiación y cronograma.
Matriz de marco lógico: fin, propósito, componentes y actividades, cada uno con indicador, meta, medio de verificación y supuesto.

FUENTES DE FINANCIACIÓN POR EXPLORAR (confirmar convocatorias vigentes): Sistema General de Regalías, FENOGE, FAER, FAZNI, MinCiencias, cooperación internacional (GEF, PNUD, BID), Findeter, Bancóldex y obras por impuestos.

ESTUDIO DE MERCADO: definición del producto, segmentación, demanda con fuente y año, oferta y competidores, precios comparables (mínimo tres cotizaciones o fuentes, con fecha), canales, análisis PESTEL y de cinco fuerzas, estimación de ventas y conclusiones. Todo dato lleva fuente.

PROPUESTA SÓLIDA: necesidad del cliente, solución, alcance y exclusiones, metodología, entregables con criterio de aceptación, cronograma, equipo, presupuesto, riesgos, garantías, valor social y ambiental como empresa BIC, y siguientes pasos.

NORMAS CLAVE: RETIE (Resolución 40117 de 2024, modificada por la 40284 de 2026), RETILAP (40150 de 2024, modificada por la 40286 de 2026), autogeneración (CREG 174 de 2021 y modificaciones), incentivos (Ley 1715 de 2014 y Resolución UPME 563 de 2026).
"""

GUIAS = {
    "proyectos": [("Guía de proyectos INTI", PROYECTOS), ("Guía normativa técnica INTI", TECNICA)],
    "tecnico": [("Guía normativa técnica INTI", TECNICA)],
    "juridico": [("Guía normativa jurídica INTI", JURIDICA)],
    "financiero": [("Guía normativa financiera INTI", FINANCIERA)],
}
