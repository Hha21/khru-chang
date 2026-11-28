"""Exploded assembly renders of the Khru Chang box: the printed parts, the Jetson with just its
connections, two M3 screws, and the box's real screen frames on its screens.

    blender -b -P tools/khru_chang_model/render_assembly.py -- MODE OUT_DIR SCRATCH_DIR [W H SAMPLES]

MODE: preview | stills | anim | stl. Textures for the two screens are read from SCRATCH_DIR/tex/oled_a.png
and oled_b.png (made with backend.display: the celebrate face and the open-app QR page).
Stills go to OUT_DIR (docs/renders/assembly/), animation frames to SCRATCH_DIR/frames/, STLs to OUT_DIR.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

import kc_lib as K  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = ARGS[0] if ARGS else "preview"
OUT = ARGS[1] if len(ARGS) > 1 else "/tmp"
SCR = ARGS[2] if len(ARGS) > 2 else "/tmp"
W, H, SAMPLES = (int(ARGS[3]), int(ARGS[4]), int(ARGS[5])) if len(ARGS) > 5 else (960, 540, 24)
BG = "#F7F0E1"

# ---- build ---------------------------------------------------------------------------------
K.clear()
shell, base = K.build_elephant(side_a=f"{SCR}/tex/oled_a.png", side_b=f"{SCR}/tex/oled_b.png")
jroot, (pins, _) = K.group(K.build_jetson, "Jetson", with_oleds=False)
jroot.location = (K.JET_X, 0.002, K.Z_BASE)
for o in list(bpy.data.objects):
    if o.name.startswith("InnerGlow"):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.update()


def grp(name, objs):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    for o in objs:
        o.parent = e
    return e


tops = {o.name: o for o in bpy.data.objects if o.parent is None}
pick = lambda *pre: [o for n, o in tops.items() if any(n.startswith(p) for p in pre)]  # noqa: E731
G = {"shell": grp("G_shell", pick("EleShell", "VentE", "BlushE", "EyeE", "LedE", "PortE"))}
ears = pick("InnerEar48")
bpy.context.view_layer.update()


def center(o):
    pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return sum(pts, Vector()) / 8


G["earL"] = grp("G_earL", [e for e in ears if center(e).y > 0])
G["earR"] = grp("G_earR", [e for e in ears if center(e).y <= 0])
G["frame"] = grp("G_frame", pick("EleWinFrame"))
G["window"] = grp("G_window", pick("EleWindow"))
G["panelA"] = grp("G_panelA", pick("PanelA"))
G["panelB"] = grp("G_panelB", pick("PanelB"))
G["jetson"] = grp("G_jetson", [jroot])
G["base"] = grp("G_base", pick("EleBase"))

# ---- screws, USB-C lead ------------------------------------------------------------------------
steel = K.mat("screw_steel", "#B9BEC6", 0.25, metal=1.0)
cable_m = K.mat("cable_black", "#25262B", 0.55)
screws = []
for i, x in enumerate((-0.045, 0.035)):
    # M3 x 10, drawn 1.6x larger than life so they read in the render (see hardware/README.md)
    s = K.cyl(f"M3_shaft{i}", 0.0024, 0.016, (x, 0.0, 0.0064), steel, verts=24)
    h = K.cyl(f"M3_head{i}", 0.0045, 0.0029, (x, 0.0, -0.0015), steel, verts=32)
    slot = K.rbox(f"M3_slot{i}", (0.0067, 0.0011, 0.001), (x, 0.0, -0.0029), K.mat("slot", "#5E636B", 0.4))
    screws += [s, h, slot]
G["screws"] = grp("G_screws", screws)
usbc = bpy.data.objects.get("J_USBC")
uc = center(usbc)
lead = K.wire("USBC_lead", [uc + Vector((0, -0.006, 0)), uc + Vector((0.004, -0.03, -0.002)),
                            uc + Vector((0.03, -0.07, -0.01)), uc + Vector((0.08, -0.1, -0.012))], cable_m, r=0.0018)
plug = K.rbox("USBC_plug", (0.011, 0.016, 0.006), uc + Vector((0, -0.011, 0)), K.mat("plug_grey", "#3B3D44", 0.4), bevel=0.002)
for o in (lead, plug):
    mw = o.matrix_world.copy(); o.parent = jroot; o.matrix_world = mw

# ---- explode ---------------------------------------------------------------------------------
LIFT = 0.06
EXPLODE = {
    "base": (0, 0, LIFT), "screws": (0, 0, LIFT - 0.045), "jetson": (0, 0, LIFT + 0.03),
    "shell": (0, 0, LIFT + 0.105), "earL": (0, 0.04, LIFT + 0.12), "earR": (0, -0.04, LIFT + 0.12),
    "panelA": (0, 0.085, LIFT + 0.105), "panelB": (0, -0.085, LIFT + 0.105),
    "frame": (-0.006, 0, LIFT + 0.17), "window": (-0.006, 0, LIFT + 0.205),
}


def set_state(t):
    for k, g in G.items():
        g.location = Vector(EXPLODE.get(k, (0, 0, 0))) * t
    bpy.context.view_layer.update()


# jumper wires (header pins 1, 3, 5, 6 = 3.3 V, SDA, SCL, GND) to the back of screen A, exploded state only
set_state(1.0)
pa = bpy.data.objects["PanelA"]
pn = (pa.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
back = pa.matrix_world.translation - pn * 0.008
jumpers = []
for k, (pin, col) in enumerate(((1, "#D9534F"), (3, "#3B6FD6"), (5, "#E8B931"), (6, "#2A2B30"))):
    p0 = jroot.matrix_world @ Vector(pins[pin])
    end = back + Vector(((k - 1.5) * 0.004, 0, (k - 1.5) * 0.002))
    mid1 = p0 + Vector((0, 0.004, 0.03))
    mid2 = (p0 + end) / 2 + Vector((0, 0.02, 0.03))
    jumpers.append(K.wire(f"Jumper{pin}", [p0 + Vector((0, 0, 0.002)), mid1, mid2, end], K.mat(f"jw{pin}", col, 0.45), r=0.0009))
G["jumpers"] = grp("G_jumpers", jumpers)

# ---- studio, camera ----------------------------------------------------------------------
K.studio(scale=1.6, bg=BG, yaw=math.radians(131))
sc = bpy.context.scene
# seamless background: no sweep; an invisible shadow-catcher floor, transparent film, cream composited later
for o in list(bpy.data.objects):
    if o.name.startswith("Sweep"):
        bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
floor = bpy.context.object; floor.name = "ShadowFloor"; floor.is_shadow_catcher = True


def bbox_all():
    pts = []
    for o in bpy.context.scene.objects:
        if o.type in ("MESH", "CURVE") and not o.hide_render and not o.name.startswith(("Sweep", "Probe", "USBC_lead", "ShadowFloor")):
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    mn = Vector([min(p[i] for p in pts) for i in range(3)]); mx = Vector([max(p[i] for p in pts) for i in range(3)])
    return mn, mx


cam_d = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Camera", cam_d); sc.collection.objects.link(cam)
sc.camera = cam; cam_d.lens = 50; cam_d.clip_start = 0.01
pivot = bpy.data.objects.new("Pivot", None); sc.collection.objects.link(pivot)
cam.parent = pivot
DIR = Vector((0.9, 0.78, 0.42)).normalized()  # from front-right: the face (+x) and screen A (+y)


def frame(margin=1.18, shift_x=0.0):
    mn, mx = bbox_all()
    c = (mn + mx) / 2
    radius = (mx - mn).length / 2
    fov = 2 * math.atan(36 / (2 * cam_d.lens)) * min(1.0, H / W)
    d = radius * margin / math.tan(fov / 2)
    return c, d


def place(c, d, yaw=0.0):
    pivot.location = c
    pivot.rotation_euler = (0, 0, yaw)
    cam.location = DIR * d
    cam.rotation_euler = (-DIR).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()


def render_setup(w, h, samples):
    r = sc.render; r.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    sc.cycles.device = "CPU"
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind; prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == kind]
            if devs:
                for d in devs: d.use = True
                sc.cycles.device = "GPU"; break
        except Exception:
            pass
    print("CYCLES DEVICE", sc.cycles.device, prefs.compute_device_type)
    sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.use_adaptive_sampling = True
    sc.cycles.max_bounces = 6; sc.cycles.transmission_bounces = 6
    r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = 100
    r.film_transparent = True
    r.image_settings.color_mode = "RGBA"
    r.threads_mode = "FIXED" if os.environ.get("KC_THREADS") else "AUTO"
    if os.environ.get("KC_THREADS"): r.threads = int(os.environ["KC_THREADS"])
    sc.view_settings.view_transform = "AgX"
    try: sc.view_settings.look = "AgX - Base Contrast"
    except Exception: pass


def still(path, t, w, h, samples, margin=1.18, shift_x=0.0, fmt="JPEG"):
    global W, H
    W, H = w, h
    set_state(t)
    G["jumpers"].hide_render = t < 0.99
    for o in G["jumpers"].children: o.hide_render = t < 0.99
    c, d = frame(margin)
    place(c, d)
    cam_d.shift_x = shift_x
    render_setup(w, h, samples)
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = path.rsplit(".", 1)[0] + ".rgba.png"
    bpy.ops.render.render(write_still=True)
    print("rendered", path)


if MODE == "screen":  # close-up of screen A, to check the texture's orientation
    set_state(0.0)
    pa = bpy.data.objects["PanelA"]
    pn = (pa.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
    pivot.location = (0, 0, 0); pivot.rotation_euler = (0, 0, 0)
    cam.location = pa.matrix_world.translation + pn * 0.09
    cam.rotation_euler = (-pn).to_track_quat("-Z", "Y").to_euler()
    render_setup(640, 400, 16); sc.render.image_settings.file_format = "PNG"
    sc.render.filepath = f"{SCR}/screen_check.png"; bpy.ops.render.render(write_still=True)
elif MODE == "preview":
    still(f"{SCR}/prev_assembled.jpg", 0.0, W, H, SAMPLES, margin=0.85)
    still(f"{SCR}/prev_exploded.jpg", 1.0, W, H, SAMPLES, margin=0.8)
elif MODE == "stills":
    still(f"{OUT}/assembled.jpg", 0.0, W, H, SAMPLES, margin=0.85)
    still(f"{OUT}/exploded.jpg", 1.0, W, H, SAMPLES, margin=0.8)
    still(f"{OUT}/exploded-slide.png", 1.0, 2000, 1125, SAMPLES, margin=1.05, shift_x=-0.17, fmt="PNG")
elif MODE == "anim":
    N = int(os.environ.get("KC_FRAMES", "72"))
    render_setup(W, H, SAMPLES)
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    set_state(0.0); c0, d0 = frame(0.85)
    set_state(1.0); c1, d1 = frame(0.8)
    for f in range(N):
        u = min(1.0, max(0.0, (f - 8) / (N - 24)))  # hold assembled, explode, hold exploded
        t = u * u * (3 - 2 * u)
        set_state(t)
        show = f >= N - 12
        G["jumpers"].hide_render = not show
        for o in G["jumpers"].children: o.hide_render = not show
        place(c0.lerp(c1, t), d0 + (d1 - d0) * t, yaw=math.radians(-12) * (f / (N - 1)))
        sc.render.filepath = f"{SCR}/frames/f_{f:04d}.png"
        bpy.ops.render.render(write_still=True)
        print("frame", f, flush=True)
elif MODE == "stl":
    set_state(0.0)
    parts = {"shell": "EleShell", "base_plate": "EleBase", "window_frame": "EleWinFrame"}
    for i, e in enumerate(ears):
        parts[f"inner_ear_{'left' if center(e).y > 0 else 'right'}"] = e.name
    for tag in ("A", "B"):
        kids = [o for o in bpy.data.objects["Panel" + tag].children_recursive if o.type == "MESH"]
        bez = max(kids, key=lambda o: len(o.data.vertices)) if kids else None
        if bez: parts[f"screen_bezel_{tag.lower()}"] = bez.name
    os.makedirs(f"{OUT}/stl", exist_ok=True)
    for part, name in parts.items():
        bpy.ops.object.select_all(action="DESELECT")
        o = bpy.data.objects[name]; o.select_set(True); bpy.context.view_layer.objects.active = o
        bpy.ops.wm.stl_export(filepath=f"{OUT}/stl/{part}.stl", export_selected_objects=True,
                              global_scale=1000.0, apply_modifiers=True)
        print("stl", part, name)
