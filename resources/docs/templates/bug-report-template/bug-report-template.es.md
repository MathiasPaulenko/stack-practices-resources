# [Síntoma] en [superficie] cuando [condición]

## Resumen

[Una o dos frases: qué falla, dónde y bajo qué condición. Incluye el texto exacto del error si existe.]

## Pasos para reproducir

1. Parte de [estado conocido: página, estado de cuenta, feature flag, dataset o archivo de entrada].
2. [Acción con entrada o comando exacto].
3. [Acción siguiente].
4. Observa [el punto donde el comportamiento se desvía].

## Comportamiento esperado

[Qué debería haber pasado, incluida la salida o el estado esperado.]

## Comportamiento actual

[Qué pasó en realidad. Cita el texto exacto del error o pega la salida relevante.]

## Entorno

- SO/dispositivo: [Windows 11 / macOS 15 / iOS 18 / Android 15 / distribución Linux]
- Navegador/runtime: [Chrome 131 / Safari 18 / Node.js 22.11 / Python 3.13]
- Versión/build/commit de la app: [v2.4.1 / build 20261109 / commit sha]
- Entorno de despliegue: [producción / staging / local / entorno del cliente]
- URL, endpoint, archivo o pantalla: [ubicación exacta]

## Introducido en

[Primera versión o commit donde aparece el bug, o el límite último-bueno/primer-malo. Escribe "desconocido" si no lo sabes.]

## Severidad

- [ ] Crítica — pérdida de datos, exposición de seguridad o caída completa
- [ ] Alta — flujo principal bloqueado o sin solución alternativa usable
- [ ] Media — flujo degradado, pero existe una solución alternativa
- [ ] Baja — problema cosmético o molestia menor

Impacto: [a quién afecta, con qué frecuencia y qué no puede hacer]

## Evidencia

- Captura o grabación corta: [enlace o adjunto]
- Error de consola, stack trace o extracto de log: [pega texto, no solo una captura]
- Petición/respuesta fallida o request ID: [estado, extracto del cuerpo, request/trace/correlation ID]
- Verificación de redacción: [ ] Eliminé tokens, cookies, credenciales, datos de clientes y URLs privadas que no necesitan ser públicas

## Contexto adicional

- Frecuencia: [siempre / x de y intentos / una vez / desconocida]
- Solución alternativa: [solución exacta / ninguna / desconocida — no dejes este campo vacío]
- Issues, PRs, incidentes o solicitudes relacionadas: [enlaces]
- Cambios recientes que pueden estar relacionados: [deploy, migración, actualización de dependencia, feature flag]
