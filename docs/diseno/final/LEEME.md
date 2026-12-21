# Evolución visual (diciembre de 2026): antes y después

La misma identidad (fondo de bosque oscuro, Barlow, magenta para la pérdida) con más jerarquía. El mapa y las imágenes siguen siendo lo principal. Cada pantalla tiene dos capturas, `-antes.jpg` y `-despues.jpg`, tomadas con los mismos datos: la demo real de Sentinel-2 después del flujo de 4 actores.

| Pantalla | Qué cambió |
|---|---|
| `05-analisis-detecciones` | Las 4 cifras forman **una sola franja de lecturas**: separadores finos, cifras más grandes, unidad pequeña y una marca magenta sobre la pérdida. Panel de detecciones más legible: el tipo ocupa una o dos líneas (antes eran cuatro), con la gravedad y la ubicación debajo, y el área y el estado juntos a la derecha |
| `06-analisis-filtro-alta` | **Filtro por gravedad** con conteos (Todas 32 · Alta 18 · Media 6 · Baja 8). Filtra la tabla **y las zonas dibujadas sobre el comparador** |
| `10-avisos-menu` | **Arreglo:** en *Avisos* ya no se resalta también *Alertas*. La sección activa lleva icono verde, negrita y `aria-current="page"` |
| `08-alertas-sin-resultados` | Estado vacío útil: dice qué pasó y ofrece **Quitar los filtros**. Sin alertas, el técnico ve **Ejecutar un análisis** y el concesionario, qué va a recibir. Sin vuelos, el técnico ve **Registrar vuelo** |
| `04-alerta-detalle` | Títulos de tarjeta en minúscula de oración en lugar de versalitas espaciadas. Lo mismo en las cabeceras de tabla |
| Todas | Título de página más grande. Cifras tabulares, para que los números se alineen. Transiciones de 150 ms en el menú, los botones y las filas. Fundido suave entre páginas con el menú fijo, que se desactiva con «reducir movimiento» |

## Accesibilidad (WCAG 2.1 AA)

Se midió el contraste de **todos los textos visibles** de 16 pantallas, con los 4 roles, sobre los estilos calculados del navegador: **0 textos por debajo de AA**. El mismo control, corrido sobre el diseño anterior, encontró el contador del menú (texto blanco sobre magenta, 3,53:1). Correcciones:

| Elemento | Antes | Ahora |
|---|---|---|
| Contador del menú y botón «Confirmar alerta» | blanco sobre magenta, 3,53:1 | fondo oscuro sobre magenta, 5,14:1 |
| Texto de ayuda de los campos | 3,61:1 | 5,17:1 |
| Borde de los campos (componente, 1.4.11) | 1,46:1 | ≥ 3:1 |

También mejoró el uso con teclado: cada detección del panel es un enlace real, que se alcanza con Tab. Antes solo se podía hacer clic en la fila.

## Verificación

- **Pruebas:** 7 nuevas en `alertas/tests.py` (`RedisenoDeInterfazTests`). Cubren el menú en Avisos, los filtros con conteos, los enlaces navegables con teclado y los estados vacíos. La suite queda en 138 pruebas.
- **Demo:** la demo completa de 4 actores (administrador, técnico, analista y cliente) pasa de punta a punta con Playwright, sobre una base limpia y sin errores.
