"""Realistic "phone photos" of filled-in worksheets, rendered with Blender (test data; we can't print).

    python tools/render_worksheets_blender.py OUT_DIR [WORKSHEET_ID ...]

Stage 1 (normal Python, needs Pillow + OpenCV + google-chrome + pdftoppm):
  print Patrick's worksheet HTML (content/worksheets/) to PDF with headless Chrome, rasterise at
  150 dpi, find the answer boxes (maths) or option circles (multiple choice) with OpenCV, and
  "handwrite" a child's answers: one typical wrong answer, one blank, the rest right ("x = N" on
  one equation item). Writes OUT_DIR/filled/*.png and OUT_DIR/truth.json (tools/bench_reader.py
  format), then runs Blender on itself.
Stage 2 (inside `blender -b --factory-startup -P this_file -- jobs.json`): the page as slightly
  curled paper on a table, window light + warm lamp, optional soft shadow, a phone-like camera
  (26-30 mm equiv., 5-25 degree tilt, small roll, mild defocus); every answer box is checked to be
  in frame before rendering. Stage 1 then adds sensor noise and saves OUT_DIR/renders/*.jpg.
"""
import json
import math
import os
import random
import subprocess
import sys
from pathlib import Path

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False

ROOT = Path(__file__).resolve().parent.parent
PAGE_W, PAGE_H = 0.210, 0.297  # metres
DEFAULT_SHEETS = ["ws-p2-add-1", "ws-p2-sub-1", "ws-p4-times-1", "ws-m1-int-1", "ws-m2-eq-1",
                  "ws-p6-word-1", "ws-p4-sci-1", "ws-p3-eng-1"]


