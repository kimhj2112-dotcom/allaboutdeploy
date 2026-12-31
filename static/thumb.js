/* ALLABOUTDEPLOY — 썸네일 제작 탭 (캔버스 편집기)
   app.js 의 $, $$, esc, api, postJSON, toast, ITEMS, current, loadItems 를 그대로 쓴다. */

const TB_PRESETS = {
  youtube: { name: "유튜브 썸네일", w: 1280, h: 720, ratio: "16:9", slot: "thumb" },
  shorts: { name: "숏폼 · 릴스 커버", w: 1080, h: 1920, ratio: "9:16", slot: "cover" },
  square: { name: "인스타 정사각", w: 1080, h: 1080, ratio: "1:1", slot: "thumb" },
  portrait: { name: "인스타 세로 4:5", w: 1080, h: 1350, ratio: "4:5", slot: "thumb" },
  blog: { name: "블로그 대표 이미지", w: 1200, h: 630, ratio: "1.91:1", slot: "thumb" },
};
const TB_FONTS = [
  ["Black Han Sans", 400, "검은고딕 (굵은 제목)"], ["Noto Sans KR", 900, "본고딕 Black"], ["Do Hyeon", 400, "도현"],
  ["Jua", 400, "주아 (둥근)"], ["Gowun Dodum", 400, "고운돋움 (얇게)"], ["Nanum Myeongjo", 800, "나눔명조"], ["Nanum Pen Script", 400, "손글씨"],
];
const TB_LAYOUTS = {
  big_left: "큰 글자 왼쪽 + 사진 자리 오른쪽",
  center_impact: "가운데 한 방",
  number: "큰 숫자 강조",
  versus: "좌우 비교 VS",
  stamp: "한 단어 평가 도장",
  news_bar: "아래 자막바",
  minimal: "깔끔한 블로그형",
  vertical_cover: "세로 위아래 글자",
};
const TB_SWATCH = ["#ffffff", "#12172b", "#000000", "#ffdd00", "#ff5b2e", "#e8222b", "#1fd1a5", "#2f7cff", "#b14cff"];

const TB = {
  itemId: "", item: null, preset: "youtube", W: 1280, H: 720,
  bg: { type: "gradient", c1: "#12172b", c2: "#ff5b2e", angle: 135, src: "", zoom: 1, fx: 0.5, fy: 0.5, dim: 0, blur: 0 },
  layers: [], sel: -1, hist: [], fut: [], editing: null, ideasTimer: null, refsLoaded: false,
};
const tbImgs = new Map();
const tbCv = () => $("#tbCanvas");
const U = () => Math.min(TB.W, TB.H);

/* ---------------- 이미지 · 글꼴 ---------------- */
function tbImg(src) {
  if (!src) return null;
  let im = tbImgs.get(src);
  if (!im) {
    im = new Image();
    im.onload = () => tbDraw();
    im.onerror = () => { im._bad = true; };
    im.src = src;
    tbImgs.set(src, im);
  }
  return im.complete && im.naturalWidth && !im._bad ? im : null;
}
const fontStr = (L, px) => `${L.weight || 400} ${Math.round(px)}px "${L.font}", "Noto Sans KR", "Segoe UI Emoji", sans-serif`;
function tbFonts() {
  for (const L of TB.layers) {
    if (L.type !== "text" && L.type !== "badge") continue;
    const f = `${L.weight || 400} 40px "${L.font}"`;
    const t = (L.text || "가") + (L.hl || "");
    if (!document.fonts.check(f, t)) document.fonts.load(f, t).then(() => tbDraw()).catch(() => {});
  }
}

