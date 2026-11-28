// Khru Chang avatars: small hand-drawn animals in the "Picture book" style (ink outline, flat fill).
// Standalone, no dependencies; the kids' app can copy this file as-is.
//   KCAvatars.svg(emojiOrKey, size = 36, name = "")  -> SVG markup string
//   KCAvatars.key(emojiOrKey)                         -> "elephant" | ... | null
// Unknown avatars fall back to the first Thai consonant of `name` (or its first letter) in a coloured circle.
(function (root) {
  "use strict";
  var INK = "#27335C";
  var S = ' stroke="' + INK + '" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"';
  var eyes = function (x1, x2, y, r) {
    r = r || 1.5;
    return '<circle cx="' + x1 + '" cy="' + y + '" r="' + r + '" fill="' + INK + '"/><circle cx="' + x2 + '" cy="' + y + '" r="' + r + '" fill="' + INK + '"/>';
  };
  var smile = function (x, y, w) { return '<path d="M' + (x - w) + " " + y + "q" + w + " " + w * 0.8 + " " + 2 * w + ' 0" fill="none"' + S + "/>"; };

  // Each animal: [background tint, drawing in a 40x40 box]
  var A = {
    elephant: ["#DCE3EF",
      '<ellipse cx="10.5" cy="19" rx="6.5" ry="8" fill="#AEB8CC"' + S + '/><ellipse cx="11" cy="19.5" rx="3.6" ry="5" fill="#E9B9A1"/>' +
      '<ellipse cx="29.5" cy="19" rx="6.5" ry="8" fill="#AEB8CC"' + S + '/><ellipse cx="29" cy="19.5" rx="3.6" ry="5" fill="#E9B9A1"/>' +
      '<path d="M20 9c-5.5 0-9 3.8-9 9 0 4 2.4 6.6 5.6 7.6.4 3.6 1.4 7 4.2 7.6 2 .4 3.4-1.4 2.4-2.8-.8-1-2-.4-2.2.2-.8-1.6-1-3.4-.8-5 3.4-1 6.8-3.6 6.8-7.6 0-5.2-3.5-9-9-9z" fill="#AEB8CC"' + S + "/>" +
      eyes(16.5, 23.5, 17)],
    tiger: ["#F6DFA6",
      '<circle cx="11.5" cy="12" r="3.6" fill="#E2A22B"' + S + '/><circle cx="28.5" cy="12" r="3.6" fill="#E2A22B"' + S + "/>" +
      '<circle cx="20" cy="21" r="11" fill="#E2A22B"' + S + "/>" +
      '<path d="M20 10.5v4M16.5 11.2l1 3M23.5 11.2l-1 3M9.5 20h3.5M9.8 24h3M30.5 20H27M30.2 24h-3" fill="none"' + S + "/>" +
      '<ellipse cx="20" cy="25.5" rx="5.5" ry="4" fill="#FFF8EA"' + S + '/><path d="M18.4 23.4h3.2l-1.6 1.8z" fill="' + INK + '"/>' +
      eyes(16, 24, 19)],
    rabbit: ["#F2D2C2",
      '<ellipse cx="15.5" cy="10.5" rx="3.4" ry="8" fill="#FBF6EA"' + S + '/><ellipse cx="15.5" cy="11" rx="1.4" ry="5" fill="#E9B9A1"/>' +
      '<ellipse cx="24.5" cy="10.5" rx="3.4" ry="8" fill="#FBF6EA"' + S + '/><ellipse cx="24.5" cy="11" rx="1.4" ry="5" fill="#E9B9A1"/>' +
      '<circle cx="20" cy="25" r="9.5" fill="#FBF6EA"' + S + "/>" + eyes(16.5, 23.5, 23.5) +
      '<path d="M18.8 27h2.4l-1.2 1.3z" fill="#B9573A"/><circle cx="14" cy="28" r="1.6" fill="#F2D2C2"/><circle cx="26" cy="28" r="1.6" fill="#F2D2C2"/>'],
    turtle: ["#D7E6C6", // domed shell with a hex pattern (QC: the old pointed shell read as a tent)
      '<circle cx="33" cy="25" r="4" fill="#9CC28A"' + S + "/>" +
      '<ellipse cx="11.5" cy="30.5" rx="3" ry="2.4" fill="#9CC28A"' + S + '/><ellipse cx="27.5" cy="30.5" rx="3" ry="2.4" fill="#9CC28A"' + S + "/>" +
      '<path d="M5.5 29C5.5 19.5 12 13 20 13s14.5 6.5 14.5 16z" fill="#5E9A52"' + S + "/>" +
      '<path d="M16.5 21.5l1.8-3.2h3.4l1.8 3.2-1.8 3.2h-3.4zM18.3 18.3l-1.6-4.4M21.7 18.3l1.6-4.4M16.5 21.5H8.4M23.5 21.5h8.1M18.3 24.7L17 29M21.7 24.7L23 29" fill="none" stroke="#2F5A28" stroke-width="1.3" stroke-linejoin="round" stroke-linecap="round"/>' +
      '<path d="M5.5 29h29" fill="none"' + S + "/>" +
      '<circle cx="34.3" cy="24" r="1" fill="' + INK + '"/>'],
    butterfly: ["#F6DFA6",
      '<path d="M19 19C15 9 6 7 6 14c0 4 5 6 13 5zM21 19c4-10 13-12 13-5 0 4-5 6-13 5z" fill="#B9573A"' + S + "/>" +
      '<path d="M19 21c-7 0-11 3-10 7 1 3 7 3 10-7zM21 21c7 0 11 3 10 7-1 3-7 3-10-7z" fill="#E2A22B"' + S + "/>" +
      '<circle cx="11" cy="14" r="1.8" fill="#FFF8EA"/><circle cx="29" cy="14" r="1.8" fill="#FFF8EA"/>' +
      '<path d="M20 13v16M20 13l-3-5M20 13l3-5" fill="none"' + S + "/>"],
    fish: ["#D6E6EE",
      '<path d="M30 20l7-6v12z" fill="#E2A22B"' + S + "/>" +
      '<path d="M5 20c4-7 11-10 17-8.5 4 1 7 4.5 8 8.5-1 4-4 7.5-8 8.5C16 30 9 27 5 20z" fill="#E2A22B"' + S + "/>" +
      '<path d="M18 12.5c-2 4-2 11 0 15M22 13c-1.5 4-1.5 10 0 14" fill="none" stroke="#B9573A" stroke-width="1.4"/>' +
      '<circle cx="11" cy="18.5" r="1.6" fill="' + INK + '"/>'],
    chick: ["#D7E6C6",
      '<path d="M18 8c1-3 4-3 4 0M20 8c1.5-2.5 4-1.5 3.5 1" fill="none"' + S + "/>" +
      '<circle cx="20" cy="21" r="11.5" fill="#F3C84B"' + S + "/>" + eyes(16, 24, 19) +
      '<path d="M17.5 23h5l-2.5 3z" fill="#B9573A"' + S + '/><path d="M8.6 22c-2 1-2 4 0 5M31.4 22c2 1 2 4 0 5" fill="none"' + S + "/>"],
    dog: ["#F6DFA6",
      '<circle cx="20" cy="21" r="10.5" fill="#E8C690"' + S + "/>" +
      '<path d="M11 13c-4 0-6 5-4 11 1 2 3 2 4 0z" fill="#9A6A3E"' + S + '/><path d="M29 13c4 0 6 5 4 11-1 2-3 2-4 0z" fill="#9A6A3E"' + S + "/>" +
      '<ellipse cx="20" cy="25.5" rx="5" ry="3.8" fill="#FFF8EA"' + S + '/><ellipse cx="20" cy="23.8" rx="2" ry="1.4" fill="' + INK + '"/>' +
      eyes(16, 24, 19) + '<path d="M20 25.4v1.8" fill="none"' + S + "/>"],
    frog: ["#F6DFA6",
      '<circle cx="13" cy="13" r="5" fill="#7DB065"' + S + '/><circle cx="27" cy="13" r="5" fill="#7DB065"' + S + "/>" +
      '<ellipse cx="20" cy="24" rx="13" ry="9" fill="#7DB065"' + S + "/>" +
      '<circle cx="13" cy="13" r="2.4" fill="#FFF8EA"/><circle cx="27" cy="13" r="2.4" fill="#FFF8EA"/>' + eyes(13, 27, 13.3, 1.3) +
      '<path d="M12 25q8 6 16 0" fill="none"' + S + '/><circle cx="11" cy="22" r="1.4" fill="#E9B9A1"/><circle cx="29" cy="22" r="1.4" fill="#E9B9A1"/>'],
    lion: ["#F6DFA6",
      '<path d="M20 4.5l3.4 3 4.4-.8 1.6 4.2 4.2 1.6-.8 4.4 3 3.1-3 3.4.8 4.4-4.2 1.6-1.6 4.2-4.4-.8-3.4 3-3.4-3-4.4.8-1.6-4.2-4.2-1.6.8-4.4-3-3.4 3-3.1-.8-4.4 4.2-1.6 1.6-4.2 4.4.8z" fill="#C97A33"' + S + "/>" +
      '<circle cx="20" cy="20.5" r="9" fill="#EDC36F"' + S + "/>" + eyes(16.5, 23.5, 18.5) +
      '<path d="M18.4 22h3.2L20 23.8z" fill="' + INK + '"/>' + smile(18, 25, 2)],
    panda: ["#D7E6C6",
      '<circle cx="11.5" cy="12" r="4.3" fill="' + INK + '"/><circle cx="28.5" cy="12" r="4.3" fill="' + INK + '"/>' +
      '<circle cx="20" cy="21.5" r="11" fill="#FFFDF7"' + S + "/>" +
      '<ellipse cx="15.5" cy="20" rx="3" ry="3.8" transform="rotate(25 15.5 20)" fill="' + INK + '"/><ellipse cx="24.5" cy="20" rx="3" ry="3.8" transform="rotate(-25 24.5 20)" fill="' + INK + '"/>' +
      '<circle cx="16" cy="19.5" r="1" fill="#fff"/><circle cx="24" cy="19.5" r="1" fill="#fff"/>' +
      '<ellipse cx="20" cy="25" rx="1.8" ry="1.2" fill="' + INK + '"/>' + smile(18.2, 27, 1.8)],
    ladybird: ["#D7E6C6",
      '<path d="M12 13a8 6 0 0 1 16 0z" fill="' + INK + '"/>' +
      '<circle cx="20" cy="22.5" r="11" fill="#C9503A"' + S + '/><path d="M20 11.5v22" fill="none"' + S + "/>" +
      '<circle cx="14.5" cy="18.5" r="2" fill="' + INK + '"/><circle cx="25.5" cy="18.5" r="2" fill="' + INK + '"/><circle cx="14" cy="26" r="2.2" fill="' + INK + '"/><circle cx="26" cy="26" r="2.2" fill="' + INK + '"/>' +
      '<path d="M16 8.5l-2-3M24 8.5l2-3" fill="none"' + S + "/>"],
    dolphin: ["#D6E6EE",
      '<path d="M5 25c3-9 13-14 22-11l2-5 2 6c3 2 4 5 4 8-3-2-6-2-8-1 2 2 2 5 0 7-1-3-3-4-6-4-6 0-11 1-16 0z" fill="#7F9BC2"' + S + "/>" +
      '<path d="M8 25c5 1 11 0 15-1" fill="none" stroke="#DCE6F2" stroke-width="1.6" stroke-linecap="round"/>' +
      '<circle cx="11" cy="20.5" r="1.3" fill="' + INK + '"/><path d="M5 25l-2 .5" fill="none"' + S + "/>"],
    owl: ["#F2D2C2",
      '<path d="M10 10l3 4M30 10l-3 4" fill="none"' + S + "/>" +
      '<path d="M20 8c-7 0-11 5-11 12 0 8 5 13 11 13s11-5 11-13c0-7-4-12-11-12z" fill="#A9774B"' + S + "/>" +
      '<ellipse cx="20" cy="26" rx="6" ry="5.5" fill="#E8C690"/>' +
      '<circle cx="15.5" cy="17" r="4" fill="#FFF8EA"' + S + '/><circle cx="24.5" cy="17" r="4" fill="#FFF8EA"' + S + "/>" + eyes(15.5, 24.5, 17, 1.8) +
      '<path d="M18.6 20.5h2.8L20 23z" fill="#E2A22B"' + S + "/>"],
    bear: ["#F6DFA6",
      '<circle cx="11.5" cy="12" r="4.3" fill="#8E5E36"' + S + '/><circle cx="28.5" cy="12" r="4.3" fill="#8E5E36"' + S + "/>" +
      '<circle cx="11.5" cy="12" r="1.8" fill="#E8C690"/><circle cx="28.5" cy="12" r="1.8" fill="#E8C690"/>' +
      '<circle cx="20" cy="21.5" r="11" fill="#8E5E36"' + S + "/>" +
      '<ellipse cx="20" cy="25.5" rx="5" ry="4" fill="#E8C690"' + S + '/><ellipse cx="20" cy="24" rx="1.9" ry="1.3" fill="' + INK + '"/>' +
      eyes(16, 24, 19.5)],
    koala: ["#D7E6C6",
      '<circle cx="9.5" cy="15" r="6" fill="#A7ADB9"' + S + '/><circle cx="30.5" cy="15" r="6" fill="#A7ADB9"' + S + "/>" +
      '<circle cx="9.8" cy="15.5" r="3" fill="#F1E5CB"/><circle cx="30.2" cy="15.5" r="3" fill="#F1E5CB"/>' +
      '<circle cx="20" cy="22" r="10" fill="#A7ADB9"' + S + "/>" + eyes(15.5, 24.5, 20.5) +
      '<ellipse cx="20" cy="24.5" rx="2.6" ry="3.4" fill="' + INK + '"/>'],
    penguin: ["#D6E6EE",
      '<ellipse cx="20" cy="21" rx="10" ry="13" fill="#3A4570"' + S + "/>" +
      '<path d="M20 11c-4 0-6 3-6 7 0 7 2 13 6 13s6-6 6-13c0-4-2-7-6-7z" fill="#FFFDF7"/>' +
      eyes(17.5, 22.5, 16.5) + '<path d="M18 19h4l-2 2.5z" fill="#E2A22B"' + S + "/>" +
      '<path d="M15 34h4M21 34h4" fill="none" stroke="#E2A22B" stroke-width="2.2" stroke-linecap="round"/>'],
    fox: ["#D7E6C6",
      '<path d="M9 6l6 8M31 6l-6 8" fill="none"' + S + "/>" +
      '<path d="M9 6l1.5 10L7 19l13 14 13-14-3.5-3L31 6l-7 6h-8z" fill="#D9743A"' + S + "/>" +
      '<path d="M8 19.5c4 0 8 2 12 8 4-6 8-8 12-8L20 33z" fill="#FFF8EA"' + S + "/>" +
      eyes(15.5, 24.5, 18.5) + '<ellipse cx="20" cy="30.5" rx="1.8" ry="1.3" fill="' + INK + '"/>'],
    whale: ["#D6E6EE",
      '<path d="M20 10c-1-3-4-4-5-3M20 10c1-3 4-4 5-3M20 13v-3" fill="none"' + S + "/>" +
      '<path d="M4 23c0-6 6-9 14-9 9 0 14 4 15 9l4-4v10l-4-2c-2 4-7 6-14 6-9 0-15-4-15-10z" fill="#5B79A8"' + S + "/>" +
      '<path d="M6 27c4 3 10 4 17 3" fill="none" stroke="#DCE6F2" stroke-width="1.6" stroke-linecap="round"/>' +
      '<circle cx="11" cy="21" r="1.4" fill="' + INK + '"/>'],
    squirrel: ["#F6DFA6", // big curled tail behind a round head
      '<path d="M24 34c7 1 12-4 12-11 0-7-5-12-10-11-4 1-5 5-2 7 2 1 4 0 4-2" fill="#C97A33"' + S + "/>" +
      '<path d="M9.5 15.5L8 7.5l6 5zM24.5 15.5L26 7.5l-6 5z" fill="#A9774B"' + S + "/>" +
      '<circle cx="17" cy="22" r="10" fill="#C98A55"' + S + "/>" +
      '<ellipse cx="17" cy="26.5" rx="5" ry="4" fill="#FFF8EA"' + S + '/><ellipse cx="17" cy="24.6" rx="1.7" ry="1.2" fill="' + INK + '"/>' +
      eyes(13, 21, 20) + smile(17, 26.6, 1.7)],
    parrot: ["#D6E6EE", // green head, red crest, hooked turmeric beak
      '<path d="M16 9c-1-4 1-6 3-6 0 2 1 3 2 4 1-2 3-3 5-2-2 1-2 3-2 4z" fill="#C9503A"' + S + "/>" +
      '<path d="M20 8c-7 0-11 6-11 13 0 7 4 13 11 13 5 0 8-4 8-9 0-8-3-17-8-17z" fill="#5E9A52"' + S + "/>" +
      '<path d="M13 27c2 3 5 5 8 5" fill="none" stroke="#E2A22B" stroke-width="2.2" stroke-linecap="round"/>' +
      '<path d="M24 17c5-1 9 2 8 8-1 2-2 2-2 0 0-2-2-3-6-3z" fill="#E2A22B"' + S + "/>" +
      '<circle cx="18.5" cy="17" r="3.4" fill="#FFF8EA"' + S + '/><circle cx="19" cy="17" r="1.5" fill="' + INK + '"/>'],
  };

  var EMOJI = {
    "\u{1F418}": "elephant", "\u{1F42F}": "tiger", "\u{1F405}": "tiger", "\u{1F430}": "rabbit", "\u{1F407}": "rabbit",
    "\u{1F422}": "turtle", "\u{1F98B}": "butterfly", "\u{1F41F}": "fish", "\u{1F420}": "fish", "\u{1F423}": "chick",
    "\u{1F424}": "chick", "\u{1F425}": "chick", "\u{1F436}": "dog", "\u{1F415}": "dog", "\u{1F438}": "frog",
    "\u{1F981}": "lion", "\u{1F43C}": "panda", "\u{1F41E}": "ladybird", "\u{1F42C}": "dolphin", "\u{1F989}": "owl",
    "\u{1F43B}": "bear", "\u{1F428}": "koala", "\u{1F427}": "penguin", "\u{1F98A}": "fox", "\u{1F433}": "whale", "\u{1F40B}": "whale",
    "\u{1F43F}": "squirrel", "\u{1F99C}": "parrot", // key() strips U+FE0F, so 🐿️ and 🐿 both match
  };
  var FALLBACK_BG = ["#F6DFA6", "#F2D2C2", "#D7E6C6", "#DCE3EF", "#D6E6EE"];

  function key(v) {
    var s = String(v == null ? "" : v).replace(/[️‍]/g, "").trim();
    if (A[s.toLowerCase()]) return s.toLowerCase();
    return EMOJI[s] || null;
  }

  function esc(s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }

  function letter(name) {
    var n = String(name || "");
    var m = n.match(/[ก-ฮ]/) || n.match(/\p{L}/u); // first Thai consonant, else first letter
    return m ? m[0].toUpperCase() : "?";
  }

  function svg(v, size, name) {
    size = size || 36;
    var k = key(v);
    var open = '<svg class="kc-av" width="' + size + '" height="' + size + '" viewBox="0 0 40 40" aria-hidden="true" focusable="false">';
    if (k) return open + '<circle cx="20" cy="20" r="19" fill="' + A[k][0] + '"/>' + A[k][1] + '<circle cx="20" cy="20" r="19" fill="none"' + S + "/></svg>";
    var ch = letter(name), code = 0;
    for (var i = 0; i < String(name || "").length; i++) code += String(name).charCodeAt(i);
    return open + '<circle cx="20" cy="20" r="19" fill="' + FALLBACK_BG[code % FALLBACK_BG.length] + '"' + S + "/>" +
      '<text x="20" y="21" text-anchor="middle" dominant-baseline="central" font-size="20" font-weight="700" fill="' + INK +
      '" font-family="Noto Sans Thai,Sukhumvit Set,Thonburi,Tahoma,sans-serif">' + esc(ch) + "</text></svg>";
  }

  root.KCAvatars = { svg: svg, key: key, names: Object.keys(A) };
})(typeof window !== "undefined" ? window : this);
