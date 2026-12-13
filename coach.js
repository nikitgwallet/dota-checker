/* Капля — помощник Dota Checker: внешность, таймеры по часам игры и подсказки по составу.
   Подключается в главном окне и в оверлее лобби. Никакого чтения игры: только console.log (время горна) и открытые данные. */
(function () {
  const css = `
.kp{display:inline-block;position:relative;width:var(--kps,64px);height:var(--kps,64px)}
.kp svg{width:100%;height:100%;overflow:visible}
.kp .kb{transform-origin:50% 92%;animation:kpBreath 3.2s ease-in-out infinite}
.kp .ke{transform-box:fill-box;transform-origin:center;animation:kpBlink 4.8s infinite}
.kp .kpu{transition:transform .25s ease-out}
.kp .kant{transform-box:fill-box;transform-origin:50% 100%;animation:kpAnt 2.8s ease-in-out infinite}
.kp .kglow{animation:kpGlow 1.6s ease-in-out infinite alternate}
.kp .kmic{transform-box:fill-box;transform-origin:0 50%}
.kp .kh{transform-box:fill-box;transform-origin:50% 0;transition:transform .35s cubic-bezier(.32,1.42,.56,1)}
.kp .kmo{transition:d .3s}
.kp .kx{opacity:0;transition:opacity .25s}
.kp[data-m=happy] .kx.happy,.kp[data-m=wow] .kx.wow,.kp[data-m=sleep] .kx.sleep,.kp[data-m=think] .kx.think,.kp[data-m=alert] .kx.alert{opacity:1}
.kp[data-m=happy] .keo,.kp[data-m=sleep] .keo{opacity:0}
.kp[data-m=sleep] .kb{animation-duration:5s}
.kp[data-m=wow] .kmo{opacity:0}
.kp[data-m=hug] .kh.l{transform:rotate(-62deg) translate(3px,-3px)}.kp[data-m=hug] .kh.r{transform:rotate(62deg) translate(-3px,-3px)}
.kp[data-m=hug] .keo{opacity:0}.kp[data-m=hug] .kx.happy{opacity:1}
.kp[data-m=hug] .kb{animation:kpSqueeze 1.8s ease-in-out infinite}
@keyframes kpSqueeze{0%,100%{transform:scale(1,1)}40%{transform:scale(1.06,.94)}60%{transform:scale(1.06,.94)}}
.kp[data-m=sleep] .kant{animation:none;transform:rotate(-24deg)}
.kp[data-m=wow] .kb{animation:kpJump .6s cubic-bezier(.3,1.6,.5,1) 2}
.kp[data-m=think] .kh.l{transform:rotate(-120deg) translate(1px,-2px)}
.kp.wave .kh.r{animation:kpWave .5s ease-in-out 3}
.kp.talk .kmo{animation:kpTalk .22s ease-in-out infinite alternate}
.kp[data-m=alert] .kglow{fill:#ffb340}
.kp .kzz{opacity:0}.kp[data-m=sleep] .kzz{animation:kpZz 2.6s ease-in-out infinite}
@keyframes kpBreath{0%,100%{transform:scale(1,1)}50%{transform:scale(1.025,.975)}}
@keyframes kpBlink{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.08)}}
@keyframes kpAnt{0%,100%{transform:rotate(-7deg)}50%{transform:rotate(9deg)}}
@keyframes kpGlow{from{opacity:.6}to{opacity:1}}
@keyframes kpJump{0%{transform:translateY(0) scale(1.08,.9)}45%{transform:translateY(-16%) scale(.95,1.06)}100%{transform:translateY(0)}}
@keyframes kpWave{0%,100%{transform:rotate(0)}50%{transform:rotate(-38deg)}}
@keyframes kpTalk{from{transform:scaleY(1)}to{transform:scaleY(.4)}}
@keyframes kpZz{0%{opacity:0;transform:translate(0,0) scale(.7)}30%{opacity:1}100%{opacity:0;transform:translate(8px,-12px) scale(1.1)}}
@media (prefers-reduced-motion:reduce){.kp .kb,.kp .ke,.kp .kant{animation:none}}`;
  if (!document.getElementById("kpcss")) {
    const st = document.createElement("style"); st.id = "kpcss"; st.textContent = css; document.head.appendChild(st);
  }
  let uid = 0;
  /* своя маскотка: стеклянная капля-диспетчер с гарнитурой */
  function svg() {
    const i = "k" + (++uid);
    return `<svg viewBox="0 0 80 84"><defs>
<radialGradient id="${i}g" cx="36%" cy="28%" r="78%"><stop offset="0" stop-color="#d7e3ff"/><stop offset=".4" stop-color="#8f9cff"/><stop offset=".85" stop-color="#7a45f2"/><stop offset="1" stop-color="#5b2fc9"/></radialGradient>
<radialGradient id="${i}c" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#ff9ad0" stop-opacity=".75"/><stop offset="1" stop-color="#ff9ad0" stop-opacity="0"/></radialGradient>
<linearGradient id="${i}h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3a3f5c"/><stop offset="1" stop-color="#1d2033"/></linearGradient></defs>
<ellipse cx="40" cy="80" rx="20" ry="3.4" fill="#000" opacity=".28"/>
<g class="kzz" fill="#c9d4ff" font-family="Segoe UI" font-weight="800"><text x="58" y="14" font-size="11">z</text><text x="65" y="6" font-size="8">z</text></g>
<g class="kb">
 <g class="kant"><path d="M40 15 Q38 7 43 3" stroke="#a4afff" stroke-width="2.4" fill="none" stroke-linecap="round"/><circle class="kglow" cx="43.5" cy="3" r="3.4" fill="#7ff0ff"/></g>
 <rect x="27" y="66" width="9" height="11" rx="4.5" fill="#5f3fd6"/><rect x="44" y="66" width="9" height="11" rx="4.5" fill="#5f3fd6"/>
 <path class="kh l" d="M15 48 q-7 6 -5 13" stroke="#7a5cf0" stroke-width="5.5" fill="none" stroke-linecap="round"/>
 <path class="kh r" d="M65 48 q7 6 5 13" stroke="#7a5cf0" stroke-width="5.5" fill="none" stroke-linecap="round"/>
 <path d="M40 14 C58 14 69 29 69 45 C69 61 56 70 40 70 C24 70 11 61 11 45 C11 29 22 14 40 14 Z" fill="url(#${i}g)"/>
 <path d="M22 30 C26 22 33 18.5 40 18.5" stroke="#fff" stroke-opacity=".6" stroke-width="3.2" fill="none" stroke-linecap="round"/>
 <circle cx="24" cy="31" r="1.8" fill="#fff" opacity=".8"/>
 <!-- гарнитура -->
 <path d="M14 40 C14 22 26 13 40 13 C54 13 66 22 66 40" stroke="url(#${i}h)" stroke-width="4" fill="none" stroke-linecap="round"/>
 <rect x="8.5" y="35" width="9" height="15" rx="4.5" fill="url(#${i}h)"/><rect x="62.5" y="35" width="9" height="15" rx="4.5" fill="url(#${i}h)"/>
 <circle cx="13" cy="42.5" r="2" fill="#7ff0ff"/><circle cx="67" cy="42.5" r="2" fill="#7ff0ff"/>
 <path class="kmic" d="M15 49 Q18 58 28 58" stroke="#2a2e46" stroke-width="2.4" fill="none" stroke-linecap="round"/><circle cx="29" cy="58" r="2.6" fill="#2a2e46"/>
 <circle cx="23" cy="52" r="5.5" fill="url(#${i}c)"/><circle cx="57" cy="52" r="5.5" fill="url(#${i}c)"/>
 <g class="keo">
  <g class="ke"><ellipse cx="31" cy="42" rx="5.6" ry="7" fill="#fff"/><g class="kpu"><circle cx="32" cy="43" r="3.1" fill="#171a36"/><circle cx="33.2" cy="41.4" r="1.1" fill="#fff"/></g></g>
  <g class="ke"><ellipse cx="49" cy="42" rx="5.6" ry="7" fill="#fff"/><g class="kpu"><circle cx="50" cy="43" r="3.1" fill="#171a36"/><circle cx="51.2" cy="41.4" r="1.1" fill="#fff"/></g></g>
 </g>
 <g class="kx happy" stroke="#171a36" stroke-width="2.6" fill="none" stroke-linecap="round"><path d="M26 44 Q31 38 36 44"/><path d="M44 44 Q49 38 54 44"/></g>
 <g class="kx sleep" stroke="#171a36" stroke-width="2.4" fill="none" stroke-linecap="round"><path d="M26 43 Q31 46 36 43"/><path d="M44 43 Q49 46 54 43"/></g>
 <g class="kx wow"><ellipse cx="40" cy="57" rx="3.2" ry="4" fill="#171a36"/></g>
 <g class="kx think" fill="#fff"><circle cx="68" cy="22" r="2.2"/><circle cx="73" cy="15" r="3"/></g>
 <g class="kx alert"><circle cx="66" cy="14" r="7" fill="#ffb340"/><rect x="65" y="9" width="2.2" height="6" rx="1.1" fill="#3a2200"/><circle cx="66.1" cy="17.6" r="1.3" fill="#3a2200"/></g>
 <path class="kmo" d="M35 55.5 Q40 60 45 55.5" stroke="#241d5c" stroke-width="2.3" fill="none" stroke-linecap="round" style="transform-box:fill-box;transform-origin:center"/>
</g></svg>`;
  }

  /* уютный уголок Капли: домик, торшер, коврик, цветок */
  function nook() {
    const i = "n" + (++uid);
    return `<svg viewBox="0 0 260 130" class="nooksvg"><defs>
<radialGradient id="${i}l" cx="50%" cy="20%" r="80%"><stop offset="0" stop-color="#ffd98a" stop-opacity=".55"/><stop offset=".55" stop-color="#ffb35c" stop-opacity=".12"/><stop offset="1" stop-color="#ffb35c" stop-opacity="0"/></radialGradient>
<linearGradient id="${i}w" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffe7a8"/><stop offset="1" stop-color="#ffb760"/></linearGradient>
<linearGradient id="${i}r" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7c5cff"/><stop offset=".5" stop-color="#b07cff"/><stop offset="1" stop-color="#7c5cff"/></linearGradient>
<linearGradient id="${i}h" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b3466"/><stop offset="1" stop-color="#262147"/></linearGradient></defs>
<g class="nl-light"><path d="M214 30 L168 128 L260 128 Z" fill="url(#${i}l)"/><circle cx="214" cy="30" r="40" fill="url(#${i}l)"/></g>
<ellipse cx="128" cy="122" rx="88" ry="8" fill="url(#${i}r)" opacity=".55"/>
<ellipse cx="128" cy="122" rx="74" ry="5.5" fill="none" stroke="#e5d6ff" stroke-opacity=".35" stroke-dasharray="3 4"/>
<!-- домик -->
<g transform="translate(18 34)">
 <path d="M0 40 L40 6 L80 40" fill="#6b4bd8"/><path d="M-4 42 L40 4 L84 42" stroke="#8d6cff" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
 <rect x="8" y="38" width="64" height="50" rx="5" fill="url(#${i}h)"/>
 <rect x="54" y="12" width="10" height="18" rx="2" fill="#4a3c8c"/>
 <g class="nl-smoke" fill="#cfc6ff" opacity=".5"><circle cx="59" cy="6" r="3"/><circle cx="63" cy="-1" r="2.2"/></g>
 <rect x="16" y="50" width="20" height="17" rx="3" fill="url(#${i}w)" class="nl-win"/><path d="M26 50v17M16 58.5h20" stroke="#3b3466" stroke-width="1.6"/>
 <path d="M46 88 V64 a9 9 0 0 1 18 0 V88 Z" fill="#8a5cf0"/><circle cx="60" cy="76" r="1.5" fill="#ffd27a"/>
 <text x="40" y="34" text-anchor="middle" font-size="9" font-family="Segoe UI" font-weight="700" fill="#e9e2ff">♥</text>
</g>
<!-- цветок -->
<g transform="translate(112 92)"><path d="M6 30 h14 l-2 -12 h-10z" fill="#c96f4a"/><path d="M13 18 C10 10 4 9 2 4 M13 18 C14 9 20 6 23 1 M13 18 C13 12 12 6 13 0" stroke="#4cc38a" stroke-width="3" fill="none" stroke-linecap="round"/></g>
<!-- торшер -->
<g class="nl-lamp" style="cursor:pointer"><rect x="210" y="40" width="3.4" height="82" rx="1.7" fill="#2d2850"/><ellipse cx="212" cy="123" rx="12" ry="3" fill="#2d2850"/>
 <path d="M198 40 L226 40 L220 22 L204 22 Z" fill="#ffcf7a" class="nl-shade"/><path d="M198 40 L226 40" stroke="#e8a94a" stroke-width="2"/>
 <line x1="221" y1="40" x2="221" y2="52" stroke="#e8a94a" stroke-width="1"/><circle cx="221" cy="53" r="1.6" fill="#e8a94a"/></g>
<!-- гирлянда -->
<path d="M6 30 Q60 46 116 30 T 196 34" stroke="#3b3466" stroke-width="1" fill="none"/>
<g class="nl-bulbs"><circle cx="20" cy="34.5" r="2.3" fill="#ff8fc8"/><circle cx="44" cy="39.5" r="2.3" fill="#7ff0ff"/><circle cx="70" cy="40.5" r="2.3" fill="#ffd27a"/><circle cx="96" cy="35" r="2.3" fill="#a98bff"/><circle cx="130" cy="28.5" r="2.3" fill="#7ff0ff"/><circle cx="160" cy="30" r="2.3" fill="#ff8fc8"/><circle cx="186" cy="33.5" r="2.3" fill="#ffd27a"/></g>
</svg>`;
  }
  function make(size) {
    const el = document.createElement("span"); el.className = "kp"; el.style.setProperty("--kps", (size || 64) + "px");
    el.innerHTML = svg(); el.dataset.m = "idle"; return el;
  }
  function mood(el, m, ms) {
    if (!el) return; el.dataset.m = m || "idle"; clearTimeout(el._mt);
    if (ms) el._mt = setTimeout(() => { el.dataset.m = "idle" }, ms);
  }
  function look(el, cx, cy) {
    if (!el) return; const r = el.getBoundingClientRect(); if (!r.width) return;
    const dx = cx - (r.left + r.width / 2), dy = cy - (r.top + r.height / 2), d = Math.hypot(dx, dy) || 1, k = Math.min(2, d / 70);
    el.querySelectorAll(".kpu").forEach(p => p.style.transform = `translate(${(dx / d * k).toFixed(2)}px,${(dy / d * k).toFixed(2)}px)`);
  }
  function talk(el, on) { el && el.classList.toggle("talk", !!on) }
  function wave(el) { if (!el) return; el.classList.remove("wave"); void el.offsetWidth; el.classList.add("wave"); setTimeout(() => el.classList.remove("wave"), 1600) }

  /* ---------- часы игры ---------- */
  function clock(L, s) {           // секунды игрового времени (может быть < 0 до горна) или null
    const now = (s && s.now) ? s.now + (Date.now() / 1000 - (s._t || Date.now() / 1000)) : Date.now() / 1000;
    const adj = (s && s.clock_adj) || 0;
    if (L && L.horn) return now - L.horn + adj;
    if (L && L.pre) return now - L.pre - 90 + adj;
    return null;
  }
  const mmss = x => { const n = x < 0; x = Math.abs(Math.round(x)); return (n ? "-" : "") + Math.floor(x / 60) + ":" + String(x % 60).padStart(2, "0") };

  /* ---------- таймеры: по последним известным мне правилам, каждое можно выключить ---------- */
  const TIMERS = [
    { k: "bounty", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="#ffd166" stroke-width="2.2"><circle cx="12" cy="12" r="8"/><path d="M12 8v8M9.5 10.5c0-1 1-1.5 2.5-1.5s2.5.6 2.5 1.6-1 1.4-2.5 1.4-2.5.5-2.5 1.5 1 1.5 2.5 1.5 2.5-.5 2.5-1.5"/></svg>', name: "Руны богатства", first: 0, every: 240 },
    { k: "water", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="#5ac8fa"><path d="M12 3s6 6.5 6 11a6 6 0 01-12 0c0-4.5 6-11 6-11z"/></svg>', name: "Водные руны", at: [120, 240] },
    { k: "power", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="#ffb340"><path d="M13 2L4 14h7l-1 8 9-12h-7z"/></svg>', name: "Руна силы", first: 360, every: 120 },
    { k: "wisdom", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="#b18cff" stroke-width="2.2"><path d="M4 5h6a2 2 0 012 2v12a2 2 0 00-2-2H4zM20 5h-6a2 2 0 00-2 2v12a2 2 0 012-2h6z"/></svg>', name: "Мудрость (опыт)", first: 420, every: 420 },
    { k: "lotus", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="#ff8fc8"><path d="M12 4c2 3 2 7 0 10-2-3-2-7 0-10zM4 10c3 0 6 2 8 4-3 1-6 0-8-4zm16 0c-3 0-6 2-8 4 3 1 6 0 8-4zM5 17h14c-2 2-4 3-7 3s-5-1-7-3z"/></svg>', name: "Лотосы", first: 180, every: 180 },
    { k: "daynight", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="#c9d4ff"><path d="M20 14.5A8 8 0 019.5 4 8 8 0 1020 14.5z"/></svg>', name: "Смена дня и ночи", first: 300, every: 300 },
    { k: "stack", ic: '<svg viewBox="0 0 24 24" width="13" height="13" fill="#4cd97b"><path d="M12 3l6 8h-3l4 6h-5v4h-4v-4H5l4-6H6z"/></svg>', name: "Стак лагерей", first: 53, every: 60 },
  ];
  function upcoming(t, cfg, n) {
    if (t == null) return [];
    const out = [];
    for (const T of TIMERS) {
      if ((cfg || { daynight: false, stack: false })[T.k] === false) continue;
      let times = [];
      if (T.at) times = T.at;
      else { const k0 = Math.max(0, Math.ceil((t - 8 - T.first) / T.every)); for (let k = k0; k < k0 + 2; k++) times.push(T.first + k * T.every) }
      for (const at of times) {
        const eta = at - t; if (eta < -8 || eta > 600) continue;
        let name = T.name; if (T.k == "daynight") name = (Math.round(at / 300) % 2 ? "Наступает ночь" : "Наступает день");
        if (T.k == "bounty" && at == 0) continue;
        out.push({ k: T.k, ic: T.ic, name, at, eta, soon: eta <= 20 && eta > 0, now: eta <= 0 });
        break;
      }
    }
    return out.sort((a, b) => a.eta - b.eta).slice(0, n || 3);
  }

  /* ---------- подсказки по составу ---------- */
  const MED = ["Рекрут", "Страж", "Рыцарь", "Герой", "Легенда", "Властелин", "Божество", "Титан"];
  function rankVal(r) {
    r = String(r || ""); const i = MED.findIndex(m => r.startsWith(m)); if (i < 0) return null;
    const st = parseInt((r.match(/\s(\d)$/) || [])[1] || "3", 10); return i * 5 + (i == 7 ? 3 : st);
  }
  function rankName(v) { if (v == null) return "?"; const i = Math.min(7, Math.floor((v - 1) / 5)); return MED[i] + (i == 7 ? "" : " " + (Math.round(v) - i * 5)) }
  const pl3 = (n, a, b, c) => { n = Math.abs(n) % 100; const d = n % 10; return n > 10 && n < 20 ? c : d == 1 ? a : d >= 2 && d <= 4 ? b : c };
  const E = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  function insights(L) {
    const pl = (L && L.players) || []; if (!pl.length) return [];
    const me = pl.find(p => p.me), my = me ? me.team : null, out = [];
    const nm = p => E(p.name || ("Игрок " + p.account_id));
    for (const p of pl) {
      if (p.me) continue;
      const enemy = my && p.team != my;
      const note = (p.seen && p.seen.note) || p.note_now;
      if (note) out.push({ pr: 5, ic: "📝", t: `<b>${nm(p)}</b> — твоя заметка: «${E(note)}»` });
      if (p.panel) out.push({ pr: 3, ic: "🔴", t: `<b>${nm(p)}</b> ${enemy ? "у соперников" : "в твоей команде"}: в профиле Steam записан его собственный SteamID — похоже, аккаунт выставлен на продажу` });
      const th = (p.top_heroes || [])[0];
      if (th && th.hero) {
        if (p.hero && p.hero == th.hero) out.push({ pr: enemy ? 4 : 2, ic: "🎯", t: `<b>${nm(p)}</b> на своём коронном <b>${E(th.hero)}</b>: ${th.games} игр, ${th.wr}% побед` });
        else if (!p.hero && enemy) out.push({ pr: 2, ic: "🎯", t: `<b>${nm(p)}</b> чаще всего играет <b>${E(th.hero)}</b> (${th.games} игр, ${th.wr}%)` });
      }
      if (p.seen && p.seen.games >= 2) out.push({ pr: 1, ic: "👋", t: `С <b>${nm(p)}</b> уже ${p.seen.games} ${pl3(p.seen.games, "игра", "игры", "игр")}: вместе ${p.seen.with}, против ${p.seen.against}` });
      if (enemy && p.winrate != null && p.winrate >= 58 && p.matches > 100) out.push({ pr: 2, ic: "🔥", t: `<b>${nm(p)}</b> у соперников с винрейтом ${Math.round(p.winrate)}% — сильный игрок` });
    }
    if (my) {
      const avg = side => { const v = pl.filter(p => p.team == side).map(p => rankVal(p.rank)).filter(x => x != null); return v.length >= 2 ? v.reduce((a, b) => a + b, 0) / v.length : null };
      const a = avg(my), b = avg(my == "Radiant" ? "Dire" : "Radiant");
      if (a != null && b != null) out.push({ pr: 1, ic: "📊", t: `Средний ранг: у вас <b>${rankName(a)}</b>, у соперников <b>${rankName(b)}</b>` + (Math.abs(a - b) >= 3 ? (a > b ? " — вы сильнее" : " — соперники сильнее") : "") });
      const sum = side => pl.filter(p => p.team == side).reduce((x, p) => x + (p.inv || 0), 0);
      const sa = sum(my), sb = sum(my == "Radiant" ? "Dire" : "Radiant");
      if (sa + sb > 50) out.push({ pr: 0, ic: "💎", t: `Инвентари: у вас $${Math.round(sa)}, у соперников $${Math.round(sb)}` });
    }
    const nw = pl.filter(p => p.seen === null).length, kn = pl.filter(p => p.seen).length;
    if (kn) out.push({ pr: 1, ic: "🤝", t: `Знакомых в лобби: <b>${kn}</b>, новых: ${nw}` });
    return out.sort((x, y) => y.pr - x.pr);
  }
  window.KAPLYA = { nook, make, mood, look, talk, wave, clock, upcoming, insights, mmss, TIMERS };
})();
