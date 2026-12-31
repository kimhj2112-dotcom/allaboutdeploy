/* ALLABOUTDEPLOY 화면 */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const KIND_ICON = { music: "♪", longform: "▶", short: "▮", blog: "✎", text: "¶" };
const STATUS = {
  queued: "대기 중", starting: "에이전트 시작", running: "올리는 중", ready: "게시 직전 멈춤", published: "게시됨",
  login_needed: "로그인 필요", failed: "실패", check: "확인 필요", compose: "메일 작성 화면 열림", manual: "직접 진행", skipped: "건너뜀",
  review: "확인 대기 — 썸네일을 보고 골라 주세요",
  payment_needed: "결제 승인 필요 — 멈춤",
};
const ACTIVE = ["queued", "starting", "running"];

let ITEMS = [], KINDS = {}, SITES = {}, PLATFORMS = [], ACCOUNTS = [];
// 서버 설정 — 윈도우는 ego 브라우저, 리눅스는 크롬 (/api/config)
let CONFIG = { browser: "ego", browser_name: "ego 브라우저", auto_thumb: false, default_targets: [] };
const BR = () => CONFIG.browser_name || "ego 브라우저";
let current = null;        // 고른 콘텐츠 (전체 정보)
let currentBrief = null;   // 지금 보고 있는 브리핑
let kindFilter = "all";
let briefTimer = null;
let progTimer = null;

async function api(url, opts) {
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    throw { title: "ALLABOUTDEPLOY 서버에 연결할 수 없습니다", steps: ["'ALLABOUTDEPLOY server' 창이 꺼져 있습니다. start.bat 을 다시 실행하세요."] };
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw { title: (data && data.error) || `오류 (${res.status})`, message: (data && data.error) || `오류 (${res.status})`, steps: [] };
  return data;
}
const postJSON = (url, body) => api(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => (t.hidden = true), 2600);
}
async function copy(text, label = "복사했습니다") {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    const ta = Object.assign(document.createElement("textarea"), { value: text });
    document.body.append(ta); ta.select(); document.execCommand("copy"); ta.remove();
  }
  toast(label);
}
const fmtSize = (n) => (n > 1e9 ? (n / 1e9).toFixed(1) + "GB" : n > 1e6 ? (n / 1e6).toFixed(1) + "MB" : Math.max(1, Math.round(n / 1e3)) + "KB");

/* ---------------- 탭 ---------------- */
$$(".tab").forEach((b) => b.addEventListener("click", () => {
  $$(".tab").forEach((x) => x.classList.toggle("active", x === b));
  $$(".pane").forEach((p) => (p.hidden = p.id !== "tab-" + b.dataset.tab));
  if (b.dataset.tab === "history") loadChannels().catch(() => {}).then(loadDeploys);
  if (b.dataset.tab === "places") renderPlaces();
  if (b.dataset.tab === "thumbs") openThumbs(current && current.id);
}));
function showTab(name) {
  $(`.tab[data-tab="${name}"]`).click();
}

/* ---------------- 상태 표시등 ---------------- */
async function loadConfig() {
  try {
    const c = await api("/api/config");
    CONFIG = { ...CONFIG, ...c };
    const L = [["제미나이", c.gemini, "GEMINI_API_KEY"], ["Claude", c.claude, "ANTHROPIC_API_KEY 없음 → 제미나이가 통합"],
      [c.browser === "chrome" ? "작업용 크롬" : "ego", c.ego, c.browser === "chrome" ? "작업용 크롬(9222)이 꺼져 있음 — 정보 수집 때 자동으로 켜집니다" : "작업용 ego 창(9222)이 꺼져 있음 → start.bat"], ["Paseo", c.paseo, "paseo CLI 없음"], ["드라이브", c.drive, c.drive_dir]];
    $("#lights").innerHTML = L.map(([n, on, tip]) => `<span class="light ${on ? "on" : "off"}" title="${esc(on ? "연결됨" : tip)}">${n}</span>`).join("");
  } catch { /* 서버 꺼짐 */ }
}

/* ---------------- 콘텐츠 목록 ---------------- */
async function loadItems(keepId) {
  const d = await api("/api/items");
  ITEMS = d.items; KINDS = d.kinds; SITES = d.sites;
  const errs = Object.entries(d.errors || {});
  $("#libErrors").hidden = !errs.length;
  $("#libErrors").textContent = errs.map(([k, v]) => `${k}: ${v}`).join(" · ");
  renderFilter();
  renderItems();
  if (keepId && ITEMS.some((i) => i.id === keepId)) selectItem(keepId, true);
}
function renderFilter() {
  const count = (k) => (k === "all" ? ITEMS.length : ITEMS.filter((i) => i.kind === k).length);
  $("#kindFilter").innerHTML = [["all", "전체"], ...Object.entries(KINDS)].map(([k, n]) =>
    `<button class="chip ${kindFilter === k ? "active" : ""}" data-k="${k}" type="button">${esc(n)}<span class="n">${count(k)}</span></button>`).join("");
}
$("#kindFilter").addEventListener("click", (e) => {
  const c = e.target.closest(".chip");
  if (!c) return;
  kindFilter = c.dataset.k;
  renderFilter(); renderItems();
});
$("#search").addEventListener("input", renderItems);
function renderItems() {
  const q = $("#search").value.trim().toLowerCase();
  const list = ITEMS.filter((i) => (kindFilter === "all" || i.kind === kindFilter) && (!q || i.title.toLowerCase().includes(q)));
  $("#items").innerHTML = list.map((i) => `
    <li class="item ${current && current.id === i.id ? "active" : ""}" data-id="${esc(i.id)}">
      <div class="thumb" style="${i.thumb ? `background-image:url('${esc(i.thumb)}')` : ""}">${i.thumb ? "" : KIND_ICON[i.kind] || "·"}</div>
      <div>
        <div class="item-title">${esc(i.title)}</div>
        <div class="item-meta">${esc(KINDS[i.kind])} · ${esc(i.source)}${i.date ? " · " + esc(i.date) : ""}</div>
        <div class="dots">${(i.deploys || []).map((d) => `<span class="dot ${esc(d.status)}" title="${esc(STATUS[d.status] || d.status)}">${esc(platName(d.platform))}</span>`).join("")}</div>
      </div>
    </li>`).join("") || `<li class="hint">콘텐츠가 없습니다.</li>`;
}
$("#items").addEventListener("click", (e) => {
  const li = e.target.closest(".item");
  if (li) selectItem(li.dataset.id);
});
const platName = (id) => (PLATFORMS.find((p) => p.id === id) || { name: id }).name;

/* ---------------- 상세 ---------------- */
async function selectItem(id, quiet) {
  clearInterval(briefTimer);
  clearTimeout(progTimer);
  try {
    current = await api("/api/item?id=" + encodeURIComponent(id));
  } catch (e) {
    return toast(e.message);
  }
  currentBrief = null;
  renderItems();
  renderDetail();
  loadProgress();
  if (!quiet) window.scrollTo({ top: 0, behavior: "smooth" });
  const { briefs } = await api("/api/research?item=" + encodeURIComponent(id));
  const last = briefs.find((b) => b.status === "done") || briefs[0];
  if (last) showBrief(last.id);
}

