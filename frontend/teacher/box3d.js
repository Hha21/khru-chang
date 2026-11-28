// Live 3D copy of the Khru Chang box for the teacher dashboard: a toy elephant at real scale (mm) with the
// Jetson visible through a window on its back and a 0.96" 128x64 OLED on each flank (A = face for the mood, B = line1/line2/wifi).
// three.js is vendored (vendor/three, MIT); no network. app.js keeps polling /api/box and calls
// KCBox3D.update(box) from renderBox(). If WebGL is missing or anything throws, this module
// removes itself and the 2D mirror (always kept up to date by app.js) shows instead.
import * as THREE from "three";
import { RoundedBoxGeometry } from "./vendor/three/RoundedBoxGeometry.js";

const host = document.getElementById("box3d");
const boxEl = host && host.closest(".box");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

const C = {
  cream: 0xf3e6c8, terracotta: 0xb9573a, ink: 0x27335c, ink2: 0x4a5482, slate: 0x6b7499,
  turmeric: 0xe2a22b, leaf: 0x4f8545, bezel: 0x1b1f36,
  ele: 0x9fb0cc, eleDark: 0x8596b4, earInner: 0xe9b9a1, cheek: 0xe08f74,
};
const OLED_FG = "#e8f0ff", OLED_BG = "#04050a";
const THAI = '"Noto Sans Thai","Sukhumvit Set","Thonburi","Leelawadee UI","Tahoma",sans-serif';

function hasWebGL2() {
  try { return !!document.createElement("canvas").getContext("webgl2"); } catch { return false; }
}

// ---------- OLED canvases: draw at 128x64 one-bit, upscale x4 nearest-neighbour ----------
function makeScreen() {
  const src = document.createElement("canvas"); src.width = 128; src.height = 64;
  const out = document.createElement("canvas"); out.width = 512; out.height = 256;
  const tex = new THREE.CanvasTexture(out);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return { src, sctx: src.getContext("2d", { willReadFrequently: true }), out, octx: out.getContext("2d"), tex };
}
function present(s) {
  const { sctx, octx } = s;
  // threshold to one bit, like the SSD1306
  const img = sctx.getImageData(0, 0, 128, 64), d = img.data;
  for (let i = 0; i < d.length; i += 4) {
    const on = d[i] + d[i + 1] + d[i + 2] > 330;
    d[i] = on ? 232 : 4; d[i + 1] = on ? 240 : 5; d[i + 2] = on ? 255 : 10; d[i + 3] = 255;
  }
  sctx.putImageData(img, 0, 0);
  octx.imageSmoothingEnabled = false;
  octx.drawImage(s.src, 0, 0, 512, 256);
  // faint pixel grid
  octx.fillStyle = "rgba(0,0,0,.35)";
  for (let x = 3; x < 512; x += 4) octx.fillRect(x, 0, 1, 256);
  for (let y = 3; y < 256; y += 4) octx.fillRect(0, y, 512, 1);
  s.tex.needsUpdate = true;
}
function clear(ctx) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = OLED_BG; ctx.fillRect(0, 0, 128, 64); }

// Screen A: reuse the dashboard's OLED face symbols (#oled-<mood> in index.html) via Path2D.
function drawFace(s, mood) {
  const ctx = s.sctx; clear(ctx);
  const sym = document.getElementById("oled-" + mood) || document.getElementById("oled-idle");
  const k = 0.54; // 120x112 viewBox -> ~65x60 px
  ctx.setTransform(k, 0, 0, k, (128 - 120 * k) / 2, 2);
  ctx.strokeStyle = ctx.fillStyle = OLED_FG; ctx.lineWidth = 4.4; ctx.lineCap = ctx.lineJoin = "round";
  const walk = (el, filled) => {
    for (const n of el.children) {
      const f = n.getAttribute("fill");
      const isFill = f ? f !== "none" : filled;
      const tag = n.tagName.toLowerCase();
      if (tag === "g") walk(n, isFill);
      else if (tag === "use") {
        const ref = document.querySelector(n.getAttribute("href"));
        if (ref) walk(ref, isFill);
      } else {
        let p = null;
        if (tag === "path") p = new Path2D(n.getAttribute("d"));
        else if (tag === "circle") { p = new Path2D(); p.arc(+n.getAttribute("cx"), +n.getAttribute("cy"), +n.getAttribute("r"), 0, Math.PI * 2); }
        if (p) isFill ? ctx.fill(p) : ctx.stroke(p);
      }
    }
  };
  if (sym) walk(sym, false);
  present(s);
}

