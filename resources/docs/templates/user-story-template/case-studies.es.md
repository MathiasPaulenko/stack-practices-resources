# Casos Reales de Historias de Usuario

Reparaciones cortas basadas en issues públicos reales de GitHub. Los extractos “antes” están abreviados; abre el issue enlazado para ver el contexto completo. Las reescrituras son ejemplos editoriales, no afirmaciones sobre lo que los equipos originales querían decir.

## 1. Plantilla sin rellenar con el trabajo real escondido en notas

Fuente: [18F/cic-site #158 — “CIC page margins differ from paragraphs to bullet lists”](https://github.com/18F/cic-site/issues/158)

Antes:

> As a [user or stakeholder type], I want [goal], so that [some reason/business value]
>
> Notes: All non-homepage were observed having different margins when paragraphs and bullet lists were used
>
> Acceptance criteria: z

Qué falló: la plantilla canónica estaba presente pero nunca se rellenó. El dato útil estaba en `Notes`, mientras el criterio de aceptación era literalmente la letra `z`.

Después:

```markdown
Como usuaria gubernamental que lee guías de contratación cloud,
quiero un espaciado consistente entre párrafos y listas con viñetas,
para poder escanear páginas largas sin confundir elementos de lista con nuevas secciones.

Criterios de aceptación:
- Dada una página interior con un párrafo seguido de una lista, cuando se renderiza en escritorio y móvil, entonces el espaciado usa el mismo ritmo vertical definido para páginas de contenido.
- Dada una lista anidada, cuando se renderiza, entonces la anidación cambia la indentación sin cambiar el margen exterior de la página.
- Dada una página de contenido sin listas, cuando se publica el cambio, entonces su espaciado existente permanece igual.

Restricciones y notas no funcionales:
- El contenido sigue siendo legible sin scroll horizontal a 320 píxeles CSS de ancho.

Fuera de alcance:
- El espaciado de la home.
- Un rediseño tipográfico más amplio.
```

## 2. Cuatro momentos de notificación comprimidos en una historia demasiado grande

Fuente: [18F/dol-whd-14c #14 — actualizaciones de estado para solicitantes](https://github.com/18F/dol-whd-14c/issues/14)

Antes:

> As an Applicant, I want to receive status updates via email notifications, so that I know where my application is in the process.
>
> Acceptance Criteria: Applicant receives email during the following actions: submission, decision, reminder 60 days out, Expiration

Qué falló: la necesidad de usuario es clara, pero la historia agrupa cuatro disparadores y estados distintos. “Recibe email” no define qué contenido observable ni qué comportamiento de fallo cuenta como terminado.

Después — primer corte vertical:

```markdown
Como solicitante,
quiero recibir una confirmación por email cuando se envía mi solicitud,
para saber que entró en el proceso de revisión y tener una referencia para seguimiento.

Criterios de aceptación:
- Dada una solicitud válida, cuando el envío se completa, entonces el solicitante recibe un email con la referencia y la fecha de envío.
- Dado que el email de la solicitud es inválido o no está disponible, cuando el envío se completa, entonces la solicitud igualmente se acepta y la entrega faltante queda visible para el personal.
- Dado que el mismo evento de confirmación se procesa dos veces, cuando llega el segundo evento, entonces el solicitante no recibe un email duplicado.

Restricciones y notas no funcionales:
- El email de confirmación se envía dentro de los 5 minutos posteriores al envío en el 95% de las solicitudes aceptadas.

Fuera de alcance:
- Emails de decisión.
- Recordatorios de renovación.
- Avisos de expiración de certificados.
```

Los disparadores excluidos no se borran; se convierten en historias separadas que pueden entregarse de forma independiente.

## 3. Un spike vestido de historia de usuario

Fuente: [mdn/sprints #968 — “React Spike: Try a single-page architecture for wiki pages”](https://github.com/mdn/sprints/issues/968)

Antes:

> As an MDN developer, I want to experiment with single-page architecture and client-side navigation, so I can determine whether this is a realistic path forward for MDN and so I know what the performance of client-side navigation is compared to full page reloads.
>
> Acceptance criteria: client side navigation is working; we have timing data comparing client-side navigation to full page reloads

Qué falló: es trabajo de investigación honesto, pero no un corte de valor de usuario. El resultado útil es una decisión con evidencia. Llamarlo historia de usuario oculta el timebox y el entregable de decisión.

Después — enfoque de spike:

```markdown
Necesidad de decisión:
Como responsable técnico de MDN,
quiero evidencia que compare navegación cliente con recargas completas de página,
para que el equipo pueda decidir si sigue investigando una arquitectura de página única.

Timebox: 3 días de ingeniería.

Criterios de aceptación:
- Los datos de tiempo comparan navegación cliente con recargas completas para las mismas páginas wiki representativas.
- El documento registra qué funcionó, qué falló y qué restricciones no se probaron.
- El resultado recomienda explícitamente una siguiente acción: hacer otro prototipo, aplazar o rechazar el enfoque.

Fuera de alcance:
- Implementación en producción.
- Un plan completo de migración.
```

## 4. Trabajo enabler con tareas junto a los criterios de aceptación

Fuente: [alphagov/govuk-infrastructure #4883 — “Rationalise permissions group names”](https://github.com/alphagov/govuk-infrastructure/issues/4883)

Antes:

> As a human onboarding another human, I want the names of the template permission sets to match what they grant, so that there's less confusion when managing permission sets
>
> What’s Needed: compare names, decide if names and purposes match, correct misleading names, update onboarding docs
>
> Acceptance Criteria: names accurately reflect what they do; documentation refers to the new names

Qué funcionó: el consumidor y el beneficio operativo son concretos. Lo que todavía difumina la frontera: las tareas de implementación están junto a los criterios de aceptación, y el caso borde sensible de seguridad queda implícito en vez de testeable.

Después:

```markdown
Como operador de plataforma que incorpora una nueva persona de ingeniería,
quiero que los nombres de los conjuntos de permisos coincidan con el acceso que conceden,
para asignar acceso sin interpretar mal el nivel de privilegio.

Criterios de aceptación:
- Dado el inventario de conjuntos de permisos, cuando se comparan los nombres con los permisos reales, entonces cada nombre engañoso se renombra o queda documentado como excepción explícita.
- Dada documentación de incorporación y acceso que usaba un nombre antiguo, cuando se publica el cambio, entonces esas referencias usan el nombre nuevo.
- Dado un conjunto de permisos cuyo nombre cambia, cuando se revisa el cambio, entonces el acceso concedido permanece igual salvo que la diferencia esté documentada y aprobada.
- Dados nombres de equipos de GitHub referenciados por los conjuntos de permisos, cuando son engañosos, entonces se aplica la misma regla de renombrar o documentar excepción.

Restricciones y notas no funcionales:
- El cambio no debe aumentar el acceso permanente a producción de ninguna persona de ingeniería existente.

Fuera de alcance:
- Rediseñar el modelo de permisos.
- Cambiar quién es elegible para acceso de producción.
```