function preview(i) {
  const v = i.files.find((f) => f.role === "video");
  if (i.media && v) return `<video src="${esc(i.media)}" controls preload="metadata" poster="${esc(i.thumb)}"></video>`;
  const a = i.files.find((f) => f.role === "audio");
  if (i.media && a) return `${i.thumb ? `<img src="${esc(i.thumb)}" alt="">` : `<div class="thumb" style="width:100%;height:200px;font-size:64px">♪</div>`}<audio src="${esc(i.media)}" controls preload="none"></audio>`;
  if (i.thumb) return `<img src="${esc(i.thumb)}" alt="">`;
  return `<div class="thumb" style="width:100%;height:200px;font-size:64px">${KIND_ICON[i.kind]}</div>`;
}

function renderDetail() {
  const i = current;
  const fits = PLATFORMS.filter((p) => p.kinds.includes(i.kind));
  const others = PLATFORMS.filter((p) => !p.kinds.includes(i.kind));
  const ai = i.ai_generated || ["makemusic", "makeshort", "higsmake", "makelong"].includes(i.source);
  $("#detail").innerHTML = `
    <div class="card">
      <div class="hero">
        <div>${preview(i)}</div>
        <div>
          <p class="kicker">${esc(KINDS[i.kind])} · ${esc((SITES[i.source] || [i.source])[0])}${i.date ? " · " + esc(i.date) : ""}</p>
          <h1>${esc(i.title)}</h1>
          ${i.description ? `<div class="desc">${esc(i.description)}</div>` : ""}
          <div class="tags">${(i.hashtags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
          ${i.custom_thumb ? `<p class="hint">🎨 썸네일 제작 탭에서 만든 썸네일을 씁니다 — 올릴 때 이 이미지가 썸네일·커버로 들어갑니다.</p>` : ""}
          ${ai ? `<p class="hint">🤖 AI로 만든 콘텐츠 — 올릴 때 플랫폼의 AI 표시를 켭니다.</p>` : ""}
          ${i.kind === "music" && ai ? `<div class="warn-box">멜론 등재: AI로 만든 곡은 국내 음원 사이트로 유통이 거절될 수 있습니다. '배포처 · 사전 준비'의 멜론 안내를 먼저 보세요.</div>` : ""}
          <div class="row-actions">
            ${i.folder ? `<button class="btn ghost small" data-act="folder" type="button">📂 파일 폴더 열기</button>` : ""}
            ${i.site_url || i.site ? `<a class="btn ghost small" href="${esc(i.site_url || i.site)}" target="_blank" rel="noopener">만든 사이트 열기 ↗</a>` : ""}
            ${i.body ? `<button class="btn ghost small" data-act="copybody" type="button">본문 복사</button>` : ""}
            ${CONFIG.auto_thumb ? `<button class="btn nano small" data-act="nano" type="button" title="내용을 읽고 나노바나나3(제미나이 웹 · 무료)로 썸네일을 자동으로 만들어 붙입니다 (몇 분)">${NANO_ICON} 나노바나나3 자동 제작</button>` : ""}
            <button class="btn accent small" data-act="thumb" type="button">🎨 썸네일 ${i.custom_thumb ? "고치기" : "만들기"}</button>
            ${i.custom_thumb || CONFIG.auto_thumb ? `<button class="btn ghost small" data-act="autothumb" type="button" title="자동 썸네일의 문구 · 배경 이미지를 고치거나 AI로 다시 만들기">✏️ 썸네일 문구 · 이미지 수정</button>` : ""}
            ${i.source === "custom" ? `<button class="btn ghost small" data-act="delcustom" type="button">삭제</button>` : ""}
          </div>
        </div>
      </div>
      ${i.body ? `<details style="margin-top:14px"><summary class="kicker">본문 · 가사 보기</summary><div class="excerpt">${esc(i.body)}</div></details>` : ""}
      ${i.files.length ? `<details style="margin-top:8px"><summary class="kicker">파일 ${i.files.length}개</summary><ul class="files">${i.files.map((f) => `<li>${esc(f.role)} · ${esc(f.path)} (${fmtSize(f.size)})</li>`).join("")}</ul></details>` : ""}
    </div>

    <div class="card">
      <div class="card-head"><h2>① 정보 수집 → 배포 브리핑</h2><span class="hint">제미나이(웹·유튜브) + 메타 AI(스레드·인스타·페북) → Claude 가 플랫폼별 문구로 통합</span></div>
      <div class="research-opts">
        <label class="check"><input type="checkbox" id="useMeta" checked> ${CONFIG.browser === "chrome" ? "작업용 크롬" : "ego 브라우저"}으로 메타 AI 검색</label>
        <button class="btn ghost small" type="button" data-act="metaprompt">메타 AI 질문 복사 (직접 묻기)</button>
      </div>
      <details><summary class="hint">메타 AI 답을 직접 붙여넣기 (자동 검색이 안 될 때)</summary>
        <textarea id="manualMeta" rows="4" placeholder="meta.ai 에 물어본 답이나 스레드·인스타 글을 붙여넣으세요. 빈 줄로 게시물을 구분합니다."></textarea></details>
      <div class="row-actions"><button class="btn accent" type="button" data-act="research">🔎 체크한 배포처로 정보 수집 시작</button></div>
      <div id="briefBox"></div>
    </div>

    <div class="card">
      <div class="card-head"><h2>② 올릴 곳 체크하고 한 번에 올리기</h2><span class="hint">체크한 곳은 ①의 정보 수집에도 쓰입니다</span></div>
      <div class="plat-grid">${fits.map((p) => platCard(p, true)).join("")}</div>
      <details style="margin-top:14px"><summary class="hint">이 콘텐츠 종류에 맞지 않는 배포처 ${others.length}곳 보기</summary>
        <div class="plat-grid" style="margin-top:10px">${others.map((p) => platCard(p, false)).join("")}</div></details>
      <div class="bulk-bar">
        <button class="btn accent big" type="button" data-act="bulk">🚀 체크한 <span id="pickCount">0</span>곳에 한 번에 올리기</button>
        <label>마무리 <select id="bulkFinish"><option value="publish" selected>끝까지 게시</option><option value="stop">게시 직전에 멈춤</option></select></label>
        <label>유튜브 공개 범위 <select id="bulkPrivacy"><option value="public" selected>공개</option><option value="unlisted">일부 공개</option><option value="private">비공개</option></select></label>
        ${CONFIG.auto_thumb ? `<label class="check" title="templitselec 참고 자료로 템플릿을 고르고, 크롬의 제미나이 · 메타 AI 로 배경을 만들어 썸네일을 붙인 뒤 올립니다"><input type="checkbox" id="bulkThumb" ${current.custom_thumb ? "" : "checked"}> 🎨 썸네일 자동 제작 후 올리기${current.custom_thumb ? " (직접 만든 썸네일은 그대로 둠)" : ""}</label>
        <label class="check" title="썸네일이 만들어지면 멈추고, 확인 · 수정 · 다시 만들기를 고른 뒤 올립니다"><input type="checkbox" id="bulkThumbReview"> 👀 썸네일 확인 후 올리기 (켜면 썸네일을 보고 「이대로 올리기」를 눌러야 시작)</label>` : ""}
        <span class="hint">에이전트 업로드는 동시에 <b id="parallelN">2</b>개씩 진행되고, 나머지는 대기열에서 차례를 기다립니다.</span>
      </div>
      <div id="progressBox"></div>
    </div>`;
  updatePickCount();
}

