// race-video (Dec 2026): "same guest, two websites". Two phones side by side run the same booking
// at the same moment: the usual site on the left, the redesign on the right. A live clock ticks above
// them, a thumb taps and types on both, and the camera moves between them as the voice tells the story.
// Built after Graham's 16 Dec review ("the vids aren't amazing"): the story-video template was one phone
// in the middle of a black frame, a 3 to 4 s static cover, and the same arc every week. This format has
// stakes (a clock, a race, money lost), something moving in every frame, and a real sound design.
//
// spec.data:
//   before/after.screen   the usual site (left) and the redesign (right), from screens/
//   clock "10:40"         time of day on the HUD and both status bars; clockSec = starting seconds
//   labels {left, right}  chips over the phones; done {left, right} = chips once each side has finished
//   beats [{text, vo, focus, left: [action], right: [action]}]
//     focus: "both" | "left" | "right" | "left-big" | "right-big" | "end"
//     action (at = seconds from the beat's start):
//       {tap: block}                       thumb taps a block (data-block id)
//       {type: [strings], into: block}     taps each input box in the block in turn and types into it
//       {sheet: true}                      the side's sheet (data.sheets.left/right) slides up
//       {lost: true}                       left: phone greys out, red stamp (data.lost)
//   sheets {left: {kind: "web"|"booked", title, sub, button}, right: {...}}
//   lost {title, sub}
//   cta {word, sub}                        end card: "Comment WORD" + one line
//   mode "walk"                            booking walk: the clock becomes two tap counters, one per phone, that
//                                          climb with every thumb tap (each typed box is one tap). Run the usual
//                                          site first ("left-big" beats), then the same booking on the redesign.
(function () {
  const { esc } = window.KIT;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
  const inout = x => { x = clamp(x); return x * x * (3 - 2 * x); };
  const words = s => (s || "").replace(/\[[^\]]*\]/g, " ").trim().split(/\s+/).filter(Boolean).length;
  const normWords = s => (s || "").toLowerCase().replace(/\[[^\]]*\]/g, " ").replace(/[‘’“”"'.,!?:;…()–—-]/g, " ").split(/\s+/).filter(Boolean);
  let R = null;

  const S = 1.17, SW = Math.round(390 * S), SH = Math.round(844 * S), BW = SW + 20, BH = SH + 20;
  const PHONE_TOP = 760;
  // where each phone sits for each kind of beat: centre x, top y, scale, brightness, tilt (deg)
  const LAYOUT = {
    both: { L: [270, PHONE_TOP, 1, 1, 7], R: [810, PHONE_TOP, 1, 1, -7] },
    left: { L: [282, PHONE_TOP - 10, 1.05, 1, 5], R: [818, PHONE_TOP + 10, 0.95, 0.5, -9] },
    right: { L: [262, PHONE_TOP + 10, 0.95, 0.5, 9], R: [798, PHONE_TOP - 10, 1.05, 1, -5] },
    "left-big": { L: [540, PHONE_TOP + 20, 1.24, 1, 0], R: [1250, PHONE_TOP + 40, 0.9, 0.35, -12] },
    "right-big": { L: [-170, PHONE_TOP + 40, 0.9, 0.35, 12], R: [540, PHONE_TOP + 20, 1.24, 1, 0] },
    end: { L: [300, 1070, 0.62, 0.8, 6], R: [780, 1070, 0.62, 1, -6] },
  };

  function timing(d) {
    const vd = d.voDurations || [];
    let t = 0;
    return d.beats.map((b, i) => {
      const last = i === d.beats.length - 1;
      const read = 0.3 + words(b.text) / 3.8;
      const lead = i === 0 ? (d.voLead || 0) : 0; // first line waits for the lead-in (see render.py VO_LEAD)
      const voice = lead + (vd[i] != null ? vd[i] + (last ? 0.5 : 0.06) : (b.vo ? 0.05 + words(b.vo) / 3.2 : 0));
      const len = b.secs || Math.max(read, voice, last ? 1.6 : 1.0);
      const r = [t, t + len]; t += len; return r;
    });
  }
  function chunkText(s) {
    const out = [];
    s.split(/(?<=[.?!,:;])\s+/).forEach(part => {
      const w = part.split(/\s+/).filter(Boolean); if (!w.length) return;
      const n = w.length <= 3 ? 1 : Math.ceil(w.length / 3), base = Math.floor(w.length / n), extra = w.length % n;
      let k = 0; for (let j = 0; j < n; j++) { const len = base + (j >= n - extra ? 1 : 0); out.push(w.slice(k, k + len).join(" ")); k += len; }
    });
    return out.length ? out : [s];
  }
  // the beat's caption groups, each shown from the moment the voice says its first word
  function groupTimes(d, i, a, b) {
    const beat = d.beats[i], groups = i === 0 || beat.focus === "end" ? [beat.text] : chunkText(beat.text || "");
    const ws = ((d.voWords || [])[i] || []).map(([w, t]) => [normWords(w).join(" "), t]);
    let from = 0;
    let st = groups.map((g, j) => {
      if (j === 0) return a;
      for (const cw of normWords(g)) {
        const k = ws.findIndex(([w], x) => x >= from && w === cw);
        if (k >= 0) { from = k + 1; return a + (i === 0 ? d.voLead || 0 : 0) + ws[k][1]; }
      }
      return null;
    });
    const wc = groups.map(g => g.split(/\s+/).length), tot = wc.reduce((x, y) => x + y, 0);
    const prop = groups.map((_, j) => a + (b - a) * wc.slice(0, j).reduce((x, y) => x + y, 0) / tot);
    if (st.some((v, j) => v == null || (j > 0 && v < st[j - 1] + 0.25)) || st[st.length - 1] > b - 0.25) st = prop;
    return groups.map((g, j) => ({ g, s: st[j], e: j === groups.length - 1 ? b : st[j + 1] }));
  }

  function keyboardHTML() {
    const rows = ["qwertyuiop", "asdfghjkl", "zxcvbnm"];
    const key = (c, w = 31) => `<span class="k" data-c="${c}" style="width:${w}px">${c}</span>`;
    return `<div class="kb"><div class="kr">${[...rows[0]].map(c => key(c)).join("")}</div>
      <div class="kr">${[...rows[1]].map(c => key(c)).join("")}</div>
      <div class="kr"><span class="k sp" style="width:42px">⇧</span>${[...rows[2]].map(c => key(c)).join("")}<span class="k sp" style="width:42px">⌫</span></div>
      <div class="kr"><span class="k sp" style="width:84px">123</span><span class="k" data-c=" " style="width:170px">space</span><span class="k sp go" style="width:84px">go</span></div></div>`;
  }
  function sheetHTML(side, s) {
    const ui = "font-family:-apple-system,Inter,Geist,sans-serif";
    if (!s) return "";
    if (s.kind === "booked") return `<div class="rsheet booked" data-side="${side}" style="${ui}"><div class="dim"></div>
      <div class="card"><div class="tick"><svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg></div>
      <div class="tt">${esc(s.title || "Booking confirmed")}</div><div class="sb">${esc(s.sub || "")}</div></div></div>`;
    return `<div class="rsheet web" data-side="${side}" style="${ui}"><div class="dim"></div>
      <div class="card"><div class="tt">${esc(s.title || "Thank you")}</div><div class="sb">${esc(s.sub || "")}</div><div class="ok">${esc(s.button || "OK")}</div></div></div>`;
  }

  const STYLE = `
  #v{position:relative;width:1080px;height:1920px;overflow:hidden;background:#0B0B0B;color:#F4F1EA;font-family:Geist,system-ui,sans-serif}
  #v .bg{position:absolute;inset:0;background:radial-gradient(90% 55% at 50% 30%,rgba(141,200,232,.13),rgba(141,200,232,0) 70%),radial-gradient(60% 40% at 50% 100%,rgba(255,255,255,.05),rgba(0,0,0,0))}
  #v .glow{position:absolute;width:900px;height:900px;border-radius:50%;filter:blur(40px);opacity:0;pointer-events:none}
  #v .glow.g{background:radial-gradient(circle,rgba(46,204,113,.38),rgba(46,204,113,0) 65%)}
  #v .glow.r{background:radial-gradient(circle,rgba(255,92,92,.36),rgba(255,92,92,0) 65%)}
  #v .cap{position:absolute;left:72px;right:72px;top:250px;height:260px;display:grid;align-items:end}
  #v .cap .ck{grid-area:1/1;font-size:104px;line-height:.98;opacity:0;transform-origin:0 100%}
  #v .cap .ck .dot{color:var(--acc)}
  #v .hud{position:absolute;left:0;right:0;top:548px;display:flex;justify-content:center}
  #v .clock{display:flex;align-items:center;gap:22px;padding:16px 34px;border-radius:999px;background:rgba(244,241,234,.07);border:2px solid rgba(244,241,234,.14)}
  #v .clock .live{width:18px;height:18px;border-radius:9px;background:#FF5C5C;box-shadow:0 0 18px #FF5C5C}
  #v .clock .tm{font-family:"Martian Mono",monospace;font-weight:800;font-size:58px;letter-spacing:-.02em;font-variant-numeric:tabular-nums;color:#F4F1EA}
  #v .clock .ap{font-family:"Geist Mono",monospace;font-size:30px;color:#8A867D}
  #v .taps{display:flex;gap:28px;align-items:center}
  #v .taps .tc{display:flex;align-items:baseline;gap:14px;padding:12px 30px 14px;border-radius:999px;color:#0B0B0B;transform-origin:50% 60%}
  #v .taps .tc.l{background:var(--warn)}#v .taps .tc.r{background:var(--acc)}
  #v .taps .tc b{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;font-size:84px;line-height:.9;font-variant-numeric:tabular-nums;min-width:44px;text-align:right}
  #v .taps .tc span{font-weight:600;font-size:34px}
  #v .ph{position:absolute;left:0;top:0;width:${BW}px;height:${BH}px;transform-origin:50% 0}
  #v .ph .chip{position:absolute;left:50%;top:-74px;transform:translateX(-50%);white-space:nowrap;font-weight:600;font-size:32px;letter-spacing:-.01em;padding:12px 22px;border-radius:14px;display:flex;gap:12px;align-items:center}
  #v .ph .chip.l{background:var(--warn);color:#0B0B0B}#v .ph .chip.r{background:var(--acc);color:#0B0B0B}
  #v .ph .chip .dn{display:none}
  #v .ph .chip.won{background:#2ECC71;color:#06210f}#v .ph .chip.gone{background:#FF5C5C;color:#fff}
  #v .ph .chip.won .up,#v .ph .chip.gone .up{display:none}#v .ph .chip.won .dn,#v .ph .chip.gone .dn{display:inline}
  #v .thumb{position:absolute;left:0;top:0;width:0;height:0;z-index:60;opacity:0;pointer-events:none}
  #v .thumb i{position:absolute;left:-30px;top:-30px;width:60px;height:60px;border-radius:30px;background:rgba(20,20,20,.32);border:3px solid #fff;box-shadow:0 4px 18px rgba(0,0,0,.4)}
  #v .thumb b{position:absolute;left:-30px;top:-30px;width:60px;height:60px;border-radius:30px;border:3px solid #fff;opacity:0}
  #v .typed{position:absolute;z-index:30;display:flex;align-items:center;padding:0 10px;font:400 15px/1 'Open Sans',sans-serif;color:#222;white-space:nowrap;overflow:hidden}
  #v .typed .cur{display:inline-block;width:1.5px;height:18px;background:#1a73e8;margin-left:1px}
  #v .kb{position:absolute;left:0;right:0;bottom:0;height:262px;z-index:35;background:#D1D3D9;padding:10px 4px 30px;display:flex;flex-direction:column;gap:11px;transform:translateY(100%);font-family:-apple-system,Inter,sans-serif}
  #v .kb .kr{display:flex;justify-content:center;gap:6px}
  #v .kb .k{height:44px;border-radius:6px;background:#fff;box-shadow:0 1px 0 rgba(0,0,0,.3);display:flex;align-items:center;justify-content:center;font-size:20px;color:#111}
  #v .kb .k.sp{background:#ADB1BA;font-size:15px}#v .kb .k.go{background:#1a73e8;color:#fff}
  #v .kb .k.hit{background:#ADB1BA;transform:scale(1.25) translateY(-8px)}
  #v .rsheet{position:absolute;inset:0;z-index:40;opacity:0}
  #v .rsheet .dim{position:absolute;inset:0;background:rgba(0,0,0,.42)}
  #v .rsheet .card{position:absolute;left:18px;right:18px;background:#fff;color:#111;display:flex;flex-direction:column;align-items:flex-start;gap:10px;box-shadow:0 -10px 40px rgba(0,0,0,.25)}
  #v .rsheet.booked .card{top:250px;border-radius:24px;padding:28px 24px 30px}
  #v .rsheet.booked .tick{width:58px;height:58px;border-radius:29px;background:#1F9D55;display:flex;align-items:center;justify-content:center}
  #v .rsheet.booked .tt{font-size:27px;font-weight:700;letter-spacing:-.02em;margin-top:6px}
  #v .rsheet.booked .sb{font-size:16px;line-height:1.4;color:#555}
  #v .rsheet.web .card{top:300px;border-radius:6px;padding:24px 22px 20px;align-items:stretch}
  #v .rsheet.web .tt{font:700 19px/1.25 Montserrat,sans-serif;color:#333}
  #v .rsheet.web .sb{font:400 15px/1.5 'Open Sans',sans-serif;color:#555}
  #v .rsheet.web .ok{align-self:flex-end;margin-top:6px;padding:10px 22px;background:#6B4A2B;color:#fff;font:600 14px/1 'Open Sans',sans-serif;border-radius:3px}
  #v .stamp{position:absolute;left:50%;top:330px;z-index:70;opacity:0;transform-origin:50% 50%;display:flex;flex-direction:column;align-items:center;gap:8px;background:#FF5C5C;color:#fff;padding:26px 40px 30px;border-radius:22px;box-shadow:0 30px 80px rgba(0,0,0,.6);white-space:nowrap}
  #v .stamp .t1{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;text-transform:uppercase;font-size:64px;line-height:.95}
  #v .stamp .t2{font-size:36px;font-weight:600;letter-spacing:-.01em}
  #v .ph.out .scr{filter:grayscale(.85) brightness(.55)}
  #v .endc{position:absolute;left:96px;right:96px;top:440px;display:flex;flex-direction:column;align-items:flex-start;gap:30px;opacity:0}
  #v .endc .pill{background:var(--acc);color:#0B0B0B;border-radius:28px;padding:30px 44px 34px;display:flex;flex-direction:column;gap:10px;box-shadow:0 30px 80px rgba(0,0,0,.55)}
  #v .endc .pill .mono{font-size:30px;color:#0B0B0B}
  #v .endc .pill .w{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;text-transform:uppercase;font-size:150px;line-height:.86;white-space:nowrap}
  #v .endc .sub{font-size:44px;line-height:1.25;color:#D9D5CA;max-width:860px}
  #v.hasaud .cap{top:276px}
  #v.hasaud .cap .ck{font-size:92px}`;

  function build(spec) {
    const d = spec.data;
    const [hh, mm] = String(d.clock || "10:40").split(":").map(Number);
    window.__feel = { ...(window.__feel || {}), clock: `${hh > 12 ? hh - 12 : hh}:${String(mm).padStart(2, "0")}` };
    const T = timing(d), duration = T[T.length - 1][1];
    const lab = d.labels || {}, done = d.done || {};
    const caps = d.beats.map((b, i) => b.focus === "end" ? "" : groupTimes(d, i, T[i][0], T[i][1]).map((g, j) =>
      `<span class="ck is" data-b="${i}" data-j="${j}" data-max-lines="2">${esc(g.g).replace(/\.$/, '<span class="dot">.</span>')}</span>`).join("")).join("");
    const phone = (side, screen) => `<div class="ph" id="ph${side}">
        <span class="chip ${side === "L" ? "l" : "r"}"><span class="up">${esc(side === "L" ? lab.left || "The usual website" : lab.right || "Our redesign")}</span><span class="dn">${esc(side === "L" ? done.left || "✕ Lost to Booking.com" : done.right || "✓ Booked direct")}</span></span>
        ${window.KIT.phone(`p${side}`, screen, S)}
        <div class="thumb" id="th${side}"><i></i><b></b></div></div>`;
    const c = d.cta || {};
    const aud = window.KIT.audHTML(d, "light");
    const html = `<style>${STYLE}</style><div id="v"${aud ? ' class="hasaud"' : ""}><div class="bg"></div><div class="glow g" id="gG"></div><div class="glow r" id="gR"></div>
      ${aud ? `<div class="audw">${aud}</div>` : ""}<div class="cap">${caps}</div>
      <div class="hud">${d.mode === "walk"
        ? `<div class="taps"><div class="tc l" id="tcL"><b>0</b><span>taps</span></div><div class="tc r" id="tcR"><b>0</b><span>taps</span></div></div>`
        : `<div class="clock"><span class="live"></span><span class="tm" id="clk">10:40:00</span><span class="ap">${hh >= 12 ? "PM" : "AM"}</span></div>`}</div>
      ${phone("L", d.before.screen)}${phone("R", d.after.screen)}
      <div class="stamp" id="stamp"><span class="t1">${esc((d.lost || {}).title || "Booked on Booking.com")}</span><span class="t2">${esc((d.lost || {}).sub || "")}</span></div>
      <div class="endc" id="endc"><div class="pill"><span class="mono">${esc(c.kicker || "Want yours checked?")}</span><span class="w">Comment ${esc(c.word || "AUDIT")}</span></div><p class="sub" data-max-lines="3">${esc(c.sub || "")}</p></div>
      </div>`;
    return { html, T, duration, clock0: hh * 3600 + mm * 60 + (d.clockSec || 0) };
  }

  // after the DOM is in: per-phone overlays, block positions (screen px, 390 x 844) and the action timeline
  function prepare(spec, checks) {
    const d = spec.data, sides = { L: "left", R: "right" };
    R.acts = { L: [], R: [] }; R.sfx = [];
    for (const s of ["L", "R"]) {
      const scr = document.querySelector(`#p${s} .scr`), inner = scr.firstElementChild, screen = inner.querySelector(".screen");
      const sr = screen.getBoundingClientRect();
      const rect = el => { const r = el.getBoundingClientRect(); return { x: (r.left - sr.left) / S, y: (r.top - sr.top) / S, w: r.width / S, h: r.height / S }; };
      const block = id => { const el = screen.querySelector(`[data-block="${CSS.escape(id)}"]`); if (!el) checks.push({ level: "error", msg: `${sides[s]} phone: no block "${id}"` }); return el; };
      inner.insertAdjacentHTML("beforeend", `<div class="kbwrap" style="position:absolute;left:0;top:0;width:390px;height:844px;overflow:hidden;z-index:34">${keyboardHTML()}</div>` + sheetHTML(s, (d.sheets || {})[sides[s]]));
      d.beats.forEach((b, i) => (b[sides[s]] || []).forEach(a => {
        let t = R.T[i][0] + (a.at || 0);
        if (a.tap) { const el = block(a.tap); if (el) { const r = rect(el); R.acts[s].push({ k: "tap", t, x: r.x + r.w / 2, y: r.y + r.h / 2 }); R.sfx.push({ at: t, kind: "tap" }); } }
        if (a.type) {
          const el = block(a.into); if (!el) return;
          const boxes = [...el.querySelectorAll("div")].filter(x => { const r = x.getBoundingClientRect(); return Math.abs(r.height / S - 40) < 3 && getComputedStyle(x).borderTopWidth !== "0px"; });
          if (boxes.length < a.type.length) checks.push({ level: "error", msg: `${sides[s]} phone: block "${a.into}" has ${boxes.length} input boxes for ${a.type.length} strings` });
          const cps = a.cps || 16; const k0 = t;
          a.type.forEach((str, j) => {
            const bx = boxes[j]; if (!bx) return; const r = rect(bx);
            const div = document.createElement("div"); div.className = "typed"; div.style.cssText += `left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px`;
            inner.appendChild(div);
            R.acts[s].push({ k: "tap", t, x: r.x + 26, y: r.y + r.h / 2 }); R.sfx.push({ at: t, kind: "tap" });
            const t0 = t + 0.22; R.acts[s].push({ k: "type", t0, t1: t0 + str.length / cps, str, el: div });
            for (let q = 0; q < str.length; q += 2) R.sfx.push({ at: t0 + q / cps, kind: "key" });
            t = t0 + str.length / cps + 0.12;
          });
          R.acts[s].push({ k: "kb", t0: k0, t1: t });
        }
        if (a.sheet) { R.acts[s].push({ k: "sheet", t }); R.sfx.push({ at: t, kind: (d.sheets || {})[sides[s]]?.kind === "booked" ? "ding" : "pop" }); }
        if (a.lost) { R.acts[s].push({ k: "lost", t }); R.sfx.push({ at: t, kind: "thud" }); }
      }));
    }
    // a whoosh on every big camera move, a soft clock tick each second while the race runs
    d.beats.forEach((b, i) => { if (i && b.focus !== d.beats[i - 1].focus && /big|end/.test(b.focus + d.beats[i - 1].focus)) R.sfx.push({ at: R.T[i][0], kind: "whoosh" }); });
    const raceEnd = R.lostAt ?? R.T[R.T.length - 1][0];
    const lost = R.acts.L.find(a => a.k === "lost"); const stop = lost ? lost.t : raceEnd;
    if (d.mode !== "walk") for (let s = 0.5; s < stop; s += 1) R.sfx.push({ at: s, kind: "tick" });
    R.sfx.sort((a, b) => a.at - b.at);
    R.doneAt = { L: (R.acts.L.find(a => a.k === "lost") || {}).t ?? Infinity, R: (R.acts.R.find(a => a.k === "sheet") || {}).t ?? Infinity };
  }

  function layoutAt(t) {
    const { T, spec } = R, beats = spec.data.beats;
    let i = T.findIndex(([a, b]) => t >= a && t < b); if (i < 0) i = T.length - 1;
    const cur = LAYOUT[beats[i].focus || "both"] || LAYOUT.both, prev = i ? (LAYOUT[beats[i - 1].focus || "both"] || LAYOUT.both) : cur;
    const m = inout((t - T[i][0]) / 0.55);
    const mix = (p, c) => p.map((v, k) => v + (c[k] - v) * m);
    return { i, L: mix(prev.L, cur.L), R: mix(prev.R, cur.R) };
  }

  function posePhone(s, P, t) {
    const el = document.getElementById(`ph${s}`); const [cx, top, sc, br, tilt] = P;
    const drift = Math.sin(t * 0.9 + (s === "L" ? 0 : 1.7)) * 6 + (1 - ease(t / (s === "L" ? 0.5 : 0.6))) * 90;
    el.style.transform = `translate(${cx - BW / 2}px,${top + drift}px) perspective(2200px) rotateY(${tilt}deg) scale(${sc})`;
    el.style.filter = br < 1 ? `brightness(${br})` : "";
    el.style.zIndex = sc >= 1.04 ? 5 : 3;
    const A = R.acts[s];
    // thumb: glides to each tap, presses, lifts away
    const taps = A.filter(a => a.k === "tap");
    const th = document.getElementById(`th${s}`);
    let next = taps.find(a => a.t >= t - 0.35), prevTap = [...taps].reverse().find(a => a.t < (next ? next.t : Infinity) && a !== next);
    if (next && t > next.t - 0.6) {
      const from = prevTap && next.t - prevTap.t < 1.6 ? prevTap : { x: next.x + 60, y: next.y + 140 };
      const g = ease((t - (next.t - 0.4)) / 0.4);
      const x = from.x + (next.x - from.x) * g, y = from.y + (next.y - from.y) * g;
      const press = clamp(1 - Math.abs(t - next.t) / 0.12);
      th.style.opacity = clamp((t - (next.t - 0.6)) / 0.15) * (1 - clamp((t - next.t - 0.2) / 0.15));
      th.style.transform = `translate(${10 + x * S}px,${10 + y * S}px) scale(${1 - 0.18 * press})`;
      const rip = clamp((t - next.t) / 0.35); const b = th.querySelector("b");
      b.style.opacity = t >= next.t ? 1 - rip : 0; b.style.transform = `scale(${1 + rip * 1.2})`;
    } else th.style.opacity = 0;
    // typing
    A.filter(a => a.k === "type").forEach(a => {
      const n = t < a.t0 ? 0 : Math.min(a.str.length, Math.floor((t - a.t0) * (a.str.length / (a.t1 - a.t0))));
      const typing = t >= a.t0 - 0.1 && t < a.t1 + 0.12;
      a.el.innerHTML = esc(a.str.slice(0, n)) + (typing && Math.floor(t * 3) % 2 === 0 ? '<span class="cur"></span>' : "");
    });
    const kb = A.find(a => a.k === "kb"), kbe = document.querySelector(`#p${s} .kb`);
    if (kb && kbe) {
      const up = ease((t - kb.t0) / 0.3) * (1 - ease((t - kb.t1) / 0.3));
      kbe.style.transform = `translateY(${(1 - up) * 100}%)`;
      const ty = A.find(a => a.k === "type" && t >= a.t0 && t < a.t1);
      kbe.querySelectorAll(".k").forEach(k => k.classList.remove("hit"));
      if (ty) { const ch = ty.str[Math.min(ty.str.length - 1, Math.floor((t - ty.t0) * (ty.str.length / (ty.t1 - ty.t0))))].toLowerCase(); const key = kbe.querySelector(`.k[data-c="${CSS.escape(ch)}"]`); if (key) key.classList.add("hit"); }
    }
    // sheet
    const sh = A.find(a => a.k === "sheet"), she = document.querySelector(`#p${s} .rsheet`);
    if (sh && she) {
      const p = ease((t - sh.t) / 0.35); she.style.opacity = t >= sh.t ? 1 : 0;
      she.querySelector(".dim").style.opacity = p; she.querySelector(".card").style.transform = `translateY(${(1 - p) * 500}px)`;
      const tick = she.querySelector(".tick"); if (tick) { const q = clamp((t - sh.t - 0.25) / 0.3); tick.style.transform = `scale(${q < 1 ? 0.3 + 0.7 * ease(q) + Math.sin(q * Math.PI) * 0.25 : 1})`; }
    }
    // chip turns green / red once the side has finished
    const chip = el.querySelector(".chip"), fin = t >= R.doneAt[s];
    chip.classList.toggle(s === "R" ? "won" : "gone", fin);
    const lost = A.find(a => a.k === "lost");
    el.classList.toggle("out", !!lost && t >= lost.t);
  }

  function pose(t) {
    const { T, spec, duration } = R, d = spec.data;
    const L = layoutAt(t), i = L.i, beat = d.beats[i];
    posePhone("L", L.L, t); posePhone("R", L.R, t);
    // captions: groups cut in with a small settle, the hook is on screen from frame 0
    document.querySelectorAll("#v .cap .ck").forEach(el => {
      const bi = +el.dataset.b, j = +el.dataset.j, g = R.groups[bi][j];
      const on = t >= g.s && t < g.e; el.style.opacity = on ? 1 : 0;
      const p = clamp((t - g.s) / 0.16); el.style.transform = `scale(${bi === 0 && j === 0 ? 1 : 1.07 - 0.07 * ease(p)})`;
    });
    // clock: real seconds from the start time; stops once the race is decided
    const endAt = T[T.length - 1][0], cs = Math.floor(R.clock0 + Math.min(t, endAt));
    const h = Math.floor(cs / 3600) % 24, mi = Math.floor(cs / 60) % 60, se = cs % 60;
    const clk = document.getElementById("clk");
    if (clk) clk.textContent = `${h > 12 ? h - 12 : h}:${String(mi).padStart(2, "0")}:${String(se).padStart(2, "0")}`;
    // booking walk: each counter is the number of thumb taps so far on its phone, with a bump on every tap
    for (const s of ["L", "R"]) {
      const tc = document.getElementById(`tc${s}`); if (!tc) continue;
      const done = R.acts[s].filter(a => a.k === "tap" && a.t <= t), last = done.length ? done[done.length - 1].t : -9;
      tc.querySelector("b").textContent = done.length;
      tc.style.transform = `scale(${1 + 0.16 * Math.sin(clamp((t - last) / 0.3) * Math.PI)})`;
      tc.style.opacity = done.length || R.acts[s].length === 0 ? 1 : 0.45;
    }
    const isEnd = beat.focus === "end", endP = isEnd ? ease((t - T[i][0]) / 0.5) : 0;
    document.querySelector("#v .hud").style.opacity = 1 - endP;
    const live = document.querySelector("#v .live"); if (live) live.style.opacity = Math.floor(t * 2) % 2 ? 0.35 : 1;
    const ec = document.getElementById("endc"); ec.style.opacity = endP; ec.style.transform = `translateY(${(1 - endP) * 40}px) scale(${0.96 + 0.04 * endP})`;
    // glow behind the winner, red behind the loser
    const gG = document.getElementById("gG"), gR = document.getElementById("gR");
    const pr = document.getElementById("phR").getBoundingClientRect(), pl = document.getElementById("phL").getBoundingClientRect();
    gG.style.opacity = clamp((t - R.doneAt.R) / 0.5) * 0.9; gG.style.left = `${pr.left + pr.width / 2 - 450}px`; gG.style.top = `${pr.top + 200 - 450}px`;
    gR.style.opacity = clamp((t - R.doneAt.L) / 0.5) * 0.8 * (1 - endP * 0.5); gR.style.left = `${pl.left + pl.width / 2 - 450}px`; gR.style.top = `${pl.top + 200 - 450}px`;
    // the stamp lands on the losing phone and stays until the end card
    const st = document.getElementById("stamp"), lost = R.acts.L.find(a => a.k === "lost");
    if (lost && t >= lost.t + 0.15) {
      const p = clamp((t - lost.t - 0.15) / 0.28), s = p < 1 ? 1.6 - 0.6 * ease(p) : 1;
      st.style.opacity = (p > 0 ? 1 : 0) * (1 - endP) * (pl.left + pl.width / 2 < 60 ? 0 : 1); // gone while its phone is off screen
      st.style.transform = `translate(-50%,0) translate(${pl.left + pl.width / 2 - 540}px,${pl.top - 330 + 330 * (pl.height / 1000)}px) rotate(-6deg) scale(${s})`;
    } else st.style.opacity = 0;
  }

  const base = { prepare: window.prepareVideo, frame: window.frame, cover: window.showCover };
  window.prepareVideo = async function (spec) {
    if (spec.format !== "race-video") { R = null; return base.prepare(spec); }
    const checks = []; window.__checks = checks;
    window.seedFeel(spec.id);
    const b = build(spec);
    const stage = document.getElementById("stage");
    stage.innerHTML = b.html; stage.classList.add("v2");
    await window.KIT.checkFonts(checks);
    await window.KIT.waitImages(checks);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    R = { ...b, spec };
    // the "Comment WORD" pill stays inside the 900 px safe width whatever the word
    { const w = document.querySelector("#endc .pill .w"); let px = 150; while (w && px > 80 && w.closest(".pill").offsetWidth > 888) { px -= 4; w.style.fontSize = px + "px"; } }
    window.KIT.audFit(900);
    R.groups = spec.data.beats.map((bt, i) => bt.focus === "end" ? [] : groupTimes(spec.data, i, b.T[i][0], b.T[i][1]));
    prepare(spec, checks);
    spec.data.beats.forEach((bt, i) => {
      if (!bt.vo) checks.push({ level: "error", msg: `Beat ${i + 1}: no spoken line (vo)` });
      if (bt.focus !== "end" && words(bt.text) > 6) checks.push({ level: "warn", msg: `Beat ${i + 1}: on-screen line has ${words(bt.text)} words, keep it to 6 or fewer` });
      if (bt.vo && bt.text) {
        const said = new Set(normWords(bt.vo)); const off = normWords(bt.text).filter(w => !said.has(w) && !/[\d$%]/.test(w));
        if (off.length) checks.push({ level: "warn", msg: `Beat ${i + 1}: on-screen words not in the spoken line (${off.join(", ")})` });
      }
    });
    if (b.duration > 21) checks.push({ level: "warn", msg: `Video is ${b.duration.toFixed(1)} s, aim for 15 to 20 s` });
    document.querySelectorAll("#v [data-max-lines]").forEach(el => {
      const cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
      const n = Math.round(el.getBoundingClientRect().height / lh), max = +el.dataset.maxLines;
      if (n > max) checks.push({ level: "error", msg: `Too long for video (${n} lines, max ${max}): "${el.textContent.trim().slice(0, 60)}"` });
    });
    window.frame(0);
    return { fps: 30, duration: Math.round(b.duration * 30) / 30, coverAt: 0, checks, starts: b.T.map(r => r[0]), sfx: R.sfx, coverMode: false };
  };
  window.frame = function (t) { if (R) return pose(t); return base.frame(t); };
  window.showCover = function () { if (R) { pose(0); return true; } return base.cover ? base.cover() : false; };
})();