# =========================================================================================
# Stage 1: flat pages with handwriting
# =========================================================================================
def stage1(out_dir: Path, sheets):
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter, ImageFont

    sys.path.insert(0, str(ROOT / "tools"))
    import make_test_worksheets as mtw  # typical_mistake(), and backend.marking on the path

    hand_font = "/usr/share/fonts/opentype/comic-neue/ComicNeue-Bold.otf"
    lessons = {}
    for p in (ROOT / "content" / "lessons").glob("*.json"):
        lesson = json.loads(p.read_text(encoding="utf-8"))
        if lesson.get("worksheet"):
            lessons[lesson["worksheet"]["id"]] = lesson
    flat, filled, renders = out_dir / "flat", out_dir / "filled", out_dir / "renders"
    for d in (flat, filled, renders):
        d.mkdir(parents=True, exist_ok=True)

    def print_page(ws_id):
        png = flat / f"{ws_id}.png"
        if not png.exists():
            pdf = flat / f"{ws_id}.pdf"
            subprocess.run(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu",
                            "--no-pdf-header-footer", f"--print-to-pdf={pdf}",
                            (ROOT / "content" / "worksheets" / f"{ws_id}.html").as_uri()],
                           check=True, capture_output=True, timeout=90)
            subprocess.run(["pdftoppm", "-r", "150", "-png", "-singlefile", str(pdf), str(flat / ws_id)], check=True)
        return Image.open(png).convert("RGB")

    def answer_boxes(img, n):
        g = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        _, bw = cv2.threshold(g, 128, 255, cv2.THRESH_BINARY_INV)
        cnts, _ = cv2.findContours(bw, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        rects = [cv2.boundingRect(c) for c in cnts]
        rects = [r for r in rects if 240 <= r[2] <= 400 and 85 <= r[3] <= 180]
        keep = []
        for r in sorted(rects, key=lambda r: -r[2] * r[3]):  # outer contour of each thick border
            if not any(abs(r[0] - k[0]) < 25 and abs(r[1] - k[1]) < 25 for k in keep):
                keep.append(r)
        keep.sort(key=lambda r: r[1])
        if len(keep) != n:
            raise RuntimeError(f"found {len(keep)} answer boxes, expected {n}")
        return keep

    def option_circles(img, items):
        """Option circles per question, keyed ก ข ค ง (2 per row: ก ข on the first, ค ง on the next)."""
        g = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        _, bw = cv2.threshold(g, 128, 255, cv2.THRESH_BINARY_INV)
        cnts, _ = cv2.findContours(bw, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        circles = []
        for c in cnts:
            x, y, w, h = cv2.boundingRect(c)
            if not (18 <= w <= 48 and abs(w - h) <= 4):
                continue
            per = cv2.arcLength(c, True)
            if per and 4 * math.pi * cv2.contourArea(c) / per ** 2 > 0.75:
                circles.append((x + w / 2, y + h / 2, w / 2))
        keep = []
        for c in sorted(circles, key=lambda c: -c[2]):
            if not any(abs(c[0] - k[0]) < 10 and abs(c[1] - k[1]) < 10 for k in keep):
                keep.append(c)
        rows = []
        for c in sorted(keep, key=lambda c: c[1]):
            if rows and abs(rows[-1][0][1] - c[1]) < 14:
                rows[-1].append(c)
            else:
                rows.append([c])
        rows = [sorted(r, key=lambda c: c[0]) for r in rows]
        need = [math.ceil(len(i["options"]) / 2) for i in items]
        if len(rows) != sum(need) or sum(map(len, rows)) != sum(len(i["options"]) for i in items):
            raise RuntimeError(f"circle rows {[len(r) for r in rows]} don't match the options")
        out, r = [], 0
        for item, k in zip(items, need):
            found = [c for row in rows[r:r + k] for c in row]
            r += k
            keys = [o["key"] for o in item["options"]]
            if len(found) != len(keys):
                raise RuntimeError(f"question {item['n']}: {len(found)} circles for {len(keys)} options")
            out.append(dict(zip(keys, found)))
        return out

    def ink(rng, pencil):
        if pencil:
            v = rng.randint(60, 90)
            return (v, v, v + 5, rng.randint(170, 215))
        return (rng.randint(20, 40), rng.randint(40, 70), rng.randint(140, 180), 245)

    def write(img, box, text, rng, pencil):
        """Handwrite text inside an (x, y, w, h) box, centred with jitter."""
        x, y, w, h = box
        size = int(h * rng.uniform(0.58, 0.68))
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        widths = [size * (0.28 if ch == " " else 0.4 if ch in "-=" else rng.uniform(0.47, 0.56)) for ch in text]
        cx = x + max(w * 0.1, (w - sum(widths)) / 2) + rng.uniform(-w * 0.06, w * 0.06)
        cy = y + h / 2 + rng.uniform(-h * 0.08, h * 0.08)
        colour = ink(rng, pencil)
        for ch, adv in zip(text, widths):
            if ch != " ":
                s = int(size * rng.uniform(0.9, 1.1))
                f = ImageFont.truetype(hand_font, s)
                tile = Image.new("L", (s * 2, s * 2), 0)
                d = ImageDraw.Draw(tile)
                bb = d.textbbox((0, 0), ch, font=f)
                d.text((s - (bb[0] + bb[2]) / 2, s - (bb[1] + bb[3]) / 2), ch, font=f, fill=255)
                tile = tile.rotate(rng.uniform(-9, 9), resample=Image.BICUBIC)
                tile = tile.point(lambda v: int(v * colour[3] / 255))
                layer.paste(Image.new("RGBA", tile.size, colour[:3] + (255,)),
                            (int(cx + adv / 2 - s), int(cy + rng.uniform(-h * 0.04, h * 0.04) - s)), tile)
            cx += adv
        img.alpha_composite(layer)

    def mark_circle(img, c, rng, pencil):
        cx, cy, r = c
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        colour = ink(rng, pencil)
        rr = r * rng.uniform(0.95, 1.15)
        d.ellipse([cx - rr + rng.uniform(-2, 2), cy - rr * 0.95, cx + rr, cy + rr + rng.uniform(-2, 2)], fill=colour)
        for _ in range(4):  # scribble strokes that overshoot a little
            a = rng.uniform(0, math.pi)
            d.line([(cx - rr * 1.2 * math.cos(a), cy - rr * 1.2 * math.sin(a)),
                    (cx + rr * 1.2 * math.cos(a), cy + rr * 1.2 * math.sin(a))], fill=colour, width=3)
        img.alpha_composite(layer.filter(ImageFilter.GaussianBlur(0.6)))

    names = ["Fah", "Ton", "Mew", "Beam", "Praew", "Oat", "Kong", "Pam"]
    jobs, truth = [], []
    for si, ws_id in enumerate(sheets):
        lesson = lessons[ws_id]
        items = lesson["worksheet"]["items"]
        page = print_page(ws_id)
        choice = any(i.get("type") == "choice" for i in items)
        if choice:
            targets = option_circles(page, items)
            regions = [[min(c[0] - c[2] for c in t.values()), min(c[1] - c[2] for c in t.values()),
                        max(c[0] + c[2] for c in t.values()), max(c[1] + c[2] for c in t.values())] for t in targets]
        else:
            targets = answer_boxes(page, len(items))
            regions = [[x, y, x + w, y + h] for x, y, w, h in targets]
        is_eq = any("=" in i.get("question", "") for i in items)
        for variant in range(2):
            rng = random.Random(1000 * si + variant)
            wrong_i, blank_i = (0, 2) if variant == 0 else (len(items) - 1, 1)
            eq_i = 1 if variant == 0 else 3
            pencil = rng.random() < 0.35
            img = page.convert("RGBA")
            write(img, (165, 238, 330, 60), names[(si + variant) % len(names)], rng, pencil)  # name line
            answers = {}
            for k, item in enumerate(items):
                if k == blank_i:
                    answers[str(item["n"])] = None
                    continue
                if choice:
                    keys = [o["key"] for o in item["options"]]
                    key = keys[(keys.index(item["answer"]) + 1) % len(keys)] if k == wrong_i else item["answer"]
                    mark_circle(img, targets[k][key], rng, pencil)
                    answers[str(item["n"])] = key
                else:
                    ans = mtw.typical_mistake(item) if k == wrong_i else str(item["answer"])
                    if is_eq and k == eq_i and k != wrong_i:
                        ans = f"x = {ans}"
                    write(img, targets[k], ans, rng, pencil)
                    answers[str(item["n"])] = ans
            name = f"{ws_id}-{'ab'[variant]}"
            png = filled / f"{name}.png"
            img.convert("RGB").save(png)
            W, H = page.size
            jobs.append({"name": name, "texture": str(png), "seed": 7000 + 31 * si + variant,
                         "regions": [[r[0] / W, r[1] / H, r[2] / W, r[3] / H] for r in regions],
                         "out": str(renders / f"{name}.png")})
            truth.append({"file": f"{name}.jpg", "lesson_id": lesson["id"], "worksheet_id": ws_id, "answers": answers})
            print("filled", name, answers, flush=True)

    (out_dir / "truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    (out_dir / "jobs.json").write_text(json.dumps(jobs, indent=1), encoding="utf-8")
    subprocess.run(["blender", "-b", "--factory-startup", "-P", str(Path(__file__).resolve()), "--",
                    str(out_dir / "jobs.json")], check=True)

    # sensor noise, a touch of vignetting, JPEG
    for job in jobs:
        im = Image.open(job["out"]).convert("RGB")
        arr = np.asarray(im).astype(np.float32)
        rng = np.random.default_rng(job["seed"])
        arr += rng.normal(0, rng.uniform(2.0, 4.5), arr.shape)
        hh, ww = arr.shape[:2]
        yy, xx = np.mgrid[0:hh, 0:ww]
        vig = 1 - 0.18 * (((xx - ww / 2) / (ww / 2)) ** 2 + ((yy - hh / 2) / (hh / 2)) ** 2) / 2
        arr *= vig[..., None]
        im = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
        im.thumbnail((1280, 1280))
        im.save(renders / f"{job['name']}.jpg", quality=85)
        os.remove(job["out"])
    print("done:", len(jobs), "renders in", renders)


# =========================================================================================
# Stage 2: Blender
# =========================================================================================
def stage2(jobs_path):
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Matrix, Quaternion, Vector

    jobs = json.loads(Path(jobs_path).read_text())
    scene = bpy.context.scene

    # GPU if we can get one
    prefs = bpy.context.preferences.addons["cycles"].preferences
    device = "CPU"
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type == kind]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type == kind
                device = kind
                break
        except (TypeError, AttributeError):
            continue
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU" if device != "CPU" else "CPU"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 960, 1280
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    print(f"[blender] device: {device}", flush=True)

    def clear():
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights,
                     bpy.data.cameras, bpy.data.worlds):
            for block in list(coll):
                coll.remove(block)

    def paper_z(u, v, p):
        """Height of the paper at page coords (u, v in 0..1): curl at the sides + a soft crease."""
        x = u - 0.5
        z = p["curl"] * (abs(x) ** 2.2) + p["lift"] * max(0, v - 0.75) ** 2
        z += p["crease"] * math.exp(-((v - p["crease_v"]) / 0.03) ** 2)
        z += 0.0006 * math.sin(7 * u + p["wave"]) * math.sin(5 * v)
        return z

    def page_point(u, v, p):
        return Vector(((u - 0.5) * PAGE_W, (0.5 - v) * PAGE_H, paper_z(u, v, p)))

    def material_paper(tex):
        m = bpy.data.materials.new("paper")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(tex)
        img.interpolation = "Cubic"
        nt.links.new(img.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.85
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.2
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 900.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.04
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    def material_table(kind, rng):
        m = bpy.data.materials.new("table")
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        bsdf.inputs["Roughness"].default_value = 0.45 if kind == "wood" else 0.6
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        if kind == "wood":
            wave = nt.nodes.new("ShaderNodeTexWave")
            wave.inputs["Scale"].default_value = rng.uniform(1.5, 3.0)
            wave.inputs["Distortion"].default_value = rng.uniform(4, 9)
            wave.inputs["Detail"].default_value = 6
            nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
            ramp.color_ramp.elements[0].color = (0.18, 0.09, 0.04, 1)
            ramp.color_ramp.elements[1].color = (0.45, 0.26, 0.12, 1)
        else:
            noise = nt.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 60
            nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
            base = rng.choice([(0.55, 0.6, 0.55), (0.62, 0.6, 0.56), (0.45, 0.52, 0.6)])
            ramp.color_ramp.elements[0].color = tuple(c * 0.85 for c in base) + (1,)
            ramp.color_ramp.elements[1].color = base + (1,)
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        return m

    for job in jobs:
        rng = random.Random(job["seed"])
        clear()
        p = {"curl": rng.uniform(0.01, 0.05), "lift": rng.uniform(0, 0.03), "crease": rng.choice([0, 0.0012, 0.002]),
             "crease_v": rng.uniform(0.35, 0.65), "wave": rng.uniform(0, 6)}

        # paper: a subdivided grid shaped by paper_z
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=70, y_subdivisions=100, size=1)
        paper = bpy.context.active_object
        for vtx in paper.data.vertices:
            u, v = vtx.co.x + 0.5, 0.5 - vtx.co.y
            vtx.co = page_point(u, v, p)
        paper.data.materials.append(material_paper(job["texture"]))
        bpy.ops.object.shade_smooth()

        # table
        # well below the paper: its ripple dips ~0.6 mm under zero, and a table at -0.5 mm poked through
        bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, -0.003))
        table = bpy.context.active_object
        table.data.materials.append(material_table(rng.choice(["wood", "plain"]), rng))

        # world, window sun, warm lamp
        world = bpy.data.worlds.new("w")
        scene.world = world
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.62, 0.66, 0.72, 1)
        world.node_tree.nodes["Background"].inputs["Strength"].default_value = rng.uniform(0.25, 0.6)
        sun_data = bpy.data.lights.new("sun", "SUN")
        sun_data.energy = rng.uniform(1.8, 3.5)
        sun_data.angle = math.radians(rng.uniform(2, 9))
        sun_data.color = (1.0, 0.97, 0.93)
        sun = bpy.data.objects.new("sun", sun_data)
        scene.collection.objects.link(sun)
        sun_dir_az, sun_el = rng.uniform(0, 2 * math.pi), math.radians(rng.uniform(40, 65))
        sun.rotation_euler = (math.pi / 2 - sun_el, 0, sun_dir_az)
        lamp_data = bpy.data.lights.new("lamp", "AREA")
        lamp_data.energy = rng.uniform(8, 25)
        lamp_data.size = 0.3
        lamp_data.color = (1.0, 0.84, 0.64)
        lamp = bpy.data.objects.new("lamp", lamp_data)
        scene.collection.objects.link(lamp)
        a = rng.uniform(0, 2 * math.pi)
        lamp.location = (0.45 * math.cos(a), 0.45 * math.sin(a), 0.55)
        lamp.rotation_quaternion = (Vector((0, 0, 0)) - lamp.location).to_track_quat("-Z", "Y")
        lamp.rotation_mode = "QUATERNION"

        # sometimes a soft shadow (a hand or phone just out of shot), invisible to the camera
        if rng.random() < 0.5:
            sun_data.angle = math.radians(rng.uniform(22, 32))  # a soft, wide window light for a soft shadow
            sun_vec = sun.rotation_euler.to_matrix() @ Vector((0, 0, -1))  # direction the light travels
            target = page_point(rng.choice([-0.02, 1.02]), rng.uniform(0.2, 0.8), p)  # just past a side edge
            h = 0.22
            pos = target - sun_vec * (h / -sun_vec.z)
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.05, location=pos)
            blob = bpy.context.active_object  # a hand-sized blob, out of shot
            blob.scale = (1.0, 1.9, 0.35)
            blob.visible_camera = False
            blob.visible_glossy = False

        # camera like a phone over a desk
        cam_data = bpy.data.cameras.new("cam")
        cam_data.sensor_fit = "AUTO"
        cam_data.sensor_width = 36
        cam_data.lens = rng.uniform(26, 30)
        cam = bpy.data.objects.new("cam", cam_data)
        scene.collection.objects.link(cam)
        scene.camera = cam
        # held in front of the page's bottom edge (world -y), image-up towards the top of the page
        tilt, az, roll = (math.radians(rng.uniform(5, 25)), math.radians(-90 + rng.uniform(-30, 30)),
                          math.radians(rng.uniform(-8, 8)))
        target = page_point(0.5 + rng.uniform(-0.03, 0.03), 0.5 + rng.uniform(-0.03, 0.03), p)
        fill = rng.choice([0.9, 0.95, 1.02, 1.06])  # >1 crops the page margins a little
        half_fov = math.atan(cam_data.sensor_width / 2 / cam_data.lens)
        dist = (PAGE_H / 2) / fill / math.tan(half_fov)
        corners = [page_point(u, v, p) for r in job["regions"] for u, v in
                   ((r[0], r[1]), (r[2], r[1]), (r[0], r[3]), (r[2], r[3]))]
        for _ in range(15):
            direction = Vector((math.sin(tilt) * math.cos(az), math.sin(tilt) * math.sin(az), math.cos(tilt)))
            cam.location = target + direction * dist
            cam.rotation_mode = "QUATERNION"
            fwd = (target - cam.location).normalized()
            right = fwd.cross(Vector((0, 1, 0))).normalized()
            up = right.cross(fwd)
            look = Matrix((right, up, -fwd)).transposed().to_quaternion()
            cam.rotation_quaternion = look @ Quaternion((0, 0, 1), roll)
            bpy.context.view_layer.update()
            uv = [world_to_camera_view(scene, cam, c) for c in corners]
            if all(0.03 < q.x < 0.97 and 0.03 < q.y < 0.97 for q in uv):
                break
            dist *= 1.06
        cam_data.dof.use_dof = True
        cam_data.dof.focus_distance = (target - cam.location).length * rng.uniform(0.97, 1.03)
        cam_data.dof.aperture_fstop = rng.uniform(5, 11)

        scene.render.filepath = job["out"]
        bpy.ops.render.render(write_still=True)
        print(f"[blender] rendered {job['name']}", flush=True)


if __name__ == "__main__":
    if IN_BLENDER:
        stage2(sys.argv[sys.argv.index("--") + 1])
    else:
        stage1(Path(sys.argv[1]), sys.argv[2:] or DEFAULT_SHEETS)
