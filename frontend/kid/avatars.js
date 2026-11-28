// Hand-drawn roster animals (no emoji in the UI). window.KCAvatars.svg(emojiOrKey, size, fallbackText)
// returns an inline <svg>. Keys: the roster's emoji or an English name. Unknown -> fallbackText's first
// letter in a coloured circle. Same ink line as the elephant: #27335C, round joins.
(function () {
  "use strict";
  const K = "#27335C";
  const s = (w = 2.4) => `stroke="${K}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"`;
  const eyes = (y = 23, dx = 6, r = 2.2, cx = 24) =>
    `<circle cx="${cx - dx}" cy="${y}" r="${r}" fill="${K}"/><circle cx="${cx + dx}" cy="${y}" r="${r}" fill="${K}"/>`;
  const smile = (y = 30, w = 4) => `<path d="M${24 - w} ${y}q${w} ${w * 0.8} ${w * 2} 0" fill="none" ${s(2)}/>`;

  const A = {
    elephant: `<path d="M12 16c-8-2-11 6-9 13 2 6 7 8 11 6" fill="#AEB8CC" ${s()}/><path d="M36 16c8-2 11 6 9 13-2 6-7 8-11 6" fill="#AEB8CC" ${s()}/>
      <path d="M11 24c0-9 6-15 13-15s13 6 13 15c0 6-3 10-7 12" fill="#AEB8CC" ${s()}/><path d="M11 24c0 6 3 10 7 12" fill="none" ${s()}/>
      <path d="M21 30c0 6 0 10 3 12 2 1 5 0 5-3" fill="#AEB8CC" ${s()}/>${eyes(23, 7, 2)}`,
    tiger: `<path d="M11 15l-1-7 7 4M37 15l1-7-7 4" fill="#E2A22B" ${s()}/><circle cx="24" cy="26" r="15" fill="#E2A22B" ${s()}/>
      <path d="M24 11v5M18 12l1 4M30 12l-1 4M9.5 24h5M33.5 24h5M10 30h4M34 30h4" fill="none" ${s(2.2)}/>
      <ellipse cx="24" cy="32" rx="7" ry="5" fill="#FBF6EA" ${s(2)}/><path d="M22 29.5h4l-2 2z" fill="${K}" ${s(1.4)}/>${eyes(23, 6)}`,
    rabbit: `<path d="M17 15c-3-7-2-13 1-13s4 6 3 13M31 15c3-7 2-13-1-13s-4 6-3 13" fill="#FBF6EA" ${s()}/>
      <path d="M18.5 12c-1-4-1-7 0-8M29.5 12c1-4 1-7 0-8" fill="none" stroke="#E9B9A1" stroke-width="2" stroke-linecap="round"/>
      <circle cx="24" cy="29" r="13" fill="#FBF6EA" ${s()}/><path d="M22 31h4l-2 2z" fill="#E9B9A1" ${s(1.4)}/>${eyes(27, 5)}
      <ellipse cx="15" cy="32" rx="2.5" ry="1.5" fill="#E9B9A1"/><ellipse cx="33" cy="32" rx="2.5" ry="1.5" fill="#E9B9A1"/>`,
    turtle: `<circle cx="38" cy="24" r="6" fill="#9CC27F" ${s()}/><circle cx="40" cy="22.5" r="1.6" fill="${K}"/>
      <path d="M10 33l-3 5M30 33l3 5M6 28l-3 1" fill="none" ${s(3)}/>
      <path d="M5 30c0-10 7-17 16-17s14 7 14 17z" fill="#4F8545" ${s()}/>
      <path d="M13 30l3-9h10l3 9M16 21l5-7 5 7" fill="none" stroke="#D7E6C6" stroke-width="2" stroke-linejoin="round"/>`,
    butterfly: `<path d="M23 22C17 8 5 8 6 17c1 6 8 8 17 7zM25 22c6-14 18-14 17-5-1 6-8 8-17 7z" fill="#B9573A" ${s()}/>
      <path d="M23 26c-8 0-13 4-11 9 2 5 8 3 11-5zM25 26c8 0 13 4 11 9-2 5-8 3-11-5z" fill="#E2A22B" ${s()}/>
      <path d="M24 16v20M24 16l-3-6M24 16l3-6" fill="none" ${s(2.6)}/><circle cx="13" cy="16" r="2" fill="#F6DFA6"/><circle cx="35" cy="16" r="2" fill="#F6DFA6"/>`,
    fish: `<path d="M34 24l10-8v16z" fill="#E2A22B" ${s()}/><path d="M4 24c5-9 13-12 20-12s12 5 12 12-5 12-12 12S9 33 4 24z" fill="#F0B95A" ${s()}/>
      <path d="M22 15c3 4 3 14 0 18" fill="none" ${s(2)}/><circle cx="13" cy="22" r="2.2" fill="${K}"/><path d="M28 19l2 2M29 26l2 2" ${s(1.8)}/>`,
    chick: `<path d="M22 9c-1-4 2-6 3-3 1-3 4-1 2 3" fill="#E2A22B" ${s(2)}/><circle cx="24" cy="26" r="15" fill="#F6CF5A" ${s()}/>
      <path d="M20 27l4 5 4-5z" fill="#B9573A" ${s(1.8)}/>${eyes(22, 6)}<path d="M9 30c-3 0-4 3-2 5M39 30c3 0 4 3 2 5" fill="none" ${s(2)}/>`,
    dog: `<circle cx="24" cy="25" r="14" fill="#D9A877" ${s()}/><path d="M12 14c-6 1-7 10-4 15 2 3 5 1 6-3M36 14c6 1 7 10 4 15-2 3-5 1-6-3" fill="#8A5A36" ${s()}/>
      <ellipse cx="24" cy="31" rx="6" ry="4.5" fill="#FBF6EA" ${s(2)}/><ellipse cx="24" cy="29" rx="2.6" ry="1.9" fill="${K}"/>${eyes(23, 6)}
      <path d="M24 34v2" ${s(1.8)}/>`,
    frog: `<circle cx="15" cy="15" r="6" fill="#7DB262" ${s()}/><circle cx="33" cy="15" r="6" fill="#7DB262" ${s()}/>
      <path d="M6 30c0-9 8-14 18-14s18 5 18 14-8 12-18 12S6 39 6 30z" fill="#7DB262" ${s()}/>
      <circle cx="15" cy="15" r="2.6" fill="${K}"/><circle cx="33" cy="15" r="2.6" fill="${K}"/><path d="M14 31q10 6 20 0" fill="none" ${s(2.2)}/>
      <ellipse cx="11" cy="27" rx="2.5" ry="1.5" fill="#E9B9A1"/><ellipse cx="37" cy="27" rx="2.5" ry="1.5" fill="#E9B9A1"/>`,
    lion: `<path d="M24 3l4 4 5-2 2 5 5 1-1 5 4 4-4 4 2 5-5 1-1 5-5-1-3 4-3-4-5 1-1-5-5-1 2-5-4-4 4-4-1-5 5-1 2-5 5 2z" fill="#B9573A" ${s(2.2)}/>
      <circle cx="24" cy="25" r="11" fill="#E2A22B" ${s()}/><ellipse cx="24" cy="30" rx="5.5" ry="4" fill="#F6DFA6" ${s(1.8)}/>
      <path d="M22.3 28h3.4l-1.7 1.8z" fill="${K}" ${s(1.2)}/>${eyes(23, 5, 2)}`,
    panda: `<circle cx="12" cy="13" r="5" fill="${K}"/><circle cx="36" cy="13" r="5" fill="${K}"/><circle cx="24" cy="26" r="15" fill="#FFFDF7" ${s()}/>
      <ellipse cx="17.5" cy="24" rx="4" ry="5" fill="${K}" transform="rotate(-25 17.5 24)"/><ellipse cx="30.5" cy="24" rx="4" ry="5" fill="${K}" transform="rotate(25 30.5 24)"/>
      <circle cx="18" cy="23.5" r="1.3" fill="#fff"/><circle cx="30" cy="23.5" r="1.3" fill="#fff"/><path d="M22 31h4l-2 2z" fill="${K}" ${s(1.4)}/>${smile(34, 3)}`,
    ladybird: `<path d="M17 12l-4-5M31 12l4-5" fill="none" ${s(2.2)}/><path d="M14 17c2-5 6-7 10-7s8 2 10 7z" fill="${K}"/>
      <path d="M8 29c0-8 7-13 16-13s16 5 16 13-7 14-16 14S8 37 8 29z" fill="#C8432C" ${s()}/><path d="M24 16v27" ${s(2.2)}/>
      <circle cx="16" cy="25" r="2.6" fill="${K}"/><circle cx="32" cy="25" r="2.6" fill="${K}"/><circle cx="17" cy="35" r="2.3" fill="${K}"/><circle cx="31" cy="35" r="2.3" fill="${K}"/>`,
    dolphin: `<path d="M5 30c4-13 16-20 29-16 4 1 7 4 9 7l-6 1c-1 6-6 12-14 13-6 1-12-1-18-5z" fill="#6E9BC8" ${s()}/>
      <path d="M21 16l3-8 5 7" fill="#6E9BC8" ${s()}/><path d="M10 33c5 2 11 2 16 0" fill="none" stroke="#DCE3F0" stroke-width="2.4" stroke-linecap="round"/>
      <circle cx="33" cy="20" r="2" fill="${K}"/><path d="M5 30l-2 7 6-3" fill="#6E9BC8" ${s()}/>`,
    owl: `<path d="M10 9l5 6M38 9l-5 6" fill="none" ${s()}/><path d="M9 26c0-10 7-16 15-16s15 6 15 16-6 16-15 16S9 36 9 26z" fill="#9C7650" ${s()}/>
      <circle cx="18" cy="23" r="6" fill="#FBF6EA" ${s(2)}/><circle cx="30" cy="23" r="6" fill="#FBF6EA" ${s(2)}/>
      <circle cx="18" cy="23" r="2.6" fill="${K}"/><circle cx="30" cy="23" r="2.6" fill="${K}"/><path d="M22 28l2 4 2-4z" fill="#E2A22B" ${s(1.6)}/>
      <path d="M17 36q2 2 4 0M23 37q2 2 4 0M29 36" fill="none" stroke="#F6DFA6" stroke-width="2" stroke-linecap="round"/>`,
    bear: `<circle cx="12" cy="13" r="6" fill="#8A5A36" ${s()}/><circle cx="36" cy="13" r="6" fill="#8A5A36" ${s()}/><circle cx="12" cy="13" r="2.4" fill="#D9A877"/><circle cx="36" cy="13" r="2.4" fill="#D9A877"/>
      <circle cx="24" cy="26" r="15" fill="#8A5A36" ${s()}/><ellipse cx="24" cy="31" rx="7" ry="5.5" fill="#D9A877" ${s(2)}/>
      <ellipse cx="24" cy="29" rx="2.6" ry="1.9" fill="${K}"/>${eyes(22, 6)}`,
    koala: `<circle cx="9" cy="18" r="8" fill="#AEB8CC" ${s()}/><circle cx="39" cy="18" r="8" fill="#AEB8CC" ${s()}/><circle cx="9" cy="18" r="4" fill="#F2D2C2"/><circle cx="39" cy="18" r="4" fill="#F2D2C2"/>
      <circle cx="24" cy="27" r="14" fill="#AEB8CC" ${s()}/><ellipse cx="24" cy="29" rx="4" ry="5.5" fill="${K}"/>${eyes(23, 7, 2)}`,
    penguin: `<path d="M24 5c-9 0-14 9-14 20s5 18 14 18 14-7 14-18S33 5 24 5z" fill="${K}"/>
      <path d="M24 14c-6 0-9 5-9 12s3 13 9 13 9-6 9-13-3-12-9-12z" fill="#FFFDF7"/>
      <circle cx="20" cy="20" r="2" fill="${K}"/><circle cx="28" cy="20" r="2" fill="${K}"/><path d="M21 24h6l-3 3z" fill="#E2A22B" ${s(1.4)}/>
      <path d="M17 43h5M26 43h5" stroke="#E2A22B" stroke-width="3" stroke-linecap="round"/>`,
    fox: `<path d="M8 6l9 9M40 6l-9 9" fill="none"/><path d="M7 5l11 9H9zM41 5L30 14h9z" fill="#D9742E" ${s()}/>
      <path d="M7 14c3-2 9-3 17-3s14 1 17 3c0 12-8 24-17 28C15 38 7 26 7 14z" fill="#D9742E" ${s()}/>
      <path d="M11 24c4 0 9 3 13 9 4-6 9-9 13-9-2 8-7 15-13 18-6-3-11-10-13-18z" fill="#FFFDF7" ${s(2)}/>
      <ellipse cx="24" cy="38" rx="2.4" ry="1.8" fill="${K}"/>${eyes(22, 6.5)}`,
    whale: `<path d="M20 12c0-4 2-6 4-6M24 12c0-4 3-6 5-5M22 12c-1-3-3-5-6-5" fill="none" stroke="#6E9BC8" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M4 28c0-9 8-14 18-14 11 0 17 7 17 14l7-6c0 6-1 10-4 12 1 3 0 6 0 6l-5-3c-3 4-9 6-15 6C11 43 4 37 4 28z" fill="#4F7FB0" ${s()}/>
      <path d="M6 32c6 5 18 6 26 2" fill="none" stroke="#DCE3F0" stroke-width="2.4" stroke-linecap="round"/><circle cx="14" cy="25" r="2.2" fill="${K}"/>`,
  };
  const EMOJI = {
    "🐘": "elephant", "🐯": "tiger", "🐅": "tiger", "🐰": "rabbit", "🐇": "rabbit", "🐢": "turtle", "🦋": "butterfly",
    "🐟": "fish", "🐠": "fish", "🐣": "chick", "🐤": "chick", "🐥": "chick", "🐶": "dog", "🐕": "dog", "🐸": "frog",
    "🦁": "lion", "🐼": "panda", "🐞": "ladybird", "🐬": "dolphin", "🦉": "owl", "🐻": "bear", "🐨": "koala",
    "🐧": "penguin", "🦊": "fox", "🐳": "whale", "🐋": "whale",
  };
  const FALLBACK_BG = ["#F6DFA6", "#F2D2C2", "#D7E6C6", "#DCE3F0"];
  const escText = (t) => String(t).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

  function keyOf(x) {
    const v = String(x || "").trim();
    if (A[v.toLowerCase()]) return v.toLowerCase();
    return EMOJI[v] || EMOJI[v.replace(/️/g, "")] || null;
  }
  function svg(emojiOrKey, size = 48, fallbackText = "") {
    const k = keyOf(emojiOrKey);
    if (k) return `<svg class="kc-av" width="${size}" height="${size}" viewBox="0 0 48 48" aria-hidden="true" focusable="false">${A[k]}</svg>`;
    // First Thai consonant (skip leading vowels like เ แ โ ใ ไ), else first character.
    const t = String(fallbackText || emojiOrKey || "?");
    const ch = (t.match(/[ก-ฮ]/) || [Array.from(t)[0] || "?"])[0];
    const bg = FALLBACK_BG[(t.codePointAt(0) || 0) % FALLBACK_BG.length];
    return `<svg class="kc-av" width="${size}" height="${size}" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
      <circle cx="24" cy="24" r="21" fill="${bg}" ${s()}/><text x="24" y="31" text-anchor="middle" font-size="22" font-weight="700" fill="${K}"
      font-family="Noto Sans Thai,Sukhumvit Set,Thonburi,Tahoma,sans-serif">${escText(ch)}</text></svg>`;
  }
  window.KCAvatars = { svg, keys: Object.keys(A), emoji: EMOJI };
})();
