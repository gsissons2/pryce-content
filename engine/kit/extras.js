// Shared extras (Graham, 19 Dec 2026: "make it clear who the post is for quicker ... more website images").
//
// data.audience  "Motel owners", "Tradies", "Caravan park owners": the reader, named in a chip that is the first
//                thing on screen from frame 0 in every video family and on slide 1 of both carousels.
//                KIT.audHTML(d, tone) builds the chip ("" when the spec has no audience, so old specs don't change).
// data.phone     { screen, focus, side } for the text-only scenes (kinetic, flash, receipt): a phone showing one of
//                the invented websites from screens/, in frame for the whole video. render.py swaps the screen's
//                name for its JSON and keeps the name in phone.name. A beat may carry its own phone
//                ({ screen?, focus? }) to cut to another site or move to another part of the page.
//   screen  a screens/*.json name without ".json" ("kelpwater-before")
//   focus   a block id in that screen ("rates", "book"): the page pushes in a little and the block gets an amber
//           ring. Or a number 0..1 (how far down the page) for the push-in alone. Left out, the whole page shows.
//   side    "right" (default) | "left" | "center" | "below". Which ones a scene takes is in docs/FORMATS.md.
(function () {
  const K = window.KIT, esc = K.esc;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const inout = x => { x = clamp(x); return x * x * (3 - 2 * x); };

  const audLabel = d => { const a = String((d && d.audience) || "").trim().replace(/[:\s]+$/, ""); return a ? a + ":" : ""; };
  // tone "light": paper chip for dark backgrounds; "dark": ink chip for white, paper, blue and amber backgrounds
  function audHTML(d, tone = "light", extra = "") {
    const a = audLabel(d); if (!a) return "";
    if (a.length > 29) (window.__checks || []).push({ level: "warn", msg: `data.audience "${a}" is long: two or three words ("Motel owners", "Caravan park owners")` });
    return `<span class="aud ${tone === "dark" ? "dark" : ""} ${extra}" data-aud="1">${esc(a)}</span>`;
  }
  // the chip never runs past the safe width, whatever the words
  function audFit(maxW = 880) {
    document.querySelectorAll("[data-aud]").forEach(el => { let px = 58; while (px > 36 && el.offsetWidth > maxW) { px -= 2; el.style.fontSize = px + "px"; } });
  }

  // ---------- side phone ----------
  const SIDES = ["right", "left", "center", "below"];
  const phoneOf = p => p && typeof p === "object" && p.screen && typeof p.screen === "object" ? p : null;
  const hasPhone = d => !!phoneOf(d && d.phone) || ((d && d.beats) || []).some(b => phoneOf(b.phone));
  function sideOf(d, allowed, checks) {
    const s = (d.phone || {}).side || allowed[0];
    if (!allowed.includes(s)) { (checks || []).push({ level: "warn", msg: `data.phone.side "${s}" is not available in this scene (use ${allowed.join(", ")}); using "${allowed[0]}"` }); return allowed[0]; }
    return s;
  }
  // every different screen the video shows, in order of first use; plan[i] = which one beat i shows and where it looks
  function phonePlan(d) {
    const screens = [], names = [], top = d.phone || {};
    const idx = p => { const key = p.name || JSON.stringify(p.screen).length + ":" + (p.screen.business || ""); let k = names.indexOf(key); if (k < 0) { names.push(key); screens.push(p.screen); k = names.length - 1; } return k; };
    const base = phoneOf(top) ? idx(top) : -1;
    const plan = (d.beats && d.beats.length ? d.beats : [{}]).map(b => {
      const bp = b.phone && typeof b.phone === "object" ? b.phone : {};
      const k = phoneOf(bp) ? idx(bp) : base;
      return { k, focus: bp.focus != null ? bp.focus : (k === base ? top.focus : null) };
    });
    // a video whose first beats have no phone of their own shows the first screen there is
    plan.forEach(p => { if (p.k < 0) p.k = 0; });
    return { screens, plan };
  }
  // html for the phone: one layer per screen, the first showing. S = scale (1 = 390 px wide screen)
  function sidePhoneHTML(d, S) {
    const { screens } = phonePlan(d);
    const W = Math.round(390 * S) + 20, H = Math.round(844 * S) + 20;
    return `<div class="sph" id="sph" style="width:${W}px;height:${H}px"><div class="spf" id="spf" style="position:absolute;inset:0;transform-origin:50% 40%">` +
      screens.map((sc, k) => `<div class="spl" data-k="${k}" style="position:absolute;left:0;top:0;opacity:${k ? 0 : 1}">${K.phone(`sp${k}`, sc, S)}</div>`).join("") + `</div></div>`;
  }
  // after the DOM is in: where each beat looks. visH = how much of the 844 px page shows (a phone cut off by the frame shows less)
  function sidePhonePrepare(d, S, checks, visH = 844) {
    const { screens, plan } = phonePlan(d);
    const at = plan.map((p, i) => {
      let y = null;
      if (typeof p.focus === "number") y = clamp(p.focus) * 844;
      else if (typeof p.focus === "string" && p.focus) {
        const scr = document.querySelector(`#sp${p.k} .scr`), el = scr && scr.querySelector(`[data-block="${CSS.escape(p.focus)}"]`);
        if (!el) checks.push({ level: "error", msg: `data.phone${i ? ` (beat ${i + 1})` : ""}: no block "${p.focus}" in that screen` });
        else {
          const sr = scr.getBoundingClientRect(), r = el.getBoundingClientRect(); y = (r.top - sr.top + r.height / 2) / S;
          // a named block gets a ring while its beat is up, so the viewer sees which part of the page is meant
          const ring = document.createElement("div"); ring.className = "spring"; ring.dataset.i = i;
          const x0 = Math.max(4, (r.left - sr.left) / S - 5), y0 = Math.max(4, (r.top - sr.top) / S - 5);
          ring.style.cssText = `position:absolute;z-index:40;left:${x0}px;top:${y0}px;width:${Math.min(382 - x0, r.width / S + 10)}px;height:${Math.min(840 - y0, r.height / S + 10)}px;border:4px solid #F5B841;border-radius:10px;box-shadow:0 0 0 2000px rgba(11,11,11,.22);opacity:0;pointer-events:none`;
          scr.querySelector(".screen").appendChild(ring);
        }
      }
      // a gentle push-in only: any closer and the page's own words are cut off at the sides
      const z = y == null ? 1 : 1.08;
      // the focus point sits in the middle of the part that shows, and the page never slides past its own edges
      const ty = y == null ? 0 : clamp(visH / 2 - y * z, visH - 844 * z, 0);
      return { k: p.k, z, tx: 195 * (1 - z), ty };
    });
    return { S, at, n: screens.length };
  }
  // pose for time t: i = current beat, a = its start. loop (0..1) makes all motion periodic (number flash).
  function sidePhonePose(P, t, i, a, o = {}) {
    const cur = P.at[Math.min(i, P.at.length - 1)], prev = i > 0 ? P.at[Math.min(i - 1, P.at.length - 1)] : { ...cur, z: 1, tx: 0, ty: 0, k: cur.k };
    // a slow push-in on the first beat, a quicker move on every later one; a still page when the video loops
    const m = o.loop != null ? 1 : inout((t - a - (i ? 0 : 0.25)) / (i ? 0.7 : 1.6));
    const same = prev.k === cur.k, z = same ? prev.z + (cur.z - prev.z) * m : cur.z, tx = same ? prev.tx + (cur.tx - prev.tx) * m : cur.tx, ty = same ? prev.ty + (cur.ty - prev.ty) * m : cur.ty;
    for (let k = 0; k < P.n; k++) {
      const layer = document.querySelector(`#sph .spl[data-k="${k}"]`); if (!layer) continue;
      layer.style.opacity = k === cur.k ? 1 : 0;
      if (k !== cur.k) continue;
      const inner = layer.querySelector(".scr").firstElementChild;
      inner.style.transform = `translate(${(tx * P.S).toFixed(2)}px,${(ty * P.S).toFixed(2)}px) scale(${(P.S * z).toFixed(4)})`;
      layer.querySelectorAll(".spring").forEach(r => { r.style.opacity = +r.dataset.i === Math.min(i, P.at.length - 1) ? (o.loop != null ? 1 : inout((t - a - 0.2) / 0.3)) : 0; });
    }
    const spf = document.getElementById("spf"); if (!spf) return;
    const ph = o.loop != null ? o.loop * Math.PI * 2 : t * 0.9, tilt = o.tilt == null ? -7 : o.tilt;
    const cut = i > 0 && o.loop == null ? Math.sin(clamp((t - a) / 0.3) * Math.PI) * 0.018 : 0; // a small kick on every cut
    spf.style.transform = o.still ? "none" : `perspective(2200px) translateY(${(Math.sin(ph) * 7).toFixed(2)}px) rotateY(${(tilt + Math.cos(ph) * 1.4).toFixed(2)}deg) rotateZ(${(-tilt / 7 * 0.8).toFixed(2)}deg) scale(${(1 + cut).toFixed(4)})`;
  }
  // text must never sit on the phone: every text element named by the selector against the phone's box
  function phoneOverlap(sel, checks, what = "text") {
    const b = document.querySelector("#sph .bezel"); if (!b) return;
    const pr = b.getBoundingClientRect(); let hit = null;
    document.querySelectorAll(sel).forEach(el => {
      const r = el.getBoundingClientRect(); if (!r.width || !r.height || !el.textContent.trim()) return;
      if (r.left < pr.right - 4 && r.right > pr.left + 4 && r.top < pr.bottom - 4 && r.bottom > pr.top + 4) hit = hit || el.textContent.trim().slice(0, 50);
    });
    if (hit) checks.push({ level: "error", msg: `The ${what} runs over the phone: shorten "${hit}"` });
  }

  // ---------- end card of scene and race videos ----------
  // data.cta {word, kicker, sub}                      a pill that says "Comment WORD", then one line (the default)
  // data.cta {mode: "save", headline, kicker, sub}    a free line in the pill instead ("Save this."), no "Comment".
  //          mode "follow" is the same with "Follow for more." as the default line; the preset names "save" and
  //          "follow" work too. The fields are the carousels' cta fields (kicker, headline, sub).
  const END_FREE = { save: { kicker: "Worth keeping", headline: "Save this." }, follow: { kicker: "More like this", headline: "Follow for more." } };
  function endCta(cta) {
    const c = typeof cta === "string" ? (END_FREE[cta] ? { mode: cta } : {}) : (cta && typeof cta === "object" ? cta : {});
    const free = !!END_FREE[c.mode] || (!c.mode && !c.word && !!c.headline);
    if (!free) return { free, kicker: c.kicker || "Want yours checked?", big: `Comment ${c.word || "AUDIT"}`, sub: c.sub || "" };
    const base = END_FREE[c.mode] || END_FREE.save;
    return { free, kicker: c.kicker || base.kicker, big: c.headline || base.headline, sub: c.sub || "" };
  }
  function endCardHTML(cta) {
    const e = endCta(cta);
    return `<div class="endc${e.free ? " free" : ""}" id="endc"><div class="pill"><span class="mono">${esc(e.kicker)}</span><span class="w">${esc(e.big)}</span></div><p class="sub" data-max-lines="3">${esc(e.sub)}</p></div>`;
  }
  // the pill stays inside the 900 px safe width whatever the words; a long free line wraps once it is as small as it goes
  function endFit(checks) {
    const w = document.querySelector("#endc .pill .w"); if (!w) return;
    const free = w.closest(".endc").classList.contains("free"), min = free ? 104 : 80;
    let px = 150; while (px > min && w.closest(".pill").offsetWidth > 888) { px -= 4; w.style.fontSize = px + "px"; }
    if (free && w.closest(".pill").offsetWidth > 888) {
      w.style.whiteSpace = "normal"; w.style.lineHeight = ".92";
      const lines = Math.round(w.getBoundingClientRect().height / (px * 0.92));
      if (lines > 3) (checks || []).push({ level: "error", msg: `End card: the line is too long (${lines} lines, 3 at most): "${w.textContent.trim().slice(0, 60)}"` });
    }
  }

  Object.assign(K, { endCta, endCardHTML, endFit, audLabel, audHTML, audFit, SIDES, hasPhone, sideOf, sidePhoneHTML, sidePhonePrepare, sidePhonePose, phoneOverlap });
})();
