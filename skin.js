/* Dota Checker — общий «скин» для главного окна и всех окон поверх игры.
   Свой стиль: акцент, свечение, скругления, шрифт заголовков, часы, прозрачность панелей.
   Все голубые акценты из таблиц стилей перекрашиваются в выбранный цвет (в «Люксе» — в белый). */
(function () {
  const ACC = { white: [255, 255, 255], ice: [124, 211, 255], violet: [186, 164, 255], gold: [255, 208, 122], mint: [122, 232, 180], rose: [255, 132, 164] };
  const DEF = { accent: "auto", glow: 55, radius: "soft", font: "wide", grid: true, clock: true, sec: false, date: false, weather: false, round: false, hudbar: true, hudfloat: true, glass: 70 };
  const S = { key: null, timer: 0, c: Object.assign({}, DEF), lux: 0 };

  function conv(r, g, b, a, T) {
    r = +r; g = +g; b = +b;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    if (d < 40 || mx < 70) return null;
    let h = mx == r ? ((g - b) / d) % 6 : mx == g ? (b - r) / d + 2 : (r - g) / d + 4;
    h = (h * 60 + 360) % 360;
    if (h < 185 || h > 222) return null;                    // только голубой/синий акцент — фиолетовый, зелёный, красный не трогаю
    const L = (mx + mn) / 2;
    let o;
    if (T[0] == 255 && T[1] == 255 && T[2] == 255) { const v = L > 150 ? 255 : Math.round(L); o = [v, v, v]; }
    else if (L < 70) o = T.map(x => Math.round(x * 0.12));
    else { const k = Math.min(1, L / 170); o = T.map(x => Math.round(x * k)); }
    return a == null ? `rgb(${o.join(", ")})` : `rgba(${o.join(", ")}, ${a})`;
  }

  function recolor(T) {
    let el = document.getElementById("skfix");
    if (!T) { if (el) el.remove(); S.key = null; return; }
    const key = T.join(",");
    if (el && S.key === key) return;
    const fix = t => { let ch = false; const o = t.replace(/rgba?\((\d+), (\d+), (\d+)(?:, ([\d.]+))?\)/g, (m, r, g, b, a) => { const c = conv(r, g, b, a, T); if (c) { ch = true; return c; } return m; }); return ch ? o : null; };
    const out = [];
    const walk = (rules, into) => {
      for (const ru of rules) {
        if (ru.cssRules && !ru.selectorText) {
          if (ru.conditionText) { const inner = []; walk(ru.cssRules, inner); if (inner.length) into.push(`@media ${ru.conditionText}{${inner.join("")}}`); }
          continue;
        }
        if (!ru.style || !ru.selectorText || /lxhud|\.bg::|kap|skacc|lxpick|nk-|srcb|\.rad|\.dire/i.test(ru.selectorText)) continue;
        let decl = "";
        for (let i = 0; i < ru.style.length; i++) {
          const p = ru.style[i], v = ru.style.getPropertyValue(p), f = fix(v);
          if (f) decl += `${p}:${f}${ru.style.getPropertyPriority(p) ? " !important" : ""};`;
        }
        if (decl) into.push(`${ru.selectorText}{${decl}}`);
      }
    };
    for (const sh of document.styleSheets) {
      if (sh.ownerNode && sh.ownerNode.id == "skfix") continue;
      try { walk(sh.cssRules, out); } catch (e) { }
    }
    if (!el) { el = document.createElement("style"); el.id = "skfix"; document.head.appendChild(el); }
    el.textContent = out.join("\n");
    S.key = key;
  }

  const WXI = {
    sun: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6"/>',
    moon: '<path d="M20 14.5A8 8 0 019.5 4a8 8 0 1010.5 10.5z"/>',
    "cloud-sun": '<path d="M8 6.5a4 4 0 017.4 1"/><path d="M7 19h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 19z"/>',
    cloud: '<path d="M7 19h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 19z"/>',
    fog: '<path d="M4 9h16M3 13h18M5 17h14"/>',
    drizzle: '<path d="M7 15h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 15z"/><path d="M9 18v1.5M13 18v1.5M17 18v1.5"/>',
    rain: '<path d="M7 14h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 14z"/><path d="M8.5 17l-1 3M12.5 17l-1 3M16.5 17l-1 3"/>',
    snow: '<path d="M7 14h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 14z"/><path d="M9 18h.01M12 20h.01M15 18h.01"/>',
    storm: '<path d="M7 14h10a4 4 0 00.4-8 5.5 5.5 0 00-10.6 1.5A3.3 3.3 0 007 14z"/><path d="M12.5 14l-2 4h3l-2 4"/>'
  };
  const MON = ["янв", "фев", "мар", "апр", "мая", "июн", "июл", "авг", "сен", "окт", "ноя", "дек"], WD = ["вс", "пн", "вт", "ср", "чт", "пт", "сб"];
  let WX = null, wxT = 0, wxBusy = false;
  async function wxLoad(force) {
    if (wxBusy || typeof api !== "function") return;
    if (!force && WX && Date.now() - wxT < 10 * 60 * 1000) return;
    wxBusy = true;
    try { WX = await api("weather"); wxT = Date.now(); } catch (e) { WX = { err: String(e && e.message || e) }; wxT = Date.now() - 8 * 60 * 1000; }
    wxBusy = false; clock();
  }
  function wxHtml() {
    if (!S.c.weather) return "";
    if (!WX) return '<span class="skwx">…</span>';
    if (WX.need_city) return '<span class="skwx" title="Укажи город: Настройки → Игра и вид → Свой стиль">погода?</span>';
    if (WX.err) return "";
    const t = (WX.t > 0 ? "+" : WX.t < 0 ? "−" : "") + Math.abs(WX.t) + "°";
    return `<span class="skwx" title="${WX.text}, ощущается ${WX.feels > 0 ? "+" : ""}${WX.feels}°, ветер ${WX.wind} м/с"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${WXI[WX.icon] || WXI.cloud}</svg>${t}</span>`;
  }
  function clock() {
    const els = document.querySelectorAll(".skclk");
    if (!els.length) return;
    const d = new Date(), p = n => String(n).padStart(2, "0");
    const html = `<span class="sktm">${p(d.getHours())}<b>:${p(d.getMinutes())}</b>${S.c.sec ? `<i>:${p(d.getSeconds())}</i>` : ""}</span>`
      + (S.c.date ? `<span class="skdt">${WD[d.getDay()]}, ${d.getDate()} ${MON[d.getMonth()]}</span>` : "") + wxHtml();
    els.forEach(e => { if (e.innerHTML !== html) e.innerHTML = html; });
    if (S.c.weather) wxLoad(false);
  }

  /** lux: 0/1/2, c: свой стиль, light: выбрана светлая тема (в «Люксе» всегда тёмная) */
  function apply(lux, c, light) {
    const B = document.body;
    if (!B) return;
    c = Object.assign({}, DEF, c || {});
    S.c = c; S.lux = +lux || 0;
    if (light !== undefined) B.classList.toggle("light", !!light && !S.lux);
    else if (S.lux) B.classList.remove("light");
    const acc = c.accent == "auto" ? (S.lux ? ACC.white : ACC.ice) : (ACC[c.accent] || ACC.ice);
    B.style.setProperty("--acc", acc.join(","));
    B.style.setProperty("--glow", (Math.max(0, Math.min(100, +c.glow)) / 100).toFixed(2));
    B.style.setProperty("--glass", (Math.max(0, Math.min(100, +c.glass)) / 100).toFixed(2));
    for (const r of ["soft", "round", "sharp"]) B.classList.toggle("sk-r-" + r, c.radius == r);
    B.style.setProperty("--wr", ({ sharp: 8, soft: 14, round: 22 }[c.radius] || 14) + "px");
    B.classList.toggle("sk-light", !!light && !S.lux);
    for (const f of ["thin", "regular", "wide"]) B.classList.toggle("sk-f-" + f, c.font == f);
    B.classList.toggle("sk-nogrid", !c.grid);
    B.classList.toggle("sk-clock", !!c.clock);
    B.classList.toggle("sk-round", !!c.round);
    B.classList.toggle("sk-nohudbar", !c.hudbar);
    B.classList.toggle("sk-nohudfloat", !c.hudfloat);
    B.classList.toggle("sk-accent", c.accent != "auto");
        recolor(S.lux || (c.accent != "auto" && c.accent != "ice") ? acc : null);
    if (!S.timer) S.timer = setInterval(clock, 1000);
    clock();
  }

  window.DCSkin = { apply, DEF, ACC, clock, get: () => S.c, weather: () => wxLoad(true) };
})();
