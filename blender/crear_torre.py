"""NÚCLEO · crea la torre de PC por piezas en Blender 4.5.

Uso (desde la carpeta torre-componentes):
  blender.exe --background --python blender/crear_torre.py -- [--prueba]

Qué hace:
  1. Empieza con una escena vacía.
  2. Modela cada componente con primitivas + bisel (nada de modelos ajenos).
  3. Cuelga cada componente de un Empty «P_xx_nombre»: moviendo ese Empty
     se mueve la pieza entera (así la fase 3 anima la vista explosionada).
  4. Arma un estudio oscuro con luz principal + luces de borde y fondo
     transparente (la página pone su propio grafito detrás).
  5. Guarda blender/torre.blend y, con --prueba, renderiza con Eevee
     una vista armada y una de despiece de prueba en blender/pruebas/.

Unidades: metros. Ejes: X = ancho (el vidrio mira a -X), Y = fondo
(el frente está en -Y), Z = arriba.
"""
import math
import os
import sys

import bpy

R = math.radians
AQUI = os.path.dirname(os.path.abspath(__file__))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

# ---------------------------------------------------------------- escena
bpy.ops.wm.read_factory_settings(use_empty=True)
escena = bpy.context.scene


def activar(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


# ------------------------------------------------------------ materiales
def material(nombre, color, metal=0.0, rugoso=0.5, **extra):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rugoso
    for clave, valor in extra.items():
        entrada = p.inputs[clave]
        entrada.default_value = (*valor, 1) if isinstance(valor, tuple) else valor
    return m


def aluminio_cepillado(nombre, color, rugoso=0.32):
    """Metal anodizado con rayado fino: el «cepillado» es una textura de ruido
    estirada en un eje que varía la rugosidad y el relieve."""
    m = material(nombre, color, metal=1.0, rugoso=rugoso, Anisotropic=0.55)
    n = m.node_tree.nodes
    l = m.node_tree.links
    p = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    mapeo = n.new("ShaderNodeMapping")
    mapeo.inputs["Scale"].default_value = (1.0, 1.0, 400.0)  # estira el ruido
    ruido = n.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 60.0
    ruido.inputs["Detail"].default_value = 8.0
    rampa = n.new("ShaderNodeMapRange")
    rampa.inputs["To Min"].default_value = rugoso - 0.08
    rampa.inputs["To Max"].default_value = rugoso + 0.08
    relieve = n.new("ShaderNodeBump")
    relieve.inputs["Strength"].default_value = 0.005
    l.new(coord.outputs["Object"], mapeo.inputs["Vector"])
    l.new(mapeo.outputs["Vector"], ruido.inputs["Vector"])
    l.new(ruido.outputs["Fac"], rampa.inputs["Value"])
    l.new(rampa.outputs["Result"], p.inputs["Roughness"])
    l.new(ruido.outputs["Fac"], relieve.inputs["Height"])
    l.new(relieve.outputs["Normal"], p.inputs["Normal"])
    return m


M = {
    "grafito": aluminio_cepillado("Grafito anodizado", (0.045, 0.047, 0.052)),
    "grafito_claro": aluminio_cepillado("Grafito claro", (0.12, 0.125, 0.135), 0.28),
    "aluminio": aluminio_cepillado("Aluminio aletas", (0.62, 0.63, 0.65), 0.22),
    "plastico": material("Plástico negro", (0.012, 0.012, 0.013), rugoso=0.55),
    "aspas": material("Aspas ahumadas", (0.02, 0.02, 0.022), rugoso=0.35,
                      **{"Coat Weight": 0.3}),
    "pcb": material("PCB mate", (0.018, 0.02, 0.022), rugoso=0.45,
                    **{"Coat Weight": 0.5, "Coat Roughness": 0.2}),
    "ranura": material("Ranura", (0.03, 0.03, 0.032), rugoso=0.4),
    "cobre": material("Cobre", (0.72, 0.36, 0.22), metal=1.0, rugoso=0.25),
    "niquel": material("Níquel", (0.7, 0.7, 0.72), metal=1.0, rugoso=0.12),
    "goma": material("Goma", (0.01, 0.01, 0.01), rugoso=0.85),
    # Vidrio ahumado: transparencia + reflejo (estable en Eevee y con fondo
    # transparente) en vez de refracción real.
    "vidrio": material("Vidrio templado", (0.02, 0.022, 0.026), rugoso=0.03,
                       Alpha=0.22, **{"Specular IOR Level": 0.7}),
    "serigrafia": material("Borde serigrafiado", (0.005, 0.005, 0.006), rugoso=0.3),
    # Luz neutra: el ámbar queda reservado para la interfaz de la página.
    "led": material("LED blanco", (1, 1, 1), rugoso=0.4,
                    **{"Emission Color": (0.92, 0.95, 1.0), "Emission Strength": 3.0}),
    # LED cercano a otras piezas: suave, para que no «queme» el plástico negro.
    "led_suave": material("LED suave", (1, 1, 1), rugoso=0.4,
                          **{"Emission Color": (0.92, 0.95, 1.0), "Emission Strength": 0.8}),
    "malla": material("Malla de cable", (0.014, 0.014, 0.016), rugoso=0.7,
                      **{"Sheen Weight": 0.4}),
}


def pistas_pcb(m):
    """Pistas de cobre bajo la máscara: dos texturas de ondas finas (una
    horizontal y otra vertical) que se turnan según un ruido; solo las crestas
    más altas se pintan, así salen líneas finas y quebradas."""
    n, l = m.node_tree.nodes, m.node_tree.links
    p = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    ondas = []
    for eje, escala in (("Y", 140.0), ("Z", 110.0)):
        w = n.new("ShaderNodeTexWave")
        w.wave_type = "BANDS"
        w.bands_direction = eje
        w.inputs["Scale"].default_value = escala
        l.new(coord.outputs["Object"], w.inputs["Vector"])
        ondas.append(w)
    ruido = n.new("ShaderNodeTexNoise")
    ruido.inputs["Scale"].default_value = 22.0
    l.new(coord.outputs["Object"], ruido.inputs["Vector"])
    turno = n.new("ShaderNodeMath")
    turno.operation = "GREATER_THAN"
    turno.inputs[1].default_value = 0.5
    l.new(ruido.outputs["Fac"], turno.inputs[0])
    elegir = n.new("ShaderNodeMix")  # float: A = horizontal, B = vertical
    l.new(turno.outputs[0], elegir.inputs[0])
    l.new(ondas[0].outputs["Fac"], elegir.inputs[2])
    l.new(ondas[1].outputs["Fac"], elegir.inputs[3])
    linea = n.new("ShaderNodeMath")
    linea.operation = "GREATER_THAN"
    linea.inputs[1].default_value = 0.93
    l.new(elegir.outputs[0], linea.inputs[0])
    color = n.new("ShaderNodeMix")
    color.data_type = "RGBA"
    color.inputs[6].default_value = (0.018, 0.02, 0.022, 1)
    color.inputs[7].default_value = (0.05, 0.056, 0.062, 1)
    l.new(linea.outputs[0], color.inputs[0])
    l.new(color.outputs[2], p.inputs["Base Color"])


pistas_pcb(M["pcb"])
if hasattr(M["vidrio"], "surface_render_method"):
    M["vidrio"].surface_render_method = "BLENDED"
else:
    M["vidrio"].blend_method = "BLEND"


# ------------------------------------------------------------- utilidades
def acabar(o, mat, bisel, padre):
    activar(o)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bisel:
        mod = o.modifiers.new("Bisel", "BEVEL")
        mod.width = bisel
        mod.segments = 3
        mod.limit_method = "ANGLE"
        bpy.ops.object.modifier_apply(modifier=mod.name)
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=R(35))
    except Exception:
        bpy.ops.object.shade_flat()
    if mat:
        o.data.materials.append(mat)
    if padre:
        o.parent = padre
    return o


