# Recursos del Sistema Operativo de Code Review Basado en Riesgo

Archivos complementarios de la guía de StackPractices sobre code review basado en riesgo.

A diferencia de una checklist genérica, este paquete se centra en las decisiones operativas de la revisión:

- cómo clasificar un cambio según su radio de impacto;
- qué decir cuando la conversación de revisión se complica;
- qué muestran los hilos públicos de PRs cuando fallan el alcance o el proceso.

## Archivos

| Archivo | Propósito |
| --- | --- |
| `src/review-checklist.md` | Checklist de triage para decidir número de revisores, alcance y evidencia |
| `src/comment-examples.md` | Scripts adaptables para conversaciones difíciles de revisión |
| `src/public-pr-review-cases.json` | Métricas y citas verificables extraídas de hilos públicos de GitHub el 2026-12-04 |
| `assets/review-thread-split-request.png` | Hilo de Kubernetes donde un revisor pide separar un fix mezclado con refactoring |
| `assets/review-thread-external-contributor.png` | Hilo de VS Code con feedback de diseño y respuesta del contribuidor externo |
| `assets/review-thread-hotfix-follow-up.png` | Hilo de Next.js con el límite del hotfix temporal, el merge y el seguimiento posterior |

## Reproducir las métricas de casos públicos

Las métricas de `public-pr-review-cases.json` se extrajeron con la CLI de GitHub. Ejemplo:

```bash
gh pr view 69788 --repo vercel/next.js --json number,title,url,createdAt,mergedAt,reviews,comments,files,additions,deletions,state
```

Los comentarios de review y los comentarios de issue son objetos separados de la API. Las cuentas bot y los resúmenes de review pueden distorsionar recuentos ingenuos, así que inspecciona el hilo bruto antes de tratar cualquier número como benchmark. El JSON es evidencia de patrones de proceso, no un objetivo de rendimiento.

## Licencia

Puedes usar y adaptar estos archivos dentro de tu equipo. Mantén los enlaces a los hilos públicos originales cuando cites a mantenedores o contribuidores.
