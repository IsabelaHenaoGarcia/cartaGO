# SOMBRA AI — Sistema visual

## Dirección

**Cartografía para moverse** presenta la ciudad como una red clara de destinos conectados. El motivo de línea y estaciones aparece en la navegación y orienta sin fingir que ya hay datos geográficos. La interfaz prioriza lectura rápida, acciones evidentes y una bienvenida breve.

## Tokens

| Uso | Token | Valor |
| --- | --- | --- |
| Sombra principal | `--color-shade` | `#155653` |
| Sombra profunda | `--color-shade-deep` | `#104845` |
| Sombra suave | `--color-shade-soft` | `#E5F1EE` |
| Sol / énfasis | `--color-sun` | `#A94D00` |
| Fondo cálido | `--color-ground` | `#F7F8F4` |
| Superficie | `--color-paper` | `#FFFFFF` |
| Texto principal | `--color-ink` | `#20302F` |
| Texto secundario | `--color-ink-muted` | `#52625F` |
| Borde | `--color-line` | `#D7E1DD` |

Familia tipográfica: DM Sans, servida desde `@fontsource/dm-sans`. Iconografía: Bootstrap Icons. No se usan emojis ni otra biblioteca de iconos.

## Comodidad

Los colores semánticos viven en `src/styles/index.css`: muy cómodo `#1B6B47`, cómodo `#4D6A12`, moderado `#85600B`, calor intenso `#9A4D00`, peligroso `#AE332E` y desconocido `#52625F`. La categoría no se comunica solo por color: el medidor presenta valor y etiqueta accesible.

## Componentes y forma

Controles con radio de 12 px, tarjetas blancas con borde sutil y radio de 16 px, sombras suaves para separar capas. El foco visible usa un anillo ámbar. Botones y navegación mantienen zonas táctiles amplias.

## Adaptación

En móvil, cabecera mínima y navegación inferior de cinco destinos; en escritorio, rail lateral compacto. La navegación conserva la red gráfica como detalle funcional y evita decoración cartográfica sin datos.

## Movimiento

Transiciones discretas de 150–250 ms. Las reglas de `prefers-reduced-motion` reducen o eliminan el movimiento no esencial.

## Alcance de Front 1

La bienvenida de tres pasos solicita un alias que se guarda localmente. Las páginas de módulos son estados de inicio vacíos; las capas geográficas y las funciones de cada módulo quedan para sus entregas aprobadas.

## SOMBRA MOVE

El mapa real de Cartago ocupa el área de trabajo. Los controles habituales del mapa permanecen visibles: origen/destino y búsqueda arriba, controles de hora y capas abajo. La navegación existente se conserva. En pantallas anchas el planificador y la comparación comparten el mapa; en móvil la comparación y el detalle de comodidad usan el bottom sheet existente.

La línea recomendada se divide en tramos y usa el `pct_sombra` devuelto por el backend para presentar poca, algo o más sombra; la ruta rápida queda gris discontinua. La hora aparece como una secuencia de barras con la categoría devuelta por el timeline; el control acepta pasos de 30 minutos. Las capas de sombras y calor se pueden apagar; alertas y Oasis Aliados permanecen identificables. Los datos de demostración o estimados reciben una insignia visible. No se dibujan geometrías ficticias.
