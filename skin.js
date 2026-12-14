/* Dota Checker — общий «скин» для главного окна и всех окон поверх игры.
   Свой стиль: акцент, свечение, скругления, шрифт заголовков, часы, прозрачность панелей.
   Все голубые акценты из таблиц стилей перекрашиваются в выбранный цвет (в «Люксе» — в белый). */
(function () {
  const ACC = { white: [255, 255, 255], ice: [124, 211, 255], violet: [186, 164, 255], gold: [255, 208, 122], mint: [122, 232, 180], rose: [255, 132, 164] };
  const DEF = { accent: "auto", glow: 55, radius: "soft", font: "wide", grid: true, clock: true, sec: false, round: true, hudbar: true, hudfloat: true, glass: 70 };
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
        if (!ru.style || !ru.selectorText || /lxhud|\.bg::|kap/i.test(ru.selectorText)) continue;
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

  function clock() {
    const els = document.querySelectorAll(".skclk");
    if (!els.length) return;
    const d = new Date(), p = n => String(n).padStart(2, "0");
    const html = `${p(d.getHours())}<b>:${p(d.getMinutes())}</b>${S.c.sec ? `<i>:${p(d.getSeconds())}</i>` : ""}`;
    els.forEach(e => { if (e.innerHTML !== html) e.innerHTML = html; });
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
    for (const f of ["thin", "regular", "wide"]) B.classList.toggle("sk-f-" + f, c.font == f);
    B.classList.toggle("sk-nogrid", !c.grid);
    B.classList.toggle("sk-clock", !!c.clock);
    B.classList.toggle("sk-round", !!c.round);
    B.classList.toggle("sk-nohudbar", !c.hudbar);
    B.classList.toggle("sk-nohudfloat", !c.hudfloat);
    B.classList.toggle("sk-accent", c.accent != "auto");
    const light2 = B.classList.contains("light");
    recolor(S.lux || (c.accent != "auto" && c.accent != "ice" && !light2) ? acc : null);
    if (!S.timer) S.timer = setInterval(clock, 1000);
    clock();
  }

  window.DCSkin = { apply, DEF, ACC, clock, get: () => S.c };
})();
