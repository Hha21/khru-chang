// Khru Chang pop-up-book celebration (full marks / practice mastered).
// Pure CSS 3D (perspective + preserve-3d + rotateX hinges); this file only builds the card,
// runs the parallax and dismisses it. No libraries, no external URLs, no audio.
//   KCPopup.show({ title, sub, cta, onClose })
//   KCPopup.askMotion()  -> call from an existing user tap (iOS asks permission for tilt)
(function (root) {
  "use strict";
  var reduce = root.matchMedia && root.matchMedia("(prefers-reduced-motion: reduce)");
  var open = null;
  var motionOK = typeof DeviceOrientationEvent === "undefined" ? false
    : typeof DeviceOrientationEvent.requestPermission !== "function"; // Android/desktop: no prompt
  var asked = false;

  // iOS 13+: permission only from inside a tap handler. Never on load; asked once per page.
  function askMotion() {
    if (asked || motionOK || typeof DeviceOrientationEvent === "undefined") return;
    if (typeof DeviceOrientationEvent.requestPermission !== "function") return;
    asked = true;
    try {
      DeviceOrientationEvent.requestPermission().then(function (r) { motionOK = r === "granted"; }, function () {});
    } catch (e) { /* not from a gesture: stay on touch parallax */ }
  }

  // A filter-free copy of the D11 celebrate elephant: same drawing, without the feTurbulence
  // wobble (a filter on a moving layer is what makes cheap phones stutter) or the twinkle.
  function flatElephant() {
    if (document.getElementById("ele-celebrate-pop")) return;
    var src = document.getElementById("ele-celebrate");
    if (!src) return;
    var copy = src.cloneNode(true);
    copy.id = "ele-celebrate-pop";
    Array.prototype.forEach.call(copy.querySelectorAll("[filter]"), function (n) { n.removeAttribute("filter"); });
    Array.prototype.forEach.call(copy.querySelectorAll(".twinkle"), function (n) { n.remove(); });
    src.parentNode.appendChild(copy);
  }

  var star = function (fill) {
    return '<svg viewBox="0 0 24 24" width="100%" height="100%" aria-hidden="true"><use href="#star" fill="' + fill + '"/></svg>';
  };
  // [left %, bottom px above the spine, size px, depth px, colour, delay ms]
  var TABS = [
    [8, 150, 34, -40, "var(--turmeric)", 330],
    [76, 170, 40, -30, "var(--terracotta)", 380],
    [20, 98, 26, 30, "var(--turmeric)", 430],
    [70, 104, 30, 40, "var(--leaf)", 470],
  ];

  function markup(o) {
    var tabs = TABS.map(function (t) {
      return '<div class="pu-fold pu-tab" style="left:' + t[0] + '%;--h:' + t[1] + 'px;--s:' + t[2] + 'px;--z:' + t[3] + 'px;--d:' + t[5] + 'ms">' +
        '<i class="pu-stem"></i><span class="pu-star">' + star(t[4]) + "</span></div>";
    }).join("");
    return '<div class="pu-stage"><div class="pu-par"><div class="pu-book">' +
      '<div class="pu-floor"></div>' +
      '<div class="pu-fold pu-back" style="--z:-70px;--d:0ms"><svg viewBox="0 0 300 220" preserveAspectRatio="none" aria-hidden="true">' +
        '<path d="M6 214V18c0-6 4-10 10-10h268c6 0 10 4 10 10v196z" fill="var(--paper-2)" stroke="var(--ink)" stroke-width="3" stroke-linejoin="round"/>' +
        '<circle cx="226" cy="64" r="30" fill="var(--turmeric)" stroke="var(--ink)" stroke-width="3"/>' +
        '<path d="M36 78c4-14 22-16 28-6 6-10 24-8 26 4 10 0 14 12 4 14H40c-10 0-12-10-4-12z" fill="#fff" stroke="var(--ink)" stroke-width="2.6" stroke-linejoin="round"/>' +
      "</svg></div>" +
      '<div class="pu-fold pu-hills" style="--z:-20px;--d:120ms"><svg viewBox="0 0 300 110" preserveAspectRatio="none" aria-hidden="true">' +
        '<path d="M4 108V64c26-30 58-40 92-20 22-26 60-34 92-8 30-20 72-16 108 16v56z" fill="var(--leaf)" stroke="var(--ink)" stroke-width="3" stroke-linejoin="round"/>' +
        '<path d="M4 108V84c40-20 80-22 120-8 40-16 100-18 172 6v26z" fill="var(--leaf-soft)" stroke="var(--ink)" stroke-width="2.6" stroke-linejoin="round"/>' +
        '<path d="M150 108c6-18 30-26 56-20 20-6 40 0 52 20z" fill="var(--terracotta-soft)" stroke="var(--ink)" stroke-width="2.4" stroke-linejoin="round"/>' +
      "</svg></div>" +
      '<div class="pu-fold pu-ele" style="--z:20px;--d:230ms"><svg viewBox="0 0 120 112" aria-hidden="true"><use href="#ele-celebrate-pop"/></svg></div>' +
      tabs +
      "</div></div></div>" +
      '<div class="pu-words"><h2>' + o.title + "</h2>" + (o.sub ? "<p>" + o.sub + "</p>" : "") +
      '<button class="bigbtn go pu-go" type="button">' + o.cta + "</button></div>";
  }

  function show(o) {
    if (open) close(true);
    flatElephant();
    var el = document.createElement("div");
    el.className = "popup pu-anim";
    el.setAttribute("role", "dialog");
    el.setAttribute("aria-modal", "true");
    el.setAttribute("aria-label", o.label || o.title);
    el.innerHTML = markup(o);
    document.body.appendChild(el);
    var st = open = { el: el, onClose: o.onClose, x: 0, y: 0, tx: 0, ty: 0, raf: 0, got: false, prev: document.activeElement };

    // will-change only while the layers unfold; the last tab ends ~1.4 s in.
    var last = el.querySelectorAll(".pu-fold");
    last = last[last.length - 1];
    var done = function () { el.classList.remove("pu-anim"); };
    last.addEventListener("animationend", done, { once: true });
    st.safety = setTimeout(done, 2000);

    el.addEventListener("click", function () { close(); });
    st.key = function (e) { if (e.key === "Escape" || e.key === "Enter") { e.preventDefault(); close(); } };
    document.addEventListener("keydown", st.key);
    var btn = el.querySelector(".pu-go");
    try { btn.focus({ preventScroll: true }); } catch (e) { btn.focus(); }

    if (!(reduce && reduce.matches)) startParallax(st);
  }

  // Tilt (deviceorientation) where it fires, else finger/mouse position, else nothing.
  function startParallax(st) {
    var par = st.el.querySelector(".pu-par");
    st.orient = function (e) {
      if (e.beta == null || e.gamma == null) return;
      st.got = true;
      st.tx = Math.max(-1, Math.min(1, e.gamma / 25));
      st.ty = Math.max(-1, Math.min(1, (e.beta - 45) / 25));
      kick();
    };
    st.move = function (e) {
      if (st.got) return; // a real tilt wins
      var p = e.touches ? e.touches[0] : e;
      if (!p) return;
      st.tx = (p.clientX / innerWidth) * 2 - 1;
      st.ty = (p.clientY / innerHeight) * 2 - 1;
      kick();
    };
    if (motionOK) addEventListener("deviceorientation", st.orient);
    addEventListener("pointermove", st.move, { passive: true });
    addEventListener("touchmove", st.move, { passive: true });
    function kick() { if (!st.raf) st.raf = requestAnimationFrame(step); }
    function step() {
      st.raf = 0;
      st.x += (st.tx - st.x) * 0.12;
      st.y += (st.ty - st.y) * 0.12;
      par.style.transform = "rotateY(" + (st.x * 7).toFixed(2) + "deg) rotateX(" + (-st.y * 5).toFixed(2) + "deg)";
      if (Math.abs(st.tx - st.x) > 0.002 || Math.abs(st.ty - st.y) > 0.002) kick();
    }
  }

  function close(now) {
    var st = open;
    if (!st) return;
    open = null;
    removeEventListener("deviceorientation", st.orient);
    removeEventListener("pointermove", st.move);
    removeEventListener("touchmove", st.move);
    document.removeEventListener("keydown", st.key);
    cancelAnimationFrame(st.raf);
    clearTimeout(st.safety);
    var gone = function () { st.el.remove(); };
    if (now || (reduce && reduce.matches)) gone();
    else { st.el.classList.add("pu-out"); setTimeout(gone, 220); }
    if (st.prev && st.prev.focus && document.contains(st.prev)) { try { st.prev.focus({ preventScroll: true }); } catch (e) { /* fine */ } }
    if (st.onClose) st.onClose();
  }

  root.KCPopup = { show: show, close: close, askMotion: askMotion };
})(window);