function platCard(p, fit) {
  const acc = ACCOUNTS.filter((a) => a.platform === p.id);
  const up = (current.uploads || {})[p.id];
  const modeLabel = { agent: "에이전트 자동", compose: "작성 화면 열기", guide: "안내 · 직접" }[p.mode];
  return `
    <div class="plat ${fit ? "" : "off"}" data-p="${p.id}">
      <div class="plat-top">
        <label class="check plat-name"><input type="checkbox" class="pick" value="${p.id}" ${fit && p.mode === "agent" && (!CONFIG.default_targets.length || CONFIG.default_targets.includes(p.id)) ? "checked" : ""}> ${esc(p.name)}</label>
        <span class="badge ${p.mode}">${modeLabel}</span>
      </div>
      ${p.mode !== "guide" ? `<select class="acc">
        <option value="">${p.id === "email" ? "받는 사람: 직접 입력" : `기본 · ${BR()}에 로그인된 내 계정`}</option>
        ${acc.map((a) => `<option value="${a.id}">${esc(a.name)}</option>`).join("")}
      </select>` : ""}
      <div class="plat-status">${up ? `만든 작업실에서 올린 기록: ${esc(up.status || "")} ${up.url ? `<a href="${esc(up.url)}" target="_blank" rel="noopener">열기</a>` : ""}` : ""}</div>
      <div class="plat-live"></div>
      <details><summary>사전 준비</summary><ul>${p.prep.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>
      <div class="btns"><button class="btn ghost small" type="button" data-act="prepare">문구 보기 · 따로 올리기</button></div>
    </div>`;
}

$("#detail").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-act]");
  if (!b || !current) return;
  const act = b.dataset.act;
  if (act === "folder") return postJSON("/api/open-folder", { id: current.id }).then(() => toast("탐색기에서 폴더를 열었습니다")).catch((x) => toast(x.message));
  if (act === "copybody") return copy(current.body, "본문을 복사했습니다");
  if (act === "nano") return startNano(current, b);
  if (act === "thumb") return showTab("thumbs");
  if (act === "autothumb") return openAutoThumb(current.id);
  if (act === "delcustom") {
    if (!confirm("직접 추가한 이 콘텐츠를 목록에서 지울까요? (파일은 지우지 않습니다)")) return;
    await api("/api/items/custom/" + encodeURIComponent(current.id), { method: "DELETE" });
    current = null;
    $("#detail").innerHTML = `<div class="empty"><h1>삭제했습니다</h1></div>`;
    return loadItems();
  }
  if (act === "metaprompt") {
    const { prompt } = await api("/api/meta-prompt?item=" + encodeURIComponent(current.id));
    await copy(prompt, "질문을 복사했습니다 — meta.ai 에 붙여넣고 답을 아래 칸에 넣으세요");
    return window.open("https://www.meta.ai/", "_blank", "noopener");
  }
  if (act === "research") return startResearch(b);
  if (act === "bulk") return startBulk(b);
  if (act === "prepare") {
    const card = b.closest(".plat");
    return openPackage(card.dataset.p, card.querySelector(".acc")?.value || "");
  }
});

/* ---------------- 한 번에 올리기 + 진행 상황 ---------------- */
function updatePickCount() {
  const n = $$(".pick:checked", $("#detail")).length;
  const el = $("#pickCount");
  if (el) el.textContent = n;
}
$("#detail").addEventListener("change", (e) => {
  if (e.target.classList.contains("pick")) updatePickCount();
});

async function startBulk(btn) {
  const picks = $$(".pick:checked", $("#detail")).map((x) => {
    const card = x.closest(".plat");
    return { platform: x.value, account: card.querySelector(".acc")?.value || "" };
  });
  if (!picks.length) return toast("올릴 곳을 하나 이상 체크해 주세요");
  const finish = $("#bulkFinish").value;
  const names = picks.map((t) => platName(t.platform)).join(", ");
  const how = finish === "publish" ? "끝까지 게시합니다" : "게시 버튼 직전까지 입력하고 멈춥니다";
  const autoThumb = !!$("#bulkThumb")?.checked;
  const first = autoThumb ? "먼저 썸네일을 만들고(크롬 · 제미나이 · 메타 AI), " : "";
  if (!confirm(`'${current.title}'\n\n${names}\n\n${first}위 ${picks.length}곳에 올립니다 (${how}). 진행할까요?`)) return;
  // 메일은 팝업 차단을 피하려고 클릭하는 순간 빈 창을 먼저 연다
  const mailWin = picks.some((t) => t.platform === "email") ? window.open("about:blank", "_blank") : null;
  btn.disabled = true;
  try {
    const r = await postJSON("/api/deploy/batch", { item_id: current.id, targets: picks, finish, privacy: $("#bulkPrivacy").value, auto_thumb: autoThumb,
      thumb_review: !!$("#bulkThumbReview")?.checked });
    const mail = r.deploys.find((d) => d.status === "compose");
    if (mailWin) mail && mail.compose_url ? (mailWin.location = mail.compose_url) : mailWin.close();
    toast(`${r.deploys.length}곳 작업을 만들었습니다 — 아래에서 진행 상황을 보세요`);
    loadProgress();
    $("#progressBox").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    if (mailWin) mailWin.close();
    toast(e.message);
  } finally {
    btn.disabled = false;
  }
}

async function loadProgress() {
  clearTimeout(progTimer);
  if (!current) return;
  const itemId = current.id;
  let data;
  try {
    data = await api("/api/deploys?item=" + encodeURIComponent(itemId));
  } catch {
    progTimer = setTimeout(loadProgress, 6000);
    return;
  }
  if (!current || current.id !== itemId) return;
  if ($("#parallelN")) $("#parallelN").textContent = data.parallel;
  const jobs = data.deploys;  // 최신순
  // 플랫폼마다 가장 최근 작업 하나 (중복이라 건너뛴 기록은 진짜 작업이 있으면 뺀다)
  const latest = {};
  for (const j of jobs) {
    const cur = latest[j.platform];
    if (!cur || (cur.status === "skipped" && j.status !== "skipped")) latest[j.platform] = j;
  }
  renderProgress(Object.values(latest));
  window._agentMode = data.mode;
  refreshCardStatus(Object.values(latest));
  if (jobs.some((j) => ACTIVE.includes(j.status))) progTimer = setTimeout(loadProgress, 4000);
}

function refreshCardStatus(jobs) {
  $$(".plat", $("#detail")).forEach((card) => {
    const last = jobs.find((j) => j.platform === card.dataset.p);
    const el = card.querySelector(".plat-live");
    if (!el) return;
    el.innerHTML = last ? `<span class="dot ${esc(last.status)}">${ACTIVE.includes(last.status) ? "<span class='spin'>◐</span> " : ""}${esc(STATUS[last.status] || last.status)}</span>
      ${last.result_url ? `<a href="${esc(last.result_url)}" target="_blank" rel="noopener">결과 ↗</a>` : ""}` : "";
  });
}

