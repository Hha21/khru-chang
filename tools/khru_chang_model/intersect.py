"""World-space BVH intersection audit for every pair of mesh/curve objects."""
import bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SKIP = ("Ground", "Sweep", "WinCut", "Probe")

def world_bvh(o, dg):
    eo = o.evaluated_get(dg)
    try:
        me = eo.to_mesh()
    except Exception:
        return None
    if me is None or len(me.polygons) == 0:
        eo.to_mesh_clear(); return None
    bm = bmesh.new(); bm.from_mesh(me); bm.transform(o.matrix_world)
    vs = [v.co.copy() for v in bm.verts]
    lo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    hi = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    t = BVHTree.FromBMesh(bm); bm.free(); eo.to_mesh_clear()
    return t, lo, hi

def is_jetson(o):
    p = o
    while p is not None:
        if p.name.startswith("Jetson"): return True
        p = p.parent
    return False

def audit(extra=None, label=""):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    objs = [o for o in bpy.context.scene.objects if o.type in ("MESH", "CURVE") and not o.hide_render
            and not o.name.startswith(SKIP)]
    data = {}
    for o in objs:
        r = world_bvh(o, dg)
        if r: data[o] = r
    if extra:
        for o in extra:
            r = world_bvh(o, dg)
            if r: data[o] = r
    keys = list(data)
    internal, external = [], []
    for i, a in enumerate(keys):
        ta, la, ha = data[a]
        for b in keys[i + 1:]:
            tb, lb, hb = data[b]
            if any(ha[k] < lb[k] or hb[k] < la[k] for k in range(3)):
                continue
            if ta.overlap(tb):
                pair = (a.name, b.name)
                if "Probe" in pair and ("EleShell" in pair): continue
                (internal if is_jetson(a) and is_jetson(b) else external).append(pair)
    print(f"AUDIT[{label}] objects={len(keys)} jetson_internal_pairs={len(internal)} other_pairs={len(external)}")
    for p in sorted(external): print(f"  X {p[0]} <-> {p[1]}")
    for p in sorted(internal): print(f"  I {p[0]} <-> {p[1]}")
    return internal, external
