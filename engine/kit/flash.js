// scene-video, data.scene "flash" (Dec 2026): one number in 6 to 8 seconds, for Shorts and Reels volume.
// Frame 0 already holds the whole hook, the big number and the source line: there is no build-up and no
// count-up. One supporting line lands a moment later and leaves before the end, so the last frame is the
// first frame and the video loops without a seam. Everything that moves in between is periodic over the
// video's length (the light, a slow breath on the number, the bar's sheen) for the same reason.
// All text sits inside the centred 900 x 1400 safe box (x 90 to 990, y 260 to 1660), clear of the app buttons.
//
// spec.data:
//   scene "flash"
//   flash {
//     hook       the owner-facing line, set in Big Shoulders caps (9 words at most)
//     value      the number, short and whole: "3 in 4", "0", "11 s"
//     qualifier  optional small word above the number: "Nearly", "Over"
//     line       one supporting sentence that says "of what" (Gloock serif)
//     source     the source line, on screen for the whole video
//     kicker     optional small line on top, default "From our study"
//     share      optional 0 to 100: a 20-segment bar under the number, filled to that share
//   }
//   tone "problem" (amber number, default) | "fix" (blue number)
//   bg   "ink" (default) | "blue" | "paper" | "amber"
//   vo   optional: one short spoken sentence
//   secs optional length, 6 to 8 (default 7; a longer voice line stretches it, the render fails past 8)
//   audience  (data.audience) the reader in a chip above the kicker, which then drops its own chip
//   phone     (data.phone {screen, focus, side: "right"|"left"}) an invented website on a phone beside the words:
//             the words take the other column and shrink to fit; the source line stays full width underneath
// Numbers are fact-checked like stat posts (engine/factcheck.py): they must be in data/lighthouse-2026.json
// or assets/proof/*/result.json, and the spec needs "sources".
(function () {
  const { esc } = window.KIT;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
  const words = s => (s || "").replace(/\[[^\]]*\]/g, " ").trim().split(/\s+/).filter(Boolean).length;
  const SAFE = { x0: 90, x1: 990, y0: 260, y1: 1660 };
  // background, text, number colour by tone, quiet text
  const BG = {
    ink: { bg: "#0B0B0B", fg: "#F4F1EA", problem: "#F5B841", fix: "#8DC8E8", dim: "rgba(244,241,234,.72)", light: "rgba(141,200,232,.16)", off: "rgba(244,241,234,.14)" },
    blue: { bg: "#8DC8E8", fg: "#0B0B0B", problem: "#0B0B0B", fix: "#0B0B0B", dim: "rgba(11,11,11,.72)", light: "rgba(255,255,255,.35)", off: "rgba(11,11,11,.16)" },
    paper: { bg: "#F4F1EA", fg: "#0B0B0B", problem: "#B26A00", fix: "#2F6F93", dim: "rgba(11,11,11,.66)", light: "rgba(255,255,255,.7)", off: "rgba(11,11,11,.12)" },
    amber: { bg: "#F5B841", fg: "#0B0B0B", problem: "#0B0B0B", fix: "#0B0B0B", dim: "rgba(11,11,11,.72)", light: "rgba(255,255,255,.32)", off: "rgba(11,11,11,.16)" },
  };
  const LINE_IN = 0.9, LINE_OUT = 0.5; // the supporting line lands at 0.9 s and is gone 0.5 s before the loop
  const COL = 470, PS = 0.98; // the words' column beside a phone, and the phone's scale
  let F = null;

  const STYLE = `
  #fl{position:relative;width:1080px;height:1920px;overflow:hidden;font-family:Geist,system-ui,sans-serif}
  #fl .lt{position:absolute;width:1500px;height:1500px;border-radius:50%;left:0;top:0;pointer-events:none}
  #fl .box{position:absolute;left:${SAFE.x0}px;top:${SAFE.y0}px;width:${SAFE.x1 - SAFE.x0}px;height:${SAFE.y1 - SAFE.y0}px;display:flex;flex-direction:column;align-items:flex-start}
  #fl .kk{font-weight:600;font-size:34px;line-height:1.15;letter-spacing:-.005em;padding:12px 22px 14px;border-radius:14px;margin-bottom:34px}
  #fl .hk{font-size:112px;line-height:.95;margin:0 0 44px;max-width:900px}
  #fl .ql{font-weight:600;font-size:44px;line-height:1;margin:0 0 26px}
  #fl .nm{font-size:440px;line-height:.84;white-space:nowrap;transform-origin:0 60%;margin:0 0 26px}
  #fl .bar{display:flex;gap:8px;width:900px;height:34px;margin:8px 0 40px;position:relative}
  #fl .bar i{flex:1;border-radius:6px}
  #fl .ln{font-size:72px;line-height:1.1;max-width:900px;margin:0;transform-origin:0 100%}
  #fl .sr{font-size:30px;line-height:1.25;font-weight:500;margin-top:auto;max-width:900px}
  #fl .aud{margin-bottom:24px}
  #fl.hasaud .kk{background:none!important;padding:0;border-radius:0;margin-bottom:26px}
  #fl.hasphone .box>*:not(.sr):not(.aud){max-width:${COL}px}
  #fl.hasphone .bar{width:${COL}px}
  #fl.hasphone .ln{font-size:54px}
  #fl.sp-left .box>*:not(.sr):not(.aud){margin-left:${900 - COL}px}`;

  function build(spec) {
    const d = spec.data, f = d.flash || {}, c = BG[d.bg] || BG.ink, num = c[d.tone === "fix" ? "fix" : "problem"];
    const share = f.share == null ? null : clamp(+f.share / 100);
    const bar = share == null ? "" : `<div class="bar" id="flbar">${Array.from({ length: 20 }, (_, k) => `<i data-k="${k}" style="background:${k < Math.round(share * 20) ? num : c.off}"></i>`).join("")}</div>`;
    const K = window.KIT, aud = K.audHTML(d, d.bg && d.bg !== "ink" && BG[d.bg] ? "dark" : "light");
    const side = K.hasPhone(d) ? K.sideOf(d, ["right", "left"], window.__checks) : null;
    const phone = side ? K.sidePhoneHTML(d, PS).replace('class="sph" id="sph" style="', `class="sph" id="sph" style="left:${side === "left" ? SAFE.x0 - 4 : SAFE.x1 - Math.round(390 * PS) - 16}px;top:450px;`) : "";
    const html = `<style>${STYLE}</style><div id="fl" class="${aud ? "hasaud" : ""}${side ? ` hasphone sp-${side}` : ""}" style="background:${c.bg};color:${c.fg}">
      <div class="lt" id="fllt" style="background:radial-gradient(circle,${c.light},rgba(0,0,0,0) 62%)"></div>${phone}
      <div class="box">
        ${aud ? aud.replace('data-aud="1"', 'data-aud="1" data-safe="audience"') : ""}
        <span class="kk" data-safe="kicker" style="background:${c.fg};color:${aud ? c.dim : c.bg}">${esc(f.kicker || "From our study")}</span>
        <h1 class="hk bs" data-safe="hook" data-max-lines="${side ? 6 : 3}">${esc(f.hook || "")}</h1>
        ${f.qualifier ? `<p class="ql" data-safe="qualifier" style="color:${c.dim}">${esc(f.qualifier)}</p>` : ""}
        <div class="nm bs" id="flnum" data-safe="number" style="color:${num}">${esc(String(f.value == null ? "" : f.value))}</div>
        ${bar}
        <p class="ln is" id="flline" data-safe="supporting line" data-max-lines="${side ? 6 : 3}">${esc(f.line || "")}</p>
        <p class="sr" data-safe="source" data-max-lines="2" style="color:${c.dim}">${esc(f.source || "")}</p>
      </div></div>`;
    return { html, share, side };
  }

  function length(d, checks) {
    const want = clamp(+d.secs || 7, 6, 8), lead = d.voLead || 0, vd = (d.voDurations || [])[0];
    const voice = d.vo ? lead + (vd != null ? vd : 0.05 + words(d.vo) / 3.2) + LINE_OUT : 0;
    if (d.secs && (+d.secs < 6 || +d.secs > 8)) checks.push({ level: "warn", msg: `data.secs ${d.secs}: a number flash runs 6 to 8 s, using ${want}` });
    if (voice > 8) checks.push({ level: "error", msg: `The spoken line needs ${voice.toFixed(1)} s and a number flash is 8 s at most: one short sentence` });
    return Math.max(want, Math.min(voice, 12));
  }

  function pose(t) {
    const { dur, share } = F, q = s => document.querySelector(s);
    const ph = (t % dur) / dur * Math.PI * 2; // one turn per loop
    if (F.P) window.KIT.sidePhonePose(F.P, t, 0, 0, { loop: (t % dur) / dur, tilt: F.side === "left" ? 6 : -6 });
    q("#fllt").style.transform = `translate(${-420 + 260 * Math.cos(ph)}px,${-520 + 200 * Math.sin(ph)}px)`;
    // the number: whole from frame 0, breathing in and out once per loop, with a small kick as the line lands
    const kick = t >= LINE_IN ? Math.sin(clamp((t - LINE_IN) / 0.3) * Math.PI) * 0.035 : 0;
    q("#flnum").style.transform = `scale(${1 + 0.022 * (1 - Math.cos(ph)) + kick})`;
    // the supporting line: in at LINE_IN, out before the loop point
    const pin = ease((t - LINE_IN) / 0.28), pout = ease((t - (dur - LINE_OUT)) / 0.3), ln = q("#flline");
    ln.style.opacity = t < LINE_IN ? 0 : pin * (1 - pout);
    ln.style.transform = `translateY(${(1 - pin) * 36 + pout * 24}px)`;
    if (share != null) {
      const on = Math.round(share * 20), head = ((t % dur) / dur) * (on + 6) - 3; // a sheen runs along the filled part once per loop
      document.querySelectorAll("#flbar i").forEach((el, k) => { el.style.opacity = k < on ? 0.72 + 0.28 * clamp(1 - Math.abs(k - head) / 2.5) : 1; });
    }
  }

  const base = { prepare: window.prepareVideo, frame: window.frame, cover: window.showCover };
  window.prepareVideo = async function (spec) {
    if (!(spec.format === "scene-video" && (spec.data || {}).scene === "flash")) { F = null; return base.prepare(spec); }
    const checks = []; window.__checks = checks;
    const d = spec.data, f = d.flash || {};
    window.seedFeel(spec.id);
    const b = build(spec);
    const stage = document.getElementById("stage"); stage.innerHTML = b.html; stage.classList.add("v2");
    await window.KIT.checkFonts(checks); await window.KIT.waitImages(checks);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    ["hook", "value", "line", "source"].forEach(k => { if (f[k] == null || String(f[k]).trim() === "") checks.push({ level: "error", msg: `Number flash: data.flash.${k} is missing` }); });
    if (words(f.hook) > 9) checks.push({ level: "warn", msg: `Hook has ${words(f.hook)} words; caps get hard to read past 9` });
    if (/\d\.\d/.test(String(f.value || "")) || String(f.value || "").length > 7) checks.push({ level: "warn", msg: `Big number "${f.value}" should be short and whole (like "3 in 4"); put the exact figure in the line or the source` });
    // the number is as big as the box allows
    const num = document.getElementById("flnum");
    let px = 440; while (px > 120 && num.scrollWidth > (b.side ? COL - 40 : 850)) { px -= 10; num.style.fontSize = px + "px"; }
    F = { ...b, spec, dur: 0 };
    F.dur = Math.round(length(d, checks) * 30) / 30;
    window.KIT.audFit(900);
    if (b.side || d.audience) {
      // beside a phone, or under the audience chip: the hook, then the number, give way until the source line is back inside the safe box
      const hk = document.querySelector("#fl .hk"), sr = document.querySelector("#fl .sr"), box = document.querySelector("#fl .box"), ln = document.getElementById("flline");
      let hp = b.side ? 84 : 112, guard = 0;
      const lines = el => Math.round(el.offsetHeight / parseFloat(getComputedStyle(el).lineHeight));
      const over = () => { const last = sr.previousElementSibling; return last.offsetTop + last.offsetHeight + 30 + sr.offsetHeight > box.clientHeight || (b.side && (lines(hk) > 6 || [...hk.textContent.split(/\s+/)].some(w => w.length * hp * 0.5 > COL))); };
      if (b.side) hk.style.fontSize = hp + "px";
      while (over() && guard++ < 60) {
        if (hp > (b.side ? 60 : 88)) { hp -= 4; hk.style.fontSize = hp + "px"; }
        else if (px > 170) { px -= 10; num.style.fontSize = px + "px"; }
        else break;
      }
      void ln;
    }
    if (b.side) F.P = window.KIT.sidePhonePrepare(d, PS, checks);
    // layout: line counts, then every text block inside the safe box with the supporting line showing
    pose(F.dur / 2);
    num.style.transform = "scale(1.06)"; // its largest size
    document.querySelectorAll("#fl [data-max-lines]").forEach(el => {
      const cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight), n = Math.round(el.offsetHeight / lh), max = +el.dataset.maxLines;
      if (n > max) checks.push({ level: "error", msg: `Too long for a number flash (${n} lines, max ${max}): "${el.textContent.trim().slice(0, 60)}"` });
    });
    document.querySelectorAll("#fl [data-safe]").forEach(el => {
      const r = el.getBoundingClientRect();
      if (r.width && (r.left < SAFE.x0 - 1 || r.right > SAFE.x1 + 1 || r.top < SAFE.y0 - 1 || r.bottom > SAFE.y1 + 1))
        checks.push({ level: "error", msg: `The ${el.dataset.safe} runs outside the safe box (x ${Math.round(r.left)} to ${Math.round(r.right)}, y ${Math.round(r.top)} to ${Math.round(r.bottom)}): shorten the text` });
    });
    const els = [...document.querySelectorAll("#fl [data-safe]")].map(el => [el.dataset.safe, el.getBoundingClientRect()]).filter(([, r]) => r.height);
    for (let i = 1; i < els.length; i++) if (els[i][1].top < els[i - 1][1].bottom - 28) checks.push({ level: "error", msg: `The ${els[i][0]} overlaps the ${els[i - 1][0]}: shorten the text` });
    if (F.P) window.KIT.phoneOverlap("#fl [data-safe]", checks, "text");
    window.frame(0);
    return { fps: 30, duration: F.dur, coverAt: F.dur / 2, checks, starts: [0], coverMode: false,
             sfx: [{ at: 0.02, kind: "hit" }, { at: LINE_IN, kind: "pop" }, { at: F.dur - LINE_OUT, kind: "whoosh" }] };
  };
  window.frame = function (t) { if (F) return pose(t); return base.frame(t); };
  window.showCover = function () { if (F) { pose(F.dur / 2); return true; } return base.cover ? base.cover() : false; };
})();