function star(ctx, x, y, r) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = i % 2 ? r * 0.45 : r;
    ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
  }
  ctx.closePath(); ctx.fill();
}
// One line of text, star emoji drawn as a glyph, shrunk then clipped to fit 124 px.
function textLine(ctx, text, y, size, weight) {
  const parts = String(text || "").split(/⭐️?\s*/);
  let px = size, w;
  const measure = () => {
    ctx.font = `${weight} ${px}px ${THAI}`;
    return parts.reduce((a, t) => a + ctx.measureText(t).width, 0) + (parts.length - 1) * (px + 2);
  };
  while ((w = measure()) > 124 && px > 11) px--;
  let x = 2;
  ctx.save(); ctx.beginPath(); ctx.rect(0, 0, 126, 64); ctx.clip();
  parts.forEach((t, i) => {
    if (i) { star(ctx, x + px / 2, y - px * 0.36, px * 0.48); x += px + 2; }
    ctx.fillText(t, x, y); x += ctx.measureText(t).width;
  });
  ctx.restore();
}
function drawStatus(s, b) {
  const ctx = s.sctx; clear(ctx);
  ctx.fillStyle = OLED_FG; ctx.textBaseline = "alphabetic";
  textLine(ctx, b.line1, 17, 15, 700);
  textLine(ctx, b.line2, 39, 15, 600);
  const l2 = String(b.line2 || "");
  if (b.wifi && !l2.includes(b.wifi)) {
    ctx.fillRect(2, 47, 124, 1);
    // little wifi arcs, then the SSID
    ctx.strokeStyle = OLED_FG; ctx.lineWidth = 1.4;
    for (const r of [2.5, 5, 7.5]) { ctx.beginPath(); ctx.arc(8, 62, r, -Math.PI * 0.75, -Math.PI * 0.25); ctx.stroke(); }
    ctx.font = `600 11px ui-monospace,Menlo,monospace`;
    ctx.fillText(String(b.wifi).slice(0, 16), 18, 61);
  }
  present(s);
}

// ---------- geometry helpers (model is built in millimetres) ----------
// Merge already-positioned geometries into one (position + normal only) so each material is one draw call.
function merge(list) {
  const parts = list.map((g) => (g.index ? g.toNonIndexed() : g));
  const n = parts.reduce((a, g) => a + g.attributes.position.count, 0);
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3);
  let o = 0;
  for (const g of parts) {
    pos.set(g.attributes.position.array, o); nor.set(g.attributes.normal.array, o);
    o += g.attributes.position.count * 3;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  out.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
  return out;
}
const bx = (w, h, d, x, y, z) => new THREE.BoxGeometry(w, h, d).translate(x, y, z);
const rbx = (w, h, d, x, y, z, r = 1) => new RoundedBoxGeometry(w, h, d, 2, r).translate(x, y, z);
// Rounded box with its flat top face removed: the opening for the window over the Jetson.
function openTopBox(w, h, d, r) {
  const g = new RoundedBoxGeometry(w, h, d, 6, r);
  const p = g.attributes.position.array, nm = g.attributes.normal.array, top = h / 2 - 1e-3;
  const keepP = [], keepN = [];
  for (let i = 0; i < p.length; i += 9) {
    if (p[i + 1] > top && p[i + 4] > top && p[i + 7] > top) continue;
    for (let j = 0; j < 9; j++) { keepP.push(p[i + j]); keepN.push(nm[i + j]); }
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.Float32BufferAttribute(keepP, 3));
  out.setAttribute("normal", new THREE.Float32BufferAttribute(keepN, 3));
  return out;
}

