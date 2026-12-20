# Proyecta el centro de cada pieza en su fotograma clave a coordenadas de pantalla (0-1)
# para que la página dibuje la cota ámbar encima de la pieza activa.
import bpy, json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
s = bpy.context.scene; cam = s.camera
PIEZAS = [("P_08_Gabinete",34),("P_07_Ventiladores",50),("P_03_GPU",64),("P_02_RAM",74),
          ("P_01_Procesador",86),("P_05_M2",92),("P_06_Fuente",108),("P_04_Placa_madre",120)]
def mallas(o):
    for c in o.children_recursive:
        if c.type == "MESH": yield c
res = {}
for nombre, f in PIEZAS:
    s.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
    xs=[];ys=[]
    for m in mallas(bpy.data.objects[nombre]):
        me = m.evaluated_get(dg)
        for v in me.bound_box:
            p = world_to_camera_view(s, cam, me.matrix_world @ Vector(v))
            xs.append(p.x); ys.append(1-p.y)
    res[nombre] = {"x":round((min(xs)+max(xs))/2,4),"y":round((min(ys)+max(ys))/2,4),
                   "x0":round(min(xs),4),"x1":round(max(xs),4),"y0":round(min(ys),4),"y1":round(max(ys),4)}
json.dump(res, open(bpy.path.abspath("//posiciones.json"),"w"), indent=1)
print("POSICIONES OK")
