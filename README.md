# NÚCLEO · PCs armadas a medida

Landing page de una marca inventada que arma PCs a pedido. Una torre de PC **modelada y renderizada en Blender** se
desarma pieza por pieza mientras haces scroll, y cada componente se explica en palabras simples.

**Verla en vivo:** https://nobody2077.github.io/nucleo-pc/

![La tarjeta gráfica sale de la torre y una cota ámbar la señala](docs/capturas/pc_3gpu.jpg)

> Marca inventada · demo de portafolio. No hay logos, precios ni testimonios reales.

## Del boceto a la página

El estilo, **Placa anodizada**, se eligió entre tres bocetos: grafito cepillado, texto "grabado", tornillos y un solo
acento ámbar reservado para lo que está activo.

![Izquierda: boceto A; derecha: la página terminada](docs/capturas/comparacion_boceto_final.jpg)

## El recorrido

| Portada | 01 · Gabinete |
|---|---|
| ![Portada](docs/capturas/pc_0intro.jpg) | ![Gabinete](docs/capturas/pc_1gab.jpg) |

| 05 · Procesador | 08 · Placa madre |
|---|---|
| ![Procesador](docs/capturas/pc_5cpu.jpg) | ![Placa madre](docs/capturas/pc_8placa.jpg) |

| Cierre | Cómo armamos |
|---|---|
| ![Cierre](docs/capturas/pc_9fin.jpg) | ![Cómo armamos](docs/capturas/pc_zcomo.jpg) |

En el celular la torre va arriba y el texto abajo:

![La página en un celular de 390 px](docs/capturas/celular.jpg)

## Cómo está hecha

### 1. La torre (Blender 4.5, todo por script)
- `blender/crear_torre.py` construye la escena entera con `bpy`: gabinete, vidrio templado, placa madre con pistas,
  procesador con disipador de cobre, tarjeta gráfica, RAM, M.2, fuente, ventiladores con aspas curvas y cables con
  curvas Bézier. Ningún modelo descargado.
- `blender/animar_torre.py` anima la "vista explosionada": cada pieza cuelga de un *Empty* que se mueve con curva
  QUART ease-out, y la cámara se aleja con SINE ease-in-out. El encuadre final se calcula con una búsqueda binaria.
- `blender/render_final.py` renderiza 150 fotogramas en **Cycles por CPU** (128 muestras + OpenImageDenoise, fondo
  transparente). Tardó 1 h 36 min con prioridad baja.
- `blender/posiciones.py` proyecta cada pieza a coordenadas de pantalla (`posiciones.json`); la página las usa para
  dibujar las cotas.

### 2. La página (HTML + CSS + JS, sin build)
- **Secuencia en canvas:** el progreso del scroll elige uno de los 150 fotogramas WebP y lo dibuja en un `<canvas>`.
  Es más preciso que adelantar un `<video>`, y funciona hacia adelante y hacia atrás.
- **Tramos:** la pista se divide en intro, 8 piezas y cierre. Cada pieza termina de salir al 70% de su tramo; el
  resto es una pausa para leer, y ahí aparece la **cota ámbar** (punto + línea + nombre) sobre la pieza.
- **Carga progresiva:** primero 1 de cada 16 fotogramas, luego se rellenan los huecos. Si falta uno, se dibuja el más
  cercano. En celular se usan los de 720 px (3,3 MB en total); en escritorio, los de 1200 px (5,2 MB).
- **GSAP ScrollTrigger + Lenis** para leer el scroll y suavizar la rueda (un solo reloj: el ticker de GSAP).
- **Movimiento de interfaz** según las reglas de Emil Kowalski: ease-out fuerte para lo que entra, salida más rápida
  que la entrada, escalonado de 40 ms, botones que se hunden al presionarlos, hover solo con mouse.
- **Accesible:** respeta "reducir movimiento" (sin scrub ni desplazamientos, solo fundidos), contraste AA, foco
  visible, enlace para saltar a cotizar y lectura normal si no hay JavaScript.
- **Fuentes locales:** Barlow Condensed (títulos), Barlow (texto) y JetBrains Mono (lecturas tipo instrumento).

## Verla en tu computadora

```bash
cd sitio
python -m http.server 8765
# abrir http://127.0.0.1:8765
```

## Estructura

```
blender/   scripts de Blender (modelo, animación, render, posiciones)
sitio/     la página publicada: index.html, css/, js/, fonts/, frames/desktop y frames/movil
docs/      capturas para este README
```

Los archivos `.blend` y los PNG del render no se suben al repositorio (pesan demasiado); se regeneran con los scripts.