// ---------- scene ----------
// Real proportions: Jetson Orin Nano Super dev kit 103 x 90.5 x 34.77 mm; shell 132 mm long just around it;
// each SSD1306 0.96" OLED shows a 21.74 x 10.86 mm active area in a small recessed bezel on a flank.
const MM = 0.02;                         // scene units per mm
const BODY = { w: 132, h: 70, d: 108, r: 16, y: 9 + 35 };
const BODY_TOP = BODY.y + BODY.h / 2;    // 79 mm
const JET = { w: 103, d: 90.5, y: 40 };  // carrier board underside height inside the shell
const SCREEN_X = -20;
function build() {
  const canvas = document.createElement("canvas");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1.4, 0.05, 50);
  const HOME = new THREE.Vector3(0, 6.9, 8.4), HOME_T = new THREE.Vector3(0, 0.9, 0);
  camera.position.copy(HOME); camera.lookAt(HOME_T);

  scene.add(new THREE.HemisphereLight(0xfff6e4, 0xb9a78a, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.position.set(-3, 5, 4); scene.add(sun);

  // three-step picture-book shading
  const grad = new THREE.DataTexture(new Uint8Array([150, 205, 255]), 3, 1, THREE.RedFormat);
  grad.minFilter = grad.magFilter = THREE.NearestFilter; grad.needsUpdate = true;
  const toon = (color, side) => new THREE.MeshToonMaterial({ color, gradientMap: grad, side: side || THREE.FrontSide });

  // ink outline: inverted hull pushed out along normals; offset is in each mesh's own units
  const hulls = {};
  const hullMat = (off) => hulls[off] || (hulls[off] = (() => {
    const m = new THREE.MeshBasicMaterial({ color: C.ink, side: THREE.BackSide });
    m.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace("#include <begin_vertex>", `vec3 transformed = position + normal * ${off.toFixed(3)};`);
    };
    m.customProgramCacheKey = () => "hull" + off; // same source text, different offset: keep programs apart
    return m;
  })());
  const add = (parent, geom, mat, { hull = 0 } = {}) => {
    const m = new THREE.Mesh(geom, mat); parent.add(m);
    if (hull) m.add(new THREE.Mesh(geom, hullMat(hull)));
    return m;
  };
  const HULL_MM = 1.7, HULL_HEAD = 0.035;

  const rig = new THREE.Group(); scene.add(rig);   // hop / bob
  const turn = new THREE.Group(); rig.add(turn);   // yaw / tilt
  const ele = new THREE.Group(); ele.scale.setScalar(MM); ele.position.x = -26 * MM; turn.add(ele); // faces +x

  // No legs: a toy-loaf body sitting straight on a flat rounded base.
  const skin = toon(C.ele), skinDark = toon(C.eleDark);
  add(ele, new RoundedBoxGeometry(168, 9, 124, 3, 4), toon(C.terracotta), { hull: HULL_MM }).position.set(12, 4.5, 0);
  const body = add(ele, openTopBox(BODY.w, BODY.h, BODY.d, BODY.r), skin, { hull: HULL_MM });
  body.position.y = BODY.y;
  // dark inner liner so the cavity reads as "inside" and the board stands out
  add(ele, openTopBox(BODY.w - 5, BODY.h - 5, BODY.d - 5, BODY.r - 2.5), toon(0x66708f, THREE.BackSide)).position.y = BODY.y;

  // window frame around the opening on the back (flat top is 88 x 64 mm)
  const ox = BODY.w / 2 - BODY.r, oz = BODY.d / 2 - BODY.r;
  add(ele, merge([
    rbx(2 * ox + 10, 3, 5, 0, BODY_TOP + 1.5, oz + 2.5), rbx(2 * ox + 10, 3, 5, 0, BODY_TOP + 1.5, -oz - 2.5),
    rbx(5, 3, 2 * oz, ox + 2.5, BODY_TOP + 1.5, 0), rbx(5, 3, 2 * oz, -ox - 2.5, BODY_TOP + 1.5, 0),
  ]), toon(C.turmeric), { hull: HULL_MM });

  // tail with a turmeric tuft
  const tailCurve = new THREE.CatmullRomCurve3([[-64, 62, 0], [-74, 56, 0], [-78, 44, 0], [-74, 35, 0]].map((p) => new THREE.Vector3(...p)));
  add(ele, new THREE.TubeGeometry(tailCurve, 16, 2.6, 8), skinDark);
  add(ele, new THREE.SphereGeometry(5.5, 12, 10), toon(C.turmeric), { hull: HULL_MM }).position.set(-73, 31, 0);

  // ---- simplified Jetson Orin Nano Super dev kit at true scale (ports face -z, toward screen B) ----
  const jet = new THREE.Group(); jet.position.set(0, JET.y, 0); ele.add(jet);
  const B = 1.6; // board thickness
  const feet = [[-47, -41], [47, -41], [-47, 41], [47, 41]].map(([x, z]) => new THREE.CylinderGeometry(2.6, 2.6, 3.7, 10).translate(x, -1.85, z));
  add(jet, merge([bx(JET.w, B, JET.d, 0, B / 2, 0), ...feet]), toon(0x2c6148));
  // module + black finned heatsink + fan shroud
  const fins = [];
  for (let i = 0; i < 15; i++) fins.push(bx(1.3, 15, 52, -33 + i * (66 / 14), B + 5.4 + 4 + 7.5, 4));
  const shroud = [bx(72, 3.6, 4, 0, B + 26.2, -20), bx(72, 3.6, 4, 0, B + 26.2, 28), bx(4, 3.6, 44, -34, B + 26.2, 4), bx(4, 3.6, 44, 34, B + 26.2, 4)];
  add(jet, merge([bx(70, 5.4, 45, 0, B + 2.7, 4), bx(72, 4, 52, 0, B + 5.4 + 2, 4), ...fins, ...shroud]), toon(0x26292f));
  // fan rotor on top of the fins (spins slowly)
  const fan = new THREE.Group(); fan.position.set(0, B + 26.2, 4); jet.add(fan);
  const blades = [new THREE.CylinderGeometry(7, 7, 3.4, 20)];
  for (let i = 0; i < 7; i++) blades.push(bx(19, 0.8, 7, 13, 0, 0).rotateX(0.4).rotateY((i * Math.PI * 2) / 7));
  add(fan, merge(blades), toon(0x3b414c));
  add(fan, new THREE.CylinderGeometry(4.2, 4.2, 0.6, 16).translate(0, 1.9, 0), toon(0x7f8794)); // hub label
  // I/O edge: barrel jack, DP, 2x USB-A stacks, Ethernet, USB-C
  const e = -JET.d / 2, up = (h) => B + h / 2;
  const ports = [
    [-30, 19, 9, 13], [-12, 14.5, 16, 17], [5, 14.5, 16, 17], [24, 16, 13.5, 21], [40, 9, 3.5, 7.5],
  ];
  add(jet, merge(ports.map(([x, w, h, d]) => bx(w, h, d, x, up(h), e + d / 2))), toon(0xb9bec8));
  add(jet, merge([
    bx(9, 11, 14, -44, up(11), e + 7),                                  // barrel jack body
    bx(15, 4.5, 0.6, -30, up(9), e - 0.3),                              // DP opening
    bx(12, 5, 0.6, -12, B + 4.5, e - 0.3), bx(12, 5, 0.6, -12, B + 12, e - 0.3),
    bx(12, 5, 0.6, 5, B + 4.5, e - 0.3), bx(12, 5, 0.6, 5, B + 12, e - 0.3),
    bx(12, 9, 0.6, 24, up(13.5), e - 0.3),                              // RJ45 opening
    bx(7, 2.2, 0.6, 40, up(3.5), e - 0.3),                              // USB-C opening
    bx(51, 2.5, 5.1, 0, B + 1.25, 40),                                  // 40-pin header base
  ]), toon(0x24262c));
  const pins = [];
  for (let i = 0; i < 20; i++) for (const dz of [-1.27, 1.27]) pins.push(bx(0.64, 6, 0.64, -24.13 + i * 2.54, B + 3, 40 + dz));
  add(jet, merge(pins), toon(0xd8aa4c));

  // tinted saddle window over the opening: drawn last, no depth write
  const wgeo = new THREE.PlaneGeometry(2 * ox - 1, 2 * oz - 1, 16, 10).rotateX(-Math.PI / 2);
  const wp = wgeo.attributes.position;
  for (let i = 0; i < wp.count; i++) {
    const x = wp.getX(i) / (ox - 0.5), z = wp.getZ(i) / (oz - 0.5);
    wp.setY(i, 6 * (1 - z * z) * (1 - x ** 6));
  }
  wgeo.computeVertexNormals(); wgeo.translate(0, BODY_TOP + 1.5, 0);
  const win = new THREE.Mesh(wgeo, new THREE.MeshPhongMaterial({
    color: 0x8fcfe0, specular: 0xffffff, shininess: 90, transparent: true, opacity: 0.18, depthWrite: false, side: THREE.DoubleSide,
  }));
  win.renderOrder = 10; ele.add(win);

  // ---- head: built in head units (radius 0.82), scaled to ~41 mm ----
  const head = new THREE.Group(); head.position.set(70, 84, 0); head.scale.setScalar(50); ele.add(head);
  add(head, new THREE.SphereGeometry(0.82, 32, 24), skin, { hull: HULL_HEAD }).scale.set(1, 0.95, 1);
  // painted eyes: ink dot + white sparkle, terracotta cheeks
  for (const s of [-1, 1]) {
    const dir = new THREE.Vector3(0.74, 0.2, 0.42 * s).normalize();
    const eye = add(head, new THREE.SphereGeometry(0.105, 16, 12), toon(C.ink));
    eye.position.copy(dir).multiplyScalar(0.77); eye.scale.set(0.7, 1.15, 1);
    const glint = add(head, new THREE.SphereGeometry(0.035, 8, 6), new THREE.MeshBasicMaterial({ color: 0xffffff }));
    glint.position.copy(dir).multiplyScalar(0.86).add(new THREE.Vector3(0, 0.05, 0.02 * s));
    const cheek = add(head, new THREE.SphereGeometry(0.12, 12, 8), toon(C.cheek));
    cheek.position.copy(new THREE.Vector3(0.6, -0.22, 0.5 * s).normalize().multiplyScalar(0.77)); cheek.scale.set(0.4, 0.7, 1);
  }
  // big floppy ears, hinged at the head so they can flap
  const ears = [];
  for (const s of [-1, 1]) {
    const hinge = new THREE.Group(); hinge.position.set(-0.1, 0.12, 0.95 * s); head.add(hinge);
    const ear = add(hinge, new THREE.SphereGeometry(0.72, 24, 16), skin, { hull: HULL_HEAD });
    ear.scale.set(0.62, 1, 0.13); ear.position.set(-0.12, -0.08, 0.3 * s); ear.rotation.y = 0.45 * s; // swept back, clear of the flanks
    const inner = add(ear, new THREE.SphereGeometry(0.6, 20, 14), toon(C.earInner));
    inner.position.z = 0.35 * s; inner.scale.set(0.82, 0.82, 0.75);
    ears.push([hinge, s]);
  }
  // short curled trunk, pivoting at the head so it can rise on celebrate
  const trunk = new THREE.Group(); trunk.position.set(0.66, -0.12, 0); head.add(trunk);
  const trunkCurve = new THREE.CatmullRomCurve3([[0, 0, 0], [0.22, -0.32, 0], [0.26, -0.66, 0], [0.4, -0.84, 0], [0.56, -0.76, 0], [0.56, -0.6, 0]].map((p) => new THREE.Vector3(...p)));
  const trunkGeo = new THREE.TubeGeometry(trunkCurve, 32, 0.2, 14);
  // taper toward the tip
  const tp = trunkGeo.attributes.position, tn = new THREE.Vector3();
  for (let i = 0; i < tp.count; i++) {
    const seg = Math.floor(i / 15) / 32, c = trunkCurve.getPointAt(Math.min(1, seg));
    tn.fromBufferAttribute(tp, i).sub(c).multiplyScalar(1 - seg * 0.45).add(c);
    tp.setXYZ(i, tn.x, tn.y, tn.z);
  }
  trunkGeo.computeVertexNormals();
  add(trunk, trunkGeo, skin, { hull: HULL_HEAD });
  // turmeric cap with a little terracotta band, toy-like
  add(head, new THREE.CylinderGeometry(0.2, 0.26, 0.18, 20), toon(C.turmeric), { hull: HULL_HEAD }).position.set(-0.1, 0.82, 0);
  add(head, new THREE.CylinderGeometry(0.265, 0.265, 0.06, 20), toon(C.terracotta)).position.set(-0.1, 0.76, 0);

  // ---- the two 0.96" OLEDs in small recessed bezels on the flanks (A = face on +z, B = status on -z) ----
  const screens = { a: makeScreen(), b: makeScreen() };
  const screenMats = [], sides = {}, hitList = [body];
  const ringGeo = merge([rbx(36, 4.5, 3, 0, 11.25, 1.5), rbx(36, 4.5, 3, 0, -11.25, 1.5), rbx(4, 18, 3, 16, 0, 1.5), rbx(4, 18, 3, -16, 0, 1.5)]);
  [["a", 1], ["b", -1]].forEach(([id, s]) => {
    const side = new THREE.Group(); side.position.set(SCREEN_X, BODY.y + 1, (BODY.d / 2) * s); side.rotation.y = s > 0 ? 0 : Math.PI; ele.add(side);
    const ring = add(side, ringGeo, toon(C.cream), { hull: HULL_MM });
    const glass = add(side, bx(28, 18, 1.6, 0, 0, 0.8), toon(C.bezel));   // module glass, 1.4 mm below the frame
    const mat = new THREE.MeshBasicMaterial({ map: screens[id].tex, toneMapped: false });
    screenMats.push(mat);
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(21.74, 10.86), mat);
    plane.position.set(0, 1, 1.65); side.add(plane);
    ring.userData.side = glass.userData.side = plane.userData.side = id;
    hitList.push(ring, glass, plane);
    sides[id] = side;
  });

  // soft contact shadow
  const sc = document.createElement("canvas"); sc.width = sc.height = 128;
  const sg = sc.getContext("2d"), rg = sg.createRadialGradient(64, 64, 0, 64, 64, 64);
  rg.addColorStop(0, "rgba(39,51,92,.55)"); rg.addColorStop(0.55, "rgba(39,51,92,.22)"); rg.addColorStop(1, "rgba(39,51,92,0)");
  sg.fillStyle = rg; sg.fillRect(0, 0, 128, 128);
  const shadowMat = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 3.6), shadowMat);
  shadow.rotation.x = -Math.PI / 2; shadow.position.y = 0.002; scene.add(shadow);

  // sparks for celebrate
  const N = 48;
  const sparkGeo = new THREE.BufferGeometry();
  const pos = new Float32Array(N * 3), vel = new Float32Array(N * 3), col = new Float32Array(N * 3);
  sparkGeo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  sparkGeo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  const dot = document.createElement("canvas"); dot.width = dot.height = 32;
  const dg = dot.getContext("2d"); dg.fillStyle = "#fff"; dg.beginPath(); dg.arc(16, 16, 14, 0, 7); dg.fill();
  const sparkMat = new THREE.PointsMaterial({ size: 0.2, map: new THREE.CanvasTexture(dot), vertexColors: true,
    transparent: true, depthWrite: false, opacity: 0 });
  const sparks = new THREE.Points(sparkGeo, sparkMat); sparks.visible = false; sparks.renderOrder = 11; scene.add(sparks);
  const palette = [C.turmeric, C.terracotta, 0xf6dfa6, C.leaf].map((c) => new THREE.Color(c));
  function burst() {
    for (let i = 0; i < N; i++) {
      const a = Math.random() * Math.PI * 2, sp = 1.4 + Math.random() * 1.6;
      pos.set([Math.cos(a) * 0.6, 2.2 + Math.random() * 0.3, Math.sin(a) * 0.5], i * 3);
      vel.set([Math.cos(a) * sp * 0.7, 1.8 + Math.random() * 1.4, Math.sin(a) * sp * 0.5], i * 3);
      palette[i % 4].toArray(col, i * 3);
    }
    sparkGeo.attributes.color.needsUpdate = true;
    sparks.visible = true; sparkAge = 0;
  }
  let sparkAge = 9;

  // ---------- state + loop ----------
  let mood = "idle", key = "", hopAt = -9, thinking = false;
  let tiltY = 0, aimX = 0, aimY = 0, hovering = false, hoverBase = 0, spin = -0.45, trunkLift = 0;
  // screen focus: the screens are true-size (tiny), so the camera turns/zooms to one on hover and every few seconds
  let hoverSide = null, forced = null, lastSide = "a", focusAmt = 0, autoT = 0;
  const AUTO_PERIOD = 12, AUTO_HOLD = 4.5; // seconds: overview, then hold on a screen, alternating A / B
  const ndc = new THREE.Vector2(), ray = new THREE.Raycaster();
  const sp = new THREE.Vector3(), sn = new THREE.Vector3(), camGoal = new THREE.Vector3(), lookAt = new THREE.Vector3();
  let visible = !document.hidden, onScreen = true, running = false, raf = 0;
  const clock = new THREE.Clock();
  const frames = []; let lastT = 0;

  function pick() {
    if (!hovering) return null;
    ray.setFromCamera(ndc, camera);
    const hit = ray.intersectObjects(hitList, false)[0];
    return hit ? hit.object.userData.side || null : null;
  }
  host.addEventListener("pointermove", (e) => {
    const r = host.getBoundingClientRect();
    aimX = ((e.clientX - r.left) / r.width) * 2 - 1;
    aimY = ((e.clientY - r.top) / r.height) * 2 - 1;
    ndc.set(aimX, -aimY);
    if (!hovering) { hovering = true; hoverBase = spin - aimX * Math.PI; }
    if (!running) { pose(clock.elapsedTime, 0); draw(); }
  });
  host.addEventListener("pointerleave", () => { hovering = false; hoverSide = null; aimX = aimY = 0; autoT = 0; if (!running) { pose(clock.elapsedTime, 0); draw(); } });

  const nearest = (target) => target + Math.round((spin - target) / (Math.PI * 2)) * Math.PI * 2;
  function pose(t, dt) {
    const still = reduced.matches;
    const k = Math.min(1, dt * 4), kf = still ? 1 : Math.min(1, dt * 2.2);
    tiltY += (aimY - tiltY) * k;
    const prevHover = hoverSide;
    hoverSide = pick() || (hoverSide && focusAmt > 0.5 && hovering && pickHold() ? hoverSide : null);
    if (prevHover && !hoverSide) hoverBase = spin - aimX * Math.PI;
    let side = forced || hoverSide;
    if (!side && !hovering && !still) {
      autoT += dt;
      const ph = autoT % AUTO_PERIOD;
      if (ph > AUTO_PERIOD - AUTO_HOLD) side = Math.floor(autoT / AUTO_PERIOD) % 2 ? "b" : "a";
    }
    if (side) lastSide = side;
    focusAmt += ((side ? 1 : 0) - focusAmt) * kf;
    // yaw: face the focused screen; otherwise slow turn, or follow the pointer while hovering
    if (side) spin += (nearest(side === "a" ? 0 : Math.PI) - spin) * kf;
    else if (still) spin = -0.45;
    else if (hovering) spin += (hoverBase + aimX * Math.PI - spin) * k;
    else spin += dt * 0.3;
    turn.rotation.y = spin;
    turn.rotation.x = still || side ? 0 : tiltY * 0.1;
    trunkLift += ((mood === "celebrate" && !still ? 1 : 0) - trunkLift) * Math.min(1, dt * 3);
    trunk.rotation.z = trunkLift * 0.95 + (still ? 0 : Math.sin(t * 1.3) * 0.06);
    for (const [hinge, s] of ears) hinge.rotation.y = -s * (still ? 0.1 : 0.1 + Math.sin(t * (2 + trunkLift * 6)) * (0.08 + trunkLift * 0.12));
    if (!still) fan.rotation.y += dt * 2.4;
    let y = still ? 0 : Math.sin(t * 1.6) * 0.02 + 0.02;
    let sq = 1;
    const hp = (t - hopAt) / 0.9;
    if (!still && hp >= 0 && hp < 1) {
      y += Math.abs(Math.sin(hp * Math.PI * 2)) * 0.42 * (1 - hp * 0.45);
      sq = 1 + Math.sin(hp * Math.PI * 4) * 0.035;
    }
    rig.position.y = y; rig.scale.set(1 / Math.sqrt(sq), sq, 1 / Math.sqrt(sq));
    const sh = 1 - Math.min(0.6, y * 1.2);
    shadow.scale.setScalar(sh); shadowMat.opacity = sh;
    // camera: modest default framing, eased toward the focused screen
    const f = focusAmt * focusAmt * (3 - 2 * focusAmt);
    if (f > 0.001) {
      rig.updateMatrixWorld(true);
      const scr = sides[lastSide];
      scr.getWorldPosition(sp); scr.getWorldDirection(sn);
      camGoal.copy(sp).addScaledVector(sn, 3.1); camGoal.y += 0.45;
      camera.position.lerpVectors(HOME, camGoal, f);
      lookAt.lerpVectors(HOME_T, sp, f);
    } else { camera.position.copy(HOME); lookAt.copy(HOME_T); }
    camera.lookAt(lookAt);
    const b = thinking && !still ? 0.72 + 0.28 * (0.5 + 0.5 * Math.cos(t * 2.6)) : 1;
    for (const m of screenMats) m.color.setScalar(b);
    if (sparks.visible) {
      sparkAge += dt;
      for (let i = 0; i < N; i++) {
        vel[i * 3 + 1] -= 6.5 * dt;
        for (let j = 0; j < 3; j++) pos[i * 3 + j] += vel[i * 3 + j] * dt;
      }
      sparkGeo.attributes.position.needsUpdate = true;
      sparkMat.opacity = Math.max(0, 1 - sparkAge / 1.3);
      if (sparkAge > 1.3) sparks.visible = false;
    }
  }
  // while zoomed in, keep the focus as long as the pointer is still over the body near the screen
  function pickHold() {
    ray.setFromCamera(ndc, camera);
    return ray.intersectObjects(hitList, false).length > 0;
  }

  function draw() { renderer.render(scene, camera); }

  function frame() {
    raf = requestAnimationFrame(frame);
    try {
      const now = performance.now();
      if (lastT) { frames.push(now - lastT); if (frames.length > 240) frames.shift(); }
      lastT = now;
      const dt = Math.min(clock.getDelta(), 0.05);
      pose(clock.elapsedTime, dt); draw();
    } catch (e) { fail(e); }
  }
  function sync() {
    const want = visible && onScreen && !reduced.matches;
    if (want && !running) { running = true; lastT = 0; clock.getDelta(); raf = requestAnimationFrame(frame); }
    else if (!want && running) { running = false; cancelAnimationFrame(raf); }
    if (!running) { pose(clock.elapsedTime, 0); draw(); } // static pose (reduced motion) or one fresh frame
  }

  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
    if (!running) draw();
  }
  const ro = new ResizeObserver(resize); ro.observe(host);
  const io = new IntersectionObserver((es) => { onScreen = es[es.length - 1].isIntersecting; sync(); });
  io.observe(host);
  const onVis = () => { visible = !document.hidden; sync(); };
  document.addEventListener("visibilitychange", onVis);
  reduced.addEventListener("change", sync);
  canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); fail(new Error("WebGL context lost")); });

  function update(b) {
    b = b || {};
    const m = ["idle", "listening", "thinking", "happy", "encouraging", "celebrate"].includes(b.mood) ? b.mood : "idle";
    const k = [m, b.line1, b.line2, b.wifi].join("\u0001");
    if (k === key) return;
    key = k;
    if (m === "celebrate" && mood !== "celebrate" && !reduced.matches) { hopAt = clock.elapsedTime; burst(); }
    mood = m; thinking = m === "thinking";
    drawFace(screens.a, m);
    drawStatus(screens.b, b);
    if (!running) { pose(clock.elapsedTime, 0); draw(); }
  }

  function dispose() {
    cancelAnimationFrame(raf); running = false;
    ro.disconnect(); io.disconnect();
    document.removeEventListener("visibilitychange", onVis);
    reduced.removeEventListener("change", sync);
    scene.traverse((o) => { if (o.geometry) o.geometry.dispose(); });
    renderer.dispose();
    canvas.remove();
  }

  resize(); sync();
  const stats = () => {
    const calls = renderer.info.render.calls;
    if (!frames.length) return { frames: 0, running, calls };
    const s = [...frames].sort((a, b) => a - b);
    const avg = s.reduce((a, b) => a + b, 0) / s.length;
    return { frames: s.length, avgMs: +avg.toFixed(2), fps: +(1000 / avg).toFixed(1), p95Ms: +s[Math.floor(s.length * 0.95)].toFixed(2), running, calls };
  };
  const redraw = () => { if (!running) { pose(clock.elapsedTime, 0); draw(); } };
  // turn to a given yaw (0 = screen A facing the viewer, PI = screen B), back to the overview; for screenshots and demos
  const look = (yaw) => { forced = null; focusAmt = 0; autoT = 0; spin = yaw; hoverBase = yaw - aimX * Math.PI; redraw(); };
  // hold the camera on a screen ("a" | "b"), or null to release
  const focus = (s) => { forced = s === "a" || s === "b" ? s : null; autoT = 0; redraw(); };
  return { update, dispose, stats, look, focus };
}

let api = null;
function fail(e) {
  console.warn("3D box unavailable, showing the 2D mirror:", e && e.message ? e.message : e);
  try { api && api.dispose(); } catch { /* already gone */ }
  api = null; window.KCBox3D = null;
  if (host) host.hidden = true;
  if (boxEl) boxEl.classList.remove("is-3d");
}

if (host && boxEl && !/[?&]box2d\b/.test(location.search)) {
  if (!hasWebGL2()) fail(new Error("WebGL2 not available"));
  else {
    try {
      host.hidden = false;
      boxEl.classList.add("is-3d");
      api = build();
      window.KCBox3D = {
        update: (b) => { try { api && api.update(b); } catch (e) { fail(e); } },
        stats: () => api && api.stats(),
        look: (y) => api && api.look(y),
        focus: (side) => api && api.focus(side),
      };
      window.KCBox3D.update(window.KCBoxState || {});
    } catch (e) { fail(e); }
  }
}