/* ---------------- 그리기 ---------------- */
function rr(ctx, x, y, w, h, r) {
  r = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  ctx.roundRect ? ctx.roundRect(x, y, w, h, r) : ctx.rect(x, y, w, h);
}
function drawBg(ctx, W, H) {
  const b = TB.bg;
  ctx.save();
  if (b.type === "image" && tbImg(b.src)) {
    const im = tbImg(b.src);
    const s = Math.max(W / im.naturalWidth, H / im.naturalHeight) * (b.zoom || 1);
    const dw = im.naturalWidth * s, dh = im.naturalHeight * s;
    if (b.blur) ctx.filter = `blur(${b.blur * U() / 100}px)`;
    ctx.drawImage(im, (W - dw) * (b.fx ?? 0.5), (H - dh) * (b.fy ?? 0.5), dw, dh);
    ctx.filter = "none";
  } else if (b.type === "color") {
    ctx.fillStyle = b.c1; ctx.fillRect(0, 0, W, H);
  } else {
    const a = ((b.angle ?? 135) * Math.PI) / 180, cx = W / 2, cy = H / 2, r = Math.hypot(W, H) / 2;
    const g = ctx.createLinearGradient(cx - Math.cos(a) * r, cy - Math.sin(a) * r, cx + Math.cos(a) * r, cy + Math.sin(a) * r);
    g.addColorStop(0, b.c1); g.addColorStop(1, b.c2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  }
  if (b.dim) { ctx.fillStyle = `rgba(0,0,0,${b.dim})`; ctx.fillRect(0, 0, W, H); }
  ctx.restore();
}
function segs(line, hl) {
  if (!hl || !line.includes(hl)) return [[line, false]];
  const out = [];
  line.split(hl).forEach((p, i, arr) => { if (p) out.push([p, false]); if (i < arr.length - 1) out.push([hl, true]); });
  return out;
}
function drawText(ctx, L, W, H) {
  const lines = String(L.text || "").split("\n");
  let px = L.size * U();
  ctx.font = fontStr(L, px);
  let wmax = Math.max(1, ...lines.map((l) => ctx.measureText(l).width));
  if (L.maxW && wmax > L.maxW * W) { px *= (L.maxW * W) / wmax; ctx.font = fontStr(L, px); wmax = Math.max(1, ...lines.map((l) => ctx.measureText(l).width)); }
  const lh = px * (L.lh || 1.12), th = lh * lines.length;
  const pad = L.box ? px * 0.28 : 0;
  const ax = L.x * W, ay = L.y * H;
  const left = L.align === "center" ? -wmax / 2 : L.align === "right" ? -wmax : 0;
  ctx.save();
  ctx.translate(ax, ay);
  ctx.rotate(((L.rot || 0) * Math.PI) / 180);
  if (L.box) {
    ctx.fillStyle = L.box;
    rr(ctx, left - pad, -pad * 0.6, wmax + pad * 2, th + pad * 1.2, px * (L.boxR ?? 0.15));
    ctx.fill();
  }
  ctx.textBaseline = "top";
  ctx.lineJoin = "round";
  lines.forEach((line, i) => {
    const lw = ctx.measureText(line).width;
    let x = L.align === "center" ? -lw / 2 : L.align === "right" ? -lw : 0;
    const y = i * lh + (lh - px) / 2;
    for (const [t, isHl] of segs(line, L.hl)) {
      const w = ctx.measureText(t).width;
      if (L.strokeW > 0) {
        ctx.save();
        if (L.shadow) { ctx.shadowColor = "rgba(0,0,0,.6)"; ctx.shadowBlur = px * 0.12; ctx.shadowOffsetY = px * 0.05; }
        ctx.lineWidth = px * L.strokeW * 2; ctx.strokeStyle = L.stroke || "#000";
        ctx.strokeText(t, x, y);
        ctx.restore();
      } else if (L.shadow) {
        ctx.shadowColor = "rgba(0,0,0,.65)"; ctx.shadowBlur = px * 0.14; ctx.shadowOffsetY = px * 0.05;
      }
      ctx.fillStyle = isHl ? L.hlColor || "#ffdd00" : L.color;
      ctx.fillText(t, x, y);
      ctx.shadowColor = "transparent";
      x += w;
    }
  });
  ctx.restore();
  L._box = [ax + left - pad, ay - pad * 0.6, wmax + pad * 2, th + pad * 1.2];
}
function drawImageLayer(ctx, L, W) {
  const im = tbImg(L.src);
  const w = L.w * W;
  const h = im ? (w * im.naturalHeight) / im.naturalWidth : w * 0.75;
  const cx = L.x * TB.W, cy = L.y * TB.H;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(((L.rot || 0) * Math.PI) / 180);
  if (L.shadow) { ctx.shadowColor = "rgba(0,0,0,.55)"; ctx.shadowBlur = U() * 0.03; ctx.shadowOffsetY = U() * 0.01; }
  if (L.round) { ctx.beginPath(); ctx.ellipse(0, 0, w / 2, h / 2, 0, 0, Math.PI * 2); }
  else rr(ctx, -w / 2, -h / 2, w, h, (L.radius || 0) * U());
  if (im) {
    if (L.shadow) { ctx.fillStyle = "#000"; ctx.fill(); ctx.shadowColor = "transparent"; }
    ctx.save(); ctx.clip(); ctx.drawImage(im, -w / 2, -h / 2, w, h); ctx.restore();
  } else {
    ctx.fillStyle = "rgba(255,255,255,.18)"; ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.fillStyle = "rgba(255,255,255,.75)"; ctx.font = `700 ${U() * 0.045}px "Noto Sans KR"`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(L.src ? "불러오는 중…" : "사진 자리 (눌러서 사진 넣기)", 0, 0);
  }
  if (L.border) { ctx.lineWidth = L.border * U(); ctx.strokeStyle = L.borderColor || "#fff"; ctx.stroke(); }
  ctx.restore();
  L._box = [cx - w / 2, cy - h / 2, w, h];
}
function drawRect(ctx, L, W, H) {
  const x = L.x * W, y = L.y * H, w = L.w * W, h = L.h * H;
  ctx.save();
  ctx.globalAlpha = L.opacity ?? 1;
  if (L.grad && L.grad !== "none") {
    const [x0, y0, x1, y1] = { left: [x, 0, x + w, 0], right: [x + w, 0, x, 0], top: [0, y, 0, y + h], bottom: [0, y + h, 0, y] }[L.grad];
    const g = ctx.createLinearGradient(x0, y0, x1, y1);
    g.addColorStop(0, L.color); g.addColorStop(1, L.color + "00");
    ctx.fillStyle = g;
  } else ctx.fillStyle = L.color;
  rr(ctx, x, y, w, h, (L.radius || 0) * U());
  ctx.fill();
  ctx.restore();
  L._box = [x, y, w, h];
}
function drawBadge(ctx, L, W, H) {
  const r = L.r * U(), cx = L.x * W, cy = L.y * H;
  ctx.save();
  ctx.translate(cx, cy);
  ctx.rotate(((L.rot || 0) * Math.PI) / 180);
  ctx.shadowColor = "rgba(0,0,0,.4)"; ctx.shadowBlur = r * 0.15; ctx.shadowOffsetY = r * 0.05;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fillStyle = L.color; ctx.fill();
  ctx.shadowColor = "transparent";
  if (L.ring) { ctx.lineWidth = r * 0.08; ctx.strokeStyle = L.ring; ctx.stroke(); }
  const lines = String(L.text || "").split("\n");
  let px = r * (lines.length > 1 ? 0.62 : 0.85);
  ctx.font = fontStr(L, px);
  const wmax = Math.max(1, ...lines.map((l) => ctx.measureText(l).width));
  if (wmax > r * 1.6) { px *= (r * 1.6) / wmax; ctx.font = fontStr(L, px); }
  ctx.fillStyle = L.textColor || "#fff"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
  lines.forEach((l, i) => ctx.fillText(l, 0, (i - (lines.length - 1) / 2) * px * 1.05 + px * 0.05));
  ctx.restore();
  L._box = [cx - r, cy - r, r * 2, r * 2];
}
function tbRender(ctx, W, H) {
  ctx.clearRect(0, 0, W, H);
  drawBg(ctx, W, H);
  for (const L of TB.layers) {
    if (L.hidden) continue;
    ctx.save();
    if (L.type === "text") drawText(ctx, L, W, H);
    else if (L.type === "image") drawImageLayer(ctx, L, W, H);
    else if (L.type === "rect") drawRect(ctx, L, W, H);
    else if (L.type === "badge") drawBadge(ctx, L, W, H);
    ctx.restore();
  }
}
let tbRaf = 0;
function tbDraw() {
  if (tbRaf) return;
  tbRaf = requestAnimationFrame(() => {
    tbRaf = 0;
    const cv = tbCv();
    if (!cv) return;
    tbRender(cv.getContext("2d"), TB.W, TB.H);
    drawOverlay();
    drawMinis();
  });
}
function drawOverlay() {
  const o = $("#tbOverlay"), ctx = o.getContext("2d"), W = TB.W, H = TB.H;
  ctx.clearRect(0, 0, W, H);
  if ($("#tbGuide").checked) {
    ctx.fillStyle = "rgba(255,40,60,.22)";
    ctx.strokeStyle = "rgba(255,255,255,.25)"; ctx.lineWidth = 1; ctx.setLineDash([6, 6]);
    for (const t of [1 / 3, 2 / 3]) {
      ctx.beginPath(); ctx.moveTo(W * t, 0); ctx.lineTo(W * t, H); ctx.moveTo(0, H * t); ctx.lineTo(W, H * t); ctx.stroke();
    }
    ctx.setLineDash([]);
    ctx.font = `700 ${U() * 0.026}px "Noto Sans KR"`; ctx.textBaseline = "top";
    const zone = (x, y, w, h, label) => { ctx.fillStyle = "rgba(255,40,60,.22)"; ctx.fillRect(x, y, w, h); ctx.fillStyle = "rgba(255,255,255,.85)"; ctx.fillText(label, x + 8, y + 6); };
    if (TB.preset === "youtube") zone(W * 0.84, H * 0.86, W * 0.15, H * 0.11, "재생시간");
    if (TB.preset === "shorts") {
      zone(0, 0, W, H * 0.1, "위 메뉴");
      zone(0, H * 0.74, W, H * 0.26, "제목 · 설명 · 음악 표시");
      zone(W * 0.84, H * 0.42, W * 0.16, H * 0.32, "버튼");
    }
    if (TB.preset === "portrait") { ctx.strokeStyle = "rgba(255,221,0,.7)"; ctx.setLineDash([10, 8]); ctx.strokeRect(0, (H - W * 4 / 3) / 2, W, W * 4 / 3); ctx.setLineDash([]); ctx.fillStyle = "rgba(255,221,0,.9)"; ctx.fillText("프로필 그리드 3:4", 8, (H - W * 4 / 3) / 2 + 6); }
  }
  const L = TB.layers[TB.sel];
  if (L && L._box) {
    const [x, y, w, h] = L._box;
    ctx.strokeStyle = "#ff5b2e"; ctx.lineWidth = Math.max(2, U() * 0.004); ctx.setLineDash([12, 8]);
    ctx.strokeRect(x - 6, y - 6, w + 12, h + 12); ctx.setLineDash([]);
  }
}
function drawMinis() {
  const vertical = TB.H > TB.W;
  [["#tbMini1", vertical ? 140 : 246], ["#tbMini2", vertical ? 90 : 168]].forEach(([sel, w]) => {
    const c = $(sel);
    const h = Math.round((w * TB.H) / TB.W);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const ctx = c.getContext("2d");
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(tbCv(), 0, 0, w, h);
  });
}

/* ---------------- 기록 (되돌리기) ---------------- */
const snap = () => JSON.stringify({ preset: TB.preset, bg: TB.bg, layers: TB.layers.map(({ _box, ...l }) => l) });
function commit() {
  const s = snap();
  if (TB.hist[TB.hist.length - 1] === s) return;
  TB.hist.push(s);
  if (TB.hist.length > 60) TB.hist.shift();
  TB.fut = [];
}
function restore(s) {
  const d = JSON.parse(s);
  setPreset(d.preset, true);
  TB.bg = d.bg; TB.layers = d.layers;
  TB.sel = Math.min(TB.sel, TB.layers.length - 1);
  tbRefresh();
}
function undo() { if (TB.hist.length < 2) return; TB.fut.push(TB.hist.pop()); restore(TB.hist[TB.hist.length - 1]); }
function redo() { if (!TB.fut.length) return; const s = TB.fut.pop(); TB.hist.push(s); restore(s); }

/* ---------------- 레이어 만들기 ---------------- */
function newText(o = {}) {
  return { type: "text", text: "제목을 입력", x: 0.5, y: 0.4, size: 0.16, font: "Black Han Sans", weight: 400, color: "#ffffff", hl: "", hlColor: "#ffdd00",
    stroke: "#000000", strokeW: 0.09, shadow: true, box: "", align: "center", rot: 0, lh: 1.1, maxW: 0.9, ...o };
}
const newImage = (o = {}) => ({ type: "image", src: "", x: 0.75, y: 0.55, w: 0.42, rot: 0, shadow: true, round: false, radius: 0, border: 0, borderColor: "#ffffff", ...o });
const newRect = (o = {}) => ({ type: "rect", x: 0, y: 0.75, w: 1, h: 0.25, color: "#000000", opacity: 0.75, radius: 0, grad: "none", ...o });
const newBadge = (o = {}) => ({ type: "badge", x: 0.85, y: 0.2, r: 0.12, color: "#e8222b", text: "NEW", textColor: "#ffffff", font: "Black Han Sans", weight: 400, ring: "#ffffff", rot: -8, ...o });

function cleanTitle(t) {
  return String(t || "").replace(/#\S+/g, "").replace(/[\[\]【】|]/g, " ").replace(/\s+/g, " ").trim();
}
function headlineFrom(title, max = 16) {
  const t = cleanTitle(title);
  if (t.length <= 9) return t;
  const words = t.split(" ");
  let out = "";
  for (const w of words) { if ((out + " " + w).trim().length > max) break; out = (out + " " + w).trim(); }
  out = out || t.slice(0, max);
  if (out.length > 9 && out.includes(" ")) {
    const mid = out.length / 2;
    let best = -1;
    [...out].forEach((c, i) => { if (c === " " && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i; });
    out = out.slice(0, best) + "\n" + out.slice(best + 1);
  }
  return out;
}
/* 한 줄로 긴 문구를 글자 수 기준으로 줄바꿈 (세로 커버처럼 폭이 좁을 때) */
function wrapHead(t, per) {
  if (!t || t.includes("\n") || t.length <= per) return t;
  const lines = [];
  let cur = "";
  for (const w of t.split(" ")) {
    if (cur && (cur + " " + w).length > per) { lines.push(cur); cur = w; } else cur = (cur + " " + w).trim();
  }
  if (cur) lines.push(cur);
  return lines.join("\n");
}
/* 지금 캔버스에 적힌 문구 (구성을 바꿔도 이어서 쓴다) */
function currentCopy() {
  const vis = TB.layers.filter((l) => !l.hidden);
  const by = (r) => vis.find((l) => l.role === r);
  const texts = vis.filter((l) => l.type === "text" && !l.role).sort((a, b) => b.size - a.size);
  let head = by("head"), headText = head?.text;
  if (!head && by("vsA")) headText = (by("vsA").full || "").includes(by("vsA").text) && (by("vsA").full || "").includes(by("vsB")?.text || "") ? by("vsA").full : `${by("vsA").text} vs ${by("vsB")?.text || ""}`.trim();
  if (!headText && texts[0]) { head = texts[0]; headText = head.text; }
  if (head && by("num") && !/\d/.test(headText)) headText = `${by("num").text.replace("\n", " ")} ${headText}`;
  return {
    headline: headText || headlineFrom(TB.item?.title),
    highlight: head?.hl || "",
    sub: by("sub")?.text || (texts.find((t) => t !== head)?.text) || "",
    badge: by("badge")?.text || "",
  };
}
/* 구성(레이아웃) — 위치·크기는 캔버스 비율이 바뀌어도 맞도록 비율값 */
function layoutLayers(id, c) {
  const vertical = TB.H > TB.W * 1.2;
  const A = c.accent || "#ffdd00", T = c.text_color || "#ffffff";
  const sq = TB.H >= TB.W * 0.9;
  const head = sq ? wrapHead(c.headline || "제목", vertical ? 6 : 9) : c.headline || "제목", sub = c.sub || "", hl = c.highlight || "";
  const L = [];
  if (vertical && id !== "minimal" && id !== "stamp") id = id === "versus" ? id : "vertical_cover";
  switch (id) {
    case "big_left":
      L.push(newRect({ x: 0, y: 0, w: 0.72, h: 1, color: "#000000", opacity: 0.85, grad: "left" }));
      L.push(newImage({ x: 0.76, y: 0.55, w: 0.42 }));
      L.push(newText({ role: "head", text: head, hl, hlColor: A, color: T, x: 0.05, y: 0.16, size: 0.2, align: "left", maxW: 0.6 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.05, y: 0.76, size: 0.07, align: "left", box: A, color: "#12172b", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.55 }));
      break;
    case "center_impact":
      L.push(newText({ role: "head", text: head, hl, hlColor: A, color: T, x: 0.5, y: 0.26, size: 0.23, strokeW: 0.11, maxW: 0.92 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.5, y: 0.78, size: 0.07, box: "#000000cc", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.8 }));
      break;
    case "number": {
      const m = head.match(/\d+[%위개가지년억만원배]?/);
      const num = m ? m[0] : c.badge || "TOP\n5";
      L.push(newBadge({ role: m ? "num" : c.badge ? "badge" : "deco", text: num, x: 0.22, y: 0.5, r: 0.34, color: A, textColor: "#12172b", ring: "#ffffff", rot: -6 }));
      L.push(newText({ role: "head", text: head.replace(num, "").trim() || head, hl, hlColor: A, color: T, x: 0.45, y: 0.22, size: 0.17, align: "left", maxW: 0.52 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.45, y: 0.74, size: 0.065, align: "left", box: "#000000cc", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.5 }));
      break;
    }
    case "versus": {
      const [a, b] = head.split(/\s*(?:vs\.?|VS\.?|\n)\s*/).concat(["이것"]).slice(0, 2);
      L.push(newRect({ x: 0, y: 0, w: 0.5, h: 1, color: "#2f7cff", opacity: 0.45 }));
      L.push(newRect({ x: 0.5, y: 0, w: 0.5, h: 1, color: "#e8222b", opacity: 0.45 }));
      L.push(newText({ role: "vsA", full: head, text: a, x: 0.25, y: vertical ? 0.12 : 0.1, size: 0.13, maxW: 0.44, color: T }));
      L.push(newText({ role: "vsB", text: b || "저것", x: 0.75, y: vertical ? 0.12 : 0.1, size: 0.13, maxW: 0.44, color: T }));
      L.push(newBadge({ text: "VS", x: 0.5, y: 0.5, r: 0.16, color: A, textColor: "#12172b", rot: 0 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.5, y: vertical ? 0.7 : 0.8, size: 0.07, box: "#000000cc", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.9 }));
      break;
    }
    case "stamp":
      L.push(newText({ role: "head", text: head, color: T, x: 0.05, y: vertical ? 0.12 : 0.08, size: vertical ? 0.13 : 0.12, align: "left", maxW: 0.9 }));
      L.push(newImage({ x: 0.36, y: 0.6, w: vertical ? 0.8 : 0.45 }));
      L.push(newText({ role: c.badge ? "badge" : "label", text: c.badge || hl || "대박", x: vertical ? 0.5 : 0.78, y: vertical ? 0.74 : 0.5, size: 0.2, color: "#ffffff", box: "#e8222b", strokeW: 0, shadow: true, rot: -10, maxW: 0.5 }));
      break;
    case "news_bar":
      L.push(newRect({ x: 0, y: 0.74, w: 1, h: 0.26, color: "#0b0f1f", opacity: 0.92 }));
      L.push(newRect({ x: 0, y: 0.72, w: 1, h: 0.02, color: A, opacity: 1 }));
      L.push(newText({ role: c.badge ? "badge" : "label", text: c.badge || "속보", x: 0.03, y: 0.79, size: 0.08, box: "#e8222b", color: "#fff", strokeW: 0, shadow: false, align: "left", font: "Noto Sans KR", weight: 900, maxW: 0.2 }));
      L.push(newText({ role: "head", text: head.replace("\n", " "), hl, hlColor: A, color: T, x: 0.2, y: 0.785, size: 0.1, align: "left", strokeW: 0, shadow: false, maxW: 0.77 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.97, y: 0.05, size: 0.06, align: "right", box: "#000000aa", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.6 }));
      break;
    case "minimal":
      L.push(newText({ role: "sub", text: sub || c.badge || "", x: 0.5, y: 0.2, size: 0.05, color: A, strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.8 }));
      L.push(newText({ role: "head", text: head, hl, hlColor: A, color: c.dark ? "#12172b" : T, x: 0.5, y: 0.34, size: 0.15, strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.84 }));
      L.push(newRect({ x: 0.44, y: 0.8, w: 0.12, h: 0.012, color: A, opacity: 1, radius: 0.01 }));
      break;
    default: // vertical_cover
      L.push(newRect({ x: 0, y: 0, w: 1, h: 0.45, color: "#000000", opacity: 0.8, grad: "top" }));
      L.push(newText({ role: "head", text: head, hl, hlColor: A, color: T, x: 0.5, y: 0.13, size: 0.15, maxW: 0.86 }));
      if (sub) L.push(newText({ role: "sub", text: sub, x: 0.5, y: 0.6, size: 0.07, box: A, color: "#12172b", strokeW: 0, shadow: false, font: "Noto Sans KR", weight: 900, maxW: 0.8 }));
  }
  if (c.badge && !["number", "news_bar", "stamp", "versus", "minimal"].includes(id))
    L.push(newBadge({ role: "badge", text: c.badge, x: vertical ? 0.8 : 0.9, y: vertical ? 0.42 : 0.17, r: vertical ? 0.13 : 0.11 }));
  return L;
}
function applyLayout(id, c = {}) {
  const copy = { ...currentCopy(), ...Object.fromEntries(Object.entries(c).filter(([, v]) => v)) };
  const keepPhoto = TB.layers.find((l) => l.type === "image" && l.src);
  TB.layers = layoutLayers(id, copy);
  if (keepPhoto) {
    const slot = TB.layers.find((l) => l.type === "image");
    if (slot) slot.src = keepPhoto.src; else TB.layers.unshift(keepPhoto);
  }
  if (c.bg_top && c.bg_bottom && TB.bg.type !== "image") TB.bg = { ...TB.bg, type: "gradient", c1: c.bg_top, c2: c.bg_bottom, angle: 120 };
  if (id === "minimal" && TB.bg.type !== "image" && !c.bg_top) TB.bg = { ...TB.bg, type: "color", c1: "#f6f5f1" };
  if (id === "minimal") { const h = TB.layers.find((l) => l.type === "text" && l.size > 0.1); if (h && TB.bg.type === "color" && isLight(TB.bg.c1)) h.color = "#12172b"; }
  TB.sel = TB.layers.findIndex((l) => l.type === "text");
  commit(); tbRefresh();
}
function isLight(hex) {
  const m = /^#?([0-9a-f]{6})/i.exec(hex || "");
  if (!m) return false;
  const n = parseInt(m[1], 16);
  return ((n >> 16) * 299 + ((n >> 8) & 255) * 587 + (n & 255) * 114) / 1000 > 160;
}

/* ---------------- 화면 갱신 ---------------- */
function setPreset(id, quiet) {
  const p = TB_PRESETS[id] || TB_PRESETS.youtube;
  TB.preset = TB_PRESETS[id] ? id : "youtube";
  TB.W = p.w; TB.H = p.h;
  for (const c of [tbCv(), $("#tbOverlay")]) { c.width = p.w; c.height = p.h; }
  $("#tbWrap").classList.toggle("vertical", p.h > p.w);
  $("#tbSlotName").textContent = p.slot === "cover" ? "세로 커버(숏폼·릴스)" : "대표 썸네일";
  $$("#tbPresets button").forEach((b) => b.classList.toggle("active", b.dataset.p === TB.preset));
  if (!quiet) { commit(); tbRefresh(); }
}
function tbRefresh() {
  tbFonts();
  renderLayers();
  renderProps();
  renderBgProps();
  tbDraw();
}
const LAYER_ICON = { text: "T", image: "▣", rect: "▬", badge: "●" };
function layerLabel(L) {
  if (L.type === "text" || L.type === "badge") return (L.text || "").replace(/\n/g, " ").slice(0, 18) || "(빈 글자)";
  if (L.type === "image") return L.src ? "사진" : "사진 자리";
  return L.grad && L.grad !== "none" ? "그늘 띠" : "띠 · 상자";
}
function renderLayers() {
  const rows = TB.layers.map((L, i) => ({ L, i })).reverse();
  $("#tbLayers").innerHTML = rows.map(({ L, i }) => `
    <li class="${i === TB.sel ? "active" : ""} ${L.hidden ? "off" : ""}" data-i="${i}">
      <span class="ic">${LAYER_ICON[L.type]}</span><span class="nm">${esc(layerLabel(L))}</span>
      <button type="button" data-l="hide" title="숨기기">${L.hidden ? "◌" : "◉"}</button>
      <button type="button" data-l="up" title="앞으로">▲</button><button type="button" data-l="down" title="뒤로">▼</button>
      <button type="button" data-l="dup" title="복제">⧉</button><button type="button" data-l="del" title="삭제">✕</button>
    </li>`).join("") || `<li class="hint">레이어가 없습니다. 위 툴바에서 추가하세요.</li>`;
}
function hex6(v) {
  const m = /^#([0-9a-f]{3,8})$/i.exec(v || "");
  if (!m) return "#000000";
  const h = m[1].length < 6 ? [...m[1].slice(0, 3)].map((c) => c + c).join("") : m[1].slice(0, 6);
  return "#" + h;
}
function colorRow(k, v, label, allowNone) {
  return `<label class="tb-color">${label}
    <span class="tb-sw">${TB_SWATCH.map((c) => `<button type="button" data-sw="${k}" data-c="${c}" style="background:${c}" title="${c}"></button>`).join("")}
    <input type="color" data-k="${k}" value="${hex6(v)}">${allowNone ? `<button type="button" class="none" data-sw="${k}" data-c="">없음</button>` : ""}</span></label>`;
}
const range = (k, v, label, min, max, step) =>
  `<label class="tb-range">${label}<input type="range" data-k="${k}" data-n="1" min="${min}" max="${max}" step="${step}" value="${v ?? 0}"></label>`;
const fontSel = (L) => `<label>글꼴<select data-k="font">${TB_FONTS.map(([f, , n]) => `<option value="${f}" ${L.font === f ? "selected" : ""}>${n}</option>`).join("")}</select></label>`;
function renderProps() {
  const L = TB.layers[TB.sel];
  const box = $("#tbProps");
  if (!L) { box.innerHTML = `<p class="hint">캔버스에서 글자나 사진을 누르세요.</p>`; return; }
  let h = "";
  if (L.type === "text") {
    h = `<label>글자 (Enter = 줄바꿈)<textarea data-k="text" rows="3">${esc(L.text)}</textarea></label>
      <label>강조할 단어 (다른 색)<input data-k="hl" value="${esc(L.hl)}" placeholder="예: 3배"></label>
      ${fontSel(L)}
      ${range("size", L.size, "크기", 0.02, 0.45, 0.005)}
      ${range("maxW", L.maxW, "최대 너비 (넘치면 자동 축소)", 0.15, 1, 0.01)}
      <label>정렬<select data-k="align">${[["left", "왼쪽"], ["center", "가운데"], ["right", "오른쪽"]].map(([v, n]) => `<option value="${v}" ${L.align === v ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      ${colorRow("color", L.color, "글자색")}
      ${colorRow("hlColor", L.hlColor, "강조색")}
      ${colorRow("stroke", L.stroke, "테두리색")}
      ${range("strokeW", L.strokeW, "테두리 두께", 0, 0.25, 0.005)}
      ${colorRow("box", L.box, "글자 상자", true)}
      <label class="check"><input type="checkbox" data-k="shadow" ${L.shadow ? "checked" : ""}> 그림자</label>
      ${range("lh", L.lh, "줄 간격", 0.8, 1.6, 0.02)}
      ${range("rot", L.rot, "기울기", -30, 30, 1)}`;
  } else if (L.type === "image") {
    h = `<div class="tb-row"><button class="btn small" type="button" data-pa="pick">사진 바꾸기</button>${TB.item?.thumb ? `<button class="btn ghost small" type="button" data-pa="usethumb">원래 썸네일 넣기</button>` : ""}</div>
      ${range("w", L.w, "크기", 0.05, 1.6, 0.01)}
      ${range("rot", L.rot, "기울기", -30, 30, 1)}
      ${range("radius", L.radius, "모서리 둥글게", 0, 0.2, 0.005)}
      <label class="check"><input type="checkbox" data-k="round" ${L.round ? "checked" : ""}> 동그랗게 자르기</label>
      <label class="check"><input type="checkbox" data-k="shadow" ${L.shadow ? "checked" : ""}> 그림자</label>
      ${range("border", L.border, "테두리 두께", 0, 0.03, 0.001)}
      ${colorRow("borderColor", L.borderColor, "테두리색")}`;
  } else if (L.type === "rect") {
    h = `${colorRow("color", L.color, "색")}
      ${range("opacity", L.opacity, "불투명도", 0, 1, 0.01)}
      <label>그늘(점점 투명)<select data-k="grad">${[["none", "없음"], ["left", "왼쪽에서"], ["right", "오른쪽에서"], ["top", "위에서"], ["bottom", "아래에서"]].map(([v, n]) => `<option value="${v}" ${L.grad === v ? "selected" : ""}>${n}</option>`).join("")}</select></label>
      ${range("x", L.x, "가로 위치", -0.2, 1, 0.005)}${range("y", L.y, "세로 위치", -0.2, 1, 0.005)}
      ${range("w", L.w, "너비", 0.01, 1.2, 0.005)}${range("h", L.h, "높이", 0.005, 1.2, 0.005)}
      ${range("radius", L.radius, "모서리", 0, 0.2, 0.005)}`;
  } else if (L.type === "badge") {
    h = `<label>글자<textarea data-k="text" rows="2">${esc(L.text)}</textarea></label>
      ${fontSel(L)}
      ${range("r", L.r, "크기", 0.04, 0.5, 0.005)}
      ${colorRow("color", L.color, "원 색")}
      ${colorRow("textColor", L.textColor, "글자색")}
      ${colorRow("ring", L.ring, "테두리", true)}
      ${range("rot", L.rot, "기울기", -30, 30, 1)}`;
  }
  box.innerHTML = h;
}
function renderBgProps() {
  const b = TB.bg;
  let h = "";
  if (b.type === "image") {
    h = `${range("zoom", b.zoom, "확대", 1, 3, 0.01)}${range("fx", b.fx, "좌우 위치", 0, 1, 0.01)}${range("fy", b.fy, "위아래 위치", 0, 1, 0.01)}
      ${range("dim", b.dim, "어둡게", 0, 0.85, 0.01)}${range("blur", b.blur, "흐리게", 0, 3, 0.05)}`;
  } else if (b.type === "color") {
    h = colorRow("c1", b.c1, "배경색") + range("dim", b.dim, "어둡게", 0, 0.85, 0.01);
  } else {
    h = colorRow("c1", b.c1, "시작 색") + colorRow("c2", b.c2, "끝 색") + range("angle", b.angle, "방향", 0, 360, 5);
  }
  $("#tbBgProps").innerHTML = h;
}

/* ---------------- 입력 ---------------- */
function propInput(e, target, isBg) {
  const el = e.target;
  const k = el.dataset.k;
  if (!k || !target) return false;
  target[k] = el.type === "checkbox" ? el.checked : el.dataset.n ? parseFloat(el.value) : el.value;
  if (k === "font") target.weight = (TB_FONTS.find(([f]) => f === el.value) || [0, 400])[1];
  if (k === "text" || k === "font" || k === "hl") tbFonts();
  if (!isBg && (k === "text")) renderLayers();
  tbDraw();
  return true;
}
function swatch(e, target, rerender) {
  const b = e.target.closest("[data-sw]");
  if (!b || !target) return;
  target[b.dataset.sw] = b.dataset.c;
  commit(); rerender(); tbDraw();
}
function wireInputs() {
  const props = $("#tbProps"), bgp = $("#tbBgProps");
  props.addEventListener("input", (e) => propInput(e, TB.layers[TB.sel]));
  props.addEventListener("change", () => { commit(); renderLayers(); });
  props.addEventListener("click", (e) => {
    swatch(e, TB.layers[TB.sel], renderProps);
    const a = e.target.closest("[data-pa]")?.dataset.pa;
    if (a === "pick") pickFile("layer");
    if (a === "usethumb") { TB.layers[TB.sel].src = TB.item.original_thumb || TB.item.thumb; commit(); tbRefresh(); }
  });
  bgp.addEventListener("input", (e) => propInput(e, TB.bg, true));
  bgp.addEventListener("change", commit);
  bgp.addEventListener("click", (e) => swatch(e, TB.bg, renderBgProps));

  $("#tbLayers").addEventListener("click", (e) => {
    const li = e.target.closest("li[data-i]");
    if (!li) return;
    const i = +li.dataset.i, act = e.target.closest("[data-l]")?.dataset.l;
    const L = TB.layers[i];
    if (act === "del") { TB.layers.splice(i, 1); TB.sel = -1; }
    else if (act === "dup") { const c = JSON.parse(JSON.stringify({ ...L, _box: undefined })); c.x += 0.03; c.y += 0.03; TB.layers.splice(i + 1, 0, c); TB.sel = i + 1; }
    else if (act === "up" && i < TB.layers.length - 1) { [TB.layers[i], TB.layers[i + 1]] = [TB.layers[i + 1], L]; TB.sel = i + 1; }
    else if (act === "down" && i > 0) { [TB.layers[i], TB.layers[i - 1]] = [TB.layers[i - 1], L]; TB.sel = i - 1; }
    else if (act === "hide") L.hidden = !L.hidden;
    else TB.sel = i;
    if (act) commit();
    tbRefresh();
  });

  $("#tbPresets").innerHTML = Object.entries(TB_PRESETS).map(([id, p]) =>
    `<button type="button" data-p="${id}"><b>${p.name}</b><span>${p.w}×${p.h} · ${p.ratio}</span></button>`).join("");
  $("#tbPresets").addEventListener("click", (e) => {
    const b = e.target.closest("[data-p]");
    if (b && b.dataset.p !== TB.preset) setPreset(b.dataset.p);
  });
  $("#tbLayouts").innerHTML = Object.entries(TB_LAYOUTS).map(([id, n]) => `<button type="button" data-lay="${id}" class="lay-${id}"><i></i>${n}</button>`).join("");
  $("#tbLayouts").addEventListener("click", (e) => {
    const b = e.target.closest("[data-lay]");
    if (b) applyLayout(b.dataset.lay);
  });

  $$("[data-bg]").forEach((b) => b.addEventListener("click", () => {
    const t = b.dataset.bg;
    if (t === "upload") return pickFile("bg");
    if (t === "orig") {
      const src = TB.item?.original_thumb || TB.item?.thumb;
      if (!src) return toast("이 콘텐츠에는 원래 썸네일이 없습니다 — 영상 장면이나 사진을 쓰세요");
      TB.bg = { ...TB.bg, type: "image", src, zoom: 1, fx: 0.5, fy: 0.5 };
    } else TB.bg = { ...TB.bg, type: t, dim: 0 };
    commit(); tbRefresh();
  }));

  $$("[data-add]").forEach((b) => b.addEventListener("click", () => {
    const t = b.dataset.add;
    const L = t === "text" ? newText({ text: "글자", y: 0.45, size: 0.12 })
      : t === "image" ? newImage({ x: 0.5, y: 0.5 })
      : t === "badge" ? newBadge()
      : t === "rect" ? newRect()
      : newText({ text: "➜", x: 0.6, y: 0.4, size: 0.22, color: "#ffdd00", font: "Noto Sans KR", weight: 900, maxW: 0 });
    TB.layers.push(L); TB.sel = TB.layers.length - 1;
    commit(); tbRefresh();
    if (t === "image") pickFile("layer");
  }));

  $("#tbGuide").addEventListener("change", tbDraw);
  $("#tbUndo").addEventListener("click", undo);
  $("#tbRedo").addEventListener("click", redo);
  $("#tbItem").addEventListener("change", (e) => loadThumbItem(e.target.value));
  $("#tbFile").addEventListener("change", onFile);
  $("#tbSave").addEventListener("click", saveThumb);
  $("#tbDownload").addEventListener("click", downloadThumb);
  $("#tbNew").addEventListener("click", () => { if (confirm("지금 캔버스를 지우고 새로 시작할까요?")) startFresh(); });
  $("#tbGenBtn").addEventListener("click", genBg);
  const nano = $("#tbNano");
  nano.hidden = !CONFIG.auto_thumb;
  nano.innerHTML = `${NANO_ICON} 나노바나나3 자동 제작`;
  // 정사각은 자동 제작 크기에 없어서 비워 보낸다 → 콘텐츠에 맞는 크기로
  nano.addEventListener("click", () => startNano(TB.item, nano, { youtube: ["thumb:youtube"], shorts: ["cover"], portrait: ["feed"], blog: ["thumb:blog"] }[TB.preset]));
  $("#tbIdeasBtn").addEventListener("click", startIdeas);
  $("#tbFrameBg").addEventListener("click", () => grabFrame("bg"));
  $("#tbFrameLayer").addEventListener("click", () => grabFrame("layer"));
  $("#tbSaved").addEventListener("click", savedAction);
  $("#tbIdeas").addEventListener("click", ideaAction);
  wireCanvas();
  wireKeys();
}

/* ---------------- 캔버스 끌기 · 휠 ---------------- */
function toCanvas(e) {
  const r = tbCv().getBoundingClientRect();
  return [((e.clientX - r.left) / r.width) * TB.W, ((e.clientY - r.top) / r.height) * TB.H];
}
function hit(x, y) {
  for (let i = TB.layers.length - 1; i >= 0; i--) {
    const L = TB.layers[i];
    if (L.hidden || !L._box) continue;
    const [bx, by, bw, bh] = L._box;
    if (x >= bx - 8 && x <= bx + bw + 8 && y >= by - 8 && y <= by + bh + 8) {
      if (L.type === "rect" && L.w >= 0.98 && L.h >= 0.98) continue; // 화면 전체 띠는 뒤의 배경처럼 취급
      return i;
    }
  }
  return -1;
}
function wireCanvas() {
  const wrap = $("#tbWrap");
  let drag = null;
  wrap.addEventListener("pointerdown", (e) => {
    const [x, y] = toCanvas(e);
    const i = hit(x, y);
    TB.sel = i;
    if (i >= 0) {
      const L = TB.layers[i];
      drag = { x, y, ox: L.x, oy: L.y, moved: false };
      wrap.setPointerCapture(e.pointerId);
    } else if (TB.bg.type === "image") {
      drag = { x, y, bg: true, fx: TB.bg.fx, fy: TB.bg.fy, moved: false };
      wrap.setPointerCapture(e.pointerId);
    }
    renderLayers(); renderProps(); tbDraw();
  });
  wrap.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const [x, y] = toCanvas(e);
    const dx = (x - drag.x) / TB.W, dy = (y - drag.y) / TB.H;
    if (Math.abs(dx) + Math.abs(dy) > 0.002) drag.moved = true;
    if (drag.bg) { TB.bg.fx = Math.min(1, Math.max(0, drag.fx - dx * 1.5)); TB.bg.fy = Math.min(1, Math.max(0, drag.fy - dy * 1.5)); }
    else { const L = TB.layers[TB.sel]; L.x = +(drag.ox + dx).toFixed(4); L.y = +(drag.oy + dy).toFixed(4); }
    tbDraw();
  });
  const end = () => {
    if (!drag) return;
    const d = drag; drag = null;
    if (d.moved) { commit(); if (d.bg) renderBgProps(); else renderProps(); }
    else if (!d.bg && TB.layers[TB.sel]?.type === "image" && !TB.layers[TB.sel].src) pickFile("layer");
  };
  wrap.addEventListener("pointerup", end);
  wrap.addEventListener("pointercancel", end);
  let wheelT = 0;
  wrap.addEventListener("wheel", (e) => {
    const L = TB.layers[TB.sel];
    if (!L) return;
    e.preventDefault();
    const f = e.deltaY < 0 ? 1.05 : 1 / 1.05;
    const k = { text: "size", image: "w", badge: "r" }[L.type];
    if (k) L[k] = +(L[k] * f).toFixed(4);
    else { L.w *= f; L.h *= f; }
    tbDraw();
    clearTimeout(wheelT); wheelT = setTimeout(() => { commit(); renderProps(); }, 300);
  }, { passive: false });
  // 사진 끌어다 놓기
  wrap.addEventListener("dragover", (e) => { e.preventDefault(); wrap.classList.add("drop"); });
  wrap.addEventListener("dragleave", () => wrap.classList.remove("drop"));
  wrap.addEventListener("drop", (e) => {
    e.preventDefault(); wrap.classList.remove("drop");
    const f = [...(e.dataTransfer.files || [])].find((x) => x.type.startsWith("image/"));
    if (f) readImage(f, e.shiftKey ? "bg" : "layer");
  });
}
function tbActive() { return !$("#tab-thumbs").hidden; }
function wireKeys() {
  document.addEventListener("keydown", (e) => {
    if (!tbActive()) return;
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && !typing) { e.preventDefault(); return e.shiftKey ? redo() : undo(); }
    if (typing) return;
    const L = TB.layers[TB.sel];
    if (!L) return;
    if (e.key === "Delete" || e.key === "Backspace") { TB.layers.splice(TB.sel, 1); TB.sel = -1; commit(); tbRefresh(); e.preventDefault(); }
    const step = e.shiftKey ? 0.02 : 0.004;
    const mv = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (mv) { L.x += mv[0]; L.y += mv[1]; e.preventDefault(); tbDraw(); clearTimeout(wireKeys.t); wireKeys.t = setTimeout(commit, 400); }
  });
  document.addEventListener("paste", (e) => {
    if (!tbActive()) return;
    const f = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith("image/"));
    if (f) { e.preventDefault(); readImage(f, "layer"); }
  });
}

/* ---------------- 사진 넣기 ---------------- */
let pickTarget = "layer";
function pickFile(target) { pickTarget = target; $("#tbFile").value = ""; $("#tbFile").click(); }
function onFile(e) { const f = e.target.files[0]; if (f) readImage(f, pickTarget); }
function readImage(file, target) {
  if (file.size > 25 * 1024 * 1024) return toast("사진이 너무 큽니다 (25MB 이하)");
  const r = new FileReader();
  r.onload = () => shrinkDataUrl(r.result, 2400).then((src) => placeImage(src, target));
  r.readAsDataURL(file);
}
/* 큰 사진은 저장 용량을 줄이려고 긴 변 기준으로 줄인다 (투명 PNG 는 PNG 그대로) */
function shrinkDataUrl(src, max) {
  return new Promise((res) => {
    const im = new Image();
    im.onload = () => {
      const s = Math.min(1, max / Math.max(im.naturalWidth, im.naturalHeight));
      if (s >= 1) return res(src);
      const c = Object.assign(document.createElement("canvas"), { width: Math.round(im.naturalWidth * s), height: Math.round(im.naturalHeight * s) });
      c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
      res(c.toDataURL(src.startsWith("data:image/png") ? "image/png" : "image/jpeg", 0.92));
    };
    im.onerror = () => res(src);
    im.src = src;
  });
}
function placeImage(src, target) {
  if (target === "bg") TB.bg = { ...TB.bg, type: "image", src, zoom: 1, fx: 0.5, fy: 0.5 };
  else {
    let L = TB.layers[TB.sel];
    if (!L || L.type !== "image") { L = newImage({ x: 0.5, y: 0.5 }); TB.layers.push(L); TB.sel = TB.layers.length - 1; }
    L.src = src;
  }
  commit(); tbRefresh();
}
function grabFrame(target) {
  const v = $("#tbVideo");
  if (!v.videoWidth) return toast("영상이 아직 불러와지지 않았습니다");
  const c = Object.assign(document.createElement("canvas"), { width: v.videoWidth, height: v.videoHeight });
  c.getContext("2d").drawImage(v, 0, 0);
  placeImage(c.toDataURL("image/jpeg", 0.92), target);
  toast(target === "bg" ? "이 장면을 배경으로 깔았습니다" : "이 장면을 사진으로 넣었습니다");
}
async function genBg() {
  const prompt = $("#tbGenPrompt").value.trim();
  if (!prompt) return toast("만들 배경을 적어 주세요");
  const btn = $("#tbGenBtn");
  btn.disabled = true; btn.textContent = "만드는 중… (20~60초)";
  try {
    const ratio = { "1.91:1": "16:9" }[TB_PRESETS[TB.preset].ratio] || TB_PRESETS[TB.preset].ratio;
    const { image } = await postJSON("/api/thumbs/bg", { prompt, aspect: ratio });
    placeImage(image, "bg");
    toast("배경을 만들었습니다");
  } catch (e) {
    toast(e.message);
  } finally {
    btn.disabled = false; btn.textContent = "배경 생성";
  }
}

/* ---------------- 콘텐츠 고르기 ---------------- */
function fillItemSelect() {
  const sel = $("#tbItem");
  sel.innerHTML = `<option value="">— 콘텐츠를 고르세요 —</option>` + ITEMS.map((i) =>
    `<option value="${esc(i.id)}" ${i.id === TB.itemId ? "selected" : ""}>${esc((KINDS[i.kind] || i.kind) + " · " + i.title.slice(0, 60))}${i.custom_thumb ? " 🎨" : ""}</option>`).join("");
}
function defaultPreset(item) {
  return item.kind === "short" ? "shorts" : item.kind === "blog" || item.kind === "text" ? "blog" : item.kind === "music" ? "square" : "youtube";
}
function startFresh() {
  const it = TB.item;
  setPreset(it ? defaultPreset(it) : "youtube", true);
  const src = it ? it.original_thumb || it.thumb : "";
  TB.bg = src ? { type: "image", src, zoom: 1, fx: 0.5, fy: 0.5, dim: 0.15, blur: 0, c1: "#12172b", c2: "#ff5b2e", angle: 135 }
    : { type: "gradient", c1: "#12172b", c2: "#ff5b2e", angle: 135, src: "", zoom: 1, fx: 0.5, fy: 0.5, dim: 0, blur: 0 };
  TB.layers = [];
  TB.hist = []; TB.fut = [];
  applyLayout(TB.preset === "shorts" ? "vertical_cover" : TB.preset === "blog" ? "minimal" : "center_impact",
    { headline: headlineFrom(it?.title), sub: "" });
}
async function loadThumbItem(id) {
  TB.itemId = id || "";
  TB.item = null;
  $("#tbFrame").hidden = true;
  if (!id) { $("#tbItemHint").textContent = "콘텐츠 없이도 만들 수 있지만, 저장하려면 콘텐츠를 골라야 합니다."; TB.item = null; startFresh(); renderSaved([]); renderIdeas(null); return; }
  try {
    TB.item = await api("/api/item?id=" + encodeURIComponent(id));
  } catch (e) { return toast(e.message); }
  const it = TB.item;
  $("#tbItemHint").innerHTML = `${esc(it.title)}${it.custom_thumb ? " · <b>직접 만든 썸네일 사용 중</b>" : ""}`;
  const video = it.files.find((f) => f.role === "video");
  startFresh();
  if (video && it.media) {
    $("#tbFrame").hidden = false;
    const v = $("#tbVideo");
    // 원래 썸네일에는 글자가 이미 박혀 있는 경우가 많아, 영상이면 1/4 지점 장면을 기본 배경으로 깐다 (아직 손대지 않았을 때만)
    const autoFrame = () => {
      v.removeEventListener("seeked", autoFrame);
      if (TB.itemId !== id || TB.hist.length > 1 || !v.videoWidth) return;
      const c = Object.assign(document.createElement("canvas"), { width: v.videoWidth, height: v.videoHeight });
      c.getContext("2d").drawImage(v, 0, 0);
      TB.bg = { ...TB.bg, type: "image", src: c.toDataURL("image/jpeg", 0.92), zoom: 1, fx: 0.5, fy: 0.5, dim: 0.2 };
      TB.hist = []; commit(); tbRefresh();
    };
    v.onloadedmetadata = () => { v.addEventListener("seeked", autoFrame); v.currentTime = Math.min(v.duration * 0.25, 60) || 1; };
    if (v.getAttribute("src") !== it.media) v.src = it.media;
    else if (v.readyState >= 1) v.onloadedmetadata();
  }
  const d = await api("/api/thumbs?item=" + encodeURIComponent(id));
  renderSaved(d.thumbs);
  renderIdeas(d.ideas);
}
function openThumbs(id) {
  if (!openThumbs.ready) { wireInputs(); openThumbs.ready = true; loadRefs(); }
  fillItemSelect();
  const want = id || TB.itemId || "";
  if (want !== TB.itemId || !TB.hist.length) { $("#tbItem").value = want; loadThumbItem(want); }
  else tbDraw();
}

/* ---------------- 저장 · 내려받기 ---------------- */
function exportImage() {
  const cv = tbCv();
  const sel = TB.sel; TB.sel = -1;
  tbRender(cv.getContext("2d"), TB.W, TB.H); // 선택 테두리는 오버레이라 원래 안 들어가지만, 그리기를 확정
  TB.sel = sel;
  let q = 0.92, url = cv.toDataURL("image/jpeg", q);
  while (url.length * 0.75 > 1.9 * 1024 * 1024 && q > 0.5) { q -= 0.08; url = cv.toDataURL("image/jpeg", q); } // 유튜브 썸네일 2MB 제한
  return url;
}
function downloadThumb() {
  const a = document.createElement("a");
  a.href = exportImage();
  a.download = `${cleanTitle(TB.item?.title || "thumbnail").slice(0, 40) || "thumbnail"}-${TB.preset}.jpg`;
  a.click();
}
async function saveThumb() {
  if (!TB.itemId) return toast("저장하려면 ① 콘텐츠를 먼저 고르세요");
  const missing = TB.layers.filter((l) => l.type === "image" && !l.src && !l.hidden);
  if (missing.length && !confirm("비어 있는 '사진 자리'가 있습니다. 그대로 저장할까요? (레이어에서 지우거나 숨길 수 있어요)")) return;
  const btn = $("#tbSave");
  btn.disabled = true; btn.textContent = "저장 중…";
  try {
    const use = $("#tbUse").checked ? TB_PRESETS[TB.preset].slot : null;
    const m = await postJSON("/api/thumbs", { item_id: TB.itemId, image: exportImage(), preset: TB.preset, use_as: use,
      design: JSON.parse(snap()), name: TB_PRESETS[TB.preset].name });
    $("#tbSaveMsg").textContent = `저장됨 · ${m.file}${use ? " — 배포할 때 이 이미지가 올라갑니다" : ""}`;
    toast(use ? "저장하고 이 콘텐츠의 썸네일로 정했습니다" : "저장했습니다");
    // 디자인 속 data: 이미지가 파일 주소로 바뀌었으니 이어서 고칠 때 그 주소를 쓴다
    TB.bg = m.design.bg; TB.layers = m.design.layers; commit();
    const d = await api("/api/thumbs?item=" + encodeURIComponent(TB.itemId));
    renderSaved(d.thumbs);
    if (use) refreshMainList();
  } catch (e) {
    toast(e.message);
  } finally {
    btn.disabled = false; btn.textContent = "💾 저장";
  }
}
function refreshMainList() {
  loadItems(current && current.id).then(fillItemSelect).catch(() => {});
}
function renderSaved(list) {
  $("#tbSaved").innerHTML = (list || []).map((t) => `
    <div class="tb-thumb ${t.used_as.length ? "used" : ""}" data-t="${esc(t.id)}">
      <img src="${esc(t.url)}?v=${esc(t.id)}" alt="" loading="lazy">
      <div class="meta">${esc((TB_PRESETS[t.preset] || {}).name || t.preset)} · ${esc(t.created.replace("T", " ").slice(5, 16))}
        ${t.design && t.design.auto ? `<span class="used-tag">자동</span>` : ""}${t.used_as.map((s) => `<span class="used-tag">사용 중 · ${{ cover: "세로 커버", feed: "인스타·스레드 4:5" }[s] || "대표 썸네일"}</span>`).join("")}</div>
      <div class="tb-row">
        ${t.design && t.design.auto ? `<button class="btn small" type="button" data-s="autoedit">✏️ 문구 · 이미지 수정</button>` : `<button class="btn small" type="button" data-s="edit">불러와 고치기</button>`}
        ${t.used_as.includes("thumb") ? `<button class="btn ghost small" type="button" data-s="unuse" data-slot="thumb">대표 해제</button>` : `<button class="btn ghost small" type="button" data-s="use" data-slot="thumb">대표 썸네일로</button>`}
        ${t.used_as.includes("cover") ? `<button class="btn ghost small" type="button" data-s="unuse" data-slot="cover">커버 해제</button>` : `<button class="btn ghost small" type="button" data-s="use" data-slot="cover">세로 커버로</button>`}
        <a class="btn ghost small" href="${esc(t.url)}" download>⬇</a>
        <button class="btn ghost small" type="button" data-s="del">삭제</button>
      </div>
    </div>`).join("") || `<p class="hint">아직 저장한 썸네일이 없습니다.</p>`;
}
async function savedAction(e) {
  const b = e.target.closest("[data-s]");
  if (!b) return;
  const tid = b.closest("[data-t]").dataset.t, act = b.dataset.s, q = `item=${encodeURIComponent(TB.itemId)}&tid=${encodeURIComponent(tid)}`;
  try {
    if (act === "autoedit") return openAutoThumb(TB.itemId);
    if (act === "edit") {
      const m = await api("/api/thumbs/one?" + q);
      setPreset(m.design.preset || m.preset, true);
      TB.bg = m.design.bg; TB.layers = m.design.layers || []; TB.sel = -1;
      commit(); tbRefresh();
      window.scrollTo({ top: 0, behavior: "smooth" });
      return toast("불러왔습니다 — 고친 뒤 저장하면 새 버전으로 저장됩니다");
    }
    if (act === "use") await postJSON("/api/thumbs/use", { item_id: TB.itemId, tid, slot: b.dataset.slot });
    if (act === "unuse") await postJSON("/api/thumbs/use", { item_id: TB.itemId, slot: b.dataset.slot });
    if (act === "del") { if (!confirm("이 썸네일을 지울까요?")) return; await api("/api/thumbs/one?" + q, { method: "DELETE" }); }
    const d = await api("/api/thumbs?item=" + encodeURIComponent(TB.itemId));
    renderSaved(d.thumbs);
    refreshMainList();
  } catch (x) { toast(x.message); }
}

/* ---------------- 제미나이 추천 ---------------- */
async function startIdeas() {
  if (!TB.itemId) return toast("① 콘텐츠를 먼저 고르세요");
  const btn = $("#tbIdeasBtn");
  btn.disabled = true;
  try {
    const job = await postJSON("/api/thumbs/ideas", { item_id: TB.itemId, preset: TB.preset });
    pollIdeas(job.id, TB.itemId);
  } catch (e) { toast(e.message); btn.disabled = false; }
}
function pollIdeas(jid, itemId) {
  clearTimeout(TB.ideasTimer);
  const tick = async () => {
    let j;
    try { j = await api("/api/thumbs/ideas/" + jid); } catch (e) { $("#tbIdeasBtn").disabled = false; return toast(e.message); }
    if (itemId !== TB.itemId) return;
    if (j.status === "running") {
      $("#tbIdeas").innerHTML = `<p class="tb-step"><span class="spin"></span>${esc(j.step)}</p>` + (j.partial ? ideasHtml(j.partial) : "");
      TB.ideasTimer = setTimeout(tick, 2500);
      return;
    }
    $("#tbIdeasBtn").disabled = false;
    if (j.status === "error") $("#tbIdeas").innerHTML = `<p class="hint error">추천 실패: ${esc(j.error)}</p>`;
    else renderIdeas(j.result);
  };
  tick();
}
let IDEAS = null;
function renderIdeas(r) {
  IDEAS = r;
  $("#tbIdeas").innerHTML = r ? ideasHtml(r) : `<p class="hint">아직 추천을 받지 않았습니다.</p>`;
}
function ideasHtml(r) {
  const concepts = (r.concepts || []).map((c, i) => `
    <div class="tb-idea">
      <div class="tb-idea-prev" style="background:linear-gradient(120deg, ${esc(c.bg_top || "#12172b")}, ${esc(c.bg_bottom || "#ff5b2e")})">
        <span style="color:${esc(c.text_color || "#fff")}">${esc(c.headline || "").replace(/\\n|\n/g, "<br>").replace(esc(c.highlight || "\u0000"), `<em style="color:${esc(c.accent || "#ffdd00")}">${esc(c.highlight || "")}</em>`)}</span>
        ${c.badge ? `<i>${esc(c.badge)}</i>` : ""}
      </div>
      <b>${esc(c.name || "추천 " + (i + 1))}</b> <span class="hint">· ${esc(TB_LAYOUTS[c.layout] || c.layout || "")}</span>
      ${c.sub ? `<p class="hint">보조 문구: ${esc(c.sub)}</p>` : ""}
      <p class="hint">${esc(c.why || "")}</p>
      <div class="tb-row">
        <button class="btn small" type="button" data-idea="${i}">적용</button>
        ${c.bg_prompt ? `<button class="btn ghost small" type="button" data-ideabg="${i}">✨ 이 배경 생성</button>` : ""}
      </div>
    </div>`).join("");
  const refs = (r.refs || []).map((v) => `
    <a class="tb-ref-yt" href="${esc(v.url)}" target="_blank" rel="noopener">
      <img src="${esc(v.thumb)}" alt="" loading="lazy" referrerpolicy="no-referrer">
      <b>${esc(v.title)}</b><span class="hint">${esc(v.channel || "")} ${v.views ? "· " + esc(v.views) : ""}</span>
      ${v.why ? `<span class="hint">${esc(v.why)}</span>` : ""}</a>`).join("");
  return `
    ${concepts ? `<div class="tb-ideas">${concepts}</div>` : ""}
    ${(r.patterns || []).length ? `<h3 class="tb-h3">인기 썸네일 공통점</h3><ul class="tb-list">${r.patterns.map((p) => `<li>${esc(p)}</li>`).join("")}</ul>` : ""}
    ${refs ? `<h3 class="tb-h3">유튜브 비슷한 인기 영상 (참고만 — 그대로 베끼지 않기)</h3><div class="tb-yts">${refs}</div>` : ""}
    ${r.trend ? `<details><summary class="tb-h3">구글 검색으로 찾은 요즘 썸네일 경향</summary><div class="excerpt">${esc(r.trend)}</div>
      ${(r.sources || []).length ? `<p class="hint">${r.sources.map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title || s.url)}</a>`).join(" · ")}</p>` : ""}</details>` : ""}
    ${r.created ? `<p class="hint">추천 받은 시각: ${esc(r.created.replace("T", " "))}</p>` : ""}`;
}
function ideaAction(e) {
  const a = e.target.closest("[data-idea]"), g = e.target.closest("[data-ideabg]");
  if (a) {
    const c = IDEAS.concepts[+a.dataset.idea];
    applyLayout(TB_LAYOUTS[c.layout] ? c.layout : "center_impact", { ...c, headline: (c.headline || "").replace(/\\n/g, "\n") });
    toast("적용했습니다 — 글자를 눌러 고칠 수 있어요");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  if (g) {
    $("#tbGenPrompt").value = IDEAS.concepts[+g.dataset.ideabg].bg_prompt;
    $("#tbGenPrompt").closest("details").open = true;
    genBg();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

/* ---------------- templitselec 참고 자료 ---------------- */
async function loadRefs() {
  try {
    const r = await api("/api/thumbs/refs");
    $("#tbRefsHint").textContent = r.found ? `${r.dir} 에서 썸네일 자료 ${r.sites.length}곳` : "templitselec 폴더를 찾지 못해 기본 목록을 보여 줍니다 (.env 의 TEMPLITSELEC_DIR)";
    $("#tbTips").innerHTML = r.tips.length ? `<h3 class="tb-h3">템플릿 구성에 적힌 썸네일 팁</h3><ul class="tb-list">${r.tips.map((t) =>
      `<li>${esc(t.tip)} <span class="hint">— ${esc(t.from)}${t.url ? ` <a href="${esc(t.url)}" target="_blank" rel="noopener">출처</a>` : ""}</span></li>`).join("")}</ul>` : "";
    $("#tbRefs").innerHTML = r.sites.map((s) => `
      <a class="tb-site" href="${esc(s.url)}" target="_blank" rel="noopener">
        <div class="img" style="${s.image ? `background-image:url('${esc(s.image)}')` : ""}">${s.image ? "" : "🖼"}</div>
        <b>${esc(s.name)}</b><span class="hint">${esc(s.desc)}</span>
        <span class="tag">${esc(s.free || "")}</span></a>`).join("");
  } catch { /* 없으면 비워 둠 */ }
}
