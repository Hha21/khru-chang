// Live 3D copy of the Khru Chang box for the teacher dashboard: a toy elephant at real scale (mm) with the
// Jetson visible through a window on its back and a 0.96" 128x64 OLED on each flank (A = face for the mood, B = line1/line2/wifi).
// three.js is vendored (vendor/three, MIT); no network. app.js keeps polling /api/box and calls
// KCBox3D.update(box) from renderBox(). If WebGL is missing or anything throws, this module
// removes itself and the 2D mirror (always kept up to date by app.js) shows instead.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/three/loaders/GLTFLoader.js";
import { RoomEnvironment } from "./vendor/three/RoomEnvironment.js";

const host = document.getElementById("box3d");
const boxEl = host && host.closest(".box");
const reduced = matchMedia("(prefers-reduced-motion: reduce)");

const C = {
  cream: 0xf3e6c8, terracotta: 0xb9573a, ink: 0x27335c, ink2: 0x4a5482, slate: 0x6b7499,
  turmeric: 0xe2a22b, leaf: 0x4f8545, bezel: 0x1b1f36,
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
// The model is the approved Blender v3 build (khru-chang-briefs/renders/v3), exported to models/khru-chang.glb in
// metres: one moulded shell with the ears, trunk and tail unioned in, the Jetson Orin Nano kit inside with >= 2 mm
// clearance, a clear window on the back and a 0.96" OLED in a recessed bezel on each flank. Named meshes:
// "screenA" / "screenB" (OLED active areas, UV 0..1) get the live canvases, "fan" spins.
const MODEL_URL = "models/khru-chang.glb";
const UNITS = 20;                        // scene units per metre (the model is ~17 cm long -> ~3.4 units)
function build(gltf) {
  const canvas = document.createElement("canvas");
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "low-power" });
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.toneMapping = THREE.NeutralToneMapping;
  host.appendChild(canvas);

  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex; scene.environmentIntensity = 0.55;
  pmrem.dispose();
  const camera = new THREE.PerspectiveCamera(26, 1.4, 0.05, 50);
  const HOME = new THREE.Vector3(0, 6.9, 8.4), HOME_T = new THREE.Vector3(0, 1.1, 0);
  camera.position.copy(HOME); camera.lookAt(HOME_T);

  scene.add(new THREE.HemisphereLight(0xfff6e4, 0xb9a78a, 1.1));
  const sun = new THREE.DirectionalLight(0xffffff, 2.0);
  sun.position.set(-3, 5, 4); scene.add(sun);
  const rim = new THREE.DirectionalLight(0xfff0dd, 0.8);
  rim.position.set(3, 3, -4); scene.add(rim);

  const rig = new THREE.Group(); scene.add(rig);   // hop / bob
  const turn = new THREE.Group(); rig.add(turn);   // yaw / tilt
  // glTF is +y up with the trunk toward +x and screen A on -z; turn it so screen A faces the camera at yaw 0
  const model = gltf.scene;
  model.rotation.y = Math.PI; model.scale.setScalar(UNITS);
  turn.add(model);
  model.updateMatrixWorld(true);
  const bb = new THREE.Box3().setFromObject(model), c = bb.getCenter(new THREE.Vector3());
  model.position.set(-c.x, -bb.min.y, -c.z);
  model.updateMatrixWorld(true);

  const byName = {};
  model.traverse((o) => { if (o.isMesh || o.name) byName[o.name] = byName[o.name] || o; });
  const fan = byName.fan;
  if (!byName.screenA || !byName.screenB || !fan) throw new Error("GLB is missing screenA / screenB / fan");
  // clear acrylic window: cheap tinted glass instead of a transmission pass
  if (byName.window) {
    byName.window.material = new THREE.MeshPhongMaterial({
      color: 0xeaf4ff, specular: 0xffffff, shininess: 90, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide,
    });
    byName.window.renderOrder = 10;
  }

  // ---- the two OLEDs: live canvases on the GLB's screen faces; an anchor on each for the camera zoom ----
  const screens = { a: makeScreen(), b: makeScreen() };
  const screenMats = [], sides = {}, hitList = [];
  const proxyMat = new THREE.MeshBasicMaterial({ visible: false });
  [["a", byName.screenA], ["b", byName.screenB]].forEach(([id, mesh]) => {
    screens[id].tex.flipY = false;   // glTF UV convention
    const mat = new THREE.MeshBasicMaterial({ map: screens[id].tex, toneMapped: false, side: THREE.DoubleSide });
    mesh.material = mat; screenMats.push(mat);
    // anchor: at the screen centre, +z along the screen's outward normal (model space)
    const g = mesh.geometry; g.computeBoundingBox();
    const ctr = g.boundingBox.getCenter(new THREE.Vector3());
    const n = new THREE.Vector3().fromBufferAttribute(g.attributes.normal, 0);
    const anchor = new THREE.Object3D(); anchor.position.copy(ctr);
    anchor.quaternion.setFromUnitVectors(new THREE.Vector3(0, 0, 1), n.normalize()).premultiply(mesh.quaternion);
    mesh.parent.add(anchor); anchor.position.applyMatrix4(mesh.matrix);
    // invisible bezel-sized pick target (cheap to raycast, bigger than the 22 x 11 mm active area)
    const proxy = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.038, 0.012), proxyMat);
    proxy.userData.side = id; anchor.add(proxy);
    hitList.push(proxy); sides[id] = anchor;
  });
  // body pick target: the model's bounding box (turn space), not its 29k triangles
  const bsz = bb.getSize(new THREE.Vector3());
  const bodyProxy = new THREE.Mesh(new THREE.BoxGeometry(bsz.x, bsz.y, bsz.z), proxyMat);
  bodyProxy.position.y = bsz.y / 2; turn.add(bodyProxy);
  hitList.push(bodyProxy);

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
  let tiltY = 0, aimX = 0, aimY = 0, hovering = false, hoverBase = 0, spin = -0.45;
  // screen focus: the screens are true-size (tiny), so the camera turns/zooms to one on hover and every few seconds
  let hoverSide = null, forced = null, lastSide = "a", focusAmt = 0, autoT = 0;
  const AUTO_PERIOD = 12, AUTO_HOLD = 4.5; // seconds: overview, then hold on a screen, alternating A / B
  const ndc = new THREE.Vector2(), ray = new THREE.Raycaster();
  const sp = new THREE.Vector3(), sn = new THREE.Vector3(), camGoal = new THREE.Vector3(), lookAt = new THREE.Vector3();
  let camOverride = null; // [[x,y,z],[tx,ty,tz]] from KCBox3D.view(), for QC shots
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
    // ears, trunk and tail are moulded into the shell: celebrate is the hop + sparks, no deforming
    if (!still) fan.rotation.y += dt * 6;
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
    if (camOverride) { camera.position.fromArray(camOverride[0]); lookAt.fromArray(camOverride[1]); }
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
    envTex.dispose(); renderer.dispose();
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
  // put the camera somewhere fixed (QC close-ups), or null to release
  const view = (p, t) => { camOverride = p ? [p, t || [0, 1.1, 0]] : null; redraw(); };
  return { update, dispose, stats, look, focus, view };
}

let api = null;
function fail(e) {
  console.warn("3D box unavailable, showing the 2D mirror:", e && e.message ? e.message : e);
  try { api && api.dispose(); } catch { /* already gone */ }
  api = null; window.KCBox3D = null;
  if (host) host.hidden = true;
  if (boxEl) boxEl.classList.remove("is-3d");
}

// The 2D mirror stays up until the GLB has loaded and the scene is built; any failure leaves it in place.
if (host && boxEl && !/[?&]box2d\b/.test(location.search)) {
  if (!hasWebGL2()) fail(new Error("WebGL2 not available"));
  else {
    new GLTFLoader().loadAsync(MODEL_URL).then((gltf) => {
      host.hidden = false;
      boxEl.classList.add("is-3d");
      api = build(gltf);
      window.KCBox3D = {
        update: (b) => { try { api && api.update(b); } catch (e) { fail(e); } },
        stats: () => api && api.stats(),
        look: (y) => api && api.look(y),
        focus: (side) => api && api.focus(side),
        view: (p, t) => api && api.view(p, t),
      };
      window.KCBox3D.update(window.KCBoxState || {});
    }).catch(fail);
  }
}