function renderProgress(rows) {
  const box = $("#progressBox");
  if (!box) return;
  if (!rows.length) {
    box.innerHTML = "";
    return;
  }
  rows = rows.slice().sort((a, b) => (b.created + String(9 - (b.order || 0))).localeCompare(a.created + String(9 - (a.order || 0))));
  const done = rows.filter((r) => !ACTIVE.includes(r.status)).length;
  const ok = rows.filter((r) => ["ready", "published", "compose"].includes(r.status)).length;
  box.innerHTML = `
    <div class="prog-head">
      <b>진행 상황</b> <span class="hint">플랫폼마다 가장 최근 작업 · ${rows.length}곳 중 ${done}곳 끝남 · 성공 ${ok}${rows.length - done ? ` · <span class="spin">◐</span> ${rows.length - done}곳 진행/대기 중` : ""}</span>
    </div>
    <div class="prog-bar"><span style="width:${Math.round((done / rows.length) * 100)}%"></span></div>
    <ul class="prog-list">${rows.map((r) => `
      <li class="prog ${esc(r.status)}">
        <div class="prog-name">${r.platform === "thumbnail" && ["review", "published"].includes(r.status) && current.thumb ? `<span class="thumb-mini"><img src="${esc(current.thumb)}${current.thumb.includes("?") ? "&" : "?"}v=${esc(r.updated || "")}" alt="" data-pa="atedit" title="눌러서 확인 · 수정"></span>` : ""}<b>${esc(r.platform_name)}</b><span class="hint">${esc((r.created || "").replace("T", " ").slice(5, 16))} · ${esc(r.finish || "")} · ${esc(r.target || "")}</span></div>
        <div class="prog-state">${r.waiting_permission ? `<span class="perm">⏸ 허가 대기</span>` : `${ACTIVE.includes(r.status) ? "<span class='spin'>◐</span> " : ""}${esc(STATUS[r.status] || r.status)}`}${r.status === "queued" && r.queue_pos ? ` (${r.queue_pos}번째)` : ""}</div>
        <div class="prog-log">${esc((r.log || []).slice(-1)[0] || "")}${(r.log || []).length > 1 ? `<details><summary>기록 ${r.log.length}줄</summary>${r.log.map(esc).join("<br>")}</details>` : ""}</div>
        <div class="prog-act">
          ${r.result_url ? `<a class="btn ghost small" href="${esc(r.result_url)}" target="_blank" rel="noopener">결과 ↗</a>` : ""}
          ${r.status === "queued" ? `<button class="btn ghost small" type="button" data-pa="cancel" data-id="${esc(r.id)}">취소</button>` : ""}
          ${r.platform === "thumbnail" && !ACTIVE.includes(r.status) ? `
            ${r.review && !r.approved && ["review", "failed", "check", "login_needed"].includes(r.status) ? `<button class="btn accent small" type="button" data-pa="approve" data-id="${esc(r.id)}">✅ ${r.status === "review" ? "이대로 올리기" : "원래 썸네일로 올리기"}</button>` : ""}
            <button class="btn ghost small" type="button" data-pa="atedit" title="문구 · 배경 이미지 수정">✏️ 수정</button>
            <button class="btn ghost small" type="button" data-pa="atredo" title="크롬 · 제미나이 · 메타 AI 로 다시 만들기">🔄 다시 제작</button>` : ""}
          ${["ready", "check", "login_needed"].includes(r.status) && r.platform !== "thumbnail" ? `<button class="btn ghost small" type="button" data-pa="published" data-id="${esc(r.id)}">게시했어요 ✓</button>` : ""}
          ${["failed", "check", "login_needed"].includes(r.status) && r.mode === "agent" && r.platform !== "thumbnail" ? `<button class="btn ghost small" type="button" data-pa="retry" data-p="${esc(r.platform)}">다시 올리기</button>` : ""}
          ${r.status === "compose" && r.compose_url ? `<a class="btn ghost small" href="${esc(r.compose_url)}" target="_blank" rel="noopener">Gmail 다시 열기</a>` : ""}
          ${r.status === "manual" ? `<button class="btn ghost small" type="button" data-pa="guide" data-p="${esc(r.platform)}">사전 준비 · 순서 보기</button>` : ""}
        </div>
      </li>`).join("")}</ul>
    ${rows.some((r) => r.waiting_permission) ? `<div class="warn-box perm-box">⏸ <b>Paseo 앱에서 허가를 기다리는 에이전트가 있습니다.</b> Paseo 앱을 열어 명령 내용을 확인하고 허용해 주세요. 허가 없이 진행하려면 <code>.env</code> 에 <code>ALLABOUT_MODE=auto</code> 를 넣고 서버를 다시 켜세요.</div>` : ""}
    ${rows.some((r) => r.status === "login_needed") ? `<div class="warn-box">로그인이 필요한 곳이 있습니다. ${BR()}에서 그 사이트에 로그인한 뒤 「다시 올리기」를 누르세요.</div>` : ""}
    ${rows.some((r) => r.status === "ready") ? `<p class="hint">「게시 직전 멈춤」인 곳은 ${BR()} 창(탭)에 입력된 화면이 남아 있습니다. 확인하고 직접 게시한 뒤 「게시했어요」를 눌러 기록하세요.</p>` : ""}`;
}

document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-pa]");
  if (!b || !current) return;
  const act = b.dataset.pa;
  try {
    if (act === "cancel") await postJSON(`/api/deploys/${b.dataset.id}/cancel`);
    if (act === "published") {
      const url = prompt("게시물 주소가 있으면 붙여넣으세요 (없으면 비워 두세요)", "") ;
      if (url === null) return;
      await postJSON(`/api/deploys/${b.dataset.id}/mark`, { status: "published", url });
    }
    if (act === "retry") {
      const card = $(`.plat[data-p="${b.dataset.p}"]`, $("#detail"));
      const r = await postJSON("/api/deploy/batch", {
        item_id: current.id, targets: [{ platform: b.dataset.p, account: card?.querySelector(".acc")?.value || "" }],
        finish: $("#bulkFinish").value, privacy: $("#bulkPrivacy").value,
      });
      toast("다시 대기열에 넣었습니다");
      return loadProgress();
    }
    if (act === "guide") return openPackage(b.dataset.p, "");
    if (act === "approve") { await postJSON(`/api/deploys/${b.dataset.id}/approve`); toast("썸네일 확인 — 배포를 시작합니다"); }
    if (act === "atedit") return openAutoThumb(current.id);
    if (act === "atredo") return openAutoThumb(current.id, true);
    loadProgress();
  } catch (x) {
    toast(x.message);
  }
});

/* ---------------- 정보 수집 ---------------- */
async function startResearch(btn) {
  const plats = $$(".pick:checked", $("#detail")).map((x) => x.value);
  btn.disabled = true;
  try {
    const b = await postJSON("/api/research", {
      item_id: current.id, platforms: plats, use_meta: $("#useMeta").checked, manual_meta: $("#manualMeta").value,
    });
    showBrief(b.id);
  } catch (e) {
    toast(e.message);
  } finally {
    btn.disabled = false;
  }
}

