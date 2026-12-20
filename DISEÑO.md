# NÚCLEO · sistema de diseño

Estilo **Placa anodizada**: la interfaz parece el panel de metal de un equipo. La máquina (el render) es la
protagonista; la interfaz se hace a un lado.

## Color

| Token | Valor | Uso |
|---|---|---|
| `--fondo` | `#1b1c1f` | Fondo de la página (el mismo con el que se compusieron las pruebas del render) |
| `--placa-a` → `--placa-b` | `#26282c` → `#1d1e21` | Placas (escenario, tarjeta de cotizar) |
| `--linea` | `#2e3035` | Divisiones de la rejilla |
| `--borde` | `#44474d` | Borde de botones |
| `--tinta` | `#eceef1` | Títulos y texto importante |
| `--texto` | `#aeb2b9` | Texto de lectura |
| `--tenue` | `#8a8f97` | Etiquetas y lecturas (5:1 sobre el fondo, pasa AA) |
| `--ambar` | `#ffb547` | **Solo lo activo:** LED de botones, número de la pieza actual, cota |

Regla: el ámbar nunca decora. Si algo es ámbar, es porque está encendido o es la pieza actual.

## Tipografía

| Rol | Fuente | Detalle |
|---|---|---|
| Títulos | Barlow Condensed 600 | Texto "grabado": sombra `0 2px 0 #000` + brillo `0 -1px 0 rgba(255,255,255,.07)` |
| Texto | Barlow 400/500 | 16–19 px, interlineado 1.55, máximo ~34 caracteres por línea |
| Lecturas | JetBrains Mono 400 | 12 px, números tabulares, como el display de un instrumento |

Las tres van en `sitio/fonts/` (subconjunto latino, ~21 KB cada una). Se eligió Barlow Condensed en vez de la
Bahnschrift del boceto porque Bahnschrift solo existe en Windows.

## Superficies

- Textura de aluminio cepillado: líneas verticales de 1 px al 1,4% de blanco cada 3 px.
- Placas con bisel: borde `#33363b`, brillo interior arriba y sombra interior abajo, radio 16 px.
- Tornillos en las esquinas, cada uno con la ranura girada distinto (como en la vida real).
- Botón físico con LED ámbar.

## Movimiento (reglas de Emil Kowalski)

| Qué | Curva | Duración |
|---|---|---|
| Texto que entra | `cubic-bezier(0.23, 1, 0.32, 1)` (ease-out fuerte) | 320 ms opacidad, 420 ms desplazamiento de 10 px |
| Texto que sale | `ease` | 160 ms (salir rápido, entrar con calma) |
| Escalonado de los hijos | — | 0 / 40 / 85 / 125 ms |
| Cota: línea que se dibuja | ease-out fuerte | 380 ms, después de 80 ms |
| Cota: nombre | ease-out fuerte | 260 ms, después de 260 ms |
| Botón al presionar | ease-out fuerte | `scale(0.97)` en 160 ms |
| Piezas en el render | QUART ease-out (Blender) | — |
| Cámara en el render | SINE ease-in-out (Blender) | — |

- El fotograma sigue al scroll de forma lineal, porque la curva ya viene dentro del render.
- Los paneles cambian **por estado**, no por scrub, para que cada entrada se vea completa.
- Hover solo en `(hover: hover) and (pointer: fine)`.
- Con `prefers-reduced-motion`: sin Lenis, sin scrub (cada tramo muestra el fotograma final de su pieza) y sin
  desplazamientos; solo fundidos.

## Composición

- Escritorio: rejilla 5fr / 7fr, texto a la izquierda y escenario cuadrado a la derecha.
- Vertical o menos de 900 px: escenario arriba (47svh) y texto abajo.
- Sección "Cómo armamos": rejilla estricta de 3 módulos con divisiones de 1 px.
