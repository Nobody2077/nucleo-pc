"""NÚCLEO · anima la vista explosionada sobre torre.blend.

Uso (desde la carpeta torre-componentes, después de crear_torre.py):
  blender.exe --background blender/torre.blend --python blender/animar_torre.py -- [--prueba]

Qué hace:
  - Pone keyframes a los Empties P_xx: cada pieza sale en orden, solapándose
    con la anterior (una sola coreografía, no una lista de pasos).
  - Piezas con ease-out (arrancan rápido, aterrizan suave); cámara con
    ease-in-out (nunca frena de golpe).
  - Encuadra la cámara final sola con camera_fit_coords.
  - Guarda torre_animada.blend. Con --prueba renderiza una hoja de contacto
    y una vista previa en video de baja resolución en blender/pruebas/.
"""
import math
import os
import shutil
import subprocess
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
escena = bpy.context.scene
OB = bpy.data.objects

FPS = 30
FIN = 150                      # 150 fotogramas = 150 imágenes de la secuencia
escena.render.fps = FPS
escena.frame_start = 1
escena.frame_end = FIN

# El ventilador trasero sale hacia atrás: le damos su propio Empty.
trasero = bpy.data.objects.new("P_07b_Ventilador_trasero", None)
escena.collection.objects.link(trasero)
OB["Ventilador trasero"].parent = trasero

# ---------------------------------------------------------- coreografía
# (grupo, [(fotograma, desplazamiento)...])  el primer tramo parte de (0,0,0)
COREO = {
    # La cámara mira desde el lado del vidrio: -X va HACIA la cámara.
    # La izquierda de la pantalla es -X +Y, así el vidrio sale del cuadro.
    "P_00_Vidrio":              [(12, (0, 0, 0)), (34, (-0.75, 0.6, 0.04))],
    "P_09_Cables":              [(22, (0, 0, 0)), (38, (0.10, 0, 0))],  # tras la bandeja; lo que sobra sale por el lateral que no se ve
    "P_07_Ventiladores":        [(28, (0, 0, 0)), (50, (0, -0.26, 0))],
    "P_07b_Ventilador_trasero": [(30, (0, 0, 0)), (50, (0, 0.20, 0.02))],
    "P_03_GPU":                 [(40, (0, 0, 0)), (64, (-0.33, 0, -0.07))],
    "P_02_RAM":                 [(52, (0, 0, 0)), (74, (-0.17, 0, 0.25))],
    "P_01_Procesador":          [(62, (0, 0, 0)), (86, (-0.30, 0, 0.15))],
    "P_05_M2":                  [(74, (0, 0, 0)), (92, (-0.15, 0, 0.035))],
    "P_06_Fuente":              [(84, (0, 0, 0)), (96, (0, 0, -0.17)), (108, (-0.24, 0, -0.19))],
    "P_04_Placa_madre":         [(98, (0, 0, 0)), (120, (-0.12, 0, 0))],
}


def curvas(obj):
    """Las F-curves de un objeto (API vieja y la de acciones por capas)."""
    act = obj.animation_data.action
    if hasattr(act, "fcurves") and len(act.fcurves):
        return list(act.fcurves)
    out = []
    for capa in act.layers:
        for tira in capa.strips:
            out.extend(tira.channelbag(obj.animation_data.action_slot).fcurves)
    return out


def suavizar(obj, tipo, easing):
    for fc in curvas(obj):
        for kp in fc.keyframe_points:
            kp.interpolation = tipo
            kp.easing = easing


for nombre, tramos in COREO.items():
    o = OB[nombre]
    for f, d in tramos:
        o.location = d
        o.keyframe_insert("location", frame=f)
    suavizar(o, "QUART", "EASE_OUT")

# ------------------------------------------------- encuadre automático
cam = OB["Cámara"]
objetivo = OB["Objetivo cámara"]
inicio_cam = cam.location.copy()
inicio_obj = objetivo.location.copy()

escena.frame_set(FIN)
dg = bpy.context.evaluated_depsgraph_get()
puntos = []
vidrio = set(OB["P_00_Vidrio"].children)          # ya salió del cuadro
for o in escena.objects:
    # Solo mallas: las curvas (cables) reportan una caja engañosa de ~2 m.
    if o.type == "MESH" and not o.hide_render and o not in vidrio:
        ev = o.evaluated_get(dg)
        puntos += [ev.matrix_world @ Vector(c) for c in ev.bound_box]
centro = sum(puntos, Vector()) / len(puntos)

# Dirección final: un poco más de frente que la inicial (órbita suave).
d_ini = (inicio_obj - inicio_cam).normalized()
giro = math.radians(-14)
d_fin = Vector((d_ini.x * math.cos(giro) - d_ini.y * math.sin(giro),
                d_ini.x * math.sin(giro) + d_ini.y * math.cos(giro),
                d_ini.z * 0.8)).normalized()

temporal = bpy.data.objects.new("cam_temporal", cam.data)
escena.collection.objects.link(temporal)
temporal.rotation_euler = d_fin.to_track_quat("-Z", "Y").to_euler()


def cabe(dist, margen=0.07):
    """¿Todos los puntos caen dentro del cuadro (con margen) a esta distancia?"""
    temporal.location = centro - d_fin * dist
    bpy.context.view_layer.update()
    for p in puntos:
        v = world_to_camera_view(escena, temporal, p)
        if not (margen <= v.x <= 1 - margen and margen <= v.y <= 1 - margen):
            return False
    return True


# Búsqueda binaria: si no cabe, alejar; si cabe, probar más cerca.
cerca, lejos = 0.3, 8.0
for _ in range(20):
    medio = (cerca + lejos) / 2
    if cabe(medio):
        lejos = medio
    else:
        cerca = medio
bpy.data.objects.remove(temporal)
print(f"DISTANCIA FINAL {lejos:.2f} m")
fin_cam = centro - d_fin * lejos
fin_obj = centro.copy()

for f, c, t in [(1, inicio_cam, inicio_obj), (14, inicio_cam, inicio_obj),
                (122, fin_cam, fin_obj), (FIN, fin_cam + d_fin * 0.06, fin_obj)]:
    cam.location = c
    objetivo.location = t
    cam.keyframe_insert("location", frame=f)
    objetivo.keyframe_insert("location", frame=f)
suavizar(cam, "SINE", "EASE_IN_OUT")
suavizar(objetivo, "SINE", "EASE_IN_OUT")
escena.frame_set(1)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, "torre_animada.blend"))
print("GUARDADO torre_animada.blend")

# ---------------------------------------------------------------- prueba
if "--prueba" in ARGS:
    salida = os.path.join(AQUI, "pruebas", "anim")
    os.makedirs(salida, exist_ok=True)
    escena.render.resolution_x = escena.render.resolution_y = 480
    escena.eevee.taa_render_samples = 24
    escena.render.film_transparent = False      # vista previa sobre el grafito
    fondo = escena.world.node_tree.nodes["Background"].inputs["Color"]
    fondo.default_value = (0.0103, 0.011, 0.0130, 1)   # ≈ #1b1c1f
    escena.render.image_settings.color_mode = "RGB"
    escena.render.filepath = os.path.join(salida, "f_")
    bpy.ops.render.render(animation=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(FPS),
                        "-i", os.path.join(salida, "f_%04d.png"), "-pix_fmt", "yuv420p",
                        "-vf", "scale=480:480", os.path.join(AQUI, "pruebas", "despiece_previa.mp4")])
        print("VIDEO LISTO")
    print("PRUEBA LISTA")
