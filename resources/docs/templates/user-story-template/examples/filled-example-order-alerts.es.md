# Historia de Usuario: avisos de estado del pedido

## Historia

Como cliente de la aplicación móvil,
quiero saber inmediatamente cuando cambia el estado de mi pedido,
para poder seguir la entrega sin abrir la aplicación repetidamente.

## Criterios de Aceptación

- Dado un cliente con un pedido en curso y avisos activados, cuando el estado cambia a enviado, entonces el cliente recibe un aviso con el número de pedido y el nuevo estado.
- Dado un cliente con un pedido en curso y avisos activados, cuando el estado cambia a entregado, entonces el cliente recibe un aviso con el número de pedido y el nuevo estado.
- Dado un cliente que desactivó los avisos de pedidos, cuando cambia el estado del pedido, entonces no se envía ningún aviso.
- Dado que el mismo cambio de estado se recibe dos veces, cuando se procesa el segundo evento, entonces el cliente no recibe un aviso duplicado.

## Restricciones y Notas No Funcionales

- El aviso se envía dentro de los 30 segundos posteriores al cambio de estado en el 95% de los eventos.
- Los avisos exponen solo el número de pedido y el estado; no exponen la dirección completa ni datos de pago.

## Fuera de Alcance

- Entrega por correo electrónico o SMS.
- Horarios de silencio para avisos.
- Avisos comerciales o promocionales.

## Preguntas Abiertas

- Ninguna.

## Checklist de Preparación

- [x] El rol es lo bastante concreto para entrevistarlo u observarlo.
- [x] El beneficio explica por qué importa el resultado.
- [x] Cada criterio de aceptación puede verificarse sin leer la implementación.
- [x] Al menos un camino negativo, de permisos, de fallo o de borde está cubierto.
- [x] Las exclusiones de alcance son explícitas.
- [x] El corte puede entregar valor visible para usuarios o consumidores sin esperar al resto de la épica.
- [x] Las decisiones de implementación están enlazadas como notas, no dentro del enunciado de la historia.