async function showBrief(id) {
  clearInterval(briefTimer);
  const tick = async () => {
    let b;
    try {
      b = await api("/api/research/" + id);
    } catch {
      return;
    }
    if (!current || b.item_id !== current.id) return clearInterval(briefTimer);
    currentBrief = b;
    renderBrief(b);
    if (b.status !== "running") clearInterval(briefTimer);
  };
  await tick();
  if (currentBrief && currentBrief.status === "running") briefTimer = setInterval(tick, 2500);
}

function renderBrief(b) {
  const box = $("#briefBox");
  if (!box) return;
  const steps = Object.values(b.steps).map((s) => `
    <div class="step ${s.status}"><b>${esc(s.label)}</b>
      <span class="s">${{ waiting: "대기", running: "진행 중…", done: "완료", error: "실패", skipped: "건너뜀" }[s.status] || s.status}${s.secs != null ? ` · ${s.secs}초` : ""}</span>
      ${s.error ? `<div class="e">${esc(s.error)}</div>` : ""}</div>`).join("");
  const r = b.result;
  let html = `<p class="hint">브리핑 ${esc(b.created.replace("T", " "))} · ${b.status === "running" ? "<span class='spin'>◐</span> 수집 중 (1~3분)" : b.status === "done" ? "완료" : "실패"}</p><div class="steps">${steps}</div>`;
  if (r) {
    const plats = (r.platforms || []).slice().sort((a, c) => (a.priority || 9) - (c.priority || 9));
    html += `
      <div class="card-head"><div class="brief-head">${esc(r.headline || "")}</div></div>
      <p>${esc(r.summary || "")}</p>
      <p class="hint">통합: ${esc(r.engine || "")} — 아래 문구는 '준비 · 올리기'에 자동으로 들어갑니다.</p>
      <div class="brief-grid">${plats.map((p) => `
        <div class="bp"><h3><span>${esc(p.name || platName(p.platform))}</span><span class="badge">우선 ${esc(p.priority ?? "-")}</span></h3>
          <div class="t">${esc(p.title || "")}</div>
          <div class="d">${esc(p.description || "")}</div>
          <div class="tags">${(p.hashtags || []).map((t) => `<span class="tag">${esc(t)}</span>`).join("")}</div>
          ${p.best_time ? `<p class="hint">🕒 ${esc(p.best_time)}</p>` : ""}
          ${(p.format_tips || []).length ? `<ul>${p.format_tips.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
          ${(p.warnings || []).length ? `<ul class="w">${p.warnings.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
        </div>`).join("")}</div>
      <div class="cols-2">
        <div><b>스레드 · 인스타 · 페북 반응</b><ul>${(r.social_pulse || []).map((x) => `<li>${esc(x)}</li>`).join("") || "<li>자료 없음</li>"}</ul></div>
        <div><b>비슷한 유튜브에서 잘 된 점</b><ul>${(r.youtube_patterns || []).map((x) => `<li>${esc(x)}</li>`).join("") || "<li>자료 없음</li>"}</ul></div>
      </div>
      ${(r.checklist || []).length ? `<p><b>올리기 전 확인</b></p><ul>${r.checklist.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${(r.sources || []).length ? `<details><summary class="hint">출처 ${r.sources.length}개</summary><ul class="src-list">${r.sources.map((s) => `<li>${esc(s.title || "")} ${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.url)}</a>` : ""}</li>`).join("")}</ul></details>` : ""}
      <details><summary class="hint">수집 원자료</summary>
        <p class="kicker">제미나이 웹검색</p><div class="raw-box">${esc(b.raw?.web?.text || "없음")}</div>
        <p class="kicker">유튜브</p><div class="raw-box">${esc(JSON.stringify(b.raw?.youtube || [], null, 1))}</div>
        <p class="kicker">메타 AI</p><div class="raw-box">${esc(JSON.stringify(b.raw?.meta || [], null, 1))}</div>
      </details>`;
  }
  box.innerHTML = html;
}

/* ---------------- 준비 · 올리기 ---------------- */
async function openPackage(platId, accId) {
  const p = PLATFORMS.find((x) => x.id === platId);
  const dlg = $("#pkgDialog");
  $("#pkgKicker").textContent = `${p.name} · 올리기 준비`;
  $("#pkgBody").innerHTML = `<p class="hint"><span class="spin">◐</span> 문구를 만드는 중…</p>`;
  if (!dlg.open) dlg.showModal();
  let k;
  try {
    k = await api(`/api/package?item=${encodeURIComponent(current.id)}&platform=${platId}&account=${encodeURIComponent(accId)}`);
  } catch (e) {
    $("#pkgBody").innerHTML = `<p class="error">${esc(e.message)}</p>`;
    return;
  }
  const field = (label, val, rows = 3) => val ? `
    <div class="field"><div class="field-head">${label}<button class="copy" type="button" data-copy>복사</button></div>
      ${rows === 1 ? `<input value="${esc(val)}" readonly>` : `<textarea rows="${rows}" readonly>${esc(val)}</textarea>`}</div>` : "";
  const isBlog = ["naver_blog", "blogger", "tistory"].includes(platId);
  let html = `
    ${k.already ? `<div class="warn-box">이미 이 플랫폼에 올린 기록이 있습니다: ${esc(k.already.status || "")} ${k.already.url ? `<a href="${esc(k.already.url)}" target="_blank" rel="noopener">열기</a>` : ""}</div>` : ""}
    <p class="hint">${k.from_brief ? "✓ 배포 브리핑의 문구를 썼습니다." : "브리핑이 없어 원래 제목·설명을 썼습니다. ①정보 수집을 하면 플랫폼에 맞춘 문구로 바뀝니다."}
      ${k.best_time ? ` · 🕒 ${esc(k.best_time)}` : ""}</p>
    ${k.warnings.length ? `<div class="warn-box">${k.warnings.map(esc).join("<br>")}</div>` : ""}
    ${field("제목", k.title, 1)}
    ${field(isBlog ? "본문 (마크다운)" : platId === "threads" ? "글 (--- 로 나눈 이어지는 글)" : "설명 · 캡션", isBlog ? k.body || k.description : platId === "email" ? k.mail_body : k.description, isBlog ? 10 : 6)}
    ${k.hashtags.length ? field("해시태그", k.hashtags.join(" "), 1) : ""}
    ${k.files.length ? `<div class="field"><div class="field-head">파일</div><ul class="files">${k.files.map((f) => `<li>${esc(f.role)} · ${esc(f.path)}</li>`).join("")}</ul></div>` : ""}
    <p class="hint">올릴 곳: <b>${esc(k.target)}</b></p>`;

  if (p.links) html += `<div class="links">${p.links.map(([n, u]) => `<a class="btn ghost small" href="${esc(u)}" target="_blank" rel="noopener">${esc(n)} ↗</a>`).join("")}</div>`;
  html += `<details ${p.mode === "guide" ? "open" : ""}><summary class="kicker">사전 준비 · 순서</summary><ol class="prep-list">${p.prep.map((x) => `<li>${esc(x)}</li>`).join("")}</ol></details>`;

  html += `<div class="deploy-box">`;
  if (k.folder) html += `<button class="btn ghost" type="button" data-pk="folder">📂 파일 폴더 열기</button>`;
  if (p.mode === "compose") {
    html += `<a class="btn accent" href="${esc(k.compose_url)}" target="_blank" rel="noopener">✉ Gmail 작성 화면 열기</a>
      <span class="hint">본문이 길면 잘릴 수 있어요 — 위 '복사'로 붙여넣으세요.</span>`;
  } else {
    html += `<a class="btn ghost" href="${esc(k.target.startsWith("http") ? k.target : p.url)}" target="_blank" rel="noopener">업로드 화면 열기 ↗</a>`;
  }
  if (p.mode === "agent") {
    html += `
      <select id="pkFinish"><option value="publish" selected>끝까지 게시</option><option value="stop">게시 직전에 멈춤</option></select>
      ${["youtube"].includes(platId) ? `<select id="pkPrivacy"><option value="public" selected>공개</option><option value="unlisted">일부 공개</option><option value="private">비공개</option></select>` : ""}
      <button class="btn accent" type="button" data-pk="agent">🚀 에이전트로 올리기</button>`;
  }
  html += `<span style="flex:1"></span>
      <input id="pkUrl" placeholder="게시물 주소 (선택)" style="width:220px">
      <button class="btn ghost" type="button" data-pk="mark">직접 올렸어요 ✓</button>
    </div><p id="pkMsg" class="hint"></p>`;
  $("#pkgBody").innerHTML = html;
  $("#pkgBody").dataset.plat = platId;
  $("#pkgBody").dataset.acc = accId;
  $("#pkgBody").dataset.target = k.target;
}

$("#pkgBody").addEventListener("click", async (e) => {
  const cp = e.target.closest("[data-copy]");
  if (cp) return copy(cp.closest(".field").querySelector("input,textarea").value);
  const b = e.target.closest("[data-pk]");
  if (!b) return;
  const { plat, acc, target } = $("#pkgBody").dataset;
  const msg = $("#pkMsg");
  if (b.dataset.pk === "folder") return postJSON("/api/open-folder", { id: current.id }).then(() => toast("탐색기에서 폴더를 열었습니다 — 업로드 창에 끌어다 놓으세요")).catch((x) => toast(x.message));
  if (b.dataset.pk === "agent") {
    const finish = $("#pkFinish").value;
    const name = platName(plat);
    if (finish === "publish" && !confirm(`${name}에 '${current.title}'을(를) 끝까지 게시합니다. 진행할까요?`)) return;
    b.disabled = true;
    msg.textContent = "에이전트를 시작하는 중…";
    try {
      const job = await postJSON("/api/deploy", { item_id: current.id, platform: plat, account: acc, finish, privacy: $("#pkPrivacy")?.value });
      msg.innerHTML = `✓ 대기열에 넣었습니다. 진행 상황은 ② 아래 <b>진행 상황</b>과 <b>배포 기록</b> 탭에서 볼 수 있습니다.`;
      loadProgress();
    } catch (x) {
      msg.innerHTML = `<span class="error">${esc(x.message)}</span>`;
    } finally {
      b.disabled = false;
    }
  }
  if (b.dataset.pk === "mark") {
    await postJSON("/api/deploys/new/mark", { item_id: current.id, platform: plat, url: $("#pkUrl").value, target });
    msg.textContent = "✓ 배포 기록에 남겼습니다.";
    loadItems(current.id);
  }
});

/* ---------------- 직접 추가 ---------------- */
$("#addCustom").addEventListener("click", () => $("#customDialog").showModal());
$("#customForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = new FormData(e.target);
  const body = Object.fromEntries(f.entries());
  body.ai_generated = f.get("ai_generated") === "on";
  try {
    const item = await postJSON("/api/items/custom", body);
    $("#customDialog").close();
    e.target.reset();
    await loadItems();
    selectItem(item.id);
  } catch (x) {
    $("#customMsg").hidden = false;
    $("#customMsg").textContent = x.message;
  }
});

