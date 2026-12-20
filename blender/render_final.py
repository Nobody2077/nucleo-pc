"""NÚCLEO · render final en Cycles (CPU) de la secuencia de 150 imágenes.

Uso (desde torre-componentes, con prioridad baja; ver NOTAS_PRIVADAS.md):
  blender.exe --background blender/torre_animada.blend --python blender/render_final.py

Protecciones:
  - threads fijos en 10 de 12: quedan 2 hilos libres para Windows;
  - reanudable: use_overwrite = False salta las imágenes ya guardadas, y sin
    «placeholder» un fotograma cortado a la mitad no deja un archivo vacío
    (cada PNG se escribe solo cuando está completo);
  - la prioridad baja se pone al lanzar el proceso (no desde aquí).
"""
import os

import bpy

AQUI = os.path.dirname(os.path.abspath(__file__))
s = bpy.context.scene

s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = 128
s.cycles.use_denoising = True
s.cycles.denoiser = "OPENIMAGEDENOISE"

s.render.threads_mode = "FIXED"
s.render.threads = 10

s.render.film_transparent = True
s.render.resolution_x = s.render.resolution_y = 1200
s.render.resolution_percentage = 100
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGBA"
s.render.image_settings.compression = 15

s.render.use_overwrite = False
s.render.use_placeholder = False

carpeta = os.path.join(AQUI, "render", "png")
os.makedirs(carpeta, exist_ok=True)
s.render.filepath = os.path.join(carpeta, "f_")
bpy.ops.render.render(animation=True)
print("RENDER FINAL TERMINADO")
