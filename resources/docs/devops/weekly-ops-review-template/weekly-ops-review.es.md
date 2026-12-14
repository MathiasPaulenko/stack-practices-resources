# Revisión operativa semanal: [YYYY-MM-DD] a [YYYY-MM-DD]

**Facilitador/a:** [nombre]
**Asistentes:** [nombres/roles]
**Fuentes de datos:** [gestor de incidentes], [dashboard de monitorización/SLO], [herramienta de paging], [informe de coste cloud], [registro de despliegues]

Rellena este documento antes de la reunión. Durante la reunión, dedica el tiempo a excepciones, decisiones y responsables — no a leer tablas en voz alta.

## 1. Acciones pendientes de la semana anterior

| ID | Acción | Responsable | Fecha límite | Estado | Evidencia o decisión |
|---|---|---|---|---|---|
| [PA-x] | [acción] | [responsable] | [YYYY-MM-DD] | [Hecha/En curso/Bloqueada/Cancelada] | [enlace, métrica o motivo] |

## 2. Semana de un vistazo

| Métrica | Esta semana | Semana anterior | Tendencia | Objetivo |
|---|---:|---:|:---:|---|
| Incidentes | [n] | [n] | [↑/↓/→] | [objetivo] |
| Incidentes SEV-1/SEV-2 | [n] | [n] | [↑/↓/→] | [objetivo] |
| Tiempo medio de detección | [n min] | [n min] | [↑/↓/→] | [objetivo] |
| Tiempo medio de resolución | [n min] | [n min] | [↑/↓/→] | [objetivo] |
| Alertas con paging | [n] | [n] | [↑/↓/→] | [objetivo] |
| Pages fuera de horario | [n] | [n] | [↑/↓/→] | [objetivo] |
| Alertas con paging no accionables | [%] | [%] | [↑/↓/→] | [objetivo] |
| Coste cloud | [$ importe] | [$ importe] | [↑/↓/→] | [presupuesto] |
| Error budget restante | [%] | [%] | [↑/↓/→] | [suelo] |

[Un párrafo corto: qué cambió esta semana, qué necesita una decisión y qué es solo contexto.]

## 3. Incidentes y patrones

| ID | Severidad | Servicio | Causa raíz | MTTD | MTTR | Impacto en clientes | Seguimiento | Responsable | Estado |
|---|---|---|---|---|---|---|---|---|---|
| [INC-x] | [SEV-x] | [servicio] | [causa, no síntoma] | [n min] | [n min] | [usuarios/impacto/duración] | [seguimiento] | [responsable] | [estado] |

### Patrones que necesitan acción

| Patrón | Ocurrencias | Servicios | Por qué importa | Acción |
|---|---|---|---|---|
| [patrón entre incidentes/alertas] | [n] | [servicios] | [consecuencia operativa] | [acción específica] |

## 4. Paging y calidad de alertas

| Alerta | Servicio | Pages | ¿Accionable? | Qué ocurrió | Decisión |
|---|---|---:|---|---|---|
| [alerta] | [servicio] | [n] | [Sí/No] | [resultado] | [mantener/ajustar/eliminar/silenciar hasta fecha] |

### Señales sin paging que merecen acción

| Señal | Servicio | Por qué importa | Acción |
|---|---|---|---|
| [métrica/evento que no generó page] | [servicio] | [riesgo o valor explicativo] | [acción] |

## 5. Cambios de monitorización y silencios

| Cambio | Alerta/servicio | Responsable | Motivo | Fecha de revisión |
|---|---|---|---|---|
| [creado/actualizado/silenciado/eliminado] | [alerta o servicio] | [responsable] | [por qué] | [YYYY-MM-DD] |

## 6. Cambios de producción planificados

| Cambio | Servicio/ventana | Riesgo | Rollback o mitigación | Responsable |
|---|---|---|---|---|
| [cambio] | [servicio — ventana] | [Bajo/Medio/Alto + por qué] | [disparador de rollback o mitigación] | [responsable] |

## 7. Salud de servicios y error budgets

| Servicio | SLO | Real | Error budget restante | Saturación | Tendencia | Decisión |
|---|---|---|---|---|---|---|
| [servicio] | [objetivo] | [real] | [%] | [pico de CPU/memoria/pool/disco] | [↑/↓/→ + nota de consumo] | [seguir/restringir/congelar/excepción] |

## 8. Coste cloud

| Categoría | Esta semana | Semana anterior | Delta | Presupuesto | Notas |
|---|---:|---:|---:|---:|---|
| [compute/storage/transferencia/servicios gestionados] | [$ importe] | [$ importe] | [%] | [$ importe] | [driver] |

### Medida de eficiencia, si el equipo ya tiene una

| Medida | Esta semana | Semana anterior | Objetivo | Notas |
|---|---:|---:|---|---|
| [coste por 1M de peticiones/cliente activo/etc.] | [$ importe] | [$ importe] | [objetivo] | [por qué se movió] |

### Drivers de coste y acciones

| Driver | Evidencia | Acción | Responsable | Fecha límite |
|---|---|---|---|---|
| [driver de coste] | [evidencia de uso/facturación] | [acción específica] | [responsable] | [YYYY-MM-DD] |

## 9. Riesgos y escalado

| Riesgo | Señal | Impacto | Mitigación | Responsable | Escalado |
|---|---|---|---|---|---|
| [riesgo] | [métrica/evento] | [qué se rompe si se ignora] | [mitigación] | [responsable] | [a quién/cuándo escalar] |

## 10. Nuevas acciones

| Prioridad | Acción | Responsable | Fecha límite | Hecha significa |
|---|---|---|---|---|
| [P1/P2/P3] | [acción específica] | [responsable] | [YYYY-MM-DD] | [condición de cumplimiento verificable] |