/* ---------------- 배포처 · 계정 ---------------- */
async function loadPlatforms() {
  const d = await api("/api/platforms");
  PLATFORMS = d.platforms; ACCOUNTS = d.accounts;
  $("#accPlatform").innerHTML = PLATFORMS.filter((p) => p.mode !== "guide").map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
  updateAccHint();
}
function updateAccHint() {
  const p = PLATFORMS.find((x) => x.id === $("#accPlatform").value);
  $("#accHint").textContent = p ? (p.account_hint || `${p.name} 주소 (${p.hosts.join(", ")})`) : "";
}
$("#accPlatform").addEventListener("change", updateAccHint);
$("#accForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const d = await postJSON("/api/accounts", { platform: $("#accPlatform").value, name: $("#accName").value, url: $("#accUrl").value });
    ACCOUNTS = d.accounts;
    $("#accMsg").hidden = true;
    $("#accName").value = $("#accUrl").value = "";
    renderPlaces();
    toast("계정을 추가했습니다");
  } catch (x) {
    $("#accMsg").hidden = false;
    $("#accMsg").textContent = x.message;
  }
});
function renderPlaces() {
  const groups = {};
  PLATFORMS.forEach((p) => (groups[p.group] = groups[p.group] || []).push(p));
  $("#placeList").innerHTML = PLATFORMS.map((p) => {
    const acc = ACCOUNTS.filter((a) => a.platform === p.id);
    return `<div class="place">
      <h3>${esc(p.name)} <span class="badge ${p.mode}">${{ agent: "에이전트 자동", compose: "작성 화면 열기", guide: "안내 · 직접" }[p.mode]}</span></h3>
      <p class="kinds">${esc(p.group)} · 올릴 수 있는 것: ${p.kinds.map((k) => esc(KINDS[k] || k)).join(", ")} · <a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.url)}</a></p>
      ${p.links ? `<div class="links">${p.links.map(([n, u]) => `<a class="btn ghost small" href="${esc(u)}" target="_blank" rel="noopener">${esc(n)} ↗</a>`).join("")}</div>` : ""}
      <ol class="prep-list">${p.prep.map((x) => `<li>${esc(x)}</li>`).join("")}</ol>
      ${p.mode !== "guide" ? `<ul class="acc-list"><li><span>기본 · ${BR()}에 로그인된 내 계정</span></li>${acc.map((a) => `<li><span><b>${esc(a.name)}</b><br>${esc(a.url)}</span><button type="button" data-del="${a.id}">삭제</button></li>`).join("")}</ul>` : ""}
    </div>`;
  }).join("");
}
$("#placeList").addEventListener("click", async (e) => {
  const d = e.target.closest("[data-del]");
  if (!d || !confirm("이 계정 주소를 지울까요?")) return;
  ACCOUNTS = (await api("/api/accounts/" + d.dataset.del, { method: "DELETE" })).accounts;
  renderPlaces();
});

