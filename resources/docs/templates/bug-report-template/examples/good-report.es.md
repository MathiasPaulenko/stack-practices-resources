# La hoja de pago no se abre en iOS Safari al aplicar un descuento

## Resumen

En iOS Safari, el botón "Pagar ahora" registra el toque, pero la hoja de pago nunca se abre cuando el carrito contiene el código FALL10. El mismo carrito abre la hoja en Safari de escritorio y en iOS Safari sin descuento.

## Pasos para reproducir

1. Abre `https://staging.example-shop.internal/checkout` en Safari en un iPhone con iOS 18.1.
2. Añade el SKU `MUG-014` al carrito y continúa al checkout.
3. Aplica el código `FALL10`; confirma que el total baja de $24.00 a $21.60.
4. Toca "Pagar ahora" una vez y espera cinco segundos.

## Comportamiento esperado

La hoja de pago se abre con el total descontado de $21.60.

## Comportamiento actual

El botón entra en estado presionado, no se abre la hoja de pago y no aparece ningún banner de error. Safari Web Inspector muestra:

```text
TypeError: undefined is not an object (evaluating 'discount.eligible')
    applyDiscount — checkout.js:418
    handlePaymentTap — checkout.js:522
```

## Entorno

- SO/dispositivo: iOS 18.1, iPhone 15
- Navegador: Safari 18.1
- Versión de app: 4.2.1, build 20261109
- Entorno: staging, checkout service release 2026.11.09-02

## Introducido en

Se observó por primera vez en 4.2.1. El mismo flujo funciona en 4.2.0 en el mismo dispositivo, así que probablemente es una regresión del rollout de descuentos.

## Severidad

Alta. Las personas que usan iOS Safari con un código de descuento no pueden completar el checkout. Aproximadamente el 12% de las sesiones móviles de checkout de la semana pasada usaban un código, según el dashboard del funnel.

## Evidencia

- Grabación de pantalla: `checkout-ios-discount-fall10.mp4`
- Extracto de consola de Web Inspector copiado arriba
- Request ID de la actualización final del carrito: `cart-refresh-2026-11-10T14-32-18Z-9f3c`
- No se incluye cookie de autenticación ni datos personales de clientes

## Contexto adicional

- Frecuencia: se reproduce en 10/10 intentos con FALL10; 0/10 intentos sin código
- Solución alternativa: quitar el código de descuento o completar el checkout en escritorio
- Relacionado: problema de redondeo de totales BUG-0987, pero ese bug no bloquea la hoja de pago
