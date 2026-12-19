// list-carousel (Graham, 19 Dec 2026: "100 of x to do to your website, 10 of x to get da da da").
// A numbered list people save: a cover with the count in a pill over a wall of website phones, then up to
// 8 slides of 3 to 6 numbered items (a short name, one plain line, a small picture), then a call to action.
//
// data.hook      "25 things to fix on your motel website": it must start with the count, and the count must
//                equal the number of items shown. The count goes in the pill, the rest beside it.
// data.hookSub   optional line under the title
// data.audience  the reader, in the chip (extras.js)
// data.cover     { bg: ink | blue | paper | amber, screens: ["wattlecreek-after", ...] } the phones on the cover
// data.groups    [{ title, items: [{ name, why, visual? }] }], numbering runs on across the slides
//   visual       { screen: "<screens/ name>", focus: "<block id>", zoom?, at?: [x, y] } a crop of that block,
//                or { icon: "<name>" } (ICONS below)
// data.cta       a preset name, an object like the other carousels' ({kicker, headline, sub, label, url}), or
//                left out: "Comment AUDIT." with prycedigital.com/audit in the box. With mode "save" or "follow"
//                ({mode, headline, sub}) the last slide is that line alone: no comment word, no link box
// data.footer    the small note at the foot of every slide
// render.py puts every screen the spec names in data.screens ({name: screen}).
(function () {
  const K = window.KIT, esc = K.esc;
  const MAX_SLIDES = 10; // publish/instagram.py MAX_CAROUSEL_ITEMS and publish/facebook.py MAX_PHOTOS
  const BGS = ["ink", "blue", "paper", "amber"];
  const DEFAULT_CTA = { kicker: "Want yours checked?", headline: "Comment AUDIT.", sub: "I’ll send you a link for a free homepage review. Plain English, no obligation.", label: "Or go straight to", url: "prycedigital.com/audit" };
  const st = (d, w = 2) => `fill="none" stroke="currentColor" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" d="${d}"`;
  const ICONS = {
    phone: `<path ${st("M7 3h3l1.5 4.5-2 1.5a12 12 0 005.5 5.5l1.5-2L21 14v3a3 3 0 01-3 3A15 15 0 014 6a3 3 0 013-3z")}/>`,
    price: `<path ${st("M3 12.5V4h8.5l9 9-8.5 8.5-9-9z")}/><circle cx="8" cy="9" r="1.6" fill="currentColor"/>`,
    calendar: `<path ${st("M4 6h16v14H4zM4 10h16M8 3v5M16 3v5")}/>`,
    clock: `<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path ${st("M12 7v5l3.5 2")}/>`,
    photo: `<path ${st("M3 6h18v13H3zM3 16l5-5 4 4 3-3 6 6")}/><circle cx="16" cy="10" r="1.5" fill="currentColor"/>`,
    pin: `<path ${st("M12 21s-7-6.2-7-11a7 7 0 0114 0c0 4.8-7 11-7 11z")}/><circle cx="12" cy="10" r="2.4" fill="none" stroke="currentColor" stroke-width="2"/>`,
    star: `<path ${st("M12 3.5l2.6 5.4 5.9.8-4.3 4.1 1 5.8-5.2-2.8-5.2 2.8 1-5.8-4.3-4.1 5.9-.8z")}/>`,
    search: `<circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path ${st("M15.5 15.5L21 21")}/>`,
    bolt: `<path ${st("M13 2L4.5 13.5H11L10 22l8.5-11.5H12z")}/>`,
    chat: `<path ${st("M4 5h16v11H10l-5 4v-4H4z")}/>`,
    check: `<circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path ${st("M8 12.5l3 3 5-6")}/>`,
    tap: `<path ${st("M3 4h18v8H3z")}/><path ${st("M11 10l8.5 3.5-3.5 1.2L14.5 19z")}/>`,
    lock: `<path ${st("M5 11h14v10H5zM8 11V7.5a4 4 0 018 0V11")}/>`,
    list: `<path ${st("M9 6h11M9 12h11M9 18h11")}/><circle cx="4.5" cy="6" r="1.4" fill="currentColor"/><circle cx="4.5" cy="12" r="1.4" fill="currentColor"/><circle cx="4.5" cy="18" r="1.4" fill="currentColor"/>`,
    words: `<path ${st("M4 6h16M4 11h16M4 16h9")}/>`,
    mail: `<path ${st("M3 6h18v13H3zM3 7l9 7 9-7")}/>`,
    car: `<path ${st("M4 16V11l2-5h12l2 5v5zM4 16v3M20 16v3M4 11h16")}/><circle cx="7.5" cy="13.5" r="1.2" fill="currentColor"/><circle cx="16.5" cy="13.5" r="1.2" fill="currentColor"/>`,
    wrench: `<path ${st("M14.5 6.5a4 4 0 005 5L10 21l-3-3 9.5-9.5a4 4 0 01-2-2z")}/><path ${st("M14.5 6.5L17 4")}/>`,
    shield: `<path ${st("M12 3l8 3v6c0 4.5-3.4 7.8-8 9-4.6-1.2-8-4.5-8-9V6z")}/><path ${st("M8.5 12l2.5 2.5 4.5-5")}/>`,
    map: `<path ${st("M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2zM9 4v14M15 6v14")}/>`,
    dog: `<path ${st("M5 9l2-4 3 2h4l3-2 2 4-1 6a6 6 0 01-12 0z")}/><circle cx="9.5" cy="11" r="1" fill="currentColor"/><circle cx="14.5" cy="11" r="1" fill="currentColor"/><path ${st("M11 15h2")}/>`,
    bed: `<path ${st("M3 18V7M3 13h18v5M21 13a4 4 0 00-4-4h-6v4")}/><circle cx="7" cy="10.5" r="1.6" fill="none" stroke="currentColor" stroke-width="2"/>`
  };
  const icon = (name, px) => `<svg width="${px}" height="${px}" viewBox="0 0 24 24">${ICONS[name] || ""}</svg>`;

  const words = t => String(t || "").trim().split(/\s+/).filter(Boolean).length;
  const groupsOf = d => (Array.isArray(d.groups) ? d.groups : []).map(g => ({ title: g.title || "", items: Array.isArray(g.items) ? g.items : [] }));
  const totalItems = d => groupsOf(d).reduce((n, g) => n + g.items.length, 0);
  const countOf = d => groupsOf(d).length + 2;
  // "25 things to fix..." -> ["25", "things to fix..."]
  function split(hook) { const m = /^\s*(\d+)\s+(.+)$/.exec(String(hook || "")); return m ? [m[1], m[2]] : null; }
  const screenOf = (d, name) => (d.screens || {})[String(name || "").replace(/^screens\//, "").replace(/\.json$/, "")];
  const bgClass = bg => bg === "blue" ? "band" : bg === "ink" ? "" : bg;
  const warn = msg => (window.__checks || []).push({ level: "warn", msg });
  const err = msg => (window.__checks || []).push({ level: "error", msg });

  function specChecks(d) {
    const gs = groupsOf(d), n = totalItems(d), sp = split(d.hook);
    if (!sp) err('List: data.hook must start with the count ("25 things to fix on your motel website")');
    else if (+sp[0] !== n) err(`List: the title says ${sp[0]} but the slides show ${n} items. The count must equal the items shown`);
    if (!gs.length) err("List: no data.groups");
    if (countOf(d) > MAX_SLIDES) err(`List: ${countOf(d)} slides. Instagram and Facebook take ${MAX_SLIDES} at most: a cover, up to ${MAX_SLIDES - 2} item slides and the last slide`);
    gs.forEach((g, k) => { if (g.items.length < 3 || g.items.length > 6) err(`List: slide ${k + 2} has ${g.items.length} items (3 to 6 a slide)`); });
    const cv = d.cover || {};
    if (cv.bg && !BGS.includes(cv.bg)) err(`Unknown cover bg "${cv.bg}" (use ${BGS.join(", ")})`);
    const names = Array.isArray(cv.screens) ? cv.screens : [];
    if (names.length < 4) warn("List cover: name at least 4 screens in data.cover.screens so the cover is a wall of real websites, not text on colour");
    names.forEach(nm => { if (!screenOf(d, nm)) err(`List cover: no screen "${nm}" in screens/`); });
    const pictured = gs.filter(g => g.items.some(it => it.visual && it.visual.screen)).length;
    if (gs.length && pictured * 2 < gs.length) warn(`List: only ${pictured} of ${gs.length} item slides show a website. Give at least half of them a visual ({"screen", "focus"})`);
  }

  function cover(d, total) {
    specChecks(d);
    const cv = d.cover || {}, bg = BGS.includes(cv.bg) ? cv.bg : "ink";
    const sp = split(d.hook) || ["", String(d.hook || "")];
    const aud = K.audHTML(d, bg === "ink" ? "light" : "dark");
    const names = (Array.isArray(cv.screens) ? cv.screens : []).filter(nm => screenOf(d, nm));
    // two rows of six small phones, tipped, running off the slide: the list's subject, shown not said
    const S = 0.5, cell = k => names.length ? K.phone(`lw${k}`, screenOf(d, names[k % names.length]), S) : "";
    const row = (from, extra) => `<div class="lwrow ${extra}">${Array.from({ length: 6 }, (_, k) => cell(from + k)).join("")}</div>`;
    const dots = Array.from({ length: total }, (_, k) => `<i class="${k ? "" : "on"}"></i>`).join("");
    return `<div class="slide v2 start lst lcover ${bgClass(bg)}">${K.head(1, total)}
      <div class="lctop${aud ? " hasaud" : ""}">${aud}
        <h1 class="lctitle"><span class="lpill bs">${esc(sp[0])}</span><span class="lrest bs" id="lrest" data-max-lines="3">${K.keep(sp[1])}</span></h1>
        ${d.hookSub ? `<p class="lcsub" data-max-lines="2">${esc(d.hookSub)}</p>` : ""}</div>
      <div class="lwall" id="lwall">${names.length ? row(0, "") + row(3, "b") : ""}</div>
      <div class="lswipe"><span class="ldots">${dots}</span><span class="lsw">Swipe <b>→</b></span></div></div>`;
  }

  function visualHTML(d, v, id) {
    if (!v || typeof v !== "object") return "";
    if (v.icon) {
      if (!ICONS[v.icon]) { err(`List: unknown icon "${v.icon}" (use ${Object.keys(ICONS).join(", ")})`); return ""; }
      return `<div class="lthumb ico">${icon(v.icon, 84)}</div>`;
    }
    if (!v.screen) return "";
    const sc = screenOf(d, v.screen);
    if (!sc) { err(`List: no screen "${v.screen}" in screens/`); return ""; }
    return `<div class="lthumb" id="${id}" data-focus="${esc(v.focus || "")}" data-zoom="${+v.zoom || 0}" data-at="${esc(JSON.stringify(Array.isArray(v.at) ? v.at : []))}"><div class="inner">${window.renderScreen(sc)}</div></div>`;
  }

  function itemSlide(d, i, total) {
    const gs = groupsOf(d), g = gs[i - 2], all = totalItems(d);
    const from = gs.slice(0, i - 2).reduce((n, x) => n + x.items.length, 0) + 1, to = from + g.items.length - 1;
    const n = g.items.length, dense = n >= 6 ? "n6" : n <= 3 ? "n3" : n === 4 ? "n4" : "n5";
    const segs = gs.map((x, k) => `<i class="${k < i - 2 ? "done" : k === i - 2 ? "on" : ""}" style="flex:${x.items.length}"></i>`).join("");
    const rows = g.items.map((it, k) => {
      if (words(it.name) > 5) warn(`Item ${from + k}: the name is ${words(it.name)} words (5 at most): "${it.name}"`);
      if (words(it.why) > 12) warn(`Item ${from + k}: the line is ${words(it.why)} words (12 at most): "${String(it.why).slice(0, 50)}"`);
      if (!String(it.name || "").trim() || !String(it.why || "").trim()) err(`Item ${from + k}: needs a name and one line of why`);
      return `<div class="lit"><span class="ln bs">${String(from + k).padStart(2, "0")}</span>
        <div class="lt"><span class="lname" data-max-lines="1">${esc(it.name)}</span><span class="lwhy tt" data-max-lines="${n <= 4 ? 3 : 2}">${esc(it.why)}</span></div>${visualHTML(d, it.visual, `lv${k}`)}</div>`;
    }).join("");
    return `<div class="slide v2 lst ${dense}">${K.head(i, total)}<div class="mid lmid">
      <div class="lhead"><div class="lprog"><span class="lrange bs">${from} to ${to}</span><span class="lof">of ${all}</span><span class="lbar">${segs}</span></div>
        <h2 class="is" data-max-lines="${n >= 5 ? 1 : 2}">${K.dotted(g.title)}</h2></div>
      <div class="litems">${rows}</div></div>${K.foot(d.footer || "Save this for later", "Swipe →")}</div>`;
  }

  window.FORMATS["list-carousel"] = {
    count: d => countOf(d),
    slide(d, i) {
      const total = countOf(d);
      if (i === 1) return cover(d, total);
      if (i === total) {
        // {mode: "save" | "follow", headline, sub}: a free last slide with no "Comment AUDIT" and no link box (the
        // same cta contract as the scene and race videos, extras.js endCta); anything else fills in from the default
        const free = d.cta && typeof d.cta === "object" && (d.cta.mode === "save" || d.cta.mode === "follow");
        const c = free ? (({ kicker, big }) => ({ kicker, headline: big, sub: "", ...d.cta }))(K.endCta({ mode: d.cta.mode }))
          : d.cta && typeof d.cta === "object" ? { ...DEFAULT_CTA, ...d.cta } : (K.CTA[d.cta] || DEFAULT_CTA);
        return K.ctaSlide(c, total, total, d.footer || "Save this for later", null, "dm");
      }
      return itemSlide(d, i, total);
    },
    // after fonts and photos are in: fit the cover title, hang the phone wall under it, aim each crop at its block
    place(d, i, checks) {
      const rest = document.getElementById("lrest"), wall = document.getElementById("lwall");
      if (rest) {
        // the count's pill is sized by its digits; the words give way until they sit in three lines beside it
        const pill = rest.previousElementSibling, lh = () => parseFloat(getComputedStyle(rest).lineHeight);
        pill.style.fontSize = (pill.textContent.length >= 3 ? 210 : 290) + "px";
        let px = 120; rest.style.fontSize = px + "px";
        while (px > 80 && Math.round(rest.getBoundingClientRect().height / lh()) > 3) { px -= 4; rest.style.fontSize = px + "px"; }
      }
      if (wall) {
        const top = document.querySelector(".lctop").getBoundingClientRect().bottom - document.querySelector(".slide").getBoundingClientRect().top;
        wall.style.top = Math.round(top + 84) + "px";
        if (top > 760) checks.push({ level: "error", msg: "List cover: the title block is too tall, the phones would be hidden. Shorten data.hook or drop data.hookSub" });
      }
      const mid = document.querySelector(".lmid"), hd = document.querySelector(".lst .s-head");
      if (mid && hd && mid.getBoundingClientRect().top < hd.getBoundingClientRect().bottom + 20)
        checks.push({ level: "error", msg: "List: too much on this slide, it runs into the top. Shorten the lines or move an item to another slide" });
      document.querySelectorAll(".lthumb[data-focus]").forEach(box => {
        const inner = box.firstElementChild, scr = inner.firstElementChild, focus = box.dataset.focus;
        const el = focus ? scr.querySelector(`[data-block="${CSS.escape(focus)}"]`) : scr;
        if (!el) { checks.push({ level: "error", msg: `List: no block "${focus}" in that screen` }); return; }
        const sr = scr.getBoundingClientRect(), r = el.getBoundingClientRect();
        const W = box.clientWidth, H = box.clientHeight;
        const x0 = r.left - sr.left, y0 = Math.max(0, r.top - sr.top), bw = r.width, bh = Math.min(844, r.bottom - sr.top) - y0;
        if (bh <= 4) { checks.push({ level: "error", msg: `List: block "${focus}" is off the bottom of that screen` }); return; }
        // the block's full width shows (a crop that cuts words off sideways looks like a mistake); zoom overrides
        const k = +box.dataset.zoom || Math.min(1.1, W / Math.min(390, bw + 24));
        const at = JSON.parse(box.dataset.at || "[]"), fx = at.length === 2 ? +at[0] : 0.5, fy = at.length === 2 ? +at[1] : (bh * k > H ? 0.3 : 0.5);
        const vw = W / k, vh = H / k;
        const x = Math.min(Math.max(0, x0 + bw * fx - vw / 2), Math.max(0, 390 - vw)), y = Math.min(Math.max(0, y0 + bh * fy - vh / 2), Math.max(0, 844 - vh));
        inner.style.transform = `translate(${(-x * k).toFixed(1)}px,${(-y * k).toFixed(1)}px) scale(${k.toFixed(3)})`;
      });
    },
    needsLabel: false
  };
  K.LIST = { ICONS: Object.keys(ICONS), MAX_SLIDES, DEFAULT_CTA };
})();
