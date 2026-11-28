import bpy, bmesh, math, random
from mathutils import Vector, Euler, Matrix

TEX = "/private/tmp/claude-501/-Users-patrickfan--claude-spares-spare-UgpmJx/32bc0e9f-72c5-412d-ae67-47d1ea47f93c/scratchpad/tex"

def lin(h):
    h = h.lstrip("#"); c = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple([(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c] + [1.0])

CREAM, TERRA, TURM, LEAF, INDIGO, ELE = "#F3E6CC", "#C25A3A", "#E2A12E", "#4F8A3F", "#27305C", "#9FB0CC"

def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")

_mats = {}
def mat(name, color, rough=0.6, metal=0.0, sss=0.0, emis=None, estr=0.0):
    if name in _mats: return _mats[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = bsdf(m)
    b.inputs["Base Color"].default_value = lin(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.01, 0.006, 0.004)
        b.inputs["Subsurface Scale"].default_value = 0.004
    if emis:
        b.inputs["Emission Color"].default_value = lin(emis)
        b.inputs["Emission Strength"].default_value = estr
    _mats[name] = m
    return m

def img_mat(name, path, rough=0.2, emissive=1.5):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = bsdf(m)
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = bpy.data.images.load(path)
    tex.interpolation = "Closest"; tex.extension = "CLIP"
    b.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1)
    nt.links.new(tex.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = emissive
    b.inputs["Roughness"].default_value = rough
    b.inputs["Specular IOR Level"].default_value = 0.08
    return m

def rbox(name, dims, loc, m, bevel=0.001, seg=3, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    o.scale = dims; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new("bev", "BEVEL"); bv.width = min(bevel, min(dims) / 2 * 0.98); bv.segments = seg
        bv.limit_method = "NONE"
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o

def plane(name, w, h, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name
    o.scale = (w, h, 1); bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(m); return o

def cyl(name, r, depth, loc, m, verts=32, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.data.materials.append(m)
    bpy.ops.object.shade_smooth(); return o

def sphere(name, r, loc, m, scale=(1, 1, 1), rot=(0, 0, 0), seg=32):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.scale = scale; o.data.materials.append(m)
    bpy.ops.object.shade_smooth(); return o

def wire(name, pts, m, r=0.0006):
    cd = bpy.data.curves.new(name, "CURVE"); cd.dimensions = "3D"
    cd.bevel_depth = r; cd.bevel_resolution = 3; cd.resolution_u = 16; cd.use_fill_caps = True
    sp = cd.splines.new("BEZIER"); sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p; bp.handle_left_type = bp.handle_right_type = "AUTO"
        if len(p) == 4: pass
    o = bpy.data.objects.new(name, cd); bpy.context.scene.collection.objects.link(o)
    cd.materials.append(m); return o

def group(fn, name, *a, **k):
    before = set(bpy.data.objects)
    ret = fn(*a, **k)
    root = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(root)
    for o in set(bpy.data.objects) - before:
        if o is not root and o.parent is None:
            o.parent = root
    return root, ret

def empty_at(name, loc, normal, up=(0, 0, 1)):
    e = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(e)
    n = Vector(normal).normalized()
    q = n.to_track_quat("Z", "Y")
    e.location = loc; e.rotation_euler = q.to_euler()
    return e

def attach(o, parent):
    o.parent = parent  # parent inverse identity -> o.location is local
    return o

# =====================================================================
#  JETSON ORIN NANO-STYLE DEV KIT (generic look-alike, no logos)
# =====================================================================
def build_jetson(with_oleds=True, seed=4):
    rnd = random.Random(seed)
    m_pcb = mat("pcb", "#0D2A1F", 0.38)
    m_gold = mat("gold", "#D9B04C", 0.28, metal=1.0)
    m_steel = mat("steel", "#C9CCD1", 0.22, metal=1.0)
    m_alu = mat("alu_black", "#141518", 0.38, metal=0.85)
    m_plast = mat("plastic_black", "#121214", 0.45)
    m_dark = mat("cavity", "#050506", 0.8)
    m_blue = mat("usb3_blue", "#1C4FD6", 0.4)
    m_white = mat("white_plast", "#E6E4DE", 0.5)
    m_modpcb = mat("module_pcb", "#123A26", 0.35)
    m_cap = mat("smd_cap", "#B39A74", 0.5)
    m_ic = mat("smd_ic", "#17171A", 0.35)
    m_led = mat("board_led", "#2BE36A", 0.3, emis="#3BFF7A", estr=8)
    m_rubber = mat("rubber_foot", "#1A1A1A", 0.9)
    BW, BD, BT = 0.100, 0.079, 0.0016
    zb = 0.0038; EPS = 0.00006; zt = zb + BT + EPS   # mounted parts float 0.06 mm above the PCB face (touch, no overlap)
    rbox("J_PCB", (BW, BD, BT), (0, 0, zb + BT / 2), m_pcb, bevel=0.0012, seg=3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * (BW / 2 - 0.0035), sy * (BD / 2 - 0.0035)
            cyl("J_Standoff", 0.0022, zb - EPS, (x, y, (zb - EPS) / 2), m_rubber)
            cyl("J_Hole", 0.0028, 0.0002, (x, y, zt + 0.0001), m_gold)
            cyl("J_Screw", 0.0017, 0.0012, (x, y, zt + 0.0002 + EPS + 0.0006), m_steel)
    # ---------- module + heatsink + fan ----------
    hx, hy, hw, hd = -0.008, 0.003, 0.066, 0.046
    rbox("J_ModulePCB", (0.0696, 0.045, 0.0012), (hx, hy, zt + 0.0035), m_modpcb, bevel=0.0005)
    rbox("J_SODIMM", (0.068, 0.005, 0.0028), (hx, hy - 0.019, zt + 0.0014), m_plast, bevel=0.0004)
    hz = zt + 0.0045
    rbox("J_HS_Base", (hw, hd, 0.004), (hx, hy, hz + 0.002), m_alu, bevel=0.0006)
    nf = 15; fin_h = 0.013
    for i in range(nf):
        y = hy - hd / 2 + 0.0015 + i * (hd - 0.003) / (nf - 1)
        rbox(f"J_Fin{i}", (hw, 0.0011, fin_h), (hx, y, hz + 0.004 + EPS + fin_h / 2), m_alu, bevel=0.0004, seg=2)
    fz = hz + 0.004 + fin_h
    fr = rbox("J_FanFrame", (0.04, 0.04, 0.006), (hx, hy, fz + 0.0035), m_plast, bevel=0.003, seg=4)
    cut = cyl("J_FanCut", 0.0185, 0.02, (hx, hy, fz + 0.0035), m_plast, verts=64)
    bo = fr.modifiers.new("hole", "BOOLEAN"); bo.object = cut; bo.operation = "DIFFERENCE"
    cut.hide_render = True; cut.hide_viewport = True
    cyl("J_FanHub", 0.0075, 0.006, (hx, hy, fz + 0.0035), m_plast, verts=48)
    cyl("J_FanHubCap", 0.0068, 0.0004, (hx, hy, fz + 0.00672), mat("hub_cap", "#2A2A2E", 0.3), verts=48)
    for i in range(7):
        a = i * 2 * math.pi / 7
        c = Vector((hx + math.cos(a) * 0.0128, hy + math.sin(a) * 0.0128, fz + 0.0035))
        rbox(f"J_Blade{i}", (0.0072, 0.0085, 0.0006), c, m_plast, bevel=0.0002, seg=2,
             rot=(math.radians(28), 0, a + math.radians(90)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            cyl("J_FanScrew", 0.0016, 0.001, (hx + sx * 0.016, hy + sy * 0.016, fz + 0.0072), m_steel)
    # ---------- I/O edge (front, -y) ----------
    fy = -BD / 2
    def io_box(name, x, w, h, depth, shell_m, inner_m=m_dark, tongue=None, inner_w=None, inner_h=None):
        cy_ = fy + depth / 2 - 0.0018
        rbox(name, (w, depth, h), (x, cy_, zt + h / 2), shell_m, bevel=0.0004, seg=2)
        iw, ih = inner_w or w - 0.0012, inner_h or h - 0.0012
        rbox(name + "_in", (iw, 0.0006, ih), (x, cy_ - depth / 2 - 0.00035, zt + h / 2), inner_m, bevel=0.0002)
        if tongue:
            rbox(name + "_t", (iw * 0.8, 0.0012, ih * 0.18), (x, cy_ - depth / 2 - 0.0013, zt + h / 2 + ih * 0.12), tongue, bevel=0.0001)
    # DC barrel jack
    rbox("J_DC", (0.008, 0.013, 0.011), (-0.0396, fy + 0.0045, zt + 0.0055), m_plast, bevel=0.0008)
    cyl("J_DC_hole", 0.0032, 0.001, (-0.0396, fy - 0.00256, zt + 0.0058), m_dark, rot=(math.radians(90), 0, 0))
    # DisplayPort
    io_box("J_DP", -0.027, 0.0165, 0.006, 0.014, m_steel, tongue=m_plast)
    # 2x stacked USB-A
    for k, x in enumerate((-0.010, 0.0065)):
        rbox(f"J_USB{k}", (0.0145, 0.016, 0.0148), (x, fy + 0.0062, zt + 0.0074), m_steel, bevel=0.0004)
        for j, z in enumerate((0.0037, 0.0111)):
            rbox(f"J_USB{k}{j}_in", (0.0125, 0.0006, 0.0052), (x, fy - 0.00215, zt + z), m_dark, bevel=0.0002)
            rbox(f"J_USB{k}{j}_t", (0.0105, 0.0016, 0.0016), (x, fy - 0.00335, zt + z + 0.0009), m_blue, bevel=0.0002)
    # RJ45
    rbox("J_RJ45", (0.016, 0.021, 0.0135), (0.025, fy + 0.0088, zt + 0.00675), m_steel, bevel=0.0005)
    rbox("J_RJ45_in", (0.0118, 0.0006, 0.0085), (0.025, fy - 0.00205, zt + 0.0062), m_dark, bevel=0.0003)
    rbox("J_RJ45_ledL", (0.0022, 0.0006, 0.0016), (0.0193, fy - 0.00205, zt + 0.0118), m_led, bevel=0)
    rbox("J_RJ45_ledR", (0.0022, 0.0006, 0.0016), (0.0307, fy - 0.00205, zt + 0.0118), mat("amber_led", "#E2A12E", 0.3, emis="#FFB030", estr=6), bevel=0)
    # USB-C
    rbox("J_USBC", (0.009, 0.0075, 0.0032), (0.0395, fy + 0.0022, zt + 0.0016), m_steel, bevel=0.0014, seg=4)
    rbox("J_USBC_in", (0.0074, 0.0006, 0.0018), (0.0395, fy - 0.0019, zt + 0.0016), m_dark, bevel=0.0008, seg=3)
    # ---------- 40-pin GPIO header (2x20, along back long edge +y) ----------
    pitch = 0.00254; gx0 = -0.012; gy = BD / 2 - 0.0062
    rbox("J_GPIO_base", (20 * pitch, 0.0051, 0.0025), (gx0 + 19 * pitch / 2, gy, zt + 0.00125), m_plast, bevel=0.0002)
    pins = {}
    for i in range(20):
        for c in range(2):
            x = gx0 + i * pitch; y = gy - pitch / 2 + c * pitch
            rbox("J_Pin", (0.00064, 0.00064, 0.006), (x, y, zt + 0.0025 + EPS + 0.003), m_gold, bevel=0)
            pins[i * 2 + c + 1] = Vector((x, y, zt + 0.0025 + 0.006))
    gx = gx0; gy0 = gy
    rbox("J_BtnHdr", (0.012, 0.0025, 0.0025), (-0.030, gy, zt + 0.00125), m_plast, bevel=0.0002)
    # ---------- 2x MIPI CSI camera connectors (+x short edge) ----------
    for k, y in enumerate((-0.004, 0.016)):
        rbox(f"J_CSI{k}", (0.0055, 0.017, 0.0022), (BW / 2 - 0.0055, y, zt + 0.0011), m_white, bevel=0.0003)
        rbox(f"J_CSI{k}_latch", (0.0018, 0.0175, 0.0012), (BW / 2 - 0.0035, y, zt + 0.0022 + 0.0006 + EPS), m_plast, bevel=0.0002)
    # ---------- M.2 slots under the board + 2280 SSD ----------
    rbox("J_M2_conn", (0.0042, 0.022, 0.0032), (-0.036, -0.004, zb - 0.00166), m_plast, bevel=0.0003)
    rbox("J_M2_conn2", (0.0042, 0.012, 0.0032), (-0.036, 0.024, zb - 0.00166), m_plast, bevel=0.0003)
    rbox("J_SSD", (0.080, 0.022, 0.0008), (0.0062, -0.004, zb - 0.0022), mat("ssd_pcb", "#16402A", 0.4), bevel=0.0003)
    for k, x in enumerate((-0.02, 0.0, 0.022)):
        rbox("J_SSD_chip", (0.012, 0.012, 0.0012), (x + 0.0022, -0.004, zb - 0.00326), m_ic, bevel=0.0002)
    rbox("J_SSD_lbl", (0.01, 0.016, 0.0002), (0.038, -0.004, zb - 0.00271), m_white, bevel=0)
    occ_extra = [(gx0 - 0.003, gy - 0.004, gx0 + 20 * pitch + 0.003, BD / 2), (-0.037, gy - 0.003, -0.023, BD / 2),
                 (BW / 2 - 0.009, -0.014, BW / 2, 0.026)]
    # ---------- SMD scatter ----------
    occ = [(hx - hw / 2 - 0.002, hy - hd / 2 - 0.004, hx + hw / 2 + 0.002, hy + hd / 2 + 0.002),
           (-0.05, fy, 0.05, fy + 0.022),
           *occ_extra,
           (-0.05, -0.05, -0.043, -0.031), (0.043, 0.031, 0.05, 0.04), (-0.05, 0.031, -0.043, 0.04)]
    def free(x, y, w, d):
        if abs(x) + w / 2 > BW / 2 - 0.0015 or abs(y) + d / 2 > BD / 2 - 0.0015: return False
        return not any(x + w / 2 > a and x - w / 2 < c and y + d / 2 > b and y - d / 2 < dd for a, b, c, dd in occ)
    placed = 0; tries = 0
    while placed < 170 and tries < 6000:
        tries += 1
        kind = rnd.random()
        if kind < 0.55: w, d, h, m = 0.0016, 0.0008, 0.0005, (m_ic if rnd.random() < 0.5 else m_cap)
        elif kind < 0.85: w, d, h, m = 0.0021, 0.0013, 0.0009, m_cap
        elif kind < 0.97: s = rnd.uniform(0.003, 0.006); w, d, h, m = s, s, 0.0008, m_ic
        else: w, d, h, m = 0.0035, 0.0025, 0.0012, m_steel
        if rnd.random() < 0.5: w, d = d, w
        x, y = rnd.uniform(-0.05, 0.05), rnd.uniform(-0.04, 0.04)
        if not free(x, y, w, d): continue
        occ.append((x - w / 2 - 0.0003, y - d / 2 - 0.0003, x + w / 2 + 0.0003, y + d / 2 + 0.0003))
        rbox("J_SMD", (w, d, h), (x, y, zt + h / 2), m, bevel=0.0001, seg=1)
        placed += 1
    # power LED
    rbox("J_PwrLED", (0.0016, 0.0008, 0.0006), (0.036, 0.029, zt + 0.0003), m_led, bevel=0)
    oleds = []
    if with_oleds:
        oleds = build_oled_pair(pins)
    return pins, oleds

def build_oled(name, loc, yaw, tex_path, emis=1.6):
    """0.96in 128x64 I2C module, flat, header edge at local +y. Returns world pin tops."""
    m_bpcb = mat("oled_pcb_blue", "#1A4FB5", 0.4)
    m_glass = mat("oled_glass", "#060608", 0.3)
    m_gold = mat("gold", "#D9B04C", 0.28, metal=1.0)
    m_plast = mat("plastic_black", "#121214", 0.45)
    root = bpy.data.objects.new(name, None); bpy.context.scene.collection.objects.link(root)
    root.location = loc; root.rotation_euler = (0, 0, yaw)
    parts = []
    parts.append(rbox(name + "_pcb", (0.0273, 0.0278, 0.0012), (0, 0, 0.0006), m_bpcb, bevel=0.0006))
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(cyl(name + "_hole", 0.001, 0.0013, (sx * 0.0115, sy * 0.0118, 0.0006), mat("tin", "#C8C8C8", 0.3, metal=1)))
    parts.append(rbox(name + "_glass", (0.0262, 0.0186, 0.0014), (0, -0.0028, 0.0019), m_glass, bevel=0.0003))
    parts.append(rbox(name + "_flex", (0.012, 0.0035, 0.0003), (0, -0.0135, 0.0013), mat("flex", "#C9892A", 0.4), bevel=0))
    scr = plane(name + "_scr", 0.0218, 0.0109, (0, -0.0024, 0.00265), img_mat(name + "_img", tex_path, emissive=emis))
    parts.append(scr)
    pins = []
    for i in range(4):
        x = -0.0038 + i * 0.00254
        parts.append(rbox(name + "_pin", (0.00064, 0.00064, 0.0075), (x, 0.0118, 0.0012 + 0.0025), m_gold, bevel=0))
        parts.append(rbox(name + "_dup", (0.0025, 0.0025, 0.012), (x, 0.0118, 0.0012 + 0.0025 + 0.006), m_plast, bevel=0.0002))
        pins.append(Vector((x, 0.0118, 0.0012 + 0.0025 + 0.012)))
    rbox(name + "_hdr", (0.0102, 0.0025, 0.0025), (0, 0.0118, 0.0024), m_plast, bevel=0.0002)
    for o in list(bpy.data.objects):
        if o.name.startswith(name + "_") and o.parent is None:
            o.parent = root
    bpy.context.view_layer.update()
    mw = root.matrix_world
    return root, [mw @ p for p in pins]

def build_oled_pair(pins):
    m_plast = mat("plastic_black", "#121214", 0.45)
    colsA = ["#D63A2F", "#18181A", "#E9C21B", "#2E9E4B"]
    colsB = ["#E27A1E", "#6B3B1E", "#2F62D9", "#EDEDED"]
    rA, pA = build_oled("OLED_A", (0.098, 0.052, 0.0), math.radians(18), f"{TEX}/oled_a.png")
    rB, pB = build_oled("OLED_B", (0.104, 0.008, 0.0), math.radians(14), f"{TEX}/oled_b.png")
    for tag, srcs, dsts, cols, hgt in (("A", (34, 36, 38, 40), pA, colsA, 0.018), ("B", (25, 27, 29, 31), pB, colsB, 0.026)):
        for k, (si, d) in enumerate(zip(srcs, dsts)):
            s = pins[si]
            rbox("J_Dupont", (0.0025, 0.0025, 0.012), (s.x, s.y, s.z + 0.002), m_plast, bevel=0.0002)
            st = Vector((s.x, s.y, s.z + 0.008))
            mid = (st + d) / 2 + Vector((0.004 + 0.0015 * k, 0, hgt + 0.002 * k))
            wire(f"Wire{tag}{k}", [st, st + Vector((0, 0, 0.008)), mid, d + Vector((0, 0, 0.008)), d],
                 mat("wire_" + cols[k], cols[k], 0.45), r=0.00065)
    return rA, rB

# =====================================================================
#  ELEPHANT DEVICE
# =====================================================================
JET_X = -0.012
Z_BASE = 0.010   # top of the flat base plate; Jetson sits here

def _raycast(obj, origin, target):
    o = Vector(origin); d = (Vector(target) - o).normalized()
    ok, loc, nrm, _ = obj.ray_cast(o, d)
    if not ok:
        raise RuntimeError(f"raycast miss {origin}->{target}")
    return loc, nrm

def _bake(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    o.modifiers.clear(); old = o.data; o.data = me
    return o

def _world_bvh(objs):
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in objs:
        eo = o.evaluated_get(dg); me = eo.to_mesh()
        tmp = bmesh.new(); tmp.from_mesh(me); tmp.transform(o.matrix_world)
        me2 = bpy.data.meshes.new("_t"); tmp.to_mesh(me2); tmp.free(); bm.from_mesh(me2); bpy.data.meshes.remove(me2)
        eo.to_mesh_clear()
    t = BVHTree.FromBMesh(bm); bm.free(); return t

def settle(e, kids, targets, step=0.0002, n=80):
    """Push empty e outward along its +Z (surface normal) until its children no longer intersect targets."""
    tb = _world_bvh(targets)
    nrm = e.matrix_world.to_3x3() @ Vector((0, 0, 1)); nrm.normalize()
    for i in range(n):
        if not _world_bvh(kids).overlap(tb):
            return i
        if e.parent: e.location.z += step
        else: e.location += nrm * step
    print("settle: gave up", e.name)
    return n

def _mesh_from(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    m = bpy.data.objects.new(o.name + "_m", me); bpy.context.scene.collection.objects.link(m)
    m.matrix_world = o.matrix_world.copy()
    bpy.data.objects.remove(o, do_unlink=True)
    return m

DECIM = 0.08

def inner_ears(core, head_bvh, ears, m_terra, R=0.0205, NR=10, NA=160, lift=0.00035, keep_off=0.0012):
    """Clean inset inner-ear discs: a polar grid on each ear's front face, clipped smoothly where the ear
    enters the head, snapped to the shell surface and lifted 0.2 mm along its normal."""
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    sb = _world_bvh([core])
    def sd(p):   # signed distance to the original (pre-ear) head/body core
        loc, n, _, _ = head_bvh.find_nearest(p)
        return (p - loc).dot(n) - keep_off
    for k, (ec, rot) in enumerate(ears):
        M = Euler(rot).to_matrix()
        def surf(rho, th):
            y, z = rho * math.cos(th) * R, rho * math.sin(th) * R
            x = 0.0039 * math.sqrt(max(0.0, 1 - (y * y + z * z) / 0.03 ** 2))
            return ec + M @ Vector((x, y, z))
        # per angle, the strip runs from where the ear leaves the head (bisected) out to the rim: smooth edges
        def edge(th, lo, hi):      # lo outside, hi inside (either order); bisect the crossing
            for _ in range(16):
                t = (lo + hi) / 2
                if sd(surf(t, th)) >= 0: lo = t
                else: hi = t
            return lo
        rmin, rmax = [], []
        S = 48
        for j in range(NA):
            th = 2 * math.pi * j / NA
            ok = [sd(surf(k / S, th)) >= 0 for k in range(S + 1)]
            best, cur = None, None
            for k, o in enumerate(ok):
                if o: cur = (cur[0], k) if cur else (k, k)
                else: cur = None
                if cur and (best is None or cur[1] - cur[0] > best[1] - best[0]): best = cur
            if best is None: rmin.append(1.0); rmax.append(1.0); continue
            a0 = best[0] / S if best[0] == 0 else edge(th, best[0] / S, (best[0] - 1) / S)
            b0 = best[1] / S if best[1] == S else edge(th, best[1] / S, (best[1] + 1) / S)
            rmin.append(a0); rmax.append(b0)
        bm = bmesh.new()
        grid = [[bm.verts.new(surf(rmin[j] + (rmax[j] - rmin[j]) * i / NR, 2 * math.pi * j / NA)) for j in range(NA)] for i in range(NR + 1)]
        for i in range(NR):
            for j in range(NA):
                q = (grid[i][j], grid[i + 1][j], grid[i + 1][(j + 1) % NA], grid[i][(j + 1) % NA])
                if len({v.co.to_tuple(7) for v in q}) >= 3: bm.faces.new(q)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        for v in bm.verts:
            loc, n, _, _ = sb.find_nearest(v.co)
            v.co = loc + n * lift
        me = bpy.data.meshes.new("InnerEar%d" % k); bm.to_mesh(me); bm.free()
        o = bpy.data.objects.new("InnerEar%d" % k, me); bpy.context.scene.collection.objects.link(o)
        me.materials.append(m_terra)
        for f in me.polygons: f.use_smooth = True

def build_elephant(side_a=f"{TEX}/oled_a.png", side_b=f"{TEX}/oled_b.png"):
    """Legless loaf elephant facing +x around a 103 x 90.5 x 34.77 mm kit.
    Ears, trunk and tail are boolean-unioned into the shell (one moulded part);
    everything else is placed to touch, never to pass through."""
    m_body = mat("ele_body", ELE, 0.62, sss=0.04)
    m_cream = mat("ele_cream", CREAM, 0.55, sss=0.03)
    m_terra = mat("ele_terra", TERRA, 0.55)
    m_turm = mat("ele_turm", TURM, 0.5)
    m_ind = mat("ele_indigo", INDIGO, 0.4)
    m_eye = mat("ele_eye", "#1B2147", 0.18)
    m_white = mat("ele_white", "#FFFFFF", 0.2)
    m_blush = mat("ele_blush", "#E58C7A", 0.7)
    m_vent = mat("ele_vent", "#1F2442", 0.8)
    m_black = mat("bezel_black", "#0B0B0E", 0.25)
    m_inner = mat("ele_inner2", "#3A4466", 0.8)
    m_led = mat("ele_led", "#4F8A3F", 0.3, emis="#7BE06A", estr=10)
    m_glass = bpy.data.materials.new("acrylic_clear"); m_glass.use_nodes = True
    g = bsdf(m_glass); g.inputs["Base Color"].default_value = lin("#F4F7FD")
    g.inputs["Transmission Weight"].default_value = 1.0; g.inputs["Roughness"].default_value = 0.0
    g.inputs["IOR"].default_value = 1.49
    before = set(bpy.data.objects)
    # ---- base plate (top 0.1 mm below the shell rim and the Jetson feet) ----
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=1, depth=Z_BASE - 0.0001, location=(-0.004, 0, (Z_BASE - 0.0001) / 2))
    bo_ = bpy.context.object; bo_.name = "EleBase"; bo_.scale = (0.084, 0.068, 1); bpy.ops.object.transform_apply(scale=True)
    bv = bo_.modifiers.new("b", "BEVEL"); bv.width = 0.003; bv.segments = 4; bv.limit_method = "ANGLE"
    bo_.data.materials.append(m_terra); bpy.ops.object.shade_smooth()
    # ---- shell core: metaball loaf + shorter head ----
    mb = bpy.data.metaballs.new("EleCore"); mb.resolution = 0.0025; mb.render_resolution = 0.0025; mb.threshold = 0.6
    mo = bpy.data.objects.new("EleCore", mb); bpy.context.scene.collection.objects.link(mo)
    def el(t, co, r, sx=1, sy=1, sz=1):
        e = mb.elements.new(); e.type = t; e.co = co; e.radius = r; e.stiffness = 2.0
        if t == "ELLIPSOID": e.size_x, e.size_y, e.size_z = sx, sy, sz
    e = mb.elements.new(); e.type = "CUBE"; e.co = (JET_X, -0.002, 0.036); e.radius = 0.05; e.stiffness = 2.0
    e.size_x, e.size_y, e.size_z = 0.042, 0.032, 0.004
    el("BALL", HEAD_C, 0.066)
    el("BALL", (HEAD_C[0] + 0.018, 0, HEAD_C[2] - 0.016), 0.03)
    bpy.context.view_layer.objects.active = mo; mo.select_set(True)
    bpy.ops.object.convert(target="MESH")
    core = bpy.context.object; core.name = "EleShell"
    core.data.materials.append(m_body); core.data.materials.append(m_inner)
    for v in core.data.vertices:
        if v.co.z < Z_BASE: v.co.z = Z_BASE
    bpy.ops.object.shade_smooth(); bpy.context.view_layer.update()
    def on(name_, origin, target):
        loc, n = _raycast(core, origin, target)
        return empty_at(name_, loc, n), loc, n
    hx_, hz_ = HEAD_C[0], HEAD_C[2]
    # ---- parts unioned into the shell: ears (+inner ear), trunk (+tip), tail (+tuft) ----
    uni = []; ears = []
    head_bvh = _world_bvh([core])
    for sy in (-1, 1):
        rot = (0, math.radians(-8), math.radians(36 * sy))       # flat round flaps swept back
        ec = Vector((hx_ - 0.012, sy * 0.046, hz_ + 0.002))
        uni.append(sphere("Ear", 0.03, ec, m_body, scale=(0.13, 1.0, 1.0), rot=rot, seg=64))
        ears.append((ec, rot))
    tx = hx_ + 0.022
    tr = wire("Trunk", [Vector((tx - 0.012, 0, hz_ - 0.012)), Vector((tx + 0.008, 0, hz_ - 0.026)), Vector((tx + 0.015, 0, hz_ - 0.04)),
                        Vector((tx + 0.021, 0, hz_ - 0.045)), Vector((tx + 0.026, 0, hz_ - 0.039)), Vector((tx + 0.025, 0, hz_ - 0.031))], m_body, r=0.011)
    cd = tr.data; cd.bevel_resolution = 6
    for bp, rr in zip(cd.splines[0].bezier_points, (1.0, 0.85, 0.68, 0.55, 0.5, 0.48)):
        bp.radius = rr
    uni.append(_mesh_from(tr))
    tipc = Vector((tx + 0.025, 0, hz_ - 0.0285))
    uni.append(sphere("TrunkTip", 0.0048, tipc, m_cream, scale=(1, 1, 0.5)))
    tl, tn = _raycast(core, (-0.4, 0, 0.055), (0, 0, 0.045))
    tw = wire("Tail", [tl + Vector((0.004, 0, 0)), tl + Vector((-0.004, 0, -0.003)), tl + Vector((-0.006, 0, -0.011)), tl + Vector((-0.005, 0, -0.018))], m_body, r=0.0026)
    uni.append(_mesh_from(tw))
    tuftc = tl + Vector((-0.005, 0, -0.0215))
    uni.append(sphere("TailTuft", 0.0045, tuftc, m_ind, scale=(1, 1, 1.25)))
    for u in uni:
        b = core.modifiers.new("u_" + u.name, "BOOLEAN"); b.object = u; b.operation = "UNION"; b.solver = "EXACT"
        b.material_mode = "TRANSFER"
    _bake(core)
    for u in uni: bpy.data.objects.remove(u, do_unlink=True)
    # v4: voxel-remesh the merged shell so the ear / trunk / tail roots are smooth fillets, not boolean seams
    rm = core.modifiers.new("rm", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.0009; rm.use_smooth_shade = True
    sm = core.modifiers.new("sm", "LAPLACIANSMOOTH"); sm.iterations = 4; sm.lambda_factor = 0.6; sm.use_volume_preserve = True
    _bake(core)
    dc = core.modifiers.new("dc", "DECIMATE"); dc.ratio = DECIM; _bake(core)
    for v in core.data.vertices:
        if v.co.z < Z_BASE + 0.0006: v.co.z = Z_BASE
    core.data.materials.clear()
    for m_ in (m_body, m_inner, m_cream, m_inner, m_ind, m_inner): core.data.materials.append(m_)
    for f in core.data.polygons:
        c_ = f.center; f.use_smooth = True; f.material_index = 0
        d1 = Vector(((c_.x - tipc.x) / 0.0048, (c_.y - tipc.y) / 0.0048, (c_.z - tipc.z) / 0.0024))
        d2 = Vector(((c_.x - tuftc.x) / 0.0045, (c_.y - tuftc.y) / 0.0045, (c_.z - tuftc.z) / 0.0056))
        if d1.length < 1.12: f.material_index = 2
        elif d2.length < 1.12: f.material_index = 4
    print("SHELL faces after remesh", len(core.data.polygons))
    inner_ears(core, head_bvh, ears, m_terra)
    # ---- side screen pockets (recessed bezels) ----
    panels = []
    for sy, img, tag in ((1, side_a, "A"), (-1, side_b, "B")):
        e, loc, n = on("Panel" + tag, (PANEL_X, sy * 0.4, 0.038), (PANEL_X, 0, 0.038))
        nn = Vector((n.x * 0.3, n.y, max(n.z, 0.0) * 0.4)).normalized()
        e.rotation_euler = nn.to_track_quat("Z", "Y").to_euler(); e.location = loc
        bpy.context.view_layer.update()
        pk = rbox("Pocket" + tag, (0.0476, 0.0356, 0.0195), (0, 0, 0.0), m_body, bevel=0.0054, seg=5)
        pk.parent = e; panels.append((e, tag, img, pk))
    bpy.context.view_layer.update()
    for e, tag, img, pk in panels:
        b = core.modifiers.new("p" + tag, "BOOLEAN"); b.object = pk; b.operation = "DIFFERENCE"; b.solver = "EXACT"
    _bake(core)
    for e, tag, img, pk in panels: bpy.data.objects.remove(pk, do_unlink=True)
    # ---- back window: bore, clear domed cap, turmeric rim ----
    WX, WY_, WC, WZ, WTOP = 0.019, 0.023, WIN_C, Z_BASE + 0.041, 0.25
    def ecyl(name, rx, ry):
        o = cyl(name, 1.0, WTOP - WZ, (WC, 0, (WTOP + WZ) / 2), m_body, verts=96); o.scale = (rx, ry, 1); o.hide_render = True; return o
    _in = [v.co for v in core.data.vertices if ((v.co.x - WC) / WX) ** 2 + (v.co.y / WY_) ** 2 < 1.3]
    cut_in = ecyl("WinCut", WX, WY_); cut_cap = ecyl("WinCutCap", WX - 0.0012, WY_ - 0.0012); cut_out = ecyl("WinCutOut", WX + 0.0045, WY_ + 0.0045)
    cap = core.copy(); cap.data = core.data.copy(); cap.name = "EleWindow"; bpy.context.scene.collection.objects.link(cap)
    frame = core.copy(); frame.data = core.data.copy(); frame.name = "EleWinFrame"; bpy.context.scene.collection.objects.link(frame)
    b = core.modifiers.new("win", "BOOLEAN"); b.object = cut_in; b.operation = "DIFFERENCE"; b.solver = "EXACT"; _bake(core)
    b = cap.modifiers.new("win", "BOOLEAN"); b.object = cut_cap; b.operation = "INTERSECT"; b.solver = "EXACT"; _bake(cap)
    bm = bmesh.new(); bm.from_mesh(cap.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.2], context="FACES")
    for v in bm.verts:                       # dome it up 5 mm at the centre, 0.25 mm lift at the rim
        r2 = ((v.co.x - WC) / WX) ** 2 + (v.co.y / WY_) ** 2
        v.co.z += 0.00025 + 0.005 * max(0.0, 1 - r2)
    bm.to_mesh(cap.data); bm.free()
    cap.data.materials.clear(); cap.data.materials.append(m_glass)
    so = cap.modifiers.new("t", "SOLIDIFY"); so.thickness = 0.0012; so.offset = 1
    for p_ in cap.data.polygons: p_.use_smooth = True
    b = frame.modifiers.new("o", "BOOLEAN"); b.object = cut_out; b.operation = "INTERSECT"; b.solver = "EXACT"
    b = frame.modifiers.new("i", "BOOLEAN"); b.object = cut_in; b.operation = "DIFFERENCE"; b.solver = "EXACT"
    _bake(frame)
    bm = bmesh.new(); bm.from_mesh(frame.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.z < 0.75], context="FACES")
    for v in bm.verts: v.co.z += 0.00025
    bm.to_mesh(frame.data); bm.free()
    frame.data.materials.clear(); frame.data.materials.append(m_turm)
    so = frame.modifiers.new("t", "SOLIDIFY"); so.thickness = 0.0026; so.offset = 1
    for p_ in frame.data.polygons: p_.use_smooth = True
    for c in (cut_in, cut_cap, cut_out): bpy.data.objects.remove(c, do_unlink=True)
    # open the bottom + bore floor, give the shell a 2.5 mm wall
    bm = bmesh.new(); bm.from_mesh(core.data)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(v.co.z <= Z_BASE + 1e-5 for v in f.verts)
                               or all(abs(v.co.z - WZ) < 2e-4 for v in f.verts)], context="FACES")
    bm.to_mesh(core.data); bm.free()
    so = core.modifiers.new("shell", "SOLIDIFY"); so.thickness = SHELL_T; so.offset = -1; so.material_offset = 1
    # ---- screens in the pockets (stacked with 0.05 mm gaps) ----
    for e, tag, img, _ in panels:
        attach(rbox("BlanketEdge" + tag, (0.046, 0.034, 0.008), (0, 0, -0.003), m_turm, bevel=0.005, seg=5), e)
        attach(rbox("Blanket" + tag, (0.040, 0.028, 0.0029), (0, 0, 0.00105 + 0.00145), m_terra, bevel=0.0012, seg=4), e)
        attach(rbox("Glass" + tag, (0.0267, 0.0193, 0.0016), (0, 0, 0.00405 + 0.0008), m_black, bevel=0.0006, seg=2), e)
        attach(plane("Screen" + tag, 0.02174, 0.01086, (0, 0.0012, 0.0057), img_mat("ele_scr_" + tag, img, emissive=2.0)), e)
    bpy.context.view_layer.update()
    for e, tag, img, _ in panels:
        print("settle panel", tag, settle(e, list(e.children), [core], step=0.0001))
    # ---- surface details: start embedded, then settle outward until they only touch ----
    det = []; hi = []
    for sy in (-1, 1):
        e, _, _ = on("EyeE", (0.4, sy * 0.13, 0.10), (hx_, sy * 0.012, hz_ - 0.002))
        eye = attach(sphere("Eye", 0.0072, (0, 0, 0), m_eye, scale=(0.85, 1.15, 0.45)), e)
        det.append((e, [eye]))
        he = bpy.data.objects.new("EyeHiE", None); bpy.context.scene.collection.objects.link(he); he.parent = e
        he.location = (0.0017, 0.003, 0.0015)
        hi.append((he, attach(sphere("EyeHi", 0.0023, (0, 0, 0), m_white, scale=(1, 1, 0.3)), he), eye))
        e, _, _ = on("BlushE", (0.4, sy * 0.3, 0.02), (hx_, sy * 0.015, hz_ - 0.008))
        det.append((e, [attach(sphere("Blush", 0.0075, (0, 0, 0), m_blush, scale=(1.3, 0.9, 0.16)), e)]))
    e, _, _ = on("PortE", (-0.4, 0.028, 0.026), (0, 0.028, 0.026))
    det.append((e, [attach(rbox("PortRing", (0.015, 0.008, 0.003), (0, 0, 0), m_turm, bevel=0.0035, seg=5), e),
                    attach(rbox("USBC", (0.0089, 0.0032, 0.0008), (0, 0, 0.00195), m_black, bevel=0.0003, seg=2), e)]))
    e, _, _ = on("LedE", (-0.4, -0.03, 0.028), (0, -0.03, 0.028))
    det.append((e, [attach(cyl("StatusLED", 0.002, 0.002, (0, 0, 0), m_led), e)]))
    for k in range(5):
        y = (k - 2) * 0.0075
        e, _, _ = on("VentE", (-0.4, y, 0.045), (0, y, 0.045))
        e.rotation_euler = Vector((-1, 0, 0.35)).normalized().to_track_quat("Z", "Y").to_euler()
        det.append((e, [attach(rbox("Vent", (0.0035, 0.011, 0.0025), (0, 0, 0), m_vent, bevel=0.0012, seg=3), e)]))
    for e, kids in det:
        settle(e, kids, [core])
    for he, h, eye in hi:
        settle(he, [h], [eye], step=0.0001)
    # light inside the shell so the board reads through the window
    ld = bpy.data.lights.new("InnerGlow", "AREA"); ld.size = 0.05; ld.energy = 1.0; ld.color = (1.0, 0.95, 0.88)
    li = bpy.data.objects.new("InnerGlow", ld); bpy.context.scene.collection.objects.link(li); li.location = (WC, 0, 0.066)
    new = set(bpy.data.objects) - before
    base_objs = [o for o in new if o.parent is None and o.name.startswith("EleBase")]
    shell_objs = [o for o in new if o.parent is None and o not in base_objs]
    return shell_objs, base_objs

HEAD_C = (0.026, 0, 0.088); PANEL_X = -0.032; WIN_C = -0.035; SHELL_T = 0.0025

def clearance_probe():
    """Copy of the shell wall thickened inward by 2 mm extra: anything overlapping it is closer than 2 mm."""
    s = bpy.data.objects["EleShell"]
    p = s.copy(); p.data = s.data.copy(); p.name = "Probe"; bpy.context.scene.collection.objects.link(p)
    p.modifiers["shell"].thickness = SHELL_T + 0.002; p.hide_render = True
    return p

def build_device(jetson=True):
    """Elephant + Jetson inside. Returns (root, shell_objs)."""
    before = set(bpy.data.objects)
    shell, base = build_elephant()
    jroot = None
    if jetson:
        jroot, _ = group(build_jetson, "Jetson", with_oleds=False)
        jroot.location = (JET_X, 0.002, Z_BASE)
    root = bpy.data.objects.new("ElephantDevice", None); bpy.context.scene.collection.objects.link(root)
    for o in set(bpy.data.objects) - before:
        if o is not root and o.parent is None: o.parent = root
    return root, shell, jroot

# =====================================================================
#  STUDIO + RENDER helpers
# =====================================================================
def clear():
    for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)

def area(name, loc, size, power, color, target):
    ld = bpy.data.lights.new(name, "AREA"); ld.size = size; ld.energy = power; ld.color = color
    o = bpy.data.objects.new(name, ld); bpy.context.scene.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o

def sweep(yaw, m, R=0.5, D=1.0, H=2.5):
    bm = bmesh.new(); prof = [(-3.0, 0.0)]
    for i in range(17):
        t = i / 16 * math.pi / 2
        prof.append((D + R * math.sin(t), R - R * math.cos(t)))
    prof.append((D + R, H))
    rows = []
    for x in (-4, 4):
        rows.append([bm.verts.new((x, y, z)) for y, z in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("Sweep"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("Sweep", me); bpy.context.scene.collection.objects.link(o)
    me.materials.append(m); o.rotation_euler = (0, 0, yaw)
    for p in me.polygons: p.use_smooth = True
    return o

def studio(scale=1.0, bg="#F1E4C9", yaw=0.0):
    sc = bpy.context.scene
    sweep(yaw, mat("studio_floor", bg, 0.85), R=0.5 * scale, D=0.45 * scale)
    w = sc.world or bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True
    b = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    b.inputs["Color"].default_value = lin(bg); b.inputs["Strength"].default_value = 1.5
    s = scale
    area("Key", (-0.5 * s, -0.2 * s, 0.32 * s), 0.9 * s, 20 * s * s, (1.0, 0.95, 0.87), (0, 0, 0.02 * s))
    area("Fill", (0.45 * s, -0.35 * s, 0.25 * s), 0.45 * s, 4 * s * s, (0.92, 0.95, 1.0), (0, 0, 0.02 * s))
    area("Rim", (0.15 * s, 0.5 * s, 0.35 * s), 0.35 * s, 9 * s * s, (1.0, 0.92, 0.8), (0, 0, 0.03 * s))

def camera(loc, target, lens=60, fstop=8.0, focus=None):
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Camera", cd); sc.collection.objects.link(cam)
    sc.camera = cam; cd.lens = lens; cd.clip_start = 0.005
    cam.location = loc; cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    f = bpy.data.objects.new("Focus", None); sc.collection.objects.link(f); f.location = focus or target
    cd.dof.use_dof = True; cd.dof.focus_object = f; cd.dof.aperture_fstop = fstop
    return cam

def render_setup(w, h, samples):
    sc = bpy.context.scene; r = sc.render
    r.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"; prefs.get_devices()
    for d in prefs.devices: d.use = True
    sc.cycles.device = "GPU"; sc.cycles.samples = samples; sc.cycles.use_denoising = True
    r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = 100
    r.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    try: sc.view_settings.look = "AgX - Punchy"
    except Exception: pass

def render(path):
    sc = bpy.context.scene; sc.render.filepath = path
    bpy.ops.render.render(write_still=True); print("rendered", path)