def caja(nombre, dim, loc, mat, bisel=0.0015, padre=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = nombre
    o.scale = dim
    return acabar(o, mat, bisel, padre)


def cilindro(nombre, radio, alto, loc, mat, rot=(0, 0, 0), lados=48,
             bisel=0.0, padre=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=lados, radius=radio,
                                        depth=alto, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = nombre
    return acabar(o, mat, bisel, padre)


def unir(objs, nombre):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.active_object
    o.name = nombre
    return o


def restar(o, cortador):
    activar(o)
    mod = o.modifiers.new("Hueco", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.solver = "EXACT"
    mod.object = cortador
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cortador, do_unlink=True)


def grupo(nombre):
    """Empty del que cuelga una pieza completa (lo que se anima después)."""
    e = bpy.data.objects.new(nombre, None)
    e.empty_display_type = "PLAIN_AXES"
    e.empty_display_size = 0.05
    escena.collection.objects.link(e)
    return e


def aspa_curva(nombre, lado, grosor, angulo0, mat, nu=10, nv=6):
    """Aspa hecha con fórmulas: para cada punto (u = del eje a la punta,
    v = de un borde al otro) calculamos radio, ángulo y altura.
    - el ancho angular se angosta hacia la punta,
    - el «barrido» curva el aspa hacia adelante (u² = curva suave),
    - la altura cambia a lo largo de la cuerda: eso es el ángulo de ataque."""
    r0, r1 = lado * 0.18, lado * 0.455
    verts, caras = [], []
    for i in range(nu + 1):
        u = i / nu
        r = r0 + (r1 - r0) * u
        ancho = R(42) - R(12) * u
        barrido = R(20) * u * u
        for j in range(nv + 1):
            v = j / nv
            th = angulo0 + barrido + ancho * (v - 0.5)
            verts.append((r * math.cos(th), r * math.sin(th), (v - 0.5) * grosor * 0.75))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            caras.append((a, a + 1, a + nv + 2, a + nv + 1))
    malla = bpy.data.meshes.new(nombre)
    malla.from_pydata(verts, [], caras)
    o = bpy.data.objects.new(nombre, malla)
    escena.collection.objects.link(o)
    activar(o)
    grosor_mod = o.modifiers.new("Grosor", "SOLIDIFY")
    grosor_mod.thickness = 0.0012
    bpy.ops.object.modifier_apply(modifier=grosor_mod.name)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


FUENTE = bpy.data.fonts.load("C:/Windows/Fonts/bahnschrift.ttf")


def texto(cuerpo, tam, loc, rot, mat, padre, relieve=0.0003):
    """Texto 3D con la misma grotesca condensada de la página."""
    c = bpy.data.curves.new("Texto " + cuerpo, "FONT")
    c.body = cuerpo
    c.font = FUENTE
    c.size = tam
    c.extrude = relieve
    c.align_x = "CENTER"
    c.align_y = "CENTER"
    c.space_character = 1.35  # letras abiertas, como grabado de panel
    o = bpy.data.objects.new("Marca " + cuerpo, c)
    escena.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    o.data.materials.append(mat)
    o.parent = padre
    return o


def cable(nombre, puntos, radio, mat, padre):
    """Tubo a lo largo de una curva Bézier (el «bevel» le da el grosor)."""
    c = bpy.data.curves.new(nombre, "CURVE")
    c.dimensions = "3D"
    c.bevel_depth = radio
    c.bevel_resolution = 4
    c.resolution_u = 24
    sp = c.splines.new("BEZIER")
    sp.bezier_points.add(len(puntos) - 1)
    for bp, co in zip(sp.bezier_points, puntos):
        bp.co = co
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    o = bpy.data.objects.new(nombre, c)
    escena.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = padre
    return o


def ventilador(nombre, lado, grosor, loc, rot, padre, aspas=7, aro=True):
    """Ventilador mirando a +Z en su origen; luego se coloca y gira."""
    marco = caja(nombre + "_marco", (lado, lado, grosor), (0, 0, 0),
                 M["plastico"], bisel=0.002)
    hueco = cilindro("corte", lado * 0.47, grosor * 3, (0, 0, 0), None, lados=64)
    restar(marco, hueco)
    partes = [marco,
              cilindro(nombre + "_eje", lado * 0.17, grosor * 0.8, (0, 0, 0),
                       M["plastico"], bisel=0.001)]
    for i in range(aspas):
        partes.append(aspa_curva(nombre + f"_aspa{i}", lado, grosor,
                                 i * 2 * math.pi / aspas, M["aspas"]))
    if aro:
        bpy.ops.mesh.primitive_torus_add(major_radius=lado * 0.475,
                                         minor_radius=0.0016,
                                         location=(0, 0, grosor / 2))
        t = bpy.context.active_object
        t.data.materials.append(M["led_suave"])
        partes.append(t)
    v = unir(partes, nombre)
    v.location = loc
    v.rotation_euler = rot
    v.parent = padre
    return v


# ================================================================ PIEZAS
# Medidas reales aproximadas: gabinete mid-tower 22 x 46 x 48 cm,
# placa ATX 30,5 x 24,4 cm, GPU de 31 cm con 3 ventiladores.
PLACA_X = 0.0808          # cara de la placa madre (mira al vidrio, -X)
CPU_Y, CPU_Z = 0.13, 0.36

# ---- 08 Gabinete -------------------------------------------------------
g = grupo("P_08_Gabinete")
caja("Lateral derecho", (0.004, 0.46, 0.48), (0.108, 0, 0.24), M["grafito"], padre=g)
caja("Bandeja placa", (0.003, 0.40, 0.40), (0.0845, 0.02, 0.28), M["grafito"], 0.001, g)
caja("Techo", (0.22, 0.46, 0.006), (0, 0, 0.477), M["grafito"], 0.002, g)
caja("Piso", (0.22, 0.46, 0.006), (0, 0, 0.003), M["grafito"], 0.002, g)
caja("Frente", (0.22, 0.012, 0.48), (0, -0.224, 0.24), M["grafito_claro"], 0.003, g)
caja("Línea de luz frontal", (0.003, 0.002, 0.34), (-0.082, -0.2305, 0.25),
     M["led"], 0, g)
texto("NÚCLEO", 0.011, (0.015, -0.2306, 0.04), (R(90), 0, 0), M["niquel"], g)
caja("Trasera", (0.22, 0.004, 0.48), (0, 0.229, 0.24), M["grafito"], 0.001, g)
caja("Cubierta fuente", (0.19, 0.44, 0.11), (0, 0.004, 0.061), M["grafito"], 0.002, g)
for i, (x, y) in enumerate([(-0.085, -0.19), (0.085, -0.19), (-0.085, 0.19), (0.085, 0.19)]):
    caja(f"Pata {i}", (0.03, 0.05, 0.012), (x, y, -0.006), M["goma"], 0.003, g)

# ---- 00 Vidrio (sale primero, va aparte) -------------------------------
v = grupo("P_00_Vidrio")
caja("Vidrio templado", (0.004, 0.452, 0.472), (-0.108, 0, 0.24), M["vidrio"], 0.0015, v)
for nombre, dim, loc in [
    ("Serigrafía arriba", (0.0006, 0.452, 0.014), (-0.1058, 0, 0.469)),
    ("Serigrafía abajo", (0.0006, 0.452, 0.014), (-0.1058, 0, 0.011)),
    ("Serigrafía frente", (0.0006, 0.014, 0.444), (-0.1058, -0.219, 0.24)),
    ("Serigrafía atrás", (0.0006, 0.014, 0.444), (-0.1058, 0.219, 0.24)),
]:
    caja(nombre, dim, loc, M["serigrafia"], 0, v)

# ---- 04 Placa madre ----------------------------------------------------
p = grupo("P_04_Placa_madre")
caja("PCB", (0.0016, 0.244, 0.305), (PLACA_X, 0.108, 0.3025), M["pcb"], 0.0005, p)
caja("Disipador VRM arriba", (0.022, 0.07, 0.018), (0.069, CPU_Y, 0.433), M["grafito_claro"], 0.002, p)
caja("Disipador VRM atrás", (0.022, 0.018, 0.08), (0.069, 0.19, CPU_Z), M["grafito_claro"], 0.002, p)
caja("Cubierta I/O", (0.03, 0.03, 0.12), (0.065, 0.214, 0.37), M["grafito"], 0.003, p)
caja("Disipador chipset", (0.008, 0.06, 0.05), (0.0755, 0.06, 0.18), M["grafito_claro"], 0.0015, p)
caja("Conector 24 pines", (0.015, 0.01, 0.05), (0.072, -0.004, 0.36), M["plastico"], 0.001, p)
for i, z in enumerate([0.27, 0.19]):
    caja(f"Ranura PCIe {i}", (0.006, 0.09, 0.007), (0.077, 0.17, z), M["ranura"], 0.0005, p)
for i, y in enumerate([0.03, 0.04, 0.05, 0.06]):
    caja(f"Ranura RAM {i}", (0.007, 0.006, 0.14), (0.0765, y, CPU_Z), M["ranura"], 0.0005, p)
for i in range(4):  # puertos SATA en el borde delantero
    caja(f"SATA {i}", (0.01, 0.006, 0.009), (0.0745, -0.009, 0.20 + i * 0.012),
         M["ranura"], 0.0006, p)
for i in range(9):  # pines del panel frontal, abajo
    caja(f"Pin {i}", (0.006, 0.0012, 0.0012), (0.0775, 0.03 + i * 0.0026, 0.157),
         M["niquel"], 0, p)
for i in range(6):  # condensadores junto a las fases de poder
    cilindro(f"Condensador {i}", 0.003, 0.008, (0.076, 0.165 - i * 0.012, 0.408),
             M["niquel"], rot=(0, R(90), 0), lados=24, padre=p)

# ---- 05 Almacenamiento M.2 ---------------------------------------------
m2 = grupo("P_05_M2")
caja("Disipador M.2", (0.006, 0.08, 0.024), (0.0765, 0.12, 0.30), M["grafito_claro"], 0.0015, m2)

# ---- 01 Procesador + disipador -----------------------------------------
c = grupo("P_01_Procesador")
caja("Base de cobre", (0.008, 0.04, 0.04), (0.0755, CPU_Y, CPU_Z), M["cobre"], 0.001, c)
aleta = caja("Aletas", (0.0006, 0.055, 0.125), (0.068, CPU_Y, CPU_Z), M["aluminio"], 0, c)
arr = aleta.modifiers.new("Pila", "ARRAY")
arr.count = 48
arr.use_relative_offset = False
arr.use_constant_offset = True
arr.constant_offset_displace = (-0.0025, 0, 0)
for i, (dy, dz) in enumerate([(-0.012, -0.03), (0.012, -0.03), (-0.012, 0.03), (0.012, 0.03)]):
    cilindro(f"Heatpipe {i}", 0.003, 0.15, (0.0, CPU_Y + dy, CPU_Z + dz), M["cobre"],
             rot=(0, R(90), 0), lados=24, padre=c)
caja("Tapa", (0.006, 0.058, 0.128), (-0.0535, CPU_Y, CPU_Z), M["grafito"], 0.002, c)
texto("NÚCLEO", 0.0075, (-0.0568, CPU_Y, CPU_Z), (R(90), 0, R(-90)),
      M["niquel"], c)
ventilador("Ventilador CPU", 0.12, 0.025, (0.009, CPU_Y - 0.0405, CPU_Z), (R(90), 0, 0), c)

# ---- 02 Memoria RAM ----------------------------------------------------
ram = grupo("P_02_RAM")
for i, y in enumerate([0.04, 0.06]):
    caja(f"RAM {i}", (0.042, 0.007, 0.133), (0.051, y, CPU_Z), M["grafito"], 0.0012, ram)
    caja(f"RAM {i} luz", (0.004, 0.0072, 0.128), (0.028, y, CPU_Z), M["led_suave"], 0.0008, ram)

# ---- 03 Tarjeta gráfica ------------------------------------------------
gpu = grupo("P_03_GPU")
GPU_Z = 0.2425
caja("Carcasa GPU", (0.125, 0.31, 0.045), (0.0145, 0.07, GPU_Z), M["grafito"], 0.004, gpu)
caja("Placa trasera GPU", (0.12, 0.30, 0.003), (0.0145, 0.07, GPU_Z + 0.024), M["grafito_claro"], 0.001, gpu)
caja("Barra de luz GPU", (0.002, 0.22, 0.004), (-0.049, 0.06, GPU_Z + 0.01), M["led"], 0, gpu)
texto("NÚCLEO", 0.008, (-0.0525, 0.17, GPU_Z - 0.008), (R(90), 0, R(-90)),
      M["niquel"], gpu)
caja("Soporte PCIe", (0.003, 0.004, 0.12), (0.03, 0.2265, GPU_Z), M["niquel"], 0.0005, gpu)
for i, y in enumerate([-0.03, 0.07, 0.17]):
    ventilador(f"Ventilador GPU {i}", 0.09, 0.012, (0.0145, y, GPU_Z - 0.0285),
               (R(180), 0, 0), gpu, aspas=9, aro=False)

# ---- 06 Fuente de poder ------------------------------------------------
psu = grupo("P_06_Fuente")
caja("Fuente", (0.15, 0.14, 0.086), (0, 0.15, 0.052), M["grafito"], 0.003, psu)
for i, r in enumerate([0.05, 0.035, 0.02]):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.0015,
                                     location=(0, 0.15, 0.0085))
    t = bpy.context.active_object
    t.name = f"Rejilla fuente {i}"
    t.data.materials.append(M["niquel"])
    t.parent = psu

# ---- 07 Ventiladores del gabinete --------------------------------------
fans = grupo("P_07_Ventiladores")
for i, z in enumerate([0.20, 0.355]):
    ventilador(f"Ventilador frontal {i}", 0.14, 0.025, (0, -0.203, z), (R(-90), 0, 0), fans)
ventilador("Ventilador trasero", 0.12, 0.025, (-0.015, 0.2035, 0.385), (R(90), 0, 0), fans)

# ---- 09 Cables ---------------------------------------------------------
cab = grupo("P_09_Cables")
for i in range(6):  # 24 pines: sale del pasacables de la bandeja
    dz = (i - 2.5) * 0.0055
    cable(f"Cable 24 pines {i}", [(0.088, -0.045, 0.40 + dz), (0.055, -0.03, 0.385 + dz),
                                  (0.064, -0.0095, 0.36 + dz)], 0.0024, M["malla"], cab)
for i in range(3):  # alimentación de la GPU
    dy = (i - 1) * 0.0055
    cable(f"Cable GPU {i}", [(0.0, 0.0 + dy, GPU_Z + 0.025), (0.01, -0.005 + dy, GPU_Z + 0.06),
                             (0.088, -0.03 + dy, GPU_Z + 0.07)], 0.0024, M["malla"], cab)

# ================================================================ ESTUDIO
objetivo = bpy.data.objects.new("Objetivo cámara", None)
objetivo.location = (0, 0.0, 0.24)
escena.collection.objects.link(objetivo)


def mirar(o):
    t = o.constraints.new("TRACK_TO")
    t.target = objetivo
    t.track_axis = "TRACK_NEGATIVE_Z"
    t.up_axis = "UP_Y"


def luz_area(nombre, loc, potencia, tam, color=(1, 1, 1), forma="SQUARE", tam_y=None):
    d = bpy.data.lights.new(nombre, "AREA")
    d.energy = potencia
    d.color = color
    d.shape = forma
    d.size = tam
    if tam_y:
        d.size_y = tam_y
    o = bpy.data.objects.new(nombre, d)
    o.location = loc
    escena.collection.objects.link(o)
    mirar(o)
    return o


luz_area("Luz principal", (-1.3, -1.1, 1.2), 55, 1.4)
luz_area("Borde derecho", (0.95, 0.95, 0.55), 90, 0.25, (0.85, 0.9, 1.0), "RECTANGLE", 1.4)
luz_area("Borde izquierdo", (-1.0, 1.0, 0.7), 60, 0.25, (0.85, 0.9, 1.0), "RECTANGLE", 1.4)
luz_area("Cenital", (0, 0, 1.4), 15, 0.8)
interior = bpy.data.lights.new("Luz interior", "AREA")
interior.energy = 4
interior.size = 0.18
interior_o = bpy.data.objects.new("Luz interior", interior)
interior_o.location = (-0.02, 0.0, 0.46)
escena.collection.objects.link(interior_o)
interior_o.parent = g

cam_d = bpy.data.cameras.new("Cámara")
cam_d.lens = 85
cam = bpy.data.objects.new("Cámara", cam_d)
cam.location = (-1.25, -1.45, 0.62)
escena.collection.objects.link(cam)
mirar(cam)
escena.camera = cam

mundo = bpy.data.worlds.new("Estudio")
mundo.use_nodes = True
mundo.node_tree.nodes["Background"].inputs["Color"].default_value = (0.01, 0.011, 0.013, 1)
mundo.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.0
escena.world = mundo

# ------------------------------------------------------------------ render
for motor in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try:
        escena.render.engine = motor
        break
    except TypeError:
        pass
ee = escena.eevee
ee.taa_render_samples = 128
for attr, val in (("use_raytracing", True), ("use_shadows", True)):
    if hasattr(ee, attr):
        setattr(ee, attr, val)
# Rayos a resolución completa y con limpieza de ruido: quita el granulado
# que aparece en el metal rugoso.
rt = getattr(ee, "ray_tracing_options", None)
if rt is not None:
    rt.resolution_scale = "1"
    rt.use_denoise = True
    rt.denoise_spatial = True
    rt.denoise_temporal = True
    rt.denoise_bilateral = True
if hasattr(ee, "fast_gi_method"):
    ee.ray_tracing_method = "SCREEN"
# Sombras finas: con pocos rayos la penumbra del techo sale «moteada» sobre
# las superficies horizontales de adentro (comprobado con pruebas aisladas).
ee.shadow_ray_count = 4
ee.shadow_step_count = 16
for luz in bpy.data.lights:
    if hasattr(luz, "use_shadow_jitter"):
        luz.use_shadow_jitter = True
    if hasattr(luz, "shadow_resolution_scale"):
        luz.shadow_resolution_scale = 2.0
escena.render.film_transparent = True
escena.render.resolution_x = 1000
escena.render.resolution_y = 1000
escena.render.image_settings.file_format = "PNG"
escena.render.image_settings.color_mode = "RGBA"
try:
    escena.view_settings.view_transform = "AgX"
except TypeError:
    pass

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI, "torre.blend"))
print("GUARDADO torre.blend")

if "--prueba" in ARGS:
    salida = os.path.join(AQUI, "pruebas")
    os.makedirs(salida, exist_ok=True)
    escena.render.filepath = os.path.join(salida, "armada.png")
    bpy.ops.render.render(write_still=True)
    # Despiece de prueba: solo para ver que cada grupo se mueve entero.
    desplazar = {
        "P_00_Vidrio": (-0.30, 0, 0),
        "P_01_Procesador": (-0.24, 0, 0.16),
        "P_02_RAM": (-0.14, 0, 0.26),
        "P_03_GPU": (-0.30, 0, -0.04),
        "P_05_M2": (-0.12, 0, 0.02),
        "P_06_Fuente": (-0.20, 0, -0.18),
        "P_07_Ventiladores": (0, -0.22, 0),
    }
    for nombre, d in desplazar.items():
        bpy.data.objects[nombre].location = d
    cam.location = (-1.9, -2.1, 0.8)
    escena.render.filepath = os.path.join(salida, "despiece_prueba.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERS LISTOS")