/* ---------------- 배포 기록 ---------------- */
let deployTimer = null;
async function loadDeploys() {
  clearTimeout(deployTimer);
  const { deploys } = await api("/api/deploys");
  $("#deployRows").innerHTML = deploys.map((d) => `
    <tr><td>${esc(d.created.replace("T", " ").slice(5, 16))}</td><td>${esc(d.title)}</td><td>${esc(d.platform_name)}<br><span class="log">${esc(d.target || "")}</span></td>
      <td>${esc(d.finish || "")}</td>
      <td><span class="dot ${esc(d.status)}">${ACTIVE.includes(d.status) ? "<span class='spin'>◐</span> " : ""}${esc(STATUS[d.status] || d.status)}</span></td>
      <td>${d.result_url ? `<a href="${esc(d.result_url)}" target="_blank" rel="noopener">열기 ↗</a>` : channelUrl(d.platform) && ["published", "ready"].includes(d.status) ? `<a href="${esc(channelUrl(d.platform))}" target="_blank" rel="noopener">내 채널에서 보기 ↗</a>` : ""}<div class="log">${(d.log || []).slice(-3).map(esc).join("<br>")}</div></td></tr>`).join("")
    || `<tr><td colspan="6" class="hint">아직 배포 기록이 없습니다.</td></tr>`;
  if (!$("#tab-history").hidden && deploys.some((d) => ACTIVE.includes(d.status))) deployTimer = setTimeout(loadDeploys, 5000);
}
/* ---------------- 내 채널 바로가기 (구글 드라이브 allaboutdeploy/channels.json) ---------------- */
let CHANNELS = [];
async function loadChannels() {
  CHANNELS = (await api("/api/channels")).channels;
  const set = CHANNELS.filter((c) => c.url);
  $("#channelLinks").innerHTML = set.length
    ? set.map((c) => `<a class="btn ghost small" href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.name)} ↗</a>`).join("")
    : `<span class="hint">아직 없음 — 「주소 고치기」로 넣으세요</span>`;
}
const channelUrl = (plat) => (CHANNELS.find((c) => c.platform === plat) || {}).url || "";
$("#channelEdit").addEventListener("click", () => {
  const f = $("#channelForm");
  if (!f.hidden) return (f.hidden = true);
  f.innerHTML = CHANNELS.map((c) => `<label for="ch-${esc(c.platform)}">${esc(c.name)}</label>
      <input id="ch-${esc(c.platform)}" name="${esc(c.platform)}" value="${esc(c.url)}" placeholder="https://… (내 채널 · 블로그 첫 화면)">`).join("")
    + `<div class="channel-actions"><button class="btn accent small" type="submit">저장</button><button class="btn ghost small" type="button" data-close>닫기</button></div>`;
  f.hidden = false;
});
$("#channelForm").addEventListener("click", (e) => { if (e.target.closest("[data-close]")) $("#channelForm").hidden = true; });
$("#channelForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    await postJSON("/api/channels", Object.fromEntries(new FormData(e.target)));
    $("#channelForm").hidden = true;
    await loadChannels();
    loadDeploys();
    toast("채널 주소를 저장했습니다 (구글 드라이브 allaboutdeploy/channels.json)");
  } catch (err) { toast(err.message); }
});

/* ---------------- 시작 ---------------- */
(async () => {
  await loadConfig();
  setInterval(loadConfig, 30000);
  try {
    await loadPlatforms();
    await loadItems();
  } catch (e) {
    $("#detail").innerHTML = `<div class="empty"><h1>${esc(e.title || "불러오지 못했습니다")}</h1><p>${(e.steps || []).map(esc).join("<br>")}</p></div>`;
  }
})();

/* ---------------- 자동 썸네일: 확인 · 문구/이미지 수정 · AI로 다시 만들기 ---------------- */
const AT_LAYOUTS = { big_left: "큰 글자 왼쪽", center_impact: "가운데 한 방", number: "큰 숫자 강조", news_bar: "아래 자막바", minimal: "깔끔한 블로그형", vertical_cover: "세로 위아래 글자" };
const AT_SLOT = { thumb: "대표 썸네일 (가로)", feed: "인스타 · 스레드 4:5", cover: "숏폼 · 릴스 커버 9:16" };
const AT = { itemId: "", data: null, upload: "" };

/* 🍌 나노바나나3 원클릭 — 내용을 읽고 배경 · 문구 · 크기까지 자동 (상세 화면 · 썸네일 제작 탭이 같이 씀) */
const NANO_ICON = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3.5c.3 7.6 5 12.6 14.5 12.9.9 0 1.3 1.1.6 1.7C13.500 23.200 2.600 19 3 4.200c0-1 1.900-1.500 2-.7z" fill="#ffd21f" stroke="#12172b" stroke-width="1.500" stroke-linejoin="round"/><path d="M17 2l1.100 2.900L21 6l-2.900 1.100L17 10l-1.100-2.900L13 6l2.900-1.100z" fill="#ff5b2e"/></svg>`;
async function startNano(item, btn, slots) {
  if (!item) return toast("콘텐츠를 먼저 골라 주세요");
  if (item.custom_thumb && !confirm("지금 붙어 있는 썸네일을 나노바나나3로 새로 만든 것으로 바꿀까요?\n(이전 썸네일은 「저장한 썸네일」에 남습니다)")) return;
  btn.disabled = true;
  try {
    await postJSON("/api/autothumb/redo", { item_id: item.id, engine: "nano3", slots });
    toast("🍌 나노바나나3로 썸네일을 만듭니다 — 상세 화면의 진행 상황에 표시됩니다 (몇 분)");
    if (current && current.id === item.id) loadProgress();
  } catch (x) {
    toast(x.message);
  } finally {
    btn.disabled = false;
  }
}

async function openAutoThumb(itemId, focusRedo) {
  AT.itemId = itemId; AT.upload = "";
  const dlg = $("#atDialog");
  $("#atBody").innerHTML = `<p class="hint"><span class="spin">◐</span> 불러오는 중…</p>`;
  if (!dlg.open) dlg.showModal();
  try {
    AT.data = await api("/api/autothumb?item=" + encodeURIComponent(itemId));
  } catch (e) {
    $("#atBody").innerHTML = `<p class="warn-box">${esc(e.message)}</p>`;
    return;
  }
  renderAutoThumb();
  if (focusRedo) $("#atNote")?.focus();
}

function atImages(images, preview) {
  const rows = Object.entries(images || {});
  if (!rows.length) return `<p class="hint">아직 붙은 썸네일이 없습니다. 아래에서 문구를 적고 「저장하고 적용」을 누르거나 AI로 만들어 보세요.</p>`;
  return `<div class="at-imgs ${preview ? "preview" : ""}">${rows.map(([slot, v]) => {
    const src = typeof v === "string" ? v : `${v.url}?v=${v.id}`;
    return `<figure><img src="${esc(src)}" alt=""><figcaption>${esc(AT_SLOT[slot] || slot)}${preview ? " · 미리보기" : v.auto === false ? " · 직접 만든 것" : ""}</figcaption></figure>`;
  }).join("")}</div>`;
}

