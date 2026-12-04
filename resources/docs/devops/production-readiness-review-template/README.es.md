# Plantilla de Production Readiness Review — Recursos complementarios

Archivos companion de [Plantilla de Production Readiness Review](https://stackpractices.com/es/docs/production-readiness-review-template/) en StackPractices.

## Archivos

| Archivo | Propósito |
|---------|-----------|
| `production-readiness-review-template.es.md` | PRR rellenable en blanco — 10 dominios con columna de evidencia por ítem, rúbrica de riesgo, reglas de decisión y tabla de sign-off |
| `example-filled.es.md` | Una revisión real rellenada y puntuada (notification service, pase condicional con hallazgos trackeados) |

## Cómo usarlo

1. Copia `production-readiness-review-template.es.md` en la wiki o repo de docs de tu equipo.
2. El owner del servicio pre-rellena cada casilla con su enlace de evidencia y hace circular la checklist al menos 5 días hábiles antes de la sesión.
3. Recorre los 10 dominios en orden; una casilla solo se marca con el artefacto adjunto.
4. Registra cada gap en las Notas de Revisión y púntalo con la rúbrica — High bloquea el lanzamiento, Medium sale trackeado, Low se revisa en la próxima re-revisión.
5. Recoge el sign-off por rol — ingeniería, producto, seguridad y SRE firman su propio dominio.
6. Decide: pass, conditional (lanzamiento con gaps trackeados) o fail (corregir y reprogramar).
7. Mueve los hallazgos a tu issue tracker; el trabajo sin asignar es trabajo sin terminar.

Compara con `example-filled.es.md` para calibrar la severidad de los hallazgos y la decisión pass / conditional / fail.
