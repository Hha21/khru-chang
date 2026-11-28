// Live 3D copy of the Khru Chang box for the teacher dashboard: a toy elephant with the Jetson inside
// and a 128x64 OLED on each flank (A = face for the mood, B = line1/line2/wifi).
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

// ---------- scene ----------
function build() {
  const canvas = document.createElement("canvas");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1.4, 0.1, 50);
  camera.position.set(0, 2.6, 10.2);
  camera.lookAt(0, 1.32, 0);

  scene.add(new THREE.HemisphereLight(0xfff6e4, 0xb9a78a, 1.6));
  const sun = new THREE.DirectionalLight(0xffffff, 2.2);
  sun.position.set(-3, 5, 4); scene.add(sun);

  // three-step picture-book shading
  const grad = new THREE.DataTexture(new Uint8Array([150, 205, 255]), 3, 1, THREE.RedFormat);
  grad.minFilter = grad.magFilter = THREE.NearestFilter; grad.needsUpdate = true;
  const toon = (color) => new THREE.MeshToonMaterial({ color, gradientMap: grad });

  // ink outline: inverted hull pushed out along normals (smooth geometry) + crease edges (hard geometry)
  const hullMat = new THREE.MeshBasicMaterial({ color: C.ink, side: THREE.BackSide });
  hullMat.onBeforeCompile = (sh) => {
    sh.vertexShader = sh.vertexShader.replace("#include <begin_vertex>", "vec3 transformed = position + normal * 0.035;");
  };
  const edgeMat = new THREE.LineBasicMaterial({ color: C.ink });
  const add = (parent, geom, mat, { hull = false, edges = false } = {}) => {
    const m = new THREE.Mesh(geom, mat); parent.add(m);
    if (hull) m.add(new THREE.Mesh(geom, hullMat));
    if (edges) m.add(new THREE.LineSegments(new THREE.EdgesGeometry(geom, 25), edgeMat));
    return m;
  };

  const rig = new THREE.Group(); scene.add(rig);   // hop / bob
  const turn = new THREE.Group(); rig.add(turn);   // yaw / tilt
  const ele = new THREE.Group(); ele.position.x = -0.65; turn.add(ele); // the elephant faces +x; centre it

  // The Jetson sits fully inside a toy elephant: chunky body, flat flanks carrying the two OLEDs.
  const skin = toon(C.ele), skinDark = toon(C.eleDark);
  add(ele, new RoundedBoxGeometry(2.7, 1.6, 1.7, 5, 0.42), skin, { hull: true }).position.y = 1.32;
  // stubby legs with cream toe pads
  for (const [x, z] of [[-0.85, -0.5], [0.85, -0.5], [-0.85, 0.5], [0.85, 0.5]]) {
    add(ele, new THREE.CylinderGeometry(0.33, 0.36, 0.78, 20), skin, { hull: true }).position.set(x, 0.39, z);
    add(ele, new THREE.CylinderGeometry(0.37, 0.37, 0.07, 20), toon(C.cream)).position.set(x, 0.035, z);
    for (const dz of [-0.14, 0, 0.14]) {
      const toe = add(ele, new THREE.SphereGeometry(0.075, 10, 8), toon(C.cream));
      toe.position.set(x + 0.33, 0.12, z + dz); toe.scale.set(0.6, 1, 1);
    }
  }
  // vent slots along the back
  for (let i = 0; i < 7; i++)
    add(ele, new RoundedBoxGeometry(0.11, 0.05, 0.9, 1, 0.025), toon(C.ink)).position.set(-0.95 + i * 0.26, 2.12, 0);
  // tail with a turmeric tuft
  const tailCurve = new THREE.CatmullRomCurve3([[-1.33, 1.6, 0], [-1.55, 1.45, 0], [-1.6, 1.15, 0], [-1.52, 0.98, 0]].map((p) => new THREE.Vector3(...p)));
  add(ele, new THREE.TubeGeometry(tailCurve, 16, 0.05, 8), skinDark);
  add(ele, new THREE.SphereGeometry(0.11, 12, 10), toon(C.turmeric), { hull: true }).position.set(-1.5, 0.92, 0);

  // head
  const head = new THREE.Group(); head.position.set(1.5, 1.88, 0); ele.add(head);
  add(head, new THREE.SphereGeometry(0.82, 32, 24), skin, { hull: true }).scale.set(1, 0.95, 1);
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
    const hinge = new THREE.Group(); hinge.position.set(-0.1, 0.12, 0.62 * s); head.add(hinge);
    const ear = add(hinge, new THREE.SphereGeometry(0.72, 24, 16), skin, { hull: true });
    ear.scale.set(0.62, 1, 0.13); ear.position.set(-0.12, -0.12, 0.2 * s); ear.rotation.y = -0.5 * s;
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
  add(trunk, trunkGeo, skin, { hull: true });
  // turmeric cap with a little terracotta band, toy-like
  add(head, new THREE.CylinderGeometry(0.2, 0.26, 0.18, 20), toon(C.turmeric), { hull: true }).position.set(-0.1, 0.82, 0);
  add(head, new THREE.CylinderGeometry(0.265, 0.265, 0.06, 20), toon(C.terracotta)).position.set(-0.1, 0.76, 0);

  // the two OLEDs on the flanks, set in saddle-blanket panels (A = face on +z, B = status on -z)
  const screens = { a: makeScreen(), b: makeScreen() };
  const screenMats = [];
  [[1, screens.a], [-1, screens.b]].forEach(([s, scr]) => {
    const side = new THREE.Group(); side.position.set(-0.1, 1.3, 0.85 * s); side.rotation.y = s > 0 ? 0 : Math.PI; ele.add(side);
    add(side, new RoundedBoxGeometry(1.72, 1.06, 0.07, 2, 0.03), toon(C.terracotta), { hull: true }).position.z = 0.02;
    add(side, new RoundedBoxGeometry(1.6, 0.94, 0.04, 2, 0.02), toon(C.cream)).position.z = 0.06;
    // blanket tassels
    for (const x of [-0.7, -0.35, 0, 0.35, 0.7])
      add(side, new THREE.SphereGeometry(0.06, 10, 8), toon(C.turmeric)).position.set(x, -0.58, 0.05);
    add(side, new RoundedBoxGeometry(1.38, 0.74, 0.05, 2, 0.025), toon(C.bezel)).position.z = 0.09;
    const mat = new THREE.MeshBasicMaterial({ map: scr.tex, toneMapped: false });
    screenMats.push(mat);
    const plane = new THREE.Mesh(new THREE.PlaneGeometry(1.26, 0.63), mat);
    plane.position.z = 0.118; side.add(plane);
  });

  // soft contact shadow
  const sc = document.createElement("canvas"); sc.width = sc.height = 128;
  const sg = sc.getContext("2d"), rg = sg.createRadialGradient(64, 64, 0, 64, 64, 64);
  rg.addColorStop(0, "rgba(39,51,92,.55)"); rg.addColorStop(0.55, "rgba(39,51,92,.22)"); rg.addColorStop(1, "rgba(39,51,92,0)");
  sg.fillStyle = rg; sg.fillRect(0, 0, 128, 128);
  const shadowMat = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false });
  const shadow = new THREE.Mesh(new THREE.PlaneGeometry(4.4, 3.4), shadowMat);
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
  const sparks = new THREE.Points(sparkGeo, sparkMat); sparks.visible = false; scene.add(sparks);
  const palette = [C.turmeric, C.terracotta, 0xf6dfa6, C.leaf].map((c) => new THREE.Color(c));
  function burst() {
    for (let i = 0; i < N; i++) {
      const a = Math.random() * Math.PI * 2, sp = 1.4 + Math.random() * 1.6;
      pos.set([Math.cos(a) * 0.6, 2.3 + Math.random() * 0.3, Math.sin(a) * 0.5], i * 3);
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
  let visible = !document.hidden, onScreen = true, running = false, raf = 0;
  const clock = new THREE.Clock();
  const frames = []; let lastT = 0;

  host.addEventListener("pointermove", (e) => {
    const r = host.getBoundingClientRect();
    aimX = ((e.clientX - r.left) / r.width) * 2 - 1;
    aimY = ((e.clientY - r.top) / r.height) * 2 - 1;
    if (!hovering) { hovering = true; hoverBase = spin - aimX * Math.PI; }
  });
  host.addEventListener("pointerleave", () => { hovering = false; aimX = aimY = 0; });

  function pose(t, dt) {
    const still = reduced.matches;
    const k = Math.min(1, dt * 4);
    tiltY += (aimY - tiltY) * k;
    // slow turn so both flank screens come round; the pointer takes over the turn while hovering
    if (still) spin = -0.45;
    else if (hovering) spin += (hoverBase + aimX * Math.PI - spin) * k;
    else spin += dt * 0.3;
    turn.rotation.y = spin;
    turn.rotation.x = still ? 0 : tiltY * 0.1;
    trunkLift += ((mood === "celebrate" && !still ? 1 : 0) - trunkLift) * Math.min(1, dt * 3);
    trunk.rotation.z = trunkLift * 0.95 + (still ? 0 : Math.sin(t * 1.3) * 0.06);
    for (const [hinge, s] of ears) hinge.rotation.y = -s * (still ? 0.1 : 0.1 + Math.sin(t * (2 + trunkLift * 6)) * (0.08 + trunkLift * 0.12));
    let y = still ? 0 : Math.sin(t * 1.6) * 0.025 + 0.025;
    let sq = 1;
    const hp = (t - hopAt) / 0.9;
    if (!still && hp >= 0 && hp < 1) {
      y += Math.abs(Math.sin(hp * Math.PI * 2)) * 0.42 * (1 - hp * 0.45);
      sq = 1 + Math.sin(hp * Math.PI * 4) * 0.035;
    }
    rig.position.y = y; rig.scale.set(1 / Math.sqrt(sq), sq, 1 / Math.sqrt(sq));
    const sh = 1 - Math.min(0.6, y * 1.2);
    shadow.scale.setScalar(sh); shadowMat.opacity = sh;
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
    if (!frames.length) return { frames: 0, running };
    const s = [...frames].sort((a, b) => a - b);
    const avg = s.reduce((a, b) => a + b, 0) / s.length;
    return { frames: s.length, avgMs: +avg.toFixed(2), fps: +(1000 / avg).toFixed(1), p95Ms: +s[Math.floor(s.length * 0.95)].toFixed(2), running };
  };
  // turn to a given yaw (0 = screen A facing the viewer, PI = screen B); for screenshots and demos
  const look = (yaw) => { spin = yaw; if (!running) { pose(clock.elapsedTime, 0); draw(); } };
  return { update, dispose, stats, look };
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
      };
      window.KCBox3D.update(window.KCBoxState || {});
    } catch (e) { fail(e); }
  }
}