function renderAutoThumb() {
  const d = AT.data, g = d.design || {};
  const job = d.job;
  const reviewing = job && job.review && !job.approved && ["review", "failed", "check", "login_needed"].includes(job.status);
  const busy = job && ACTIVE.includes(job.status);
  $("#atBody").innerHTML = `
    ${busy ? `<p class="warn-box"><span class="spin">◐</span> AI가 썸네일을 만드는 중입니다 (${esc(STATUS[job.status] || job.status)}) — ${esc((job.log || []).slice(-1)[0] || "")}</p>` : ""}
    <div id="atShown">${atImages(d.images)}</div>
    ${reviewing ? `<div class="at-actions"><button class="btn accent" type="button" data-at="approve">✅ ${job.status === "review" ? "이대로 올리기" : "원래 썸네일로 올리기"}</button>
      <span class="hint">배포 작업들이 이 썸네일 확인을 기다리고 있습니다.</span></div>` : ""}
    <h3 style="margin-top:16px">✏️ 문구 · 이미지 수정 <span class="hint">— 바로 다시 그립니다 (AI 없이, 몇 초)</span></h3>
    <form id="atForm" class="at-form">
      <label class="full">큰 글자 <span class="hint">줄을 바꾸려면 엔터 · 12자 안팎 2줄 이하가 잘 보입니다</span>
        <textarea name="headline" rows="2" maxlength="60">${esc(g.headline || cleanTitle(current?.title || ""))}</textarea></label>
      <label>작은 글 <span class="hint">「큰 숫자」 구성에서는 숫자</span><input name="sub" maxlength="40" value="${esc(g.sub || "")}"></label>
      <label>강조 단어 <span class="hint">쉼표로 여러 개</span><input name="accent" maxlength="40" value="${esc(g.accent || "")}"></label>
      <label>구성 <select name="layout">${(d.layouts || Object.keys(AT_LAYOUTS)).map((l) => `<option value="${l}" ${l === (g.layout || "big_left") ? "selected" : ""}>${esc(AT_LAYOUTS[l] || l)}</option>`).join("")}</select></label>
      <label>강조색 <input type="color" name="color" value="${esc(g.color || "#ffdd00")}"></label>
      <div class="full at-bg"><b>배경</b>
        <label class="check"><input type="radio" name="bg" value="current" ${g.bg_file ? "checked" : "disabled"}> 지금 배경 유지</label>
        <label class="check"><input type="radio" name="bg" value="original" ${d.has_original ? "" : "disabled"} ${!g.bg_file && d.has_original ? "checked" : ""}> 콘텐츠 원래 이미지</label>
        <label class="check"><input type="radio" name="bg" value="upload" ${!g.bg_file && !d.has_original ? "checked" : ""}> 🖼️ 내 사진</label>
        <span class="at-drop" id="atDrop">사진을 끌어다 놓거나 Ctrl+V · <input type="file" id="atFile" accept="image/*"></span>
      </div>
      <div class="full hint">만들 크기: ${(d.sizes || []).map((x) => esc(x)).join(" · ")}</div>
    </form>
    <div class="at-actions">
      <button class="btn ghost" type="button" data-at="preview">👀 미리보기</button>
      <button class="btn accent" type="button" data-at="save">💾 저장하고 적용</button>
      <button class="btn ghost" type="button" data-at="editor">🎨 편집기에서 직접 만들기</button>
    </div>
    <div id="atPreview"></div>
    <div class="at-redo">
      <h3>🔄 AI로 다시 제작 <span class="hint">— 크롬의 제미나이 · 메타 AI 로 배경부터 새로 (몇 분)</span></h3>
      ${d.auto_ok ? `<textarea id="atNote" maxlength="500" placeholder="원하는 방향을 적으면 그대로 따릅니다 (예: 더 밝게, 사람 얼굴 넣기, 문구는 그대로 배경만 바꾸기, 빨간 계열)"></textarea>
        <div class="at-actions"><button class="btn ghost" type="button" data-at="redo" ${busy ? "disabled" : ""}>🔄 AI로 다시 제작</button></div>`
        : `<p class="hint">AI 제작은 크롬을 쓰는 PC(리눅스)에서만 됩니다.</p>`}
    </div>`;
}

function atPayload() {
  const f = $("#atForm");
  const bg = f.querySelector("input[name=bg]:checked")?.value || "current";
  if (bg === "upload" && !AT.upload) throw new Error("배경으로 쓸 사진을 올려 주세요");
  return { item_id: AT.itemId, headline: f.headline.value, sub: f.sub.value, accent: f.accent.value, layout: f.layout.value,
    color: f.color.value, bg: bg === "upload" ? AT.upload : bg };
}

function atSetUpload(file) {
  if (!file || !file.type.startsWith("image/")) return;
  const r = new FileReader();
  r.onload = () => {
    AT.upload = r.result;
    const radio = $("#atForm input[name=bg][value=upload]");
    if (radio) radio.checked = true;
    $("#atDrop").classList.add("has");
    $("#atDrop").firstChild.textContent = `✓ ${file.name || "붙여넣은 사진"} · `;
  };
  r.readAsDataURL(file);
}

$("#atDialog").addEventListener("change", (e) => { if (e.target.id === "atFile") atSetUpload(e.target.files[0]); });
$("#atDialog").addEventListener("dragover", (e) => e.preventDefault());
$("#atDialog").addEventListener("drop", (e) => { e.preventDefault(); atSetUpload(e.dataTransfer.files[0]); });
$("#atDialog").addEventListener("paste", (e) => {
  const it = [...(e.clipboardData?.items || [])].find((x) => x.type.startsWith("image/"));
  if (it) { e.preventDefault(); atSetUpload(it.getAsFile()); }
});

$("#atDialog").addEventListener("click", async (e) => {
  const b = e.target.closest("[data-at]");
  if (!b) return;
  const act = b.dataset.at;
  const label = b.textContent;
  b.disabled = true;
  try {
    if (act === "approve") {
      await postJSON(`/api/deploys/${AT.data.job.id}/approve`);
      toast("썸네일 확인 — 배포를 시작합니다");
      $("#atDialog").close();
      return loadProgress();
    }
    if (act === "editor") { $("#atDialog").close(); return showTab("thumbs"); }
    if (act === "preview") {
      b.textContent = "그리는 중…";
      const r = await postJSON("/api/autothumb/preview", atPayload());
      $("#atPreview").innerHTML = `<p class="kicker" style="margin-top:12px">미리보기 (아직 적용 안 됨)</p>${atImages(r.images, true)}`;
    }
    if (act === "save") {
      b.textContent = "저장하는 중…";
      await postJSON("/api/autothumb/save", atPayload());
      toast("수정한 썸네일을 적용했습니다");
      AT.upload = "";
      AT.data = await api("/api/autothumb?item=" + encodeURIComponent(AT.itemId));
      renderAutoThumb();
      loadItems(current && current.id).catch(() => {});
      loadProgress();
    }
    if (act === "redo") {
      b.textContent = "요청하는 중…";
      const r = await postJSON("/api/autothumb/redo", { item_id: AT.itemId, note: $("#atNote").value });
      toast(r.reused ? "AI가 썸네일을 다시 만듭니다 — 배포는 계속 기다립니다" : "AI가 썸네일을 다시 만듭니다 — 진행 상황에 표시됩니다");
      $("#atDialog").close();
      loadProgress();
    }
  } catch (x) {
    toast(x.message);
  } finally {
    b.disabled = false;
    b.textContent = label;
  }
});
