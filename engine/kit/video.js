// 9:16 videos (1080×1920). prepareVideo(spec) builds the whole timeline once and returns
// {fps, duration, coverAt, checks}; frame(t) poses every element for time t. Deterministic,
// so the same spec always renders the same video.
(function () {
  const { esc } = window.KIT;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
  const prog = (t, a, b) => ease((t - a) / (b - a));
  const LABEL = "";
  let TL = null; // timeline state

  const frameCSS = `
  #v{position:relative;width:1080px;height:1920px;overflow:hidden;background-color:#0B0B0B;
     background-image:linear-gradient(rgba(244,241,234,0.035) 1px,transparent 1px),linear-gradient(90deg,rgba(244,241,234,0.035) 1px,transparent 1px);
     background-size:80px 80px;color:#F4F1EA;font-family:Geist,system-ui,sans-serif}
  #v .vh{position:absolute;left:72px;right:72px;top:96px;display:flex;justify-content:space-between;font-size:26px;letter-spacing:.18em;color:#8A867D;white-space:nowrap}
  #v .bar{position:absolute;left:72px;right:72px;top:146px;height:4px;background:rgba(244,241,234,.12)}
  #v .bar i{display:block;height:4px;background:var(--acc);width:0}
  #v .layer{position:absolute;left:0;right:0;opacity:0}
  #v .cap{position:absolute;left:72px;right:72px;top:236px;display:flex;flex-direction:column;gap:18px;opacity:0}
  #v .cap .k{font-size:30px;letter-spacing:.18em;color:var(--acc)}
  #v .cap .h{font-size:88px;line-height:1}
  #v .cap .row{display:flex;gap:28px;align-items:flex-start}
  #v .cap .n{font-size:84px;line-height:.9;color:var(--acc);flex:none}
  #v .cap .tt{font-size:56px;font-weight:600;line-height:1.1}
  #v .cap .tb{font-size:38px;line-height:1.3;color:#D9D5CA;margin-top:12px}
  #v .hook{position:absolute;left:72px;right:72px;top:236px}
  #v .hook h1{font-size:126px;line-height:.94}
  #v .hook h1 span{display:inline-block;opacity:0}
  #v .ph{position:absolute;left:50%;top:600px}
  #v .wipe{position:absolute;top:0;bottom:0;width:6px;background:var(--acc);box-shadow:0 0 24px var(--acc);z-index:60;opacity:0}
  #v .end{position:absolute;left:72px;right:72px;top:420px;display:flex;flex-direction:column;gap:56px;opacity:0}
  #v .end h2{font-size:108px;line-height:1}
  #v .end .sub{font-size:40px;line-height:1.3;color:#D9D5CA}
  #v .stage-slide{position:absolute;left:0;top:285px;opacity:0}
  #v .stage-slide .s-head{visibility:hidden}
  #v .stage-slide .slide{background:transparent}
  #v .stage-slide .slide::after{display:none}
  .v2 #v{background-image:radial-gradient(120% 70% at 30% 8%,rgba(255,255,255,.06),rgba(255,255,255,0) 55%,rgba(0,0,0,.3) 100%);background-size:100% 100%}`;

  function shell(rightLabel) {
    return `<style>${frameCSS}</style><div id="v"><div class="vh mono"><span>Pryce Digital</span><span>${esc(rightLabel)}</span></div><div class="bar"><i></i></div>`;
  }

  // ---------------- redesign video ----------------
  function buildRedesign(spec) {
    const d = spec.data, S = 1.32;
    const W = Math.round(390 * S), BW = W + 20;
    const nb = d.before.items.length, na = d.after.items.length;
    const T = {}; let t = 0;
    T.hook = [t, t += 2.8];
    T.beforeTitle = [t, t += 1.1];
    T.before = d.before.items.map(() => [t, t += 1.6]);
    T.wipe = [t, t += 0.8];
    T.afterTitle = [t, t += 1.1];
    T.after = d.after.items.map(() => [t, t += 1.6]);
    T.end = [t, t += 3.2];
    const words = d.hook.split(/\s+/).map(w => `<span>${esc(w)}</span>`).join(" ");
    const cap = (k, n, it) => `<div class="cap" data-cap="${k}"><div class="row"><span class="n bs">${String(n).padStart(2, "0")}</span><div><div class="tt" data-max-lines="2">${esc(it.title)}</div><div class="tb" data-max-lines="2">${esc(it.body)}</div></div></div></div>`;
    const ttl = (k, kicker, title) => `<div class="cap" data-cap="${k}"><span class="k mono">${esc(kicker)}</span><span class="h is" data-max-lines="2">${esc(title)}</span></div>`;
    const c = typeof d.cta === "object" ? d.cta : window.KIT.CTA[d.cta || "review"];
    const html = shell(LABEL) +
      `<div class="hook"><h1 class="bs" data-max-lines="3">${words}</h1></div>` +
      ttl("bt", "Before", d.before.title) + d.before.items.map((it, i) => cap(`b${i}`, i + 1, it)).join("") +
      ttl("at", "After", d.after.title) + d.after.items.map((it, i) => cap(`a${i}`, i + 1, it)).join("") +
      `<div class="ph" id="phwrap" style="margin-left:${-BW / 2}px;width:${BW}px"><div style="position:relative">
         <div id="lb" style="position:relative;z-index:1">${window.KIT.phone("phb", d.before.screen, S)}</div>
         <div id="la" style="position:absolute;left:0;top:0;z-index:2">${window.KIT.phone("pha", d.after.screen, S)}</div>
         <div class="wipe" id="wipe"></div></div></div>` +
      `<div class="end"><div style="display:flex;flex-direction:column;gap:28px"><span class="kick mono" style="font-size:30px">${esc(c.kicker)}</span><h2 class="is" data-max-lines="3">${esc(c.headline)}</h2><p class="sub" data-max-lines="2">${esc(c.sub)}</p></div>
         <div class="card"><span class="mono">${esc(c.label)}</span><span class="u bs">${esc(c.url)}</span></div></div></div>`;
    return { html, T, duration: t, coverAt: 2.4, BW };
  }

  function poseRedesign(t) {
    const { T, duration } = TL;
    const q = s => document.querySelector(s);
    q("#v .bar i").style.width = `${(t / duration * 100).toFixed(2)}%`;
    // hook words
    const ws = document.querySelectorAll("#v .hook h1 span");
    ws.forEach((w, i) => { const p = 1; w.style.opacity = p; w.style.transform = `translateY(${(1 - p) * 40}px)`; });
    const hookOut = prog(t, T.hook[1] - 0.3, T.hook[1]);
    q("#v .hook").style.opacity = 1 - hookOut;
    // phone: rises in during hook, fades back at the end
    const ph = q("#phwrap"); const rise = prog(t, 0.1, 1.0); const endP = prog(t, T.end[0], T.end[0] + 0.6);
    ph.style.opacity = (0.15 + 0.85 * rise) * (1 - 0.88 * endP);
    ph.style.transform = `translateY(${(1 - rise) * 260 + endP * 120}px) scale(${1 - endP * 0.08})`;
    // captions
    const show = (sel, [a, b], last) => { const el = q(sel); if (!el) return; const pin = prog(t, a, a + 0.3), pout = last ? 0 : prog(t, b - 0.2, b); el.style.opacity = t < a || t >= b + (last ? 99 : 0) ? 0 : pin * (1 - pout); el.style.transform = `translateY(${(1 - pin) * 24}px)`; };
    show('[data-cap="bt"]', T.beforeTitle); TL.spec.data.before.items.forEach((_, i) => show(`[data-cap="b${i}"]`, T.before[i]));
    show('[data-cap="at"]', T.afterTitle); TL.spec.data.after.items.forEach((_, i) => show(`[data-cap="a${i}"]`, T.after[i]));
    // wipe from before to after
    const w = prog(t, T.wipe[0], T.wipe[1]);
    const la = q("#la"); la.style.clipPath = `inset(0 ${(100 - w * 100).toFixed(2)}% 0 0)`;
    const wipe = q("#wipe"); wipe.style.opacity = w > 0 && w < 1 ? 1 : 0; wipe.style.left = `${w * TL.BW - 3}px`;
    // markers pop with their caption and stay
    const pop = (root, ranges) => root.querySelectorAll(".mk").forEach(m => { const i = +m.textContent - 1; const r = ranges[i]; if (!r) return; const p = clamp((t - r[0]) / 0.25); const s = p < 1 ? 0.4 + 0.6 * ease(p) + Math.sin(p * Math.PI) * 0.15 : 1; m.style.opacity = t >= r[0] ? 1 : 0; m.style.transform = `scale(${s})`; });
    pop(q("#phb"), TL.markIdx.before); pop(q("#pha"), TL.markIdx.after);
    // end card
    const e = prog(t, T.end[0] + 0.2, T.end[0] + 0.8); const end = q("#v .end"); end.style.opacity = e; end.style.transform = `translateY(${(1 - e) * 40}px)`;
  }


  // ---------------- story video (script-led) ----------------
  // data.beats: [{show: "hook"|"before"|"after"|"end", text, vo, focus?, tap?, zoom?, secs?}]
  // Each beat lasts as long as its spoken line (data.voDurations[i], filled by render.py from the
  // voiceover audio, or estimated at 3.4 words a second), and never less than the on-screen line
  // needs to be read (0.3 s + 3.8 words a second).
  const words = s => (s || "").trim().split(/\s+/).filter(Boolean).length;
  const STORY_CAM = { x0: 540, winTop: 560, winH: 1360, top: 40, focusY: 620, bottomPad: 40 };
  // design 2: captions sit lower (clear of the For You / Following bar), focused blocks land around
  // y 1050 and never below about y 1400, so nothing that matters sits in the bottom fifth (app UI).
  const STORY_CAM2 = { x0: 540, winTop: 610, winH: 1310, top: 40, focusY: 400, minBottom: 770, safeMaxY: 1480 };
  let CAM = STORY_CAM;
  // design 2 cold open (payoff first, then a hard cut to the old site) only when the spec asks (data.coldOpen):
  // the outside audit (8 Dec) found the payoff-first open read as the fix before the problem, with no cue
  let OPEN_AFTER = 0.8;
  function storyTiming(d, v2) {
    const vd = d.voDurations || [];
    let t = 0;
    return d.beats.map((b, i) => {
      const read = 0.3 + words(b.text) / 3.8;
      // design 2: the last line gets 0.45 s of room after it, so the loop never clips the last word
      const tail = v2 && i === d.beats.length - 1 ? 0.3 : 0.04;
      // the first line starts after a short lead-in (data.voLead), so autoplay and loops don't eat the first word
      const lead = i === 0 ? (d.voLead || 0) : 0;
      const voice = lead + (vd[i] != null ? vd[i] + tail : (b.vo ? 0.05 + words(b.vo) / 3.4 + tail : 0));
      const min = b.show === "end" ? (v2 ? 1.2 : 2.4) : b.show === "hook" ? (v2 ? 1.9 : 1.4) : v2 && b.tap && d.payoff ? 2.3 : 1.0;
      const len = b.secs || Math.max(read, voice, min);
      const r = [t, t + len]; t += len; return r;
    });
  }
  // ---- round 3 helpers (outside audit 8 Dec: captions, page that acts, variety) ----
  // split a caption into 2 to 3 word groups, breaking at punctuation first; shorter groups go first
  const normWords = s => (s || "").toLowerCase().replace(/[‘’“”"'.,!?:;…()]/g, " ").split(/\s+/).filter(Boolean);
  // when each caption word group is said, in seconds from the beat's start: the group's first word
  // that the voice says, found in order in data.voWords[beat]; null where it can't be found
  function sayTimes(d) {
    const W = d.voWords || [];
    return d.beats.map((b, i) => {
      const ws = (W[i] || []).map(([w, t]) => [normWords(w).join(" "), t]);
      if (!ws.length || !b.text) return null;
      let from = 0;
      return chunkText(b.text).map(ch => {
        for (const cw of normWords(ch)) {
          const k = ws.findIndex(([w], x) => x >= from && w === cw);
          if (k >= 0) { from = k + 1; return ws[k][1]; }
        }
        return null;
      });
    });
  }
  function chunkText(s) {
    const out = [];
    s.split(/(?<=[.?!,:;])\s+/).forEach(part => {
      const w = part.split(/\s+/).filter(Boolean); if (!w.length) return;
      const n = w.length <= 4 ? 1 : Math.ceil(w.length / 3), base = Math.floor(w.length / n), extra = w.length % n;
      let k = 0; for (let j = 0; j < n; j++) { const len = base + (j >= n - extra ? 1 : 0); out.push(w.slice(k, k + len).join(" ")); k += len; }
    });
    return out.length ? out : [s];
  }
  // labels, top bar and end pill: data.look overrides, otherwise picked from the business name
  function lookFor(d) {
    let h = 7; for (const ch of (d.business || "")) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
    const L = d.look || {}, pick = (a, sh) => a[(h >>> sh) % a.length];
    const lab = pick([["The usual homepage", "Our redesign"], ["Old site", "Rebuilt"], ["Before", "After the rebuild"]], 0);
    return {
      before: L.before || lab[0], after: L.after || lab[1],
      hookTag: L.hookTag || pick(["Website redesign · Before → After", "Website redesign", "Old site → new site"], 3),
      bar: L.bar || pick(["thin", "none", "thick"], 6), barText: L.barText || pick(["Website redesign", "Before / after", "Homepage rebuild"], 9),
      pill: L.pill || pick(["acc", "paper", "line"], 12),
    };
  }
  // what the tap does: a call screen, or a booking confirmation sheet (data.payoff), drawn inside the redesign phone
  function payoffHTML(d) {
    const p = d.payoff, ui = "font-family:-apple-system,Inter,Geist,sans-serif";
    if (p.kind === "call") {
      const ini = (p.title || d.business || "").split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
      return `<div id="payoff" class="po-call" style="position:absolute;inset:0;z-index:40;opacity:0;background:linear-gradient(180deg,#2a2d33,#16181c);color:#fff;${ui};display:flex;flex-direction:column;align-items:center">
        <div style="margin-top:150px;width:96px;height:96px;border-radius:48px;background:#5b6270;display:flex;align-items:center;justify-content:center;font-size:38px;font-weight:600">${esc(ini)}</div>
        <div style="margin-top:22px;font-size:30px;font-weight:600;letter-spacing:-.02em">${esc(p.title || d.business)}</div>
        <div class="po-sub" style="margin-top:8px;font-size:17px;color:rgba(255,255,255,.62)">${esc(p.sub || "calling…")}</div>
        <div style="margin-top:auto;margin-bottom:120px;width:76px;height:76px;border-radius:38px;background:#E5484D;display:flex;align-items:center;justify-content:center">
          <svg width="34" height="34" viewBox="0 0 24 24" fill="#fff" style="transform:rotate(135deg)"><path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg></div></div>`;
    }
    return `<div id="payoff" class="po-sheet" style="position:absolute;inset:0;z-index:40;opacity:0;${ui}">
      <div class="po-dim" style="position:absolute;inset:0;background:rgba(0,0,0,.38)"></div>
      <div class="po-card" style="position:absolute;left:18px;right:18px;top:150px;background:#fff;color:#111;border-radius:24px;padding:28px 24px 30px;display:flex;flex-direction:column;align-items:flex-start;gap:10px;box-shadow:0 -10px 40px rgba(0,0,0,.25)">
        <div style="width:54px;height:54px;border-radius:27px;background:#1F9D55;display:flex;align-items:center;justify-content:center"><svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>
        <div style="font-size:26px;font-weight:700;letter-spacing:-.02em;margin-top:6px">${esc(p.title || "Booking confirmed")}</div>
        <div style="font-size:16px;line-height:1.4;color:#555">${esc(p.sub || "")}</div></div></div>`;
  }

  function buildStory(spec) {
    const d = spec.data, S = 1.9, v2 = (spec.design || 2) >= 2;
    CAM = v2 ? STORY_CAM2 : STORY_CAM;
    OPEN_AFTER = v2 && !d.coldOpen ? 0 : 0.8;
    // how the old site becomes the redesign: "flip" (the phone turns over) or "swipe" (a thumb swipes the new site in)
    const flip = v2 && (d.transition || "flip") === "flip";
    const T = storyTiming(d, v2), duration = T[T.length - 1][1];
    const PW = Math.round(390 * S) + 20, PH = Math.round(844 * S) + 20;
    const c = typeof d.cta === "object" ? d.cta : window.KIT.CTA[d.cta || "review"];
    // round 3 audit: vary the labels, top bar and end card between videos (seeded by the business, or data.look)
    const V = v2 ? lookFor(d) : null;
    const tag = b => b.show === "hook" ? (v2 ? `<em class="mono rd">${esc(V.hookTag)}</em>` : "")
      : b.show === "before" || b.show === "after" ? `<em class="mono ${b.show}">${b.show === "before" ? (v2 ? V.before : "Before") : (v2 ? V.after : "After")}</em>` : "";
    // round 3 audit: captions of two or three words that change about every second, not one line held for the beat
    const capText = (b, i) => !v2 ? `<span class="${b.show === "hook" ? "bs" : "is"}" data-max-lines="3">${esc(b.text || "")}</span>`
      : `<div class="cks">${(b.show === "end" ? [b.text || ""] : chunkText(b.text || "")).map((w, j) => `<span class="${b.show === "hook" ? "bs" : "is"} ck" data-j="${j}" data-max-lines="2">${esc(w)}</span>`).join("")}</div>`;
    const caps = d.beats.map((b, i) => b.show === "end" && !v2 ? "" :
      `<div class="scap${b.show === "hook" ? " shook" : ""}" data-b="${i}">${tag(b)}${capText(b, i)}</div>`).join("");
    const aud = window.KIT.audHTML(d, "light");
    const html = shell(v2 ? V.barText : LABEL).replace('<div id="v">', `<div id="v"${aud ? ' class="hasaud"' : ""}>`) + (aud ? `<div class="audw">${aud}</div>` : "") + caps +
      `<div id="win" style="position:absolute;left:0;right:0;top:${CAM.winTop}px;height:${CAM.winH}px;overflow:hidden${v2 ? ";perspective:2400px;perspective-origin:50% 42%" : ""}${v2 ? `;-webkit-mask-image:linear-gradient(to bottom,#000 ${CAM.safeMaxY + 60 - CAM.winTop}px,transparent ${CAM.safeMaxY + 200 - CAM.winTop}px)` : ""}">
       <div id="cam" style="position:absolute;left:0;top:0;width:${PW}px;height:${PH}px;transform-origin:0 0">
         <div id="lb" style="position:absolute;left:0;top:0;z-index:1">${window.KIT.phone("phb", d.before.screen, S)}</div>
         <div id="la" style="position:absolute;left:0;top:0;z-index:2${flip ? ";transform:scaleX(-1);visibility:hidden" : ""}">${window.KIT.phone("pha", d.after.screen, S)}</div>
         <div class="wipe" id="wipe"></div>
       </div><div id="tap"><i></i></div></div>` +
      (v2 ? `<div id="vcover" class="bg-${esc(((d.cover || {}).bg) || "ink")}"><div class="vband">${window.KIT.audHTML(d, ["blue", "paper", "amber"].includes((d.cover || {}).bg) ? "dark" : "light")}<span class="vpill is it">${esc((d.cover || {}).pill || "Website redesign")}</span><span class="vhook bs" data-max-lines="3">${esc((d.cover || {}).text || (d.beats[0] || {}).text || "")}</span></div><div class="vring"></div></div>` : "") +
      (v2 ? `<div id="endpill" class="ep-${V.pill}"><span class="mono">${esc(c.label)}</span><span class="bs">${esc(c.url)}</span></div>${d.strikeText ? `<div id="strike"><i></i><span>${esc(d.strikeText)}</span></div>` : ""}` : "") +
      `<div class="end"${v2 ? ' style="display:none"' : ""}><div style="display:flex;flex-direction:column;gap:28px"><span class="kick mono" style="font-size:30px">${esc(c.kicker)}</span><h2 class="is" data-max-lines="3">${esc(c.headline)}</h2><p class="sub" data-max-lines="2">${esc(c.sub)}</p></div>
         <div class="card"><span class="mono">${esc(c.label)}</span><span class="u bs">${esc(c.url)}</span></div></div></div>` +
      `<style>
        #v .scap{position:absolute;left:72px;right:72px;top:210px;opacity:0}
        #v .scap span{display:block;font-size:112px;line-height:.98}
        #v .scap.shook span{font-size:132px;line-height:.94}
        #v.hasaud .scap{top:${v2 ? 356 : 350}px}#v .audw{top:${v2 ? 258 : 252}px}
        #v #vcover .aud{margin-bottom:-8px}
        ${v2 ? `#v .scap{top:300px}
        #v .scap.shook span{font-size:104px}
        #v #endpill{position:absolute;left:120px;right:120px;top:1130px;z-index:90;opacity:0;background:var(--acc);color:#0B0B0B;border:0;border-radius:26px;padding:30px 36px;display:flex;flex-direction:column;gap:14px;box-shadow:0 30px 80px rgba(0,0,0,.6)}
        #v #endpill .mono{font-size:30px;color:#0B0B0B}
        #v #endpill .bs{font-size:84px;line-height:.92;color:#0B0B0B;white-space:nowrap}
        #v #endpill.ep-paper{background:#F4F1EA}
        #v #endpill.ep-line{background:#0B0B0B;border:5px solid var(--acc)}#v #endpill.ep-line .mono{color:#F4F1EA}#v #endpill.ep-line .bs{color:var(--acc)}
        #v .scap .cks{display:grid}#v .scap .cks .ck{grid-area:1/1;opacity:0;transform-origin:0 70%}
        #v.bar-none .bar{display:none}#v.bar-none .vh{opacity:0}
        #v.bar-thick .bar{height:10px}#v.bar-thick .bar i{background:var(--acc)}
        #v #strike{position:absolute;left:0;top:0;width:0;height:0;z-index:85;opacity:0}
        #v #vcover{position:absolute;inset:0;z-index:95;display:none;pointer-events:none}
        #v #vcover .vband{position:absolute;left:0;right:0;top:0;height:1000px;z-index:2;background:#0B0B0B;display:flex;flex-direction:column;justify-content:flex-end;gap:40px;padding:0 72px 64px;box-shadow:0 20px 60px rgba(0,0,0,.5)}
        #v #vcover .vpill{align-self:flex-start;background:var(--acc);color:#0B0B0B;font-size:72px;line-height:1;padding:22px 36px 26px;border-radius:20px;white-space:nowrap}
        #v #vcover .vhook{font-size:124px;line-height:.94;color:#F4F1EA}
        #v #vcover.bg-blue .vband{background:#8DC8E8}#v #vcover.bg-blue .vhook{color:#0B0B0B}#v #vcover.bg-blue .vpill{background:#0B0B0B;color:#8DC8E8}
        #v #vcover.bg-paper .vband{background:#F4F1EA}#v #vcover.bg-paper .vhook{color:#0B0B0B}
        #v #vcover.bg-amber .vband{background:#F5B841}#v #vcover.bg-amber .vhook{color:#0B0B0B}#v #vcover.bg-amber .vpill{background:#0B0B0B;color:#F5B841}
        #v #vcover .vring{position:absolute;z-index:1;border:8px solid var(--warn);border-radius:20px;box-shadow:0 0 0 9999px rgba(11,11,11,.5)}
        #v #strike i{position:absolute;left:0;top:-5px;height:10px;width:0;background:#FF5C5C;border-radius:5px;box-shadow:0 4px 18px rgba(0,0,0,.4)}
        #v #strike span{position:absolute;left:0;top:34px;white-space:nowrap;font-size:40px;font-weight:600;letter-spacing:-.02em;color:#fff;background:#FF5C5C;padding:12px 20px;border-radius:12px}` : ""}
        #v .scap em{display:block;font-style:normal;font-size:28px;letter-spacing:.18em;text-transform:uppercase;margin-bottom:22px;color:#8A867D}
        ${v2 ? `#v .scap em{font-size:34px;margin-bottom:18px}#v .scap em.rd{font-size:34px}#v .vh{font-size:30px}` : ""}
        #v .scap em.after{color:var(--acc)}
        #v .scap em.before{color:${v2 ? "var(--warn)" : "#8A867D"}}
        #v .scap em.rd{display:inline-block;background:var(--acc);color:#0B0B0B;font-weight:600;font-size:32px;letter-spacing:.12em;padding:18px 26px;border-radius:14px;margin-bottom:30px}
        #v .vh span:last-child{color:${v2 ? "var(--acc)" : "inherit"}}
        #v #tap{position:absolute;left:0;top:0;width:0;height:0;opacity:0;z-index:80}
        #v #tap i{position:absolute;left:-46px;top:-46px;width:92px;height:92px;border-radius:46px;background:rgba(15,15,15,.38);border:4px solid #fff;box-shadow:0 6px 30px rgba(0,0,0,.45)}
        #v #tap b{position:absolute;left:-46px;top:-46px;width:92px;height:92px;border-radius:46px;border:4px solid var(--acc)}
        #v .fring{position:absolute;border:5px solid var(--acc);border-radius:14px;box-shadow:0 0 0 9999px rgba(11,11,11,.0);opacity:0;pointer-events:none;z-index:50}
        ${v2 ? `#v .fring{border-width:7px;border-radius:16px}
        #v .fring.before{border-color:var(--warn);box-shadow:0 0 0 9999px rgba(11,11,11,.32)}
        #v .fring .ftag{position:absolute;left:-7px;top:calc(100% + 12px);white-space:nowrap;background:var(--warn);color:#0B0B0B;font-family:Geist,system-ui,sans-serif;font-weight:600;font-size:30px;letter-spacing:-.02em;padding:10px 16px;border-radius:10px}
        #v .fring .ftag.in{left:14px;top:34%}#v .fring .ftag.up{top:auto;bottom:calc(100% + 12px)}` : ""}
      </style>`;
    return { html, T, duration, coverAt: v2 ? 1.6 : 1.2, PW, PH, S, flip, look: V };
  }
  function storyMeasure(d, checks) {
    // focus rectangles in phone-local px (camera at identity), one per beat
    const cam = document.getElementById("cam"); cam.style.transform = "none";
    // measure the after phone face-on (design 2 keeps it turned over until the flip)
    const laEl = document.getElementById("la"), laT = laEl.style.transform; laEl.style.transform = "none";
    const cr = cam.getBoundingClientRect();
    const one = (side, mark, i, k) => {
      const ph = document.getElementById(side === "before" ? "phb" : "pha");
      const el = ph.querySelector(`[data-block="${CSS.escape(mark)}"]`);
      if (!el) { checks.push({ level: "error", msg: `Beat ${i + 1}: no block "${mark}" in the ${side} screen` }); return null; }
      const r = el.getBoundingClientRect(), scr = ph.querySelector(".scr"), sr = scr.getBoundingClientRect();
      if (i != null) {
        const ring = document.createElement("div"); ring.className = `fring ${side}`; ring.dataset.b = i; ring.dataset.k = k || 0;
        const b = d.beats[i], tg = Array.isArray(b.tags) ? b.tags[k || 0] : (k ? null : b.tags);
        // strict audit 9 Dec: a tall block's tag sat in the bottom UI zone, so tall blocks carry it inside, top-left
        const tp = Array.isArray(b.tagPos) ? b.tagPos[k || 0] : b.tagPos; // "above": keep the evidence under the block readable
        if (tg) ring.innerHTML = `<span class="ftag${r.height > 0.3 * sr.height ? " in" : tp === "above" ? " up" : ""}">${esc(tg)}</span>`;
        const pad = 8;
        ring.style.left = `${r.left - sr.left - pad}px`; ring.style.top = `${Math.max(0, r.top - sr.top - pad)}px`;
        ring.style.width = `${r.width + pad * 2}px`; ring.style.height = `${Math.min(r.height + pad * 2, sr.height)}px`;
        scr.appendChild(ring);
      }
      return { x: r.left - cr.left + r.width / 2, y: r.top - cr.top + r.height / 2, h: r.height, w: r.width, sx: r.left - sr.left, sy: r.top - sr.top };
    };
    // design 2 cold open uses the Up close pair (data.closeup) from the carousel
    if (TL && TL.v2) {
      const c = d.closeup || {};
      const pick = (side, k) => typeof k === "string" ? k : ((side.items || [])[Math.min(Math.max(k || 0, 0), (side.items || [1]).length - 1)] || {}).mark;
      const bm = pick(d.before, c.before), am = pick(d.after, c.after);
      if (!d.closeup) checks.push({ level: "warn", msg: "No data.closeup: the opening uses the first before and after items" });
      TL.close = { b: bm ? one("before", bm, null) : null, a: am ? one("after", am, null) : null };
    }
    // a tap can land on its own block ("tap": "book"), e.g. the button inside the focused card
    TL.tapAt = d.beats.map((b, i) => typeof b.tap === "string" && (b.show === "before" || b.show === "after") ? one(b.show, b.tap, null) : null);
    const out = d.beats.map((b, i) => {
      if (!b.focus || (b.show !== "before" && b.show !== "after")) return null;
      if (Array.isArray(b.focus)) {
        // a quick montage: several blocks flash in turn, camera frames them all
        const rs = b.focus.map((m, k) => one(b.show, m, i, k)).filter(Boolean);
        if (!rs.length) return null;
        const y = rs.reduce((t, r) => t + r.y, 0) / rs.length;
        if (TL && TL.v2 && b.show === "before" && (!Array.isArray(b.tags) || b.tags.length !== rs.length)) checks.push({ level: "warn", msg: `Beat ${i + 1}: give each montage block a short tag (beat.tags) so muted viewers see what's wrong` });
        return { x: rs[0].x, y, h: 0, many: rs.length, list: rs };
      }
      return one(b.show, b.focus, i, 0);
    });
    laEl.style.transform = laT;
    return out;
  }
  function camOn(f, z) {
    const { PW, PH } = TL;
    const tx = CAM.x0 - z * (f ? f.x : PW / 2);
    let ty = CAM.focusY - z * f.y;
    ty = Math.min(ty, CAM.top); ty = Math.max(ty, (CAM.minBottom ?? CAM.winH - CAM.bottomPad) - z * PH);
    return { z, tx: f && z > 1.3 ? tx : CAM.x0 - z * PW / 2, ty };
  }
  function storyCamFor(i) {
    const { spec, focus, PW } = TL; const b = spec.data.beats[i];
    if (TL.v2 && b.show === "end" && spec.data.payoff) return { z: 1, tx: CAM.x0 - PW / 2, ty: CAM.top };
    if (TL.v2 && b.show === "end" && TL.close && TL.close.a) return camOn(TL.close.a, 1);
    if (b.show === "hook" || b.show === "end" || !focus[i]) return { z: 1, tx: CAM.x0 - PW / 2, ty: CAM.top };
    const f = focus[i];
    const c = camOn(f, b.zoom || (f.many ? 1 : 1.12));
    // design 2: keep a tapped button above the app's caption band
    const tp = TL.v2 && TL.tapAt && TL.tapAt[i];
    if (tp) { const y = CAM.winTop + c.ty + c.z * tp.y + 60; if (y > CAM.safeMaxY) c.ty -= y - CAM.safeMaxY; }
    return c;
  }
  // design 2 montage: hard cuts, one block per cut, each held for an equal share of the beat
  const CUT_Z = 1.3;
  function cutAt(i, t) {
    const [a, bEnd] = TL.T[i], f = TL.focus[i], n = f.list.length, slot = (bEnd - a) / n;
    const j = Math.min(n - 1, Math.max(0, Math.floor((t - a) / slot)));
    // round 3 audit: no still longer than 1.2 s, so a long slot gets hard punch-ins on the same block
    const s0 = a + j * slot, sub = Math.floor((t - s0) / 1.1), zb = TL.spec.data.beats[i].zoom || CUT_Z;
    // audit 3b: a punch must never crop words or the tag, so a wide block gets a pull-back instead of a push-in
    const fj = f.list[j], pk = fj.w * zb * 1.3 <= 960 ? 1.3 : 0.8;
    return { j, slot, s0, sub, cam: camOn(fj, zb), f: fj };
  }
  function poseStory(t) {
    const { T, duration, spec } = TL; const d = spec.data; const q = s => document.querySelector(s);
    q("#v .bar i").style.width = `${(t / duration * 100).toFixed(2)}%`;
    let i = T.findIndex(([a, b]) => t >= a && t < b); if (i < 0) i = T.length - 1;
    const [a, bEnd] = T[i], b = d.beats[i], lt = t - a;
    // captions
    document.querySelectorAll("#v .scap").forEach(el => {
      const k = +el.dataset.b, [ka, kb] = T[k];
      const pin = k === 0 ? 1 : prog(t, ka, ka + 0.15), pout = prog(t, kb - 0.1, kb);
      el.style.opacity = t >= ka && t < kb ? pin * (1 - pout) : 0;
      el.style.transform = `translateY(${(1 - pin) * 28}px)`;
      // word groups: each one cuts in with a small pop, spread over the beat by word count
      const cks = el.querySelectorAll(".ck"); if (!cks.length) return;
      const wc = [...cks].map(c => c.textContent.split(/\s+/).length), tot = wc.reduce((x, y) => x + y, 0);
      // spoken captions: a word group shows when the voice says it (data.voWords), else spread by word count
      // if any group can't be found in the speech, or the times would hide a group, spread them all
      const prop = wc.map((_, j) => ka + (kb - ka) * wc.slice(0, j).reduce((x, y) => x + y, 0) / tot);
      const sayAt = TL.sayAt && TL.sayAt[k];
      const lead = k === 0 ? (d.voLead || 0) : 0;
      let st = sayAt ? sayAt.map((v, j) => j === 0 ? ka : v == null ? null : ka + lead + v) : null;
      if (!st || st.length !== cks.length || st.some((v, j) => v == null || (j > 0 && v < st[j - 1] + 0.25)) || st[st.length - 1] > kb - 0.25) st = prop;
      cks.forEach((c, j) => {
        const s0 = st[j], s1 = j === cks.length - 1 ? kb : st[j + 1];
        const on = t >= s0 && t < s1, p = clamp((t - s0) / 0.16);
        c.style.opacity = on ? 1 : 0;
        c.style.transform = `scale(${j === 0 && k === 0 && t < 0.05 ? 1 : 1.08 - 0.08 * ease(p)})`;
      });
    });
    // camera eases from the previous beat's framing to this one's over 0.7 s
    let cur = storyCamFor(i), prev = i > 0 ? storyCamFor(i - 1) : cur, m = prog(t, a, a + 0.35);
    if (TL.v2 && i > 0 && d.payoff && d.beats[i - 1].tap) prev = { z: 1, tx: CAM.x0 - TL.PW / 2, ty: CAM.top };
    // design 2 cold open: 0 to 0.8 s the redesign, pushing in on the fix; hard cut to the old site with a strike
    const cold = TL.v2 && i === 0 && d.coldOpen && TL.close && TL.close.a && TL.close.b;
    const inAfterOpen = cold && t < OPEN_AFTER;
    const HW = 0; // round 3 audit: no wide shot, open full-bleed on the problem
    if (cold) {
      const zc = 1.45;
      if (inAfterOpen) { const p = ease(t / OPEN_AFTER); cur = prev = camOn(TL.close.a, zc + 0.25 * p); }
      // round 3: the first second shows the whole old page (whip in, cookie bar and chat pop), then a hard cut to the problem
      else if (t < HW) { const zw = (CAM.safeMaxY - CAM.winTop - 30) / TL.PH; cur = prev = { z: zw, tx: CAM.x0 - zw * TL.PW / 2, ty: 10 }; }
      else { const p = ease((t - OPEN_AFTER - HW) / (bEnd - OPEN_AFTER - HW)); cur = prev = camOn(TL.close.b, zc + 0.05 * p); }
      m = 1;
    }
    if (TL.v2 && i === 1 && cold) { prev = camOn(TL.close.b, 1.5 * 1.07); }
    // data.openScroll (test 28 Dec 2026, views diagnosis): no still card at the start. From frame 0 the camera
    // travels down the old site like a thumb scroll, from the top of the page to the problem block, and the
    // next beat starts from there. Use with data.coverOpen false.
    const scrollOpen = TL.v2 && d.openScroll && TL.close && TL.close.b && !cold;
    if (scrollOpen && i === 0) {
      const p = ease(clamp((t - a) / Math.max(0.8, (bEnd - a) * 0.85))), s0 = { z: 1, tx: CAM.x0 - TL.PW / 2, ty: CAM.top }, e = camOn(TL.close.b, 1.35);
      cur = prev = { z: s0.z + (e.z - s0.z) * p, tx: s0.tx + (e.tx - s0.tx) * p, ty: s0.ty + (e.ty - s0.ty) * p }; m = 1;
    }
    if (scrollOpen && i === 1) prev = camOn(TL.close.b, 1.35);
    const cut = TL.v2 && TL.focus[i] && TL.focus[i].many ? cutAt(i, t) : null;
    if (cut) { cur = prev = cut.cam; m = 1; }
    let z = prev.z + (cur.z - prev.z) * m, tx = prev.tx + (cur.tx - prev.tx) * m, ty = prev.ty + (cur.ty - prev.ty) * m;
    if (TL.v2 && !inAfterOpen) {
      // a slow push-in through every beat, centred on what the beat is about, so the picture never holds still
      const k = cut ? 1 + 0.16 * Math.sin(Math.PI / 2 * clamp((t - cut.s0) / cut.slot)) : 1 + 0.12 * Math.sin(Math.PI / 2 * Math.min(1, (t - a) / Math.max(1.5, bEnd - a)));
      const fz = cut ? cut.f : (cold && i === 0) ? TL.close.b : (TL.tapAt && TL.tapAt[i]) || (TL.focus[i] && !TL.focus[i].many ? TL.focus[i] : null);
      const px = fz ? tx + z * fz.x : 540, py = fz ? ty + z * fz.y : CAM.winH / 3;
      tx = px - (px - tx) * k; ty = py - (py - ty) * k; z *= k;
      // the tap's payoff: once the button is pressed the camera pulls back to show the whole phone answering
      if (b.tap && d.payoff) {
        const pb = prog(t, a + 0.8, a + 1.25), full = { z: 1, tx: CAM.x0 - TL.PW / 2, ty: CAM.top };
        z += (full.z - z) * pb; tx += (full.tx - tx) * pb; ty += (full.ty - ty) * pb;
      }
    }
    const endP = b.show === "end" && !TL.v2 ? prog(t, a, a + 0.6) : 0;
    const firstAfter = d.beats.findIndex(x => x.show === "after");
    const cam = q("#cam");
    if (TL.v2) {
      // design 2 moves the phone in 3D (Graham 8 Dec: videos were a zoom on a flat screen). The phone holds a slight,
      // drifting angle like a hand-held product shot, and turns over to show the redesign: the old site is on the
      // front, the new one on the back (#la is pre-turned 180 degrees), so the before/after change is one physical move.
      const fa = firstAfter < 0 ? Infinity : T[firstAfter][0];
      // ease in and out so the phone passes edge-on in a couple of frames
      const fx = clamp((t - fa + 0.05) / 0.7), fp = !TL.flip ? 0 : inAfterOpen ? 1 : fx * fx * (3 - 2 * fx);
      // swipe: a thumb drags the old site off to the left and the redesign comes in behind it, like changing tabs
      const sp = TL.flip ? 0 : inAfterOpen ? 1 : ease(clamp((t - fa + 0.15) / 0.5));
      if (!TL.flip) {
        q("#lb").style.transform = `translateX(${-sp * TL.PW * 1.08}px)`; q("#la").style.transform = `translateX(${(1 - sp) * TL.PW * 1.08}px)`; q("#la").style.visibility = sp > 0 ? "visible" : "hidden"; q("#lb").style.visibility = sp >= 1 ? "hidden" : "visible";
      }
      // something changes about every second: inside a long beat, hard punch-in cuts alternate the framing
      const punch = false && (b.show === "before" || b.show === "after") && !b.tap && !(TL.focus[i] && TL.focus[i].many) && lt > 0.3
        ? (Math.floor((lt - 0.3) / 1.05) % 2 ? 1.12 : 1) : 1;
      // audit 3b: never crop through words: a block that would overflow the frame gets a pull-back cut instead
      const pfb = (cold && i === 0) ? TL.close.b : TL.focus[i] && !TL.focus[i].many ? TL.focus[i] : null;
      const pk = punch > 1 && pfb && z * 1.12 * pfb.w > 960 ? 0.86 : punch;
      z *= pk; tx = 540 - (540 - tx) * pk; ty = CAM.focusY - (CAM.focusY - ty) * pk;
      const tapCalm = b.tap ? 1 - 0.75 * prog(t, a, a + 0.3) : 1;
      let yaw, pitch;
      if (inAfterOpen) { yaw = -9 + 6 * ease(t / OPEN_AFTER); pitch = 6; }
      else if (b.show === "hook") {
        // round 3: the phone whips in from a hard angle in the first half second, then settles
        const w = i === 0 ? ease(clamp(lt / 0.9)) : 1;
        yaw = -16 - 12 * (1 - w) + 9 * ease(clamp(lt / Math.max(0.6, bEnd - a))); pitch = 9 + 4 * (1 - w) - 3 * ease(clamp(lt / 1.2));
        z *= 1 + 0.06 * (1 - w); tx = 540 - (540 - tx) * (1 + 0.06 * (1 - w)); ty = CAM.focusY - (CAM.focusY - ty) * (1 + 0.06 * (1 - w));
      }
      else if (b.show === "end") { yaw = 12 * ease(prog(t, a, a + 0.8)) + 10 * clamp((lt - 0.8) / 2.5); pitch = 7 * ease(prog(t, a, a + 0.8)); }
      else { const dir = b.show === "after" ? 1 : -1; yaw = dir * (7 - 4 * clamp(lt / 2)) * tapCalm + 1.5 * Math.sin(t * 1.3); pitch = (4 + 1.2 * Math.sin(t * 0.9)) * tapCalm; }
      const turn = 180 * fp, mid = Math.sin(Math.PI * fp);
      const zz = z * (1 - 0.42 * mid), px = TL.PW / 2, py = (CAM.winH * 0.42 - ty) / z;
      const ttx = tx + (z - zz) * (540 - tx) / z, tty = ty + (z - zz) * (CAM.winH * 0.42 - ty) / z;
      cam.style.transform = `translate(${ttx}px,${tty}px) scale(${zz}) translate(${px}px,${py}px) rotateX(${pitch}deg) rotateY(${turn + yaw}deg) translate(${-px}px,${-py}px)`;
      const dim = b.show === "end" ? 1 - 0.62 * prog(t, a, a + 0.4) : 1;
      q("#lb").style.opacity = dim; q("#la").style.opacity = dim; cam.style.opacity = 1;
      if (TL.flip) { const front = Math.cos((turn + yaw) * Math.PI / 180) > 0; const edge = Math.abs(Math.cos((turn + yaw) * Math.PI / 180)) < 0.16; q("#lb").style.visibility = front && !edge ? "visible" : "hidden"; q("#la").style.visibility = front || edge ? "hidden" : "visible"; }
      q("#la").style.clipPath = "none"; q("#wipe").style.opacity = 0;
      // round 3: the old site acts up in the first second: the cookie bar slams up, the chat bubble pops
      const fb = d.beats.findIndex(x => x.show === "before"), ff = fb >= 0 && TL.focus[fb] && TL.focus[fb].many ? TL.focus[fb] : null;
      const t0 = fb < 0 ? 0 : ff ? T[fb][0] + (T[fb][1] - T[fb][0]) * (ff.list.length - 1) / ff.list.length + 0.25 : T[fb][0] + 0.25;
      const ck = q('#phb [data-block="cookie"]'), ch = q('#phb [data-block="chat"]');
      if (ck) { const u = clamp((t - t0 - 0.55) / 0.22), o = u < 1 ? 1 - Math.pow(1 - u, 3) * 1 + Math.sin(u * Math.PI) * 0.12 : 1; ck.style.transform = `translateY(${(1 - o) * 110}%)`; ck.style.opacity = t - t0 < 0.55 ? 0 : 1; }
      if (ch) { const u = clamp((t - t0 - (ck ? 0.9 : 0.6)) / 0.25); ch.style.transform = `scale(${u <= 0 ? 0 : u < 1 ? 1.25 * Math.sin(u * Math.PI / 2) - 0.25 * u * u : 1})`; }
      const po = q("#payoff");
      if (po) {
        const ti = d.beats.findIndex(x => x.tap && x.show === "after"), pa = ti >= 0 ? T[ti][0] + 0.8 : Infinity, pp = ease(clamp((t - pa) / 0.32));
        // strict audit round 6: the booking sheet fades out under the end card (its "$63" showed through the URL pill)
        const ei = d.beats.findIndex(x => x.show === "end"), gone = ei >= 0 ? ease(clamp((t - T[ei][0]) / 0.3)) : 0;
        po.style.opacity = (t >= pa ? (po.classList.contains("po-call") ? pp : 1) : 0) * (1 - gone);
        if (po.classList.contains("po-sheet")) { po.querySelector(".po-dim").style.opacity = pp; po.querySelector(".po-card").style.transform = `translateY(${(1 - pp) * 60}px) scale(${0.9 + 0.1 * pp})`; po.querySelector(".po-card").style.opacity = pp; }
        else { const sub = po.querySelector(".po-sub"); sub.style.opacity = 0.55 + 0.45 * Math.abs(Math.cos((t - pa) * 2.4)); }
      }
    } else {
      cam.style.transform = `translate(${tx}px,${ty + endP * 300}px) scale(${z})`;
      cam.style.opacity = 1 - endP;
      // before / after: the after phone wipes in at the first "after" beat
      let w = firstAfter < 0 ? 0 : prog(t, T[firstAfter][0], T[firstAfter][0] + 0.45);
      if (inAfterOpen) w = 1;
      q("#la").style.clipPath = `inset(0 ${(100 - w * 100).toFixed(2)}% 0 0)`;
      const wipe = q("#wipe"); wipe.style.opacity = w > 0 && w < 1 && !inAfterOpen ? 1 : 0; wipe.style.left = `${w * TL.PW - 3}px`;
    }
    // focus ring on this beat's block
    const nRing = Array.isArray(b.focus) ? b.focus.length : 1, slot = (bEnd - a - 0.25) / nRing;
    document.querySelectorAll("#v .fring").forEach(r => {
      const k = +r.dataset.b, j = +(r.dataset.k || 0);
      if (cut && k === i) {
        const p = j === cut.j ? clamp((t - cut.s0 - 0.08) / 0.14) : 0;
        r.style.opacity = p; r.style.transform = `scale(${1.08 - 0.08 * ease(p)})`;
      } else r.style.opacity = k === i ? prog(t, a + 0.25 + j * slot, a + 0.4 + j * slot) : 0;
    });
    if (TL.v2) {
      // strike-through on the old site's block after the cut
      const st = q("#strike");
      if (st && cold && !inAfterOpen && TL.close.b && t >= HW) {
        const f = TL.close.b, sx = tx + z * (f.x - f.w / 2) , sy = CAM.winTop + ty + z * f.y;
        const p = ease((t - OPEN_AFTER - HW - 0.1) / 0.35);
        st.style.opacity = 1; st.style.transform = `translate(${Math.max(60, sx)}px,${sy}px)`;
        st.querySelector("span").style.top = `${z * f.h / 2 + 22}px`;
        st.querySelector("i").style.width = `${Math.min(z * f.w, 1080 - 120) * p}px`;
        st.querySelector("span").style.opacity = prog(t, OPEN_AFTER + HW + 0.35, OPEN_AFTER + HW + 0.5);
      } else if (st) st.style.opacity = 0;
      const ep = b.show === "end" ? prog(t, a + 0.05, a + 0.3) : 0, pill = q("#endpill");
      pill.style.opacity = ep; pill.style.transform = `translateY(${(1 - ep) * 30}px)`;
    }
    // thumb: moves in, presses, ripples
    const tap = q("#tap"); const f = (TL.tapAt && TL.tapAt[i]) || TL.focus[i];
    if (b.tap && f) {
      const sx = tx + z * f.x, sy = ty + z * f.y;
      const inP = prog(t, a + 0.2, a + 0.5), press = clamp((lt - 0.55) / 0.2), rip = clamp((lt - 0.6) / 0.5);
      tap.style.opacity = inP * (1 - prog(t, d.payoff ? a + 0.85 : bEnd - 0.3, d.payoff ? a + 1.05 : bEnd));
      tap.style.transform = `translate(${sx}px,${sy + (1 - inP) * 160}px)`;
      tap.querySelector("i").style.transform = `scale(${1 - 0.18 * Math.sin(press * Math.PI)})`;
      let ring = tap.querySelector("b"); if (!ring) { ring = document.createElement("b"); tap.appendChild(ring); }
      ring.style.opacity = rip > 0 && rip < 1 ? 1 - rip : 0; ring.style.transform = `scale(${1 + rip * 0.9})`;
    } else if (TL.v2 && b.hunt && cut) {
      // round 3: a thumb hunting the old page for the number: it lands on each block in turn and nothing happens
      const f2 = cut.f, u = (t - cut.s0) / cut.slot, dx = (cut.j % 2 ? -1 : 1) * 0.18 * f2.w;
      const sx = tx + z * (f2.x + dx * (1 - ease(clamp(u / 0.35)))), sy = ty + z * (f2.y + f2.h * 0.1) + 40 * (1 - ease(clamp(u / 0.35)));
      tap.style.opacity = Math.min(1, u * 8, (1 - u) * 8); tap.style.transform = `translate(${sx}px,${sy}px)`;
      const pr = clamp((u - 0.42) / 0.14), rp = clamp((u - 0.5) / 0.35);
      tap.querySelector("i").style.transform = `scale(${1 - 0.18 * Math.sin(pr * Math.PI)})`;
      let ring = tap.querySelector("b"); if (!ring) { ring = document.createElement("b"); tap.appendChild(ring); }
      ring.style.borderColor = "#fff"; ring.style.opacity = rp > 0 && rp < 1 ? 1 - rp : 0; ring.style.transform = `scale(${1 + rp * 1.4})`;
      const sh = u > 0.62 && u < 0.85 ? Math.sin((u - 0.62) * 80) * 10 : 0; tap.style.transform = `translate(${sx + sh}px,${sy}px)`;
    } else tap.style.opacity = 0;
    { const rg = tap.querySelector("b"); if (rg && !(TL.v2 && b.hunt && cut)) rg.style.borderColor = ""; }
    if (TL.v2 && !TL.flip && firstAfter >= 0) {
      // the thumb that does the swipe
      const fa = T[firstAfter][0], sw = clamp((t - fa + 0.3) / 0.75);
      if (sw > 0 && sw < 1) {
        const x = 860 - 620 * ease(clamp((sw - 0.2) / 0.7)), y = CAM.winTop + 760 - 30 * Math.sin(Math.PI * sw);
        tap.style.opacity = Math.min(1, sw * 5, (1 - sw) * 5); tap.style.transform = `translate(${x}px,${y}px)`;
        tap.querySelector("i").style.transform = "scale(.92)"; const rg = tap.querySelector("b"); if (rg) rg.style.opacity = 0;
      }
    }
    // end card
    const e = b.show === "end" ? prog(t, a + 0.1, a + 0.45) : 0; const end = q("#v .end"); end.style.opacity = e; end.style.transform = `translateY(${(1 - e) * 40}px)`;
  }

  // ---------------- stat video (stat-carousel data, animated) ----------------
  function buildStat(spec) {
    const d = spec.data; const fmt = window.FORMATS["stat-carousel"];
    const T = []; let t = 0;
    d.slides.forEach((sl, i) => { const len = sl.secs || (sl.type === "cta" ? 3.4 : sl.type === "statement" || sl.type === "loading" ? 3.6 : 3.0); T.push([t, t += len]); });
    const html = shell(d.videoLabel || "Research") + d.slides.map((_, i) => `<div class="stage-slide" data-i="${i}">${fmt.slide(d, i + 1)}</div>`).join("") + `</div>`;
    return { html, T, duration: t, coverAt: Math.min(1.8, T[0][1] - 0.2) };
  }
  function poseStat(t) {
    const { T, duration } = TL;
    document.querySelector("#v .bar i").style.width = `${(t / duration * 100).toFixed(2)}%`;
    document.querySelectorAll("#v .stage-slide").forEach(el => {
      const i = +el.dataset.i, [a, b] = T[i], last = i === T.length - 1;
      const pin = i === 0 ? 1 : prog(t, a, a + 0.35), pout = last ? 0 : prog(t, b - 0.25, b);
      const vis = t >= a && (t < b || last);
      el.style.opacity = vis ? pin * (1 - pout) : 0;
      el.style.transform = `translateY(${(1 - pin) * 40}px)`;
      const lt = t - a;
      el.querySelectorAll('[data-anim="grow"]').forEach((g, k) => { g.style.transformOrigin = "0 50%"; g.style.transform = `scaleX(${ease((lt - 0.3 - k * 0.15) / 0.9)})`; });
      el.querySelectorAll('[data-anim="count"]').forEach(c => {
        const raw = c.dataset.v, m = raw.match(/^([^\d]*)([\d,]*\.?\d+)(.*)$/); if (!m) return;
        const target = parseFloat(m[2].replace(/,/g, "")), dec = (m[2].split(".")[1] || "").length;
        const v = i === 0 ? target : target * ease((lt - 0.15) / 1.0);
        let s = v.toFixed(dec); if (m[2].includes(",")) s = Number(s).toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec });
        c.textContent = m[1] + s + m[3];
      });
      const dots = [...el.querySelectorAll('[data-anim="dot"]')];
      dots.forEach((dt, k) => { const on = dt.dataset.on === "1" && lt > 0.4 + k * 0.06; dt.style.background = on ? "var(--acc)" : "rgba(244,241,234,.12)"; });
    });
  }

  window.prepareVideo = async function (spec) {
    const checks = []; window.__checks = checks;
    const stage = document.getElementById("stage");
    let built;
    window.seedFeel(spec.id);
    if (spec.format === "redesign-video") built = buildRedesign(spec);
    else if (spec.format === "stat-video") built = buildStat(spec);
    else if (spec.format === "story-video") built = buildStory(spec);
    else return { checks: [{ level: "error", msg: `Unknown video format ${spec.format}` }], fps: 30, duration: 0 };
    stage.innerHTML = built.html;
    stage.classList.toggle("v2", (spec.design || 2) >= 2);
    if (built.look) {
      document.getElementById("v").classList.add(`bar-${built.look.bar}`);
      const ps = document.querySelector("#pha .screen");
      if (spec.data.payoff && ps) ps.insertAdjacentHTML("beforeend", payoffHTML(spec.data));
    }
    await window.KIT.checkFonts(checks);
    await window.KIT.waitImages(checks);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    window.KIT.audFit(900);
    TL = { ...built, spec, markIdx: { before: [], after: [] }, v2: (spec.design || 2) >= 2 };
    if (spec.format === "redesign-video") {
      window.KIT.placeMarkers({ phb: spec.data.before.items, pha: spec.data.after.items }, checks);
      TL.markIdx.before = built.T.before; TL.markIdx.after = built.T.after;
      document.querySelectorAll("#v .mk").forEach(m => { m.style.opacity = 0; });
    }
    if (spec.format === "story-video") {
      TL.focus = storyMeasure(spec.data, checks);
      TL.sayAt = sayTimes(spec.data);
      if (TL.v2) {
        if (built.duration > 20.5) checks.push({ level: "warn", msg: `Video is ${built.duration.toFixed(1)} s, aim for 15 to 20 s: cut words or merge before beats into one montage beat` });
        // nothing that matters in the bottom fifth: check each focused block's resting position
        spec.data.beats.forEach((b, i) => {
          const f = TL.focus[i]; if (!f || f.many) return;
          const c = storyCamFor(i), y = CAM.winTop + c.ty + c.z * f.y;
          if (y > CAM.safeMaxY) checks.push({ level: "warn", msg: `Beat ${i + 1}: "${b.focus}" sits at y ${Math.round(y)}, under the app buttons; zoom in or pick a higher block` });
          const tp = TL.tapAt[i]; if (tp) { const ty = CAM.winTop + c.ty + c.z * tp.y; if (ty > CAM.safeMaxY) checks.push({ level: "warn", msg: `Beat ${i + 1}: tap target "${b.tap}" sits at y ${Math.round(ty)}, under the app buttons` }); }
        });
      }
      spec.data.beats.forEach((b, i) => {
        if (b.show !== "end" && words(b.text) > 6) checks.push({ level: "warn", msg: `Beat ${i + 1}: on-screen line has ${words(b.text)} words, keep it to 6 or fewer` });
        if (!b.vo) checks.push({ level: "error", msg: `Beat ${i + 1}: no spoken line (vo)` });
        // on-screen words come from the spoken line (Graham, 10 Dec: the screen must match what's said)
        if (TL.v2 && b.vo && b.text) {
          const said = new Set(normWords(b.vo.replace(/\[[^\]]*\]/g, " ")));
          const off = normWords(b.text).filter(w => !said.has(w) && !/[\d$%]/.test(w)); // numbers may be written as digits
          if (off.length) checks.push({ level: "warn", msg: `Beat ${i + 1}: on-screen words not in the spoken line (${off.join(", ")}): lift the words from the script` });
        }
      });
    }
    // layout checks on every caption (they exist in the DOM even while hidden)
    document.querySelectorAll("#v [data-max-lines]").forEach(el => {
      const cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
      const n = Math.round(el.getBoundingClientRect().height / lh), max = +el.dataset.maxLines;
      if (n > max) checks.push({ level: "error", msg: `Too long for video (${n} lines, max ${max}): "${el.textContent.trim().slice(0, 60)}"` });
    });
    window.frame(0);
    const starts = spec.format === "story-video" ? built.T.map(r => r[0]) : null;
    const sfx = spec.format === "story-video" && TL.v2 && TL.close && TL.close.a && TL.close.b ? [OPEN_AFTER] : [];
    if (TL.v2 && spec.format === "story-video" && !(TL.close && TL.close.b)) checks.push({ level: "warn", msg: "No data.closeup.before: the Reel cover needs a problem block to show" });
    return { fps: 30, duration: Math.round(built.duration * 30) / 30, coverAt: built.coverAt, checks, starts, sfx, coverMode: TL.v2 && spec.format === "story-video" };
  };

  // design 2 story video cover (the Reel's grid tile): a solid band with a big "Website redesign" pill and
  // the hook, over a dimmed screenshot of the usual homepage's problem block (not its logo or header)
  window.showCover = function () {
    if (!TL || TL.spec.format !== "story-video" || !TL.v2) return false;
    window.frame(TL.coverAt || 1.0);
    return coverOverlay(0);
  };
  // strict audit 9 Dec: the first frame must carry the whole hook with the problem already ringed, so the
  // hook beat IS the cover (with a slow push), then a hard cut to the old site
  function coverOverlay(p) {
    const q = s => document.querySelector(s);
    document.querySelectorAll("#v .scap, #v .fring, #v #strike, #v #tap, #v #endpill").forEach(el => { el.style.opacity = 0; });
    q("#la").style.clipPath = "inset(0 100% 0 0)";
    q("#wipe").style.opacity = 0;
    const f = TL.close && TL.close.b; if (!f) return false;
    const z = 1.35 + 0.08 * ease(clamp(p)), c = camOn(f, z);
    c.ty = (1110 - CAM.winTop) - z * (f.y - f.h / 2); // the block's top sits just under the band, inside the 3:4 grid crop (y 240 to 1680)
    q("#cam").style.transform = `translate(${c.tx}px,${c.ty}px) scale(${z})`;
    q("#cam").style.opacity = 1;
    const ring = q("#vcover .vring");
    ring.style.left = `${Math.max(36, c.tx + z * (f.x - f.w / 2) - 16)}px`; ring.style.top = `${CAM.winTop + c.ty + z * (f.y - f.h / 2) - 16}px`;
    ring.style.width = `${Math.min(1080 - 72, z * f.w + 32)}px`; ring.style.height = `${Math.min(330, z * f.h + 32)}px`;
    // data.coverRing {y, h}: ring a band of a tall block (y = fraction down the block, h = screen px), e.g. the stairs in a hero photo
    const cr = TL.spec.data.coverRing;
    if (cr && cr.hide) ring.style.display = "none";
    else if (cr) { ring.style.top = `${CAM.winTop + c.ty + z * (f.y - f.h / 2 + f.h * (cr.y || 0)) - 16}px`; ring.style.height = `${Math.min(420, z * (cr.h || 120) + 32)}px`; }
    q("#vcover").style.display = "block";
    return true;
  }

  window.frame = function (t) {
    if (!TL) return;
    // no film grain in video: moving grain took the file from 3.6 MB to 35 MB, and at a sane bitrate it blocked up the text; platforms re-encode harder still
    if (TL.spec.format === "redesign-video") poseRedesign(t);
    else if (TL.spec.format === "story-video") {
      poseStory(t);
      const vc = document.querySelector("#vcover");
      if (vc) vc.style.display = "none";
      const ch = TL.spec.data.coverHold, cEnd = TL.T ? (ch ? Math.min(ch, TL.T[0][1]) : TL.T[0][1]) : 0;
      // data.coverHold (s): show the bold cover for just the first moment, then cut to the page (strict audit round 4)
      if (TL.v2 && TL.spec.data.coverOpen !== false && TL.T && t < cEnd) coverOverlay(t / cEnd);
    }
    else poseStat(t);
  };
})();
