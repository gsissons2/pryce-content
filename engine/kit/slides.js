// Slide frames for each format, marker placement and layout checks.
// boot(spec, params) builds one slide into #stage and resolves with the checks for that slide.
(function () {
  const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const LABEL = "Pryce Digital";
  const SLIDE_H = 1440; // 3:4 carousel slide height, as .slide in kit.css and SLIDE_H in render.py
  const CTA = {
    review: { kicker: "Is yours doing this?", headline: "We’ll show you what to fix first.", sub: "A free review of your homepage on a phone. Plain English, no obligation.", label: "Book a free review", url: "prycedigital.com/book" },
    bio: { kicker: "Is yours doing this?", headline: "Free homepage review.", sub: "Plain English, no obligation. Book it from the link in our bio.", label: "Book a free review", url: "Link in bio" },
    comment: { kicker: "Want this for yours?", headline: "Comment AUDIT.", sub: "We’ll send you a link for a free homepage review. Plain English, no obligation.", label: "Or book it", url: "Link in bio" },
    save: { kicker: "Worth keeping", headline: "Save this. Check your site tonight.", sub: "Want a second pair of eyes? Free homepage review, link in bio.", label: "Free homepage review", url: "Link in bio" },
    redesign: { kicker: "Want one of these?", headline: "We redesign one homepage a week. Free.", sub: "Send us your link. You see it first, before anything gets posted.", label: "Send your link", url: "studio@prycedigital.com" }
  };

  const head = (num, total) => `<div class="s-head mono"><span>Pryce Digital</span><span>${String(num).padStart(2, "0")} / ${String(total).padStart(2, "0")}</span></div>`;
  const foot = (l, r) => `<div class="s-foot"><div class="s-rule"></div><div class="s-foot-row mono"><span>${esc(l)}</span><span>${esc(r)}</span></div></div>`;

  // phone: a photoreal frame rendered in three.js (engine/phone3d, img/frame-*.png) laid over the live screen.
  // The .bezel box keeps its old size (screen + 10px) so every layout stays put; the frame image is larger
  // and hangs over it. The frame has the island, so no HTML island.
  function phone(id, screen, s) {
    const W = Math.round(390 * s), H = Math.round(844 * s), r = Math.round(55 * s);
    return `<div class="bezel" id="${id}" style="--s:${s};width:${W + 20}px;height:${H + 20}px;border-radius:${r + 10}px">
      <div class="scr" style="width:${W}px;height:${H}px;border-radius:${r}px" data-s="${s}">
        <div style="position:absolute;left:0;top:0;transform:scale(${s});transform-origin:0 0">${renderScreen(screen)}</div>
      </div></div>`;
  }

  // the site's headline motif (prycedigital, Dec 2026): a Gloock headline ends on a full stop in the brand blue
  function dotted(t) {
    const e = esc(t || "");
    if (/\.$/.test(e)) return e.slice(0, -1) + '<span class="dot">.</span>';
    return /[A-Za-z0-9’']$/.test(e) ? e + '<span class="dot">.</span>' : e;
  }
  function callouts(kicker, title, items) {
    return `<div class="col"><div class="col-h"><span class="kick mono">${esc(kicker)}</span><h2 class="is" data-max-lines="3">${dotted(title)}</h2></div>
      <div class="list">${items.map((it, i) => `<div class="item"><span class="n bs">${String(i + 1).padStart(2, "0")}</span><div class="t"><span class="tt" data-max-lines="2">${esc(it.title)}</span><span class="tb" data-max-lines="3">${esc(it.body)}</span></div></div>`).join("")}</div></div>`;
  }

  // ---------- design 2 (Dec 2026) ----------
  const keep = t => esc(t).replace(/(\S+-\S+)/g, '<span style="white-space:nowrap">$1</span>');
  const isV2 = spec => ((spec && spec.design) || 2) >= 2;
  const cls = (extra) => `slide v2${extra ? " " + extra : ""}`;
  const pick = (items, k) => items[Math.min(Math.max(k || 0, 0), items.length - 1)];
  function closeup(d) {
    const c = d.closeup || {};
    const b = pick(d.before.items, c.before), a = pick(d.after.items, c.after);
    // closeup.beforeTitle/afterTitle relabel the cards when beforeMark/afterMark crop a different block
    return { b: c.beforeTitle ? { ...b, title: c.beforeTitle } : b, a: c.afterTitle ? { ...a, title: c.afterTitle } : a, title: c.title, kicker: c.kicker };
  }
  // with a share line (design 2 redesign decks), the share ask is the headline and the booking line drops
  // to the sub: people who won't buy can still send it on, and the box keeps the booking route
  const SHARE_SUB = { review: "Want yours checked? Free homepage review at prycedigital.com/book.", comment: "Want yours checked? Comment AUDIT." };
  function ctaSlide(c, num, total, footL, share, ctaKey, extra) {
    const kicker = share ? (c.shareKicker || "Know one?") : c.kicker, headline = share || c.headline;
    const sub = share ? (c.shareSub || SHARE_SUB[ctaKey] || "Want yours checked? It’s free, in plain English, no obligation.") : c.sub;
    return `<div class="${cls("band")}">${head(num, total)}<div class="cta${share ? " shared" : ""}"><div class="t"><span class="kick mono">${esc(kicker)}</span><h2 class="is" data-max-lines="${share ? 4 : 3}" style="font-size:${share ? 84 : 104}px">${dotted(headline)}</h2><p class="sub" data-max-lines="${c.url ? 2 : 4}" style="font-size:${c.url ? 38 : 44}px">${esc(sub)}</p></div>
      ${extra || ""}${c.url ? `<div class="card"><span class="mono">${esc(c.label)}</span><span class="u bs">${esc(c.url)}</span></div>` : ""}</div>${foot(footL, "prycedigital.com")}</div>`;
  }
  // covers vary so the grid never repeats itself: data.cover = {layout, bg, mark}
  //   layout: phone (straight phone, ringed problem) | tilt (big angled phone) | pair (usual and redesign phones, angled)
  //           | crop (one huge crop of the problem, hook at the bottom) | type (big type, small phone peeking in)
  //   bg: ink | blue | paper | amber. mark: which block of the usual homepage the cover shows (default: the Up close problem)
  const COVER_LAYOUTS = ["phone", "tilt", "pair", "crop", "type"], COVER_BGS = ["ink", "blue", "paper", "amber"];
  function coverOf(d) {
    const c = d.cover || {}, layout = COVER_LAYOUTS.includes(c.layout) ? c.layout : "phone";
    const bg = COVER_BGS.includes(c.bg) ? c.bg : (layout === "type" ? "blue" : "ink");
    if (c.layout && !COVER_LAYOUTS.includes(c.layout)) (window.__checks || []).push({ level: "error", msg: `Unknown cover layout "${c.layout}" (use ${COVER_LAYOUTS.join(", ")})` });
    if (c.bg && !COVER_BGS.includes(c.bg)) (window.__checks || []).push({ level: "error", msg: `Unknown cover bg "${c.bg}" (use ${COVER_BGS.join(", ")})` });
    return { layout, bg, mark: c.mark || closeup(d).b.mark, amark: c.afterMark || closeup(d).a.mark, sub: !!c.sub };
  }
  function coverV2(d, total) {
    const cv = coverOf(d), bgc = cv.bg === "blue" ? "band" : cv.bg === "ink" ? "" : cv.bg;
    // strict audit round 7: data.banner false drops the "Website redesign" pill so the reader (in the hook) leads the cover
    // data.audience: the reader named in a chip above everything else on the cover (extras.js)
    const aud = window.KIT.audHTML(d, cv.bg === "paper" ? "dark" : "light");
    const hook = (extra, sub = true) => `<div class="hook2 ${extra}${aud ? " hasaud" : ""}">${aud}${d.banner === false ? "" : `<div class="rbanner"><span class="is it">Website redesign</span><span class="mono">${esc(d.bannerSub || "How we’d fix it")}</span></div>`}<h1 class="bs" data-max-lines="${extra === "big" || d.banner === false ? 4 : 3}">${keep(d.hook)}</h1>${sub && d.hookSub ? `<p class="sub" data-max-lines="2">${esc(d.hookSub)}</p>` : ""}</div>`;
    const open = `<div class="${cls(`start cover-${cv.layout} ${bgc}`.trim())}">${head(1, total)}`;
    if (cv.layout === "pair") return open + hook(cv.sub ? "withsub" : "", !!cv.sub) +
      `<div class="pair"><div class="p b"><span class="chip b">${esc(d.beforeLabel || "The usual homepage")}</span>${phone("ph0", d.before.screen, 1.12)}</div><div class="p a"><span class="chip a">Redesign</span>${phone("ph1", d.after.screen, 1.12)}</div></div></div>`;
    if (cv.layout === "crop") return open +
      `<div class="covcrop${aud ? " hasaud" : ""}">${aud}<span class="chip b">${esc(d.beforeLabel || "The usual homepage")}</span><div class="crop" id="cvc" style="--tone:var(--warn)"></div></div>` + hook("low").replace(aud || "\u0000", "") + `</div>`;
    if (cv.layout === "type") return open + hook("big", false) +
      `<div class="covph peek"><span class="chip b">${esc(d.beforeLabel || "The usual homepage")}</span>${phone("ph0", d.before.screen, 1.3)}</div></div>`;
    return open + hook("") + `<div class="covph${cv.layout === "tilt" ? " tilt" : ""}"><span class="chip b">${esc(d.beforeLabel || "The usual homepage")}</span>${phone("ph0", d.before.screen, cv.layout === "tilt" ? 2.05 : 2)}</div></div>`;
  }
  function redesignV2(d, i) {
    const total = 6;
    // order: 1 cover, 2 up close, 3 old site, 4 redesign, 5 side by side, 6 call to action
    if (i === 1) return coverV2(d, total);
    if (i === 3 || i === 4) {
      const side = i === 3 ? d.before : d.after;
      // the site's product panel: the redesign phone sits on the grainy 2905 sweep; the old site stays on plain ink
      const ph = i === 4 ? `<div class="ppanel">${phone("ph", side.screen, 1.1)}</div>` : phone("ph", side.screen, 1.1);
      return `<div class="${cls(i === 3 ? "warn" : "sv")}">${head(i, total)}<div class="mid">${ph}${callouts(i === 3 ? (d.beforeLabel || "The usual homepage") + " · what’s wrong" : "Redesign · what changed", side.title, side.items)}</div>${foot(d.footLabel || "Website redesign", "Swipe →")}</div>`;
    }
    if (i === 2) {
      const c = closeup(d);
      if (!d.closeup) (window.__checks || []).push({ level: "warn", msg: "No data.closeup: pick the before problem and after fix for the Up close slide" });
      // Graham 8 Dec ("still weak"): rebuilt to the site's card system: the old block on a dull ink card, the fix on
      // the site's grainy 2905 product panel, each with a big serif label, filling the slide
      return `<div class="${cls("uc")}">${head(2, total)}<div class="close"><div class="col-h"><span class="kick mono">${esc(c.kicker || "Up close")}</span><h2 class="is" data-max-lines="2">${dotted(c.title || "The change that matters most")}</h2></div>
        <div class="ucard old"><div class="uh"><span class="pill b">${esc(d.beforeLabel || "The usual homepage")}</span><span class="is ut" data-max-lines="1">${dotted(c.b.title)}</span></div><div class="crop" id="cb"></div></div>
        <div class="ucard new"><div class="uh"><span class="pill a">Redesign</span><span class="is ut" data-max-lines="1">${dotted(c.a.title)}</span></div><div class="crop" id="ca"></div></div>
        </div>${foot(d.footLabel || "Website redesign", "Swipe →")}</div>`;
    }
    if (i === 5 && d.money) {
      const m = d.money, sv = m.survey;
      // real proof (engine/scan.py): a counted survey of real local homepages, numbers from assets/proof/scan-*/result.json
      const survey = sv ? `<div style="display:flex;flex-direction:column;gap:18px;padding:36px 40px;border-radius:28px;background:#F5B841;color:#0B0B0B">
          <span class="bs" style="font-size:150px;line-height:.85;white-space:nowrap">${esc(sv.value)}</span>
          <div style="display:flex;flex-direction:column;gap:8px;min-width:0"><span data-max-lines="3" style="font:600 36px/1.2 Geist,system-ui,sans-serif">${esc(sv.body)}</span><span data-max-lines="1" style="font:400 22px/1.3 Geist,system-ui,sans-serif;opacity:.7">${esc(sv.foot || "")}</span></div></div>` : "";
      return `<div class="${cls()}">${head(5, total)}<div class="mid" style="display:flex;flex-direction:column;gap:${sv ? 30 : 44}px;justify-content:center;align-items:stretch;width:100%">
        ${survey}<div style="display:flex;flex-direction:column;gap:22px"><span class="kick mono" style="font-size:32px">${esc(m.kicker || "")}</span>${m.title ? `<h2 class="is" data-max-lines="2" style="font-size:${sv ? 68 : 88}px;line-height:1">${dotted(m.title)}</h2>` : ""}</div>
        <div style="display:flex;flex-direction:column;gap:22px">${m.rows.map(r => `<div style="display:flex;justify-content:space-between;align-items:center;gap:30px;padding:${sv ? "22px 36px" : "34px 40px"};border-radius:28px;${r.good ? "background:var(--acc);color:#0B0B0B" : "background:rgba(255,255,255,.06);color:var(--fg)"}">
          <div style="display:flex;flex-direction:column;gap:10px"><span style="font:600 38px/1.1 Geist,system-ui,sans-serif">${esc(r.label)}</span><span style="font:400 28px/1.3 Geist,system-ui,sans-serif;opacity:.75">${esc(r.note || "")}</span></div>
          <span class="bs" style="font-size:${sv ? 96 : 120}px;line-height:.9;white-space:nowrap">${esc(r.value)}</span></div>`).join("")}</div>
        ${m.foot ? `<p style="font:400 32px/1.35 Geist,system-ui,sans-serif;color:var(--soft);margin:0">${esc(m.foot)}</p>` : ""}</div>${foot(d.footLabel || "Website redesign", "Swipe →")}</div>`;
    }
    if (i === 5) return `<div class="${cls()}">${head(5, total)}<div class="sbs">
      <div class="c"><div class="lbl"><span class="mono" style="color:var(--warn)">${esc(d.beforeLabel || "The usual homepage")}</span><span class="stat" data-max-lines="2">${esc(d.before.stat)}</span></div>${phone("ph0", d.before.screen, 0.98)}</div>
      <div class="c a ppanel"><div class="lbl"><span class="mono">Redesign</span><span class="stat" data-max-lines="2">${esc(d.after.stat)}</span></div>${phone("ph1", d.after.screen, 0.98)}</div>
      </div>${foot(d.footLabel || "Website redesign", "Swipe →")}</div>`;
    const c = typeof d.cta === "object" ? d.cta : CTA[d.cta || "review"];
    // strict audit round 3: show what the free screen recording looks like (their site, on a phone, recording)
    if (c.dm) {
      const rec = c.rec === false ? "" : `<div class="recx" style="display:flex;gap:44px;align-items:center">
        <div style="position:relative;flex:none">${phone("phr", d.before.screen, 0.5)}</div>
        <ul style="list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:22px;font:500 34px/1.25 Geist,system-ui,sans-serif"><li><span style="display:inline-block;background:#E5484D;color:#fff;font:600 26px/1 Geist,system-ui,sans-serif;padding:12px 18px;border-radius:12px">● REC 1:52</span></li>${(c.gets || ["Your site, recorded on a phone", "Where people get stuck", "The first thing I’d fix"]).map(g => `<li style="display:flex;gap:14px"><span style="opacity:.55">→</span><span>${esc(g)}</span></li>`).join("")}</ul></div>`;
      return ctaSlide(c, 6, total, LABEL, null, "dm", rec);
    }
    if (!d.share) (window.__checks || []).push({ level: "warn", msg: "No data.share: add a share line for the last slide (\"Send this to a roofer whose number you can't tap.\")" });
    return ctaSlide(d.shareKicker ? { ...c, shareKicker: d.shareKicker } : c, 6, total, LABEL, d.share, typeof d.cta === "string" ? d.cta : "review");
  }

  // zoomed crop of one block of a phone screen, centred, clamped to the screen
  // cover: one big straight phone of the old site, scrolled so the problem block shows, ringed in amber
  function placeCover(mark, checks, id = "ph0", tone = "warn") {
    const ph = document.getElementById(id); if (!ph) return;
    const scr = ph.querySelector(".scr"), inner = scr.firstElementChild, s = parseFloat(scr.dataset.s);
    const el = scr.querySelector(`[data-block="${CSS.escape(mark || "")}"]`);
    if (!el) { checks.push({ level: "error", msg: `Cover: no block "${mark}" in the before screen` }); return; }
    const sr = scr.getBoundingClientRect(), r = el.getBoundingClientRect();
    const visible = (SLIDE_H - sr.top) / s; // screen px that show above the slide's bottom edge
    const top = (r.top - sr.top) / s, h = r.height / s;
    let dy = Math.max(0, top - Math.max(60, (visible - h) / 2));
    dy = Math.min(dy, 844 - visible);
    inner.style.transform = `translateY(${-dy * s}px) scale(${s})`;
    if (dy > 0) {
      // scrolled: keep a status bar strip in the page colour so content slides under it, like a real phone
      const bar = document.createElement("div"); bar.className = "covbar";
      bar.style.height = `${50 * s}px`; bar.style.background = getComputedStyle(inner.firstElementChild).backgroundColor;
      bar.innerHTML = `<span style="font:600 ${17 * s}px/1 Inter,sans-serif;position:absolute;left:${42 * s}px;top:${18 * s}px;color:${getComputedStyle(inner.firstElementChild).color}">${(window.__feel || {}).clock || "10:12"}</span>`;
      scr.appendChild(bar);
    }
    const ring = document.createElement("div"); ring.className = `covring ${tone}`;
    ring.style.left = `${r.left - sr.left - 12}px`; ring.style.top = `${(top - dy) * s - 12}px`;
    ring.style.width = `${r.width + 24}px`; ring.style.height = `${Math.min(h * s + 24, SLIDE_H - sr.top - (top - dy) * s - 20)}px`;
    scr.appendChild(ring);
  }
  function placeCrops(cropMap, d, checks, budget = 560) {
    if (cropMap.__cover) {
      const cv = cropMap.__cover;
      if (cv.layout === "crop") { placeCrops({ cvc: { screen: "before", mark: cv.mark } }, d, checks, d.audience ? 470 : 510); return; } // +80 for the 1440px slide
      placeCover(cv.mark, checks);
      if (cv.layout === "pair") placeCover(cv.amark, checks, "ph1", "acc");
      // Cover phones are posed in 3D: render.py photographs the flat screen, renders a real phone at this pose
      // (engine/phone3d/phone.html) and lays it over. If that fails it falls back to the flat 2D angles (.angled).
      // rx tips the top away, ry turns it, rz rolls it (degrees).
      const POSES = { phone: { rx: 10, ry: -12, rz: -3 }, tilt: { rx: 24, ry: -24, rz: -10 }, type: { rx: 16, ry: -22, rz: 10 } };
      const pose = (id, p) => { const b = document.getElementById(id); if (b) b.dataset.pose = JSON.stringify(p); };
      if (cv.layout === "pair") { pose("ph0", { rx: 12, ry: 20, rz: -5, dim: 1 }); pose("ph1", { rx: 12, ry: -20, rz: 4 }); }
      else pose("ph0", POSES[cv.layout] || POSES.phone);
      return;
    }
    const jobs = [];
    for (const [id, c] of Object.entries(cropMap)) {
      const box = document.getElementById(id); if (!box) continue;
      box.innerHTML = `<div class="inner">${renderScreen(d[c.screen].screen)}</div>`;
      const inner = box.firstChild, scr = inner.firstChild;
      const el = scr.querySelector(`[data-block="${CSS.escape(c.mark || "")}"]`);
      if (!el) { checks.push({ level: "error", msg: `Up close: no block "${c.mark}" in the ${c.screen} screen` }); continue; }
      const sr = scr.getBoundingClientRect(), r = el.getBoundingClientRect();
      const bw = box.clientWidth;
      // the block plus a little of the screen around it, kept inside the screen
      const x0 = Math.max(0, r.left - sr.left - 18), x1 = Math.min(390, r.right - sr.left + 18);
      const y0 = Math.max(0, r.top - sr.top - 8), y1 = Math.min(844, r.bottom - sr.top + 8);
      jobs.push({ box, inner, bw, clip: c.clip, x: x0, y: y0, w: x1 - x0, h: c.clip ? Math.min(y1 - y0, c.clip) : y1 - y0 });
    }
    // every window is the full panel width (Graham 8 Dec: narrow crops looked odd). Each shows its block as large as
    // the height budget allows; when that means zooming out, the window takes in more of the screen around the block
    // instead of shrinking, and if the screen runs out of width the window crops top and bottom around the block.
    // Up close cards: the crops take all the height left between the headline and the footer (no empty bottom third).
    // Each block shows as large as the card width allows; leftover height shows more of the page above and below it.
    const uc = jobs[0] && jobs[0].box.closest(".uc");
    if (uc) {
      jobs.forEach(j => { j.box.style.height = "0px"; });
      const cl = uc.querySelector(".close"), ft = uc.querySelector(".s-foot"), hd = uc.querySelector(".s-head");
      const room = ft.getBoundingClientRect().top - hd.getBoundingClientRect().bottom - cl.getBoundingClientRect().height - 110;
      // each card gets an even share of the room, so one tall block can't shrink the other card's crop
      const share = room / jobs.length;
      for (const j of jobs) { j.k = Math.min(j.bw / j.w, 2.4, share / j.h); j.extra = Math.max(0, share - j.h * j.k); }
      for (const j of jobs) {
        const k = j.k, extra = j.extra, W = Math.round(Math.min(j.bw, 390 * k));
        const want = j.h + extra / k, y = Math.max(0, Math.min(844 - want, j.y - (want - j.h) * (j.clip ? 1 : 0.45))), hh = Math.min(want, 844);
        const vw = W / k, cx = j.x + j.w / 2, x = Math.min(Math.max(0, cx - vw / 2), 390 - vw);
        j.box.style.width = `${W}px`; j.box.style.height = `${Math.round(hh * k)}px`;
        j.inner.style.transform = `translate(${-x * k}px,${-y * k}px) scale(${k})`;
      }
      return;
    }
    for (const j of jobs) j.k = Math.min(j.bw / j.w, 2.6);
    const sum = jobs.reduce((t, j) => t + j.h * j.k, 0), f = Math.min(1, budget / Math.max(sum, 1));
    for (const j of jobs) {
      // the whole block always shows (the problem must be readable); the window widens to as much of the screen
      // as the panel width allows, so a zoomed-out crop is wide rather than a narrow sliver
      const k = j.k * f, W = Math.round(Math.min(j.bw, 390 * k)), H = Math.round(j.h * k);
      const vw = W / k, cx = j.x + j.w / 2, x = Math.min(Math.max(0, cx - vw / 2), 390 - vw);
      j.box.style.width = `${W}px`; j.box.style.height = `${H}px`;
      j.inner.style.transform = `translate(${-x * k}px,${-j.y * k}px) scale(${k})`;
    }
  }

  const FORMATS = {
    "redesign-carousel": {
      count: (d, spec) => isV2(spec) ? 6 : 5,
      slide(d, i, spec) {
        if (isV2(spec)) return redesignV2(d, i);
        const total = 5;
        if (i === 1) return `<div class="slide start">${head(1, total)}
          <div class="hook"><span class="kick mono">Redesign</span><h1 class="bs" data-max-lines="3">${esc(d.hook)}</h1><p class="sub" data-max-lines="2">${esc(d.hookSub)}</p></div>
          <div class="hook-phone">${phone("ph", d.before.screen, 1.1)}</div></div>`;
        if (i === 2 || i === 3) {
          const side = i === 2 ? d.before : d.after;
          return `<div class="slide">${head(i, total)}<div class="mid">${phone("ph", side.screen, 1.1)}${callouts(i === 2 ? "Before" : "After", side.title, side.items)}</div>${foot(LABEL, "Swipe →")}</div>`;
        }
        if (i === 4) return `<div class="slide">${head(4, total)}<div class="sbs">
          <div class="c"><div class="lbl"><span class="mono" style="color:var(--dim)">Before</span><span class="stat">${esc(d.before.stat)}</span></div>${phone("ph0", d.before.screen, 0.95)}</div>
          <div class="c"><div class="lbl"><span class="mono" style="color:var(--acc)">After</span><span class="stat">${esc(d.after.stat)}</span></div>${phone("ph1", d.after.screen, 0.95)}</div>
          </div>${foot(LABEL, "Swipe →")}</div>`;
        const c = typeof d.cta === "object" ? d.cta : CTA[d.cta || "review"];
        return `<div class="slide">${head(5, total)}<div class="cta"><div class="t"><span class="kick mono">${esc(c.kicker)}</span><h2 class="is" data-max-lines="3">${esc(c.headline)}</h2><p class="sub" data-max-lines="2">${esc(c.sub)}</p></div>
          <div class="card"><span class="mono">${esc(c.label)}</span><span class="u bs">${esc(c.url)}</span></div></div>${foot(LABEL, "prycedigital.com")}</div>`;
      },
      marks(d, i, spec) {
        const o = isV2(spec) ? 1 : 0;
        if (i === 2 + o) return { ph: d.before.items };
        if (i === 3 + o) return { ph: d.after.items };
        return {};
      },
      crops(d, i, spec) {
        if (isV2(spec) && i === 1) return { __cover: coverOf(d) };
        if (!isV2(spec) || i !== 2) return {};
        const c = closeup(d);
        const cc = d.closeup || {};
        return { cb: { screen: "before", mark: cc.beforeMark || c.b.mark, clip: cc.beforeClip }, ca: { screen: "after", mark: cc.afterMark || c.a.mark, clip: cc.afterClip } };
      },
      needsLabel: false
    }
  };

  // ---------- stat carousel (ports of batch 1 posts 1 to 5) ----------
  const big = (v, maxPx) => Math.min(maxPx, Math.floor(900 / (Math.max(String(v).length, 1) * 0.76)));
  const STAT = {
    bignum: d => `<div style="display:flex;flex-direction:column;gap:48px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span>
      <h1 class="bs" style="display:flex;flex-direction:column;gap:8px;line-height:.88;letter-spacing:-.045em"><span data-anim="count" data-v="${esc(d.value)}" data-max-lines="1" style="font-size:${big(d.value, 420)}px;color:var(--acc);white-space:nowrap">${esc(d.value)}</span>${d.unit ? `<span data-max-lines="1" style="font-size:${big(d.unit, 140)}px;white-space:nowrap">${esc(d.unit)}</span>` : ""}</h1>
      <p data-max-lines="4" style="max-width:820px;font-size:48px;line-height:1.25;color:var(--soft);text-wrap:pretty">${esc(d.body)}</p></div>`,
    statement: d => `<div style="display:flex;flex-direction:column;gap:56px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span>
      <h2 class="is" data-max-lines="5" style="font-size:${Math.round((d.size || 96) * 1.12)}px;line-height:1.02;letter-spacing:-.035em">${esc(d.title)}</h2>
      ${d.facts ? `<div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:32px">${d.facts.map(f => `<div style="display:flex;flex-direction:column;gap:12px;padding-top:24px;border-top:1px solid var(--rule)"><span class="mono" style="font-size:22px;letter-spacing:.16em;color:var(--dim)">${esc(f.label)}</span><span data-max-lines="3" style="font-size:38px;line-height:1.25;color:var(--soft)">${esc(f.value)}</span></div>`).join("")}</div>` : ""}
      ${d.body ? `<p data-max-lines="4" style="font-size:40px;line-height:1.3;color:var(--soft);text-wrap:pretty">${esc(d.body)}</p>` : ""}</div>`,
    bars: d => {
      const max = d.max || Math.max(...d.bars.map(b => b.value)) * 1.08, tight = d.bars.length > 5, bh = tight ? 34 : 56;
      const mk = d.marker ? `<span style="position:absolute;left:${(d.marker.value / max * 100).toFixed(1)}%;top:-10px;bottom:-10px;border-left:3px dashed var(--fg);z-index:1"></span>` : "";
      return `<div style="display:flex;flex-direction:column;gap:${tight ? 44 : 64}px"><div style="display:flex;flex-direction:column;gap:24px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span><h2 class="is" data-max-lines="3" style="font-size:${tight ? 72 : 84}px;line-height:1;letter-spacing:-.035em">${esc(d.title)}</h2></div>
      <div style="position:relative;display:flex;flex-direction:column;gap:${tight ? 22 : 44}px">${d.bars.map(b => `<div style="display:flex;flex-direction:column;gap:${tight ? 8 : 14}px"><div class="mono" style="display:flex;justify-content:space-between;font-size:28px;font-weight:600;letter-spacing:.06em;text-transform:none"><span>${esc(b.label)}</span><span style="color:${b.highlight ? "var(--acc)" : "var(--fg)"}">${esc(b.display ?? b.value + (d.unit || ""))}</span></div>
        <div style="position:relative;height:${bh}px;width:100%;background:rgba(244,241,234,.06)">${mk}<div data-anim="grow" style="height:${bh}px;width:${Math.min(100, b.value / max * 100).toFixed(1)}%;background:${b.highlight ? "var(--acc)" : "var(--soft)"}"></div></div></div>`).join("")}
      ${d.marker ? `<div style="display:flex;align-items:center;gap:20px;padding-top:8px"><span style="width:56px;flex:none;border-top:3px dashed var(--fg)"></span><span data-max-lines="2" style="font-size:32px;line-height:1.3;color:var(--soft)">${esc(d.marker.note)}</span></div>` : ""}</div></div>`;
    },
    // real proof: one real Lighthouse run on a real homepage (engine/proof.py). The page shows only as a grey
    // mosaic and is never named; the numbers come straight from assets/proof/<slug>/result.json
    proofcard: d => {
      const src = (window.ASSET_ROOT || "../../assets/photos/") + "../proof/" + d.proof + "/final.jpg";
      const col = d.score < 50 ? "#D6453D" : d.score < 90 ? "#F5B841" : "#3DAA6A";
      return `<div style="display:flex;flex-direction:column;gap:48px"><div style="display:flex;flex-direction:column;gap:22px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span><h2 class="is" data-max-lines="3" style="font-size:${Math.round((d.size || 72) * 1.12)}px;line-height:1.02;letter-spacing:-.035em">${esc(d.title)}</h2></div>
      <div style="display:flex;gap:56px;align-items:center"><div style="flex:none;width:300px;aspect-ratio:9/17;border-radius:40px;border:10px solid #1d1d1d;box-shadow:0 0 0 2px rgba(244,241,234,.25);background:#ddd url('${src}') top/cover"></div>
      <div style="display:flex;flex-direction:column;gap:30px;min-width:0"><div style="display:flex;align-items:center;gap:24px"><span class="bs" style="font-size:190px;line-height:.85;color:${col}">${esc(d.score)}</span><span class="mono" style="font-size:26px;line-height:1.3;text-transform:none;color:var(--soft)">out of 100<br>Google’s phone test</span></div>
      ${d.rows.map(r => `<div style="display:flex;justify-content:space-between;gap:20px;padding-top:18px;border-top:1px solid var(--rule)"><span style="font-size:32px;color:var(--soft)">${esc(r.label)}</span><span style="font-size:32px;font-weight:600">${esc(r.value)}</span></div>`).join("")}</div></div>
      ${d.body ? `<p data-max-lines="3" style="font-size:28px;line-height:1.35;color:var(--dim)">${esc(d.body)}</p>` : ""}</div>`;
    },
    percent: d => {
      const total = d.dots || 20, on = Math.round((parseFloat(d.value) / 100) * total);
      return `<div style="display:flex;flex-direction:column;gap:48px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span>
      <h2 class="bs" data-anim="count" data-v="${esc(d.value)}" data-max-lines="1" style="white-space:nowrap;font-size:${big(d.value, 260)}px;line-height:.88;letter-spacing:-.045em">${esc(d.value)}</h2>
      <p data-max-lines="3" style="max-width:860px;font-size:52px;line-height:1.22;color:var(--soft);text-wrap:pretty">${esc(d.body)}</p>
      <div style="display:grid;grid-template-columns:repeat(${total},minmax(0,1fr));gap:10px;max-width:904px">${Array.from({ length: total }, (_, k) => `<span data-anim="dot" data-on="${k < on ? 1 : 0}" style="height:34px;background:${k < on ? "var(--acc)" : "rgba(244,241,234,.12)"}"></span>`).join("")}</div></div>`;
    },
    loading: d => `<div style="display:flex;align-items:center;gap:64px">
      <div style="flex:none;width:340px;height:680px;border:2px solid rgba(244,241,234,.3);border-radius:44px;padding:28px 22px;display:flex;flex-direction:column;gap:18px;background:#121212">
        <span style="align-self:center;width:96px;height:8px;border-radius:4px;background:rgba(244,241,234,.18)"></span><span style="height:220px;border-radius:10px;background:rgba(244,241,234,.08)"></span>
        <span style="height:26px;width:80%;border-radius:6px;background:rgba(244,241,234,.1)"></span><span style="height:26px;width:62%;border-radius:6px;background:rgba(244,241,234,.1)"></span><span style="height:26px;width:70%;border-radius:6px;background:rgba(244,241,234,.1)"></span>
        <span style="flex:1 1 auto"></span><span class="mono" style="height:64px;border:2px dashed rgba(244,241,234,.3);border-radius:8px;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:600;letter-spacing:.14em;color:var(--dim)">${esc(d.button || "Book now")}</span>
        <span class="mono" style="align-self:center;font-size:18px;letter-spacing:.12em;color:var(--acc);text-transform:none">${esc(d.status || "Still loading · 9.4 s")}</span></div>
      <div style="display:flex;flex-direction:column;gap:40px;min-width:0"><h2 class="is" data-max-lines="6" style="font-size:${Math.round((d.size || 56) * 1.15)}px;line-height:1;letter-spacing:-.035em">${esc(d.title)}</h2><p data-max-lines="5" style="font-size:34px;line-height:1.3;color:var(--soft)">${esc(d.body)}</p></div></div>`,
    list: d => `<div style="display:flex;flex-direction:column;gap:56px"><div style="display:flex;flex-direction:column;gap:24px"><span class="kick mono" style="font-size:26px">${esc(d.kicker)}</span><h2 class="is" data-max-lines="3" style="font-size:${Math.round((d.size || 96) * 1.12)}px;line-height:1.02;letter-spacing:-.04em">${esc(d.title)}</h2></div>
      <div style="display:flex;flex-direction:column">${d.items.map((it, i) => `<div style="display:grid;grid-template-columns:160px minmax(0,1fr);gap:24px;padding:36px 0;border-top:1px solid var(--rule);${i === d.items.length - 1 ? "border-bottom:1px solid var(--rule)" : ""}"><span class="bs" style="font-size:80px;line-height:.9;color:var(--acc)">${String(i + 1).padStart(2, "0")}</span><div style="display:flex;flex-direction:column;gap:10px"><span data-max-lines="2" style="font-size:44px;font-weight:600;line-height:1.15">${esc(it.title)}</span><span data-max-lines="3" style="font-size:32px;line-height:1.3;color:var(--soft)">${esc(it.body)}</span></div></div>`).join("")}</div></div>`
  };
  const statCover = d => !!d.hook;
  FORMATS["stat-carousel"] = {
    count: (d, spec) => d.slides.length + (isV2(spec) && statCover(d) ? 1 : 0),
    slide(d, i, spec) {
      if (isV2(spec)) return statV2(d, i);
      const total = d.slides.length, sl = d.slides[i - 1], last = i === total;
      if (sl.type === "cta") {
        const c = typeof sl.cta === "object" ? sl.cta : CTA[sl.cta || "review"];
        return `<div class="slide">${head(i, total)}<div class="cta"><div class="t"><span class="kick mono">${esc(c.kicker)}</span><h2 class="is" data-max-lines="3">${esc(c.headline)}</h2><p class="sub" data-max-lines="2">${esc(c.sub)}</p></div>
          <div class="card"><span class="mono">${esc(c.label)}</span><span class="u bs">${esc(c.url)}</span></div></div>${foot(sl.foot || d.footer || "", "prycedigital.com")}</div>`;
      }
      const body = STAT[sl.type] ? STAT[sl.type](sl) : `<p>Unknown slide type ${esc(sl.type)}</p>`;
      if (!STAT[sl.type]) (window.__checks || []).push({ level: "error", msg: `Unknown stat slide type ${sl.type}` });
      return `<div class="slide">${head(i, total)}<div class="mid" style="display:block">${body}</div>${foot(sl.foot || d.footer || "", last ? "prycedigital.com" : "Swipe →")}</div>`;
    },
    needsLabel: false
  };

  // Big Shoulders is condensed: the same hook needs about a third more size to carry the same weight as before
  const bsPx = px => Math.round(px * 1.32);
  const hookPx = t => { const n = String(t).length; return n <= 22 ? 128 : n <= 34 ? 112 : n <= 48 ? 96 : 84; };
  // Google's own PageSpeed bands as a dial: 0-49 poor (red), 50-89 needs improvement (amber), 90-100 good (green), needle at the value
  function gaugeSvg(g) {
    const R = 250, cx = 300, cy = 290, pt = (v, r = R) => { const a = Math.PI * (1 - v / 100); return [cx + r * Math.cos(a), cy - r * Math.sin(a)]; };
    const arc = (a, b, col) => { const [x1, y1] = pt(a), [x2, y2] = pt(b); return `<path d="M${x1.toFixed(1)} ${y1.toFixed(1)} A${R} ${R} 0 0 1 ${x2.toFixed(1)} ${y2.toFixed(1)}" stroke="${col}" stroke-width="48" fill="none"/>`; };
    const [nx, ny] = pt(g.needle != null ? g.needle : g.value, R - 70), [mx, my] = pt(g.mark || 90, R + 70);
    // strict audit round 7: the number sits under the pivot in its band's colour (64 printed over the red arc read as "failing")
    const v = parseFloat(g.value), col = isNaN(v) ? "currentColor" : v < 50 ? "#C2382F" : v < 90 ? "#B7790A" : "#2E8B57";
    const under = g.under !== false;
    return `<div style="position:relative;width:600px;height:${under ? 440 : 320}px;flex:none;zoom:${g.zoom || 1}"><svg width="600" height="320" viewBox="0 0 600 320" style="position:absolute;inset:0;overflow:visible">${arc(0, 49.4, "#D6453D")}${arc(50.6, 89.4, "#F5B841")}${arc(90.6, 100, "#3DAA6A")}
      <line x1="${cx}" y1="${cy}" x2="${nx.toFixed(1)}" y2="${ny.toFixed(1)}" stroke="currentColor" stroke-width="9" stroke-linecap="round"/><circle cx="${cx}" cy="${cy}" r="15" fill="currentColor"/></svg>
      <span style="position:absolute;left:${cx + R - 125}px;top:${cy + 22}px;width:150px;text-align:right;font:600 24px/1 Geist,sans-serif">${esc(g.markLabel || "Good: 90+")}</span>
      ${under ? `<span class="bs" style="position:absolute;left:0;right:0;top:${cy + 26}px;text-align:center;font-size:120px;line-height:1;color:${col}">${esc(g.value)}</span>`
        : `<span class="bs" style="position:absolute;left:${cx - 185}px;top:${cy - 128}px;font-size:120px;line-height:1;color:${col}">${esc(g.value)}</span>`}</div>`;
  }
  function statV2(d, i) {
    const off = statCover(d) ? 1 : 0, total = d.slides.length + off;
    const cbg = (d.cover || {}).bg || "blue";
    const clayout = (d.cover || {}).layout || "number";
    if (off && i === 1 && d.coverStat && (/\d\.\d/.test(String(d.coverStat.value)) || String(d.coverStat.value).length > 6))
      (window.__checks || []).push({ level: "warn", msg: `Cover number "${d.coverStat.value}" is hard to read as a grid thumbnail: use the result as a short whole number or "2 in 3" (never the sample size or a decimal)` });
    if (!["number", "type"].includes(clayout)) (window.__checks || []).push({ level: "error", msg: `Unknown stat cover layout "${clayout}" (use number or type)` });
    // type: the question huge, the study's number as a strip at the foot of the slide
    if (off && i === 1 && clayout === "type") return `<div class="${cls(`${cbg === "blue" ? "band" : cbg === "ink" ? "" : cbg} stype`)}">${head(1, total)}
      <div style="display:flex;flex-direction:column;gap:40px;margin-top:${d.audience ? 60 : 110}px">${window.KIT.audHTML(d, cbg === "paper" ? "dark" : "light", "audstat")}<span class="kick mono" style="font-size:26px">${esc(d.coverKicker || "From our study")}</span>
      <h1 class="bs" data-max-lines="5" style="font-size:${bsPx(Math.min(hookPx(d.hook) + 16, 132))}px;line-height:.92;letter-spacing:-.05em">${keep(d.hook)}</h1></div>
      ${d.coverStat ? `<div class="sstrip"><span class="bs" data-max-lines="1">${esc(d.coverStat.value)}</span><span class="mono" data-max-lines="2">${esc(d.coverStat.label || "")}</span></div>` : ""}
      ${foot(d.footer || "", "Swipe →")}</div>`;
    if (off && i === 1) return `<div class="${cls(cbg === "blue" ? "band" : cbg === "ink" ? "" : cbg)}">${head(1, total)}
      <div style="display:flex;flex-direction:column;gap:44px">${window.KIT.audHTML(d, cbg === "paper" ? "dark" : "light", "audstat")}<span class="kick mono" style="font-size:26px">${esc(d.coverKicker || "From our study")}</span>
      ${d.coverGauge ? gaugeSvg(d.coverGauge) : ""}
      ${d.coverStat ? `<div style="display:flex;flex-direction:column;gap:40px"><span class="bs" data-max-lines="1" style="font-size:${big(d.coverStat.value, 230)}px;line-height:.85;letter-spacing:-.05em;white-space:nowrap">${esc(d.coverStat.value)}</span><span class="mono" data-max-lines="2" style="font-size:26px;letter-spacing:.12em;line-height:1.3;color:var(--soft)">${esc(d.coverStat.label || "")}</span></div>` : ""}
      <h1 class="bs" data-max-lines="5" style="font-size:${bsPx(d.coverStat || d.coverGauge ? Math.min(hookPx(d.hook), 84) : hookPx(d.hook))}px;line-height:.92;letter-spacing:-.05em">${keep(d.hook)}</h1>
      ${d.hookSub ? `<p data-max-lines="3" style="font-size:40px;line-height:1.28;color:var(--soft);max-width:880px;text-wrap:pretty">${esc(d.hookSub)}</p>` : ""}</div>
      ${foot(d.footer || "", "Swipe →")}</div>`;
    const n = i - off, sl = d.slides[n - 1], last = i === total;
    // blue bands: the cover, the first statement without facts, and the CTA unless the slide before it is blue
    const firstStmt = d.slides.findIndex(x => x.type === "statement" && !x.facts) + 1;
    const isBand = k => (off && k === 0) || (k + 1 - off === firstStmt && firstStmt > 0);
    if (sl.type === "cta") {
      const c = typeof sl.cta === "object" ? sl.cta : CTA[sl.cta || "review"];
      // strict audit round 6: the stat CTA shows the free thing (a phone recording with your score), not an empty field
      const rec = c.dm && c.gauge ? `<div class="recx" style="display:flex;gap:36px;align-items:center">${gaugeSvg({ zoom: 0.62, markLabel: "\u00a0", under: false, ...c.gauge })}
        <ul style="list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:20px;font:500 32px/1.25 Geist,system-ui,sans-serif"><li><span style="display:inline-block;background:#E5484D;color:#fff;font:600 26px/1 Geist,system-ui,sans-serif;padding:12px 18px;border-radius:12px">● REC 1:52</span></li>${(c.gets || []).map(g => `<li style="display:flex;gap:14px"><span style="opacity:.55">→</span><span>${esc(g)}</span></li>`).join("")}</ul></div>` : "";
      const html = ctaSlide(c, i, total, sl.foot || d.footer || "", null, "dm", rec);
      return isBand(i - 2) ? html.replace('slide v2 band', 'slide v2') : html;
    }
    let body;
    if (sl.type === "percent") {
      const on = Math.round(parseFloat(sl.value));
      body = `<div style="display:flex;flex-direction:column;gap:48px"><span class="kick mono" style="font-size:26px">${esc(sl.kicker)}</span>
        <h2 class="bs" data-max-lines="1" style="white-space:nowrap;font-size:${big(sl.value, 300)}px;line-height:.86;letter-spacing:-.05em;color:var(--acc)">${esc(sl.value)}</h2>
        <p data-max-lines="3" style="max-width:880px;font-size:54px;line-height:1.2;color:var(--fg);text-wrap:pretty">${esc(sl.body)}</p>
        <div class="g100">${Array.from({ length: 100 }, (_, k) => `<span class="${k < on ? "on" : ""}"></span>`).join("")}</div>
        <span class="mono" style="font-size:22px;letter-spacing:.14em;color:var(--dim)">Each square is 1% of sites</span></div>`;
    } else if (STAT[sl.type]) body = STAT[sl.type](sl);
    else { body = `<p>Unknown slide type ${esc(sl.type)}</p>`; (window.__checks || []).push({ level: "error", msg: `Unknown stat slide type ${sl.type}` }); }
    const band = isBand(i - 1) ? "band" : "";
    return `<div class="${cls(band)}">${head(i, total)}<div class="mid" style="display:block">${body}</div>${foot(sl.foot || d.footer || "", last ? "prycedigital.com" : "Swipe →")}</div>`;
  }

  window.FORMATS = FORMATS;
  window.KIT = { COVER_LAYOUTS, COVER_BGS, phone, placeMarkers, placeCrops, isV2, runChecks, waitImages, checkFonts, esc, CTA, LABEL, head, foot, ctaSlide, dotted, keep };

  // ---------- markers ----------
  // markStyle (spec): "numbers" (default), "rings" (a soft outline round each block, no numbers) or "none".
  // Rotate it across the week so the numbered circles don't become the house template (outside audit, 8 Dec).
  function placeMarkers(markMap, checks, style = "numbers") {
    if (style === "none") return;
    for (const [phId, items] of Object.entries(markMap)) {
      const root = document.getElementById(phId); if (!root) continue;
      const scr = root.querySelector(".scr"), sr = scr.getBoundingClientRect(), s = parseFloat(scr.dataset.s);
      (items || []).forEach((it, idx) => {
        if (!it.mark) return;
        const el = scr.querySelector(`[data-block="${CSS.escape(it.mark)}"]`);
        if (!el) { checks.push({ level: "error", msg: `Marker ${idx + 1}: no block "${it.mark}" in screen` }); return; }
        const r = el.getBoundingClientRect();
        const top = Math.max(r.top, sr.top) - sr.top, bottom = Math.min(r.bottom, sr.bottom) - sr.top;
        const left = r.left - sr.left, right = r.right - sr.left, w = right - left, h = bottom - top;
        if (h <= 4) { checks.push({ level: "error", msg: `Marker ${idx + 1}: block "${it.mark}" is off screen` }); return; }
        const a = it.anchor || "right";
        let cx, cy;
        if (typeof a === "object") { cx = left + a.x * w; cy = top + a.y * h; }
        else if (a === "left") { cx = left + 8 * s; cy = top + h / 2; }
        else if (a === "center") { cx = left + w / 2; cy = top + h / 2; }
        else if (a === "top-right") { cx = right - 40 * s; cy = top + 40 * s; }
        else { cx = right - 8 * s; cy = top + h / 2; }
        cx = Math.min(Math.max(cx, 28), sr.width - 28); cy = Math.min(Math.max(cy, 28), sr.height - 28);
        if (style === "rings") {
          const g = document.createElement("div"); g.className = "mring";
          g.style.left = `${Math.round(left - 6)}px`; g.style.top = `${Math.round(top - 6)}px`; g.style.width = `${Math.round(w + 12)}px`; g.style.height = `${Math.round(h + 12)}px`;
          scr.appendChild(g); return;
        }
        const m = document.createElement("div");
        m.className = "mk"; m.textContent = String(idx + 1);
        m.style.left = `${Math.round(cx - 24)}px`; m.style.top = `${Math.round(cy - 24)}px`;
        scr.appendChild(m);
      });
    }
  }

  // ---------- checks ----------
  function lineCount(el) {
    const cs = getComputedStyle(el); let lh = parseFloat(cs.lineHeight);
    if (isNaN(lh)) lh = parseFloat(cs.fontSize) * 1.2;
    return Math.round(el.getBoundingClientRect().height / lh);
  }
  function lastLineWords(el) {
    const tn = [...el.childNodes].find(n => n.nodeType === 3); if (!tn) return 99;
    const words = tn.textContent.trim().split(/\s+/); if (words.length < 3) return 99;
    const range = document.createRange(); const text = tn.textContent; let idx = text.length, tops = [];
    // walk words from the end and see how many share the last line's top
    let count = 0, lastTop = null, pos = text.length;
    for (let k = words.length - 1; k >= 0; k--) {
      const start = text.lastIndexOf(words[k], pos - 1); if (start < 0) break;
      range.setStart(tn, start); range.setEnd(tn, start + words[k].length);
      const top = Math.round(range.getBoundingClientRect().top);
      if (lastTop === null) lastTop = top;
      if (Math.abs(top - lastTop) > 2) break;
      count++; pos = start;
    }
    return count;
  }
  function runChecks(slide, needsLabel, checks) {
    slide.querySelectorAll("[data-max-lines]").forEach(el => {
      const n = lineCount(el), max = +el.dataset.maxLines;
      if (n > max) checks.push({ level: "error", msg: `Too long (${n} lines, max ${max}): "${el.textContent.trim().slice(0, 60)}"` });
      if (el.scrollWidth > el.clientWidth + 1) checks.push({ level: "error", msg: `Overflows sideways: "${el.textContent.trim().slice(0, 60)}"` });
      const words = el.textContent.trim().split(/\s+/).length;
      if (!el.closest(".cta") && words >= 4 && (el.tagName === "H1" || el.tagName === "H2" || el.classList.contains("tt")) && n > 1 && lastLineWords(el) === 1)
        checks.push({ level: "warn", msg: `Single word on last line: "${el.textContent.trim().slice(0, 60)}"` });
    });
    const sr = slide.getBoundingClientRect();
    slide.querySelectorAll("h1,h2,p,span").forEach(el => {
      if (el.closest(".bezel,.crop,.lthumb,.lswipe") || !el.textContent.trim()) return;
      const r = el.getBoundingClientRect();
      if (r.width && (r.right > sr.right - 86 || r.left < sr.left + 86)) checks.push({ level: "error", msg: `Runs past the margin: "${el.textContent.trim().slice(0, 40)}"` });
    });
    const foot = slide.querySelector(".s-foot"), mid = slide.querySelector(".mid,.sbs,.cta,.close");
    if (foot && mid && mid.getBoundingClientRect().bottom > foot.getBoundingClientRect().top - 24)
      checks.push({ level: "error", msg: "Content runs into the footer" });
    const hb = slide.querySelector(".hook");
    if (hb && hb.getBoundingClientRect().bottom > 760) checks.push({ level: "error", msg: "Hook text is too tall, phone would be hidden" });
    const h2b = slide.querySelector(".hook2");
    if (h2b && !h2b.classList.contains("low") && !h2b.classList.contains("big") && h2b.getBoundingClientRect().bottom > 660) checks.push({ level: "error", msg: "Hook text is too tall, it would cover the phones" });
    // No "concept / not a client project" label any more (Graham, 8 Dec 2026).
  }

  async function waitImages(checks) {
    const urls = new Set();
    document.querySelectorAll("#stage *").forEach(el => {
      const bg = getComputedStyle(el).backgroundImage;
      (bg.match(/url\("?(.*?)"?\)/g) || []).forEach(m => urls.add(m.replace(/^url\("?|"?\)$/g, "")));
    });
    await Promise.all([...urls].map(u => new Promise(res => {
      const im = new Image(); im.onload = () => res(); im.onerror = () => { checks.push({ level: "error", msg: `Image failed to load: ${u}` }); res(); }; im.src = u;
    })));
  }

  async function checkFonts(checks) {
    const need = ['800 40px "Big Shoulders"', '400 40px "Gloock"', '500 20px "Geist Mono"', '400 20px "Geist"', '600 20px "Geist"'];
    await Promise.all(need.map(q => document.fonts.load(q).catch(() => null)));
    await document.fonts.ready;
    need.forEach(q => { if (!document.fonts.check(q)) checks.push({ level: "error", msg: `Font not loaded: ${q}` }); });
  }

  window.boot = async function (spec, params) {
    const checks = []; window.__checks = checks;
    const fmt = FORMATS[spec.format];
    if (!fmt) return [{ level: "error", msg: `Unknown format ${spec.format}` }];
    const stage = document.getElementById("stage");
    const feel = window.seedFeel(spec.id);
    stage.innerHTML = fmt.slide(spec.data, params.slide, spec);
    stage.querySelectorAll(".slide").forEach(el => { el.style.setProperty("--lx", feel.lx); el.style.setProperty("--ly", feel.ly); });
    await checkFonts(checks);
    await waitImages(checks);
    // second pass so layout settles with real fonts
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    if (window.KIT.audFit) window.KIT.audFit(900);
    // a cover with the audience chip: the hook gives way a little so the chip never pushes it onto the phones
    { const h2 = stage.querySelector(".hook2.hasaud:not(.low):not(.big)"), h1 = h2 && h2.querySelector("h1"); let px = 106;
      while (h1 && px > 78 && h2.getBoundingClientRect().bottom > 660) { px -= 4; h1.style.fontSize = px + "px"; } }
    placeMarkers(fmt.marks ? fmt.marks(spec.data, params.slide, spec) : {}, checks, spec.markStyle);
    if (fmt.crops) placeCrops(fmt.crops(spec.data, params.slide, spec), spec.data, checks);
    if (fmt.place) fmt.place(spec.data, params.slide, checks);
    runChecks(stage.querySelector(".slide"), fmt.needsLabel, checks);
    // Graham, 22 Dec 2026: on the CI runner Chrome sometimes leaves parts of a light slide's textured background
    // unpainted, so the black page showed through and black headline words vanished ("dark grey on black").
    // The page behind the slide now takes the slide's own colour, so any unpainted patch is the right colour.
    { const sl = stage.querySelector(".slide"), bgc = sl && getComputedStyle(sl).backgroundColor;
      if (bgc) { document.documentElement.style.background = bgc; document.body.style.background = bgc; stage.style.background = bgc; } }
    return checks;
  };
})();
