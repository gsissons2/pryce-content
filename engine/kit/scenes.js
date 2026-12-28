// scene-video (Dec 2026): video families that need no before/after site screens, so they can be made
// in volume (Graham, 17 Dec: "we need like 100 styles ... posting like 10 videos a day"). One format,
// several scenes, picked by data.scene:
//   "kinetic"   big words land as they're said, background colour cuts on every beat
//   "chat"      a text thread plays out (guest and owner), typing dots, read receipts
//   "receipt"   a receipt prints line by line; amounts count up
//   "lock"      notifications stack on a phone's lock screen; the clock moves on
//   "flash"     a 6 to 8 s single-number video; built in flash.js
// Every beat has a spoken line (vo) and on-screen words lifted from it (text). The end beat
// (scene: any, beat.end true or last beat) shows "Comment WORD" from data.cta, or a free line
// ("Save this.") when data.cta is {mode: "save", headline, sub} (extras.js endCta).
//
// Beat extras by scene:
//   kinetic: {text, big?: "15%", bg?: "ink"|"blue"|"amber"|"paper"}  *word* = highlighted word
//   chat:    {msgs: [{from: "them"|"me", text} | {time: "Fri 10:41 pm"} | {seen: "Seen 11:02 pm"}]}
//            data.chat {name, sub, me: "Guest"|...}
//   receipt: {lines: [{l, r, red?, big?} | {rule: true} | {head: "TAX INVOICE"}]}
//            data.receipt {title, sub}
//   lock:    {time: "11:02", notes: [{app, title, body, ago?: "now"}]}
//            data.lock {date: "Friday 15 January"}
//
// Any scene: data.audience "Motel owners" puts the reader in a chip at the top from frame 0 (extras.js).
// kinetic and receipt: data.phone {screen, focus, side} shows an invented website on a phone for the whole
// video. kinetic takes side right | left | center | below and the words shrink to fit beside or above it;
// receipt always feeds the phone into the printer above the paper. A beat's own phone {screen?, focus?}
// cuts to another site or part of the page. chat and lock are already a picture of a phone and take no data.phone.
(function () {
  const { esc } = window.KIT;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = x => { x = clamp(x); return 1 - Math.pow(1 - x, 3); };
  const words = s => (s || "").replace(/\[[^\]]*\]/g, " ").trim().split(/\s+/).filter(Boolean).length;
  const norm = s => (s || "").toLowerCase().replace(/\[[^\]]*\]/g, " ").replace(/[*‘’“”"'.,!?:;…()–—-]/g, " ").split(/\s+/).filter(Boolean);
  const BG = { ink: ["#0B0B0B", "#F4F1EA", "#8DC8E8"], blue: ["#8DC8E8", "#0B0B0B", "#0B0B0B"], amber: ["#F5B841", "#0B0B0B", "#0B0B0B"], paper: ["#F4F1EA", "#0B0B0B", "#2F6F93"] };
  const CYCLE = ["ink", "blue", "ink", "amber", "ink", "paper"];
  let Z = null;

  function timing(d) {
    const vd = d.voDurations || [];
    let t = 0;
    return d.beats.map((b, i) => {
      const last = i === d.beats.length - 1, lead = i === 0 ? (d.voLead || 0) : 0;
      const extra = (b.msgs || b.lines || b.notes || []).length * 0.35; // room for things to land on silent viewers
      const voice = lead + (vd[i] != null ? vd[i] + (last ? 0.5 : 0.08) : (b.vo ? 0.05 + words(b.vo) / 3.2 : 0));
      const len = b.secs || Math.max(0.4 + words(b.text) / 3.8, voice, extra, last ? 1.8 : 1.0);
      const r = [t, t + len]; t += len; return r;
    });
  }
  // when each on-screen word is said (s from video start); words the voice doesn't say are spread evenly
  function wordTimes(d, i, a, b, list) {
    const ws = ((d.voWords || [])[i] || []).map(([w, t]) => [norm(w).join(" "), t]);
    const lead = i === 0 ? (d.voLead || 0) : 0;
    let from = 0;
    const st = list.map(w => {
      const n = norm(w)[0]; if (!n) return null;
      const k = ws.findIndex(([x], j) => j >= from && x === n);
      if (k < 0) return null; from = k + 1; return a + lead + ws[k][1];
    });
    const span = Math.max(0.3, (b - a) * 0.7);
    return st.map((v, j) => v != null ? v : a + lead + span * j / Math.max(1, list.length));
  }
  // things that appear in a beat (messages, lines, notes) are spaced through the spoken line
  // Opening rule (28 Dec 2026, views audit: Reels watched ~2.5 s on average): frame 0 already shows the
  // scene's first real thing (first message, first notification, first receipt line), not an empty phone
  // that fills in a second later. Beat 0's items up to and including the first real one are on frame 0.
  const open0 = (i, ts, real) => { if (i !== 0) return ts; const k = real.findIndex(Boolean); return k < 0 ? ts : ts.map((t, j) => j <= k ? -1 : t); };
  const spread = (a, b, n, lead = 0) => Array.from({ length: n }, (_, j) => a + lead + 0.15 + (b - a - lead - 0.5) * j / Math.max(1, n));

  const STYLE = `
  #z{position:relative;width:1080px;height:1920px;overflow:hidden;background:#0B0B0B;color:#F4F1EA;font-family:Geist,system-ui,sans-serif}
  #z .bgp{position:absolute;inset:0}
  #z .cap{position:absolute;left:72px;right:72px;top:250px;height:260px;display:grid;align-items:end}
  #z .cap .ck{grid-area:1/1;font-size:100px;line-height:.98;opacity:0;transform-origin:0 100%}
  #z .cap .ck .dot{color:var(--acc)}
  #z .endc{position:absolute;left:96px;right:96px;top:520px;display:flex;flex-direction:column;align-items:flex-start;gap:30px;opacity:0;z-index:90}
  #z .endc .pill{background:var(--acc);color:#0B0B0B;border-radius:28px;padding:30px 44px 34px;display:flex;flex-direction:column;gap:10px;box-shadow:0 30px 80px rgba(0,0,0,.45)}
  #z .endc .pill .mono{font-size:30px;color:#0B0B0B}
  #z .endc .pill .w{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;text-transform:uppercase;font-size:150px;line-height:.86;white-space:nowrap}
  #z .endc .sub{font-size:44px;line-height:1.25;max-width:860px}
  /* kinetic */
  #z .kin{position:absolute;left:84px;right:84px;top:330px;bottom:420px;display:flex;flex-direction:column;justify-content:center;gap:40px;opacity:0}
  #z .kin .ln{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;text-transform:uppercase;font-size:150px;line-height:.9;letter-spacing:.005em}
  #z .kin .ln span{display:inline-block;opacity:0;margin-right:.18em}
  #z .kin .ln span.hl{background:var(--hlb);color:var(--hlc);padding:0 .12em;margin-right:.24em}
  #z .kin .big{font-family:"Big Shoulders",Geist,sans-serif;font-weight:800;font-size:420px;line-height:.82;opacity:0;transform-origin:0 80%}
  #z .kin .tag{font-family:"Geist Mono",monospace;font-size:32px;letter-spacing:.16em;text-transform:uppercase;opacity:.7}
  /* chat */
  #z.chat{background:#fff;color:#111}
  #z .ch-top{position:absolute;left:0;right:0;top:0;height:330px;background:rgba(246,246,246,.96);border-bottom:1px solid #ddd;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;padding-bottom:26px;gap:10px;z-index:5;font-family:-apple-system,Inter,sans-serif}
  #z .ch-top .av{width:110px;height:110px;border-radius:55px;background:linear-gradient(#a9b0bb,#868d98);color:#fff;font-size:46px;font-weight:600;display:flex;align-items:center;justify-content:center}
  #z .ch-top .nm{font-size:34px;font-weight:600;color:#111}
  #z .ch-top .sb{display:block;width:auto;height:auto;padding:0;font-size:24px;color:#8a8a8e}
  #z .ch-list{position:absolute;left:0;right:0;top:330px;height:960px;overflow:hidden;font-family:-apple-system,Inter,sans-serif}
  #z .ch-in{position:absolute;left:0;right:0;bottom:0;padding:0 40px 30px;display:flex;flex-direction:column;gap:14px}
  #z .bub{max-width:740px;padding:22px 30px;border-radius:40px;font-size:40px;line-height:1.28;opacity:0;transform-origin:var(--o) 100%}
  #z .bub.them{align-self:flex-start;background:#E9E9EB;color:#111;--o:0%}
  #z .bub.me{align-self:flex-end;background:#1F8AFF;color:#fff;--o:100%}
  #z .bub.dots{display:flex;gap:10px;padding:28px 30px}#z .bub.dots i{width:16px;height:16px;border-radius:8px;background:#999}
  #z .ch-time{align-self:center;font-size:24px;color:#8a8a8e;margin:14px 0 4px;opacity:0}
  #z .ch-seen{align-self:flex-end;font-size:24px;color:#8a8a8e;opacity:0;margin-top:-6px}
  #z .bcap{position:absolute;left:56px;right:56px;top:1310px;height:220px;display:grid;align-items:center;z-index:8}
  #z .bcap .ck{grid-area:1/1;justify-self:start;background:#0B0B0B;color:#F4F1EA;font-size:76px;line-height:1.02;padding:22px 34px 28px;border-radius:26px;opacity:0;box-shadow:0 20px 60px rgba(0,0,0,.25)}
  #z .bcap .ck .dot{color:#8DC8E8}
  /* receipt */
  #z .rc{position:absolute;left:90px;width:900px;top:560px;height:980px;overflow:hidden}
  #z .rc .slot{position:absolute;left:-30px;right:-30px;top:0;height:26px;background:#222;border-radius:13px;z-index:3;box-shadow:inset 0 6px 10px rgba(0,0,0,.6)}
  #z .rc .paper{position:absolute;left:0;right:0;top:13px;background:#FBFAF6;color:#1b1b1b;padding:56px 60px 70px;font-family:"Geist Mono",monospace;font-size:40px;line-height:1.4;box-shadow:0 30px 60px rgba(0,0,0,.4);
     -webkit-mask-image:linear-gradient(#000,#000);}
  #z .rc .paper::after{content:"";position:absolute;left:0;right:0;bottom:-18px;height:18px;background:linear-gradient(135deg,#FBFAF6 50%,transparent 50%) 0 0/36px 18px,linear-gradient(225deg,#FBFAF6 50%,transparent 50%) 0 0/36px 18px}
  #z .rc .rl{display:flex;justify-content:space-between;gap:30px;opacity:0;text-transform:uppercase}
  #z .rc .rl.red{color:#D8392B}
  #z .rc .rl.big{font-size:60px;font-weight:500;margin-top:10px}
  #z .rc .rl.head{justify-content:center;font-size:38px;letter-spacing:.2em;margin-bottom:14px}
  #z .rc .rule{border-top:3px dashed #999;margin:18px 0;opacity:0}
  /* lock screen */
  #z.lock .bgp{background:radial-gradient(120% 80% at 30% 10%,#3a5a78,#14202c 60%,#090d12)}
  #z .lk-date{position:absolute;left:0;right:0;top:240px;text-align:center;font-family:-apple-system,Inter,sans-serif;font-size:40px;font-weight:600;color:rgba(255,255,255,.85)}
  #z .lk-time{position:absolute;left:0;right:0;top:290px;text-align:center;font-family:-apple-system,Inter,sans-serif;font-size:250px;font-weight:700;letter-spacing:-.03em;color:rgba(255,255,255,.92);line-height:1}
  #z .lk-list{position:absolute;left:44px;right:44px;top:640px;height:640px;overflow:hidden}
  #z .note{position:absolute;left:0;right:0;height:168px;border-radius:40px;background:rgba(245,245,245,.78);backdrop-filter:blur(30px);color:#111;display:flex;gap:26px;align-items:center;padding:0 30px;font-family:-apple-system,Inter,sans-serif;opacity:0}
  #z .note .ic{width:84px;height:84px;border-radius:20px;flex:none;display:flex;align-items:center;justify-content:center;color:#fff;font-weight:700;font-size:40px}
  #z .note .tx{flex:1;min-width:0;display:flex;flex-direction:column;gap:6px}
  #z .note .t1{display:flex;justify-content:space-between;font-size:30px;font-weight:600}
  #z .note .t1 i{font-style:normal;font-weight:400;color:#666;font-size:26px}
  #z .note .t2{font-size:30px;line-height:1.25;color:#222;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
  #z .lcap{position:absolute;left:56px;right:56px;top:1310px;height:220px;display:grid;align-items:center}
  #z .lcap .ck{grid-area:1/1;justify-self:start;background:var(--acc);color:#0B0B0B;font-size:76px;line-height:1.02;padding:22px 34px 28px;border-radius:26px;opacity:0}
  /* data.audience: the chip is first, everything else moves down to make room */
  #z .audw{left:84px}
  #z.hasaud .kin{top:372px}
  #z.chat .audw{left:40px;top:352px}
  #z.chat.hasaud .ch-list{top:452px;height:838px}
  #z.receipt .audw,#z.lock .audw{left:72px}
  #z.receipt.hasaud .cap{top:284px}
  #z.lock .audw{left:0;right:0;justify-content:center}
  #z.lock.hasaud .lk-date{top:356px}
  #z.lock.hasaud .lk-time{top:402px;font-size:200px}
  #z.lock.hasaud .lk-list{top:650px;height:630px}
  /* data.phone: the words keep clear of the phone */
  #z #sphw{position:absolute;left:0;top:0;width:1080px;height:1920px;z-index:6;pointer-events:none}
  #z.sp-right .kin{right:524px}
  #z.sp-left .kin{left:524px}
  #z.sp-center .kin{bottom:1206px;justify-content:flex-end;gap:22px}
  #z.sp-below .kin{bottom:1010px;gap:26px}
  #z.sp-right .kin,#z.sp-left .kin{gap:30px}
  #z.sp-below #sphw{-webkit-mask-image:linear-gradient(to bottom,#000 1490px,transparent 1630px)}
  #z.receipt.hasphone #sphw{height:1034px;overflow:hidden}
  #z.receipt.hasphone .rc{top:1022px;height:518px}`;
  // where the phone sits for each side: scale, left, top, tilt, how much of the page shows, largest words, largest number
  const PH = {
    right: { S: 1, left: 586, top: 500, tilt: -7, visH: 844, px: 120, big: 300 },
    left: { S: 1, left: 84, top: 500, tilt: 7, visH: 844, px: 120, big: 300 },
    center: { S: 0.98, left: 339, top: 740, tilt: -4, visH: 844, px: 104, big: 200 },
    below: { S: 1.1, left: 315, top: 950, tilt: -4, visH: 490, px: 132, big: 260 },
    above: { S: 1.2, left: 296, top: 590, tilt: 0, visH: 360, still: true },
  };

  const APPS = { "booking.com": ["#003580", "B"], mail: ["#1F8AFF", "✉"], phone: ["#34C759", "✆"], messages: ["#34C759", "…"], bookings: ["#2F6F93", "P"], calendar: ["#FF3B30", "15"], bank: ["#111", "$"], google: ["#4285F4", "G"] };
  const dotted = s => esc(s).replace(/\.$/, '<span class="dot">.</span>');

  function build(spec) {
    const d = spec.data, sc = d.scene || "kinetic", T = timing(d), duration = T[T.length - 1][1];
    const endIdx = d.beats.findIndex(b => b.end) >= 0 ? d.beats.findIndex(b => b.end) : d.beats.length - 1;
    const K = window.KIT;
    const aud = K.audHTML(d, sc === "chat" ? "dark" : "light");
    const canPhone = sc === "kinetic" || sc === "receipt";
    if (!canPhone && K.hasPhone(d)) (window.__checks || []).push({ level: "warn", msg: `data.phone is ignored in the ${sc} scene (it is already a picture of a phone). Use kinetic, flash or receipt to show a website.` });
    const side = canPhone && K.hasPhone(d) ? (sc === "receipt" ? "above" : K.sideOf(d, K.SIDES, window.__checks)) : null;
    const pg = side ? PH[side] : null;
    const phone = pg ? `<div id="sphw">${K.sidePhoneHTML(d, pg.S).replace('class="sph" id="sph" style="', `class="sph" id="sph" style="left:${pg.left}px;top:${pg.top}px;`)}</div>` : "";
    let body = "", caps = "";
    const capWrap = sc === "chat" ? "bcap" : sc === "lock" ? "lcap" : "cap";
    // top/bottom captions for the scenes with a picture (kinetic is all words)
    if (sc !== "kinetic") caps = `<div class="${capWrap}">` + d.beats.map((b, i) => i === endIdx || !b.text ? "" : `<span class="ck${sc === "receipt" ? " is" : " is"}" data-b="${i}" data-max-lines="2">${dotted(b.text)}</span>`).join("") + "</div>";
    if (sc === "kinetic") {
      body = d.beats.map((b, i) => {
        if (i === endIdx) return "";
        const toks = (b.text || "").split(/\s+/).filter(Boolean);
        const line = toks.map(w => /^\*.*\*[.,!?]*$/.test(w) ? `<span class="hl">${esc(w.replace(/\*/g, ""))}</span>` : `<span>${esc(w)}</span>`).join("");
        return `<div class="kin" data-b="${i}">${b.tag ? `<span class="tag">${esc(b.tag)}</span>` : ""}${b.big ? `<span class="big">${esc(b.big)}</span>` : ""}<div class="ln" data-max-lines="5">${line}</div></div>`;
      }).join("");
    } else if (sc === "chat") {
      const ch = d.chat || {}, ini = (ch.name || "?").split(/\s+/).map(w => w[0]).join("").slice(0, 2).toUpperCase();
      const items = [];
      d.beats.forEach((b, i) => (b.msgs || []).forEach((m, j) => {
        if (m.time) items.push(`<div class="ch-time" data-b="${i}" data-j="${j}">${esc(m.time)}</div>`);
        else if (m.seen) items.push(`<div class="ch-seen" data-b="${i}" data-j="${j}">${esc(m.seen)}</div>`);
        else {
          if (m.from === "them") items.push(`<div class="bub them dots" data-b="${i}" data-j="${j}" data-dots="1"><i></i><i></i><i></i></div>`);
          items.push(`<div class="bub ${m.from === "me" ? "me" : "them"}" data-b="${i}" data-j="${j}">${esc(m.text)}</div>`);
        }
      }));
      body = `<div class="ch-top"><div class="av">${esc(ini)}</div><div class="nm">${esc(ch.name || "")}</div><div class="sb">${esc(ch.sub || "")}</div></div><div class="ch-list"><div class="ch-in">${items.join("")}</div></div>`;
    } else if (sc === "receipt") {
      const rc = d.receipt || {};
      const lines = [];
      if (rc.title) lines.push(`<div class="rl head" data-b="-1">${esc(rc.title)}</div>`);
      if (rc.sub) lines.push(`<div class="rl" data-b="-1" style="justify-content:center;font-size:32px;color:#666">${esc(rc.sub)}</div><div class="rule" data-b="-1"></div>`);
      d.beats.forEach((b, i) => (b.lines || []).forEach((l, j) => {
        if (l.rule) lines.push(`<div class="rule" data-b="${i}" data-j="${j}"></div>`);
        else if (l.head) lines.push(`<div class="rl head" data-b="${i}" data-j="${j}">${esc(l.head)}</div>`);
        else lines.push(`<div class="rl${l.red ? " red" : ""}${l.big ? " big" : ""}" data-b="${i}" data-j="${j}"><span>${esc(l.l || "")}</span><span class="amt" data-v="${esc(l.r || "")}">${esc(l.r || "")}</span></div>`);
      }));
      body = `<div class="rc"><div class="slot"></div><div class="paper">${lines.join("")}</div></div>`;
    } else if (sc === "lock") {
      const lk = d.lock || {};
      const notes = [];
      d.beats.forEach((b, i) => (b.notes || []).forEach((n, j) => {
        const [col, glyph] = APPS[(n.app || "").toLowerCase()] || ["#555", (n.app || "?")[0]];
        notes.push(`<div class="note" data-b="${i}" data-j="${j}"><div class="ic" style="background:${col}">${esc(n.icon || glyph)}</div><div class="tx"><div class="t1"><span>${esc(n.title || n.app)}</span><i>${esc(n.ago || "now")}</i></div><div class="t2">${esc(n.body || "")}</div></div></div>`);
      }));
      body = `<div class="lk-date">${esc(lk.date || "")}</div><div class="lk-time" id="lkt">${esc((d.beats[0] || {}).time || "9:41")}</div><div class="lk-list">${notes.join("")}</div>`;
    }
    const html = `<style>${STYLE}</style><div id="z" class="${sc}${aud ? " hasaud" : ""}${side ? ` hasphone sp-${side}` : ""}"><div class="bgp" id="bgp"></div>${phone}${body}${caps}${aud ? `<div class="audw" id="audw">${aud}</div>` : ""}
      ${K.endCardHTML(d.cta)}</div>`;
    return { html, T, duration, sc, endIdx, side, pg };
  }
  // kinetic words beside a phone or under the audience chip: the largest size at which every beat fits its box
  function fitKinetic(checks) {
    const pg = Z.pg || { px: 150, big: 420 };
    document.querySelectorAll("#z .kin").forEach(k => {
      const ln = k.querySelector(".ln"), big = k.querySelector(".big"); if (!ln) return;
      if (Z.pg) ln.dataset.maxLines = 9; // the box, not a line count, is the limit beside a phone
      let px = pg.px, bp = pg.big;
      const set = () => { ln.style.fontSize = px + "px"; if (big) big.style.fontSize = Math.round(bp) + "px"; };
      const over = () => {
        const kids = [...k.children], first = kids[0], last = kids[kids.length - 1];
        return last.offsetTop + last.offsetHeight - first.offsetTop > k.clientHeight + 1 || [...ln.children].some(sp => sp.offsetWidth > ln.clientWidth + 1) || (big && big.offsetWidth > k.clientWidth + 1);
      };
      if (!Z.pg && !over()) return; // no phone and it already fits: leave the template's own sizes alone
      set(); while (over() && px > 60) { px -= 4; bp = Math.max(120, bp * 0.95); set(); }
      if (over()) checks.push({ level: "error", msg: `Beat ${+k.dataset.b + 1}: too many words to fit ${Z.pg ? "with the phone" : "under the audience chip"}: "${ln.textContent.trim().slice(0, 50)}"` });
    });
  }

  function prepare(spec, checks) {
    const d = spec.data, { T, sc } = Z;
    Z.sfx = []; Z.items = [];
    const lead = i => i === 0 ? (d.voLead || 0) : 0;
    // kinetic: per-word times
    if (sc === "kinetic") {
      document.querySelectorAll("#z .kin").forEach(k => {
        const i = +k.dataset.b, [a, b] = T[i];
        const spans = [...k.querySelectorAll(".ln span")];
        const ts = wordTimes(d, i, a, b, spans.map(s => s.textContent));
        spans.forEach((s, j) => Z.items.push({ el: s, t: i === 0 ? -1 : ts[j], kind: "word" })); // the hook is whole and still on frame 0
        const big = k.querySelector(".big"); if (big) Z.items.push({ el: big, t: i === 0 ? -1 : a + 0.02, kind: "big" });
        Z.sfx.push({ at: a, kind: i === 0 ? "hit" : "whoosh" });
      });
    }
    if (sc === "chat") {
      d.beats.forEach((b, i) => {
        const ms = b.msgs || [], ts = open0(i, spread(T[i][0], T[i][1], ms.length, lead(i)), ms.map(m => !!m.text));
        ms.forEach((m, j) => {
          const els = [...document.querySelectorAll(`#z [data-b="${i}"][data-j="${j}"]`)];
          els.forEach(el => {
            if (el.dataset.dots) Z.items.push({ el, t: ts[j] - 0.55, end: ts[j], kind: "dots" });
            else { Z.items.push({ el, t: ts[j], kind: el.classList.contains("bub") ? "bub" : "fade" }); if (el.classList.contains("bub")) Z.sfx.push({ at: ts[j], kind: m.from === "me" ? "whoosh" : "pop" }); }
          });
        });
      });
    }
    if (sc === "receipt") {
      document.querySelectorAll('#z [data-b="-1"]').forEach((el, k) => { Z.items.push({ el, t: 0.05 * k, kind: "line" }); });
      d.beats.forEach((b, i) => {
        const ls = b.lines || [], ts = open0(i, spread(T[i][0], T[i][1], ls.length, lead(i)), ls.map(l => !l.rule && !l.head));
        ls.forEach((l, j) => { const el = document.querySelector(`#z .rc [data-b="${i}"][data-j="${j}"]`); if (el) { Z.items.push({ el, t: ts[j], kind: "line" }); Z.sfx.push({ at: ts[j], kind: l.big ? "ding" : "key" }); if (!l.big) Z.sfx.push({ at: ts[j] + 0.06, kind: "key" }); } });
      });
    }
    if (sc === "lock") {
      d.beats.forEach((b, i) => {
        const ns = b.notes || [], ts = open0(i, spread(T[i][0], T[i][1], ns.length, lead(i)), ns.map(() => true));
        ns.forEach((n, j) => { const el = document.querySelector(`#z .note[data-b="${i}"][data-j="${j}"]`); if (el) { Z.items.push({ el, t: ts[j], kind: "note" }); Z.sfx.push({ at: ts[j], kind: "pop" }); } });
      });
    }
    Z.items.sort((x, y) => x.t - y.t);
    // captions (non-kinetic): show for the whole beat once the voice starts it
    Z.caps = [...document.querySelectorAll("#z .cap .ck, #z .bcap .ck, #z .lcap .ck")].map(el => ({ el, i: +el.dataset.b }));
    Z.sfx.push({ at: T[Z.endIdx][0], kind: "whoosh" });
    Z.sfx.sort((a, b) => a.at - b.at);
    window.KIT.audFit(sc === "chat" ? 990 : 900);
    if (sc === "kinetic" && (Z.pg || d.audience)) fitKinetic(checks);
    if (Z.pg) Z.P = window.KIT.sidePhonePrepare(d, Z.pg.S, checks, Z.pg.visH);
  }

  function pose(t) {
    const { T, sc, spec, endIdx } = Z, d = spec.data;
    let i = T.findIndex(([a, b]) => t >= a && t < b); if (i < 0) i = T.length - 1;
    const isEnd = i >= endIdx, endP = isEnd ? ease((t - T[endIdx][0]) / 0.45) : 0;
    const bgp = document.getElementById("bgp");
    if (sc === "kinetic") {
      const key = (d.beats[i] || {}).bg || CYCLE[i % CYCLE.length];
      const [bg, fg, hl] = BG[isEnd ? (d.endBg || "ink") : key];
      // hard cut, with the new colour wiping up from the bottom over 0.18 s
      const prevKey = i ? ((d.beats[i - 1] || {}).bg || CYCLE[(i - 1) % CYCLE.length]) : key;
      const w = clamp((t - T[i][0]) / 0.18);
      bgp.style.background = w < 1 && i > 0 ? `linear-gradient(to top, ${bg} ${w * 100}%, ${BG[prevKey][0]} ${w * 100}%)` : bg;
      document.getElementById("z").style.color = fg;
      document.querySelectorAll("#z .kin").forEach(k => {
        const on = +k.dataset.b === i && !isEnd; k.style.opacity = on ? 1 : 0;
        k.style.setProperty("--hlb", hl); k.style.setProperty("--hlc", bg);
      });
      document.querySelector("#z .endc .sub").style.color = BG[d.endBg || "ink"][1];
      const ac = document.querySelector("#audw .aud"); if (ac) ac.classList.toggle("dark", bg !== BG.ink[0]);
    }
    if (Z.P) {
      window.KIT.sidePhonePose(Z.P, t, Math.min(i, endIdx), T[Math.min(i, endIdx)][0], { tilt: Z.pg.tilt, still: Z.pg.still });
      const w = document.getElementById("sphw"); w.style.opacity = 1 - endP * 0.88; w.style.filter = endP ? `blur(${endP * 6}px)` : "";
    }
    if (sc === "kinetic") Z.items.forEach(it => {
      if (it.kind === "word") { const p = clamp((t - it.t) / 0.14); it.el.style.opacity = t >= it.t ? 1 : 0; it.el.style.transform = `translateY(${(1 - ease(p)) * 30}px) scale(${1.12 - 0.12 * ease(p)})`; }
      if (it.kind === "big") { const p = clamp((t - it.t) / 0.3); it.el.style.opacity = t >= it.t ? 1 : 0; it.el.style.transform = `scale(${p < 1 ? 0.7 + 0.3 * ease(p) + Math.sin(p * Math.PI) * 0.08 : 1})`; }
    });
    if (sc === "chat") {
      Z.items.forEach(it => {
        if (it.kind === "dots") { const on = t >= it.t && t < it.end; it.el.style.display = on ? "flex" : "none"; it.el.style.opacity = on ? 1 : 0; it.el.querySelectorAll("i").forEach((x, k) => { x.style.opacity = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 9 - k * 0.9)); }); }
        else if (it.kind === "bub") { const shown = t >= it.t; it.el.style.display = shown ? "" : "none"; const p = clamp((t - it.t) / 0.22); it.el.style.opacity = shown ? 1 : 0; it.el.style.transform = `scale(${p < 1 ? 0.6 + 0.4 * ease(p) + Math.sin(p * Math.PI) * 0.05 : 1})`; }
        else { const shown = t >= it.t; it.el.style.display = shown ? "" : "none"; it.el.style.opacity = shown ? clamp((t - it.t) / 0.2) : 0; }
      });
    }
    if (sc === "receipt") {
      let h = 0;
      Z.items.forEach(it => { const shown = t >= it.t; it.el.style.display = shown ? "" : "none"; it.el.style.opacity = shown ? 1 : 0; });
      // amounts count up from zero as their line prints
      Z.items.forEach(it => { const a = it.el.querySelector(".amt"); if (!a) return; const raw = a.dataset.v, m = raw.match(/^([^\d]*)([\d,]*\.?\d+)(.*)$/); if (!m) return; const v = parseFloat(m[2].replace(/,/g, "")), dec = (m[2].split(".")[1] || "").length; const p = ease((t - it.t) / 0.45); a.textContent = m[1] + (v * p).toLocaleString("en-AU", { minimumFractionDigits: dec, maximumFractionDigits: dec }) + m[3]; });
      const paper = document.querySelector("#z .rc .paper"); h = paper.offsetHeight;
      // the paper feeds down out of the slot; once it's longer than the window it scrolls up
      paper.style.transform = `translateY(${Math.min(0, (Z.pg ? 478 : 940) - h)}px)`;
    }
    if (sc === "lock") {
      const shown = Z.items.filter(it => t >= it.t);
      Z.items.forEach(it => { if (t < it.t) it.el.style.opacity = 0; });
      shown.reverse().forEach((it, k) => {
        const p = ease((t - it.t) / 0.35), y = k * 184 - (k === 0 ? (1 - p) * 120 : 0);
        it.el.style.opacity = k > 3 ? 0 : (k === 0 ? p : 1); it.el.style.transform = `translateY(${y}px) scale(${k === 0 ? 0.92 + 0.08 * p : 1})`;
      });
      const tm = (d.beats[i] || {}).time; if (tm) document.getElementById("lkt").textContent = tm;
      document.querySelectorAll("#z .lk-list, #z .lk-time, #z .lk-date").forEach(e => { e.style.opacity = 1 - endP * 0.85; });
    }
    // captions: the beat's line pops in as the beat starts (frame 0 already carries the hook)
    (Z.caps || []).forEach(({ el, i: bi }) => {
      const [a, b] = T[bi], on = t >= a && t < b && !isEnd; el.style.opacity = on ? 1 : 0;
      const p = clamp((t - a) / 0.16); el.style.transform = `scale(${bi === 0 ? 1 : 1.06 - 0.06 * ease(p)})`;
    });
    if (sc === "chat" || sc === "receipt") { const sel = sc === "chat" ? "#z .ch-list, #z .ch-top" : "#z .rc"; document.querySelectorAll(sel).forEach(e => { e.style.opacity = 1 - endP * 0.85; e.style.filter = endP ? `blur(${endP * 6}px)` : ""; }); }
    const ec = document.getElementById("endc"); ec.style.opacity = endP; ec.style.transform = `translateY(${(1 - endP) * 40}px)`;
    if (sc === "chat") document.querySelector("#z .endc .sub").style.color = "#111";
  }

  const base = { prepare: window.prepareVideo, frame: window.frame, cover: window.showCover };
  window.prepareVideo = async function (spec) {
    if (spec.format !== "scene-video") { Z = null; return base.prepare(spec); }
    const checks = []; window.__checks = checks;
    window.seedFeel(spec.id);
    const b = build(spec);
    const stage = document.getElementById("stage"); stage.innerHTML = b.html; stage.classList.add("v2");
    await window.KIT.checkFonts(checks); await window.KIT.waitImages(checks);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    Z = { ...b, spec };
    // the "Comment WORD" pill stays inside the 900 px safe width whatever the word
    window.KIT.endFit(checks);
    prepare(spec, checks);
    spec.data.beats.forEach((bt, i) => {
      if (!bt.vo) checks.push({ level: "error", msg: `Beat ${i + 1}: no spoken line (vo)` });
      if (bt.vo && bt.text) {
        const said = new Set(norm(bt.vo)); const off = norm(bt.text).filter(w => !said.has(w) && !/[\d$%]/.test(w));
        if (off.length) checks.push({ level: "warn", msg: `Beat ${i + 1}: on-screen words not in the spoken line (${off.join(", ")})` });
      }
    });
    if (b.duration > 21) checks.push({ level: "warn", msg: `Video is ${b.duration.toFixed(1)} s, aim for 15 to 20 s` });
    document.querySelectorAll("#z [data-max-lines]").forEach(el => {
      const cs = getComputedStyle(el), lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2;
      const disp = el.style.display; el.style.display = ""; const op = el.style.opacity;
      const pad = parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom), n = Math.round((el.getBoundingClientRect().height - pad) / lh), max = +el.dataset.maxLines; el.style.display = disp; el.style.opacity = op;
      if (n > max) checks.push({ level: "error", msg: `Too long for video (${n} lines, max ${max}): "${el.textContent.trim().slice(0, 60)}"` });
    });
    if (Z.P && Z.sc === "kinetic" && Z.side !== "below") window.KIT.phoneOverlap("#z .kin .ln span, #z .kin .big, #z .kin .tag, #z .aud", checks, "words");
    window.frame(0);
    return { fps: 30, duration: Math.round(b.duration * 30) / 30, coverAt: 0, checks, starts: b.T.map(r => r[0]), sfx: Z.sfx, coverMode: false };
  };
  window.frame = function (t) { if (Z) return pose(t); return base.frame(t); };
  window.showCover = function () { if (Z) { pose(Math.max(0.6, (Z.spec.data.voLead || 0) + 0.6)); return true; } return base.cover ? base.cover() : false; };
})();
