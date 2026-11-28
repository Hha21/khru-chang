# Blender: export the approved v3 device (khru-chang-briefs/renders/v3/khru-chang-elephant-hero.blend) for the dashboard.
#   Blender -b khru-chang-elephant-hero.blend -P tools/export_khru_chang_glb.py -- frontend/teacher/models/khru-chang.glb
# Keeps only ElephantDevice (shell + base + window + screens + Jetson), bakes modifiers, joins meshes by role:
# body / window / fan / screenA / screenB (screens keep UV 0..1 for the live canvases). Metres, +y up.
import bpy, bmesh, sys
from collections import defaultdict
from mathutils import Matrix, Vector
OUT = sys.argv[sys.argv.index("--") + 1]
root = bpy.data.objects["ElephantDevice"]
keep = set([root]) | set(root.children_recursive)
for o in list(bpy.data.objects):
    if o not in keep or o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
root.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
FAN = ("J_Blade", "J_FanHub")
groups = defaultdict(list)
for o in list(bpy.data.objects):
    if o.type not in ("MESH", "CURVE"): continue
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    if len(me.polygons) == 0: continue
    me.transform(o.matrix_world)
    n = o.name
    if n.startswith("ScreenA"): key = "screenA"
    elif n.startswith("ScreenB"): key = "screenB"
    elif n.startswith(FAN): key = "fan"
    elif n.startswith("EleWindow"): key = "window"
    else: key = "body"
    groups[key].append(me)
print("GROUPS", {k: len(v) for k, v in groups.items()})
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

def build(name, meshes):
    bm = bmesh.new(); allm = []
    uv = bm.loops.layers.uv.new("UVMap")
    for me in meshes:
        remap = []
        for m in me.materials:
            if m not in allm: allm.append(m)
            remap.append(allm.index(m))
        t = bmesh.new(); t.from_mesh(me)
        for f in t.faces: f.material_index = remap[f.material_index] if remap else 0
        tm = bpy.data.meshes.new("_t"); t.to_mesh(tm); t.free(); bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    out = bpy.data.meshes.new(name); bm.to_mesh(out); bm.free()
    for m in allm: out.materials.append(m)
    ob = bpy.data.objects.new(name, out); bpy.context.scene.collection.objects.link(ob)
    for p in out.polygons: p.use_smooth = True
    return ob

objs = {k: build(k, v) for k, v in groups.items()}
fan = objs["fan"]
c = Vector((0, 0, 0))
for v in fan.data.vertices: c += v.co
c /= len(fan.data.vertices)
fan.data.transform(Matrix.Translation(-c)); fan.location = c
print("FAN centre", tuple(c))
for k in ("screenA", "screenB"):
    o = objs[k]; uvl = o.data.uv_layers[0].data
    print("UV", k, [tuple(round(x, 3) for x in uvl[i].uv) for i in range(min(4, len(uvl)))], len(o.data.polygons))
for m in bpy.data.materials:
    if m.use_nodes:
        for nd in list(m.node_tree.nodes):
            if nd.type == "TEX_IMAGE": m.node_tree.nodes.remove(nd)
for k in ("body", "fan", "window"):
    me = objs[k].data
    while me.uv_layers: me.uv_layers.remove(me.uv_layers[0])
    while me.color_attributes: me.color_attributes.remove(me.color_attributes[0])
for o in bpy.context.scene.objects:
    print("OBJ", o.name, len(o.data.polygons), len(o.data.materials))
bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True, export_yup=True,
    export_texcoords=True, export_normals=True, export_materials="EXPORT", export_lights=False, export_cameras=False)
