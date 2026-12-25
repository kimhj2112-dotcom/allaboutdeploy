/* 홈페이지 게시 — 내 GitHub 저장소 → templitselec 스타일 · 프론트 이미지 → Render (app.js 의 $ · esc · api · postJSON · toast · STATUS 를 같이 씀) */
const HP = { repos: [], styles: null, slug: "", state: null, timer: null, saveT: null, loaded: false };

$('.tab[data-tab="homepage"]').addEventListener("click", () => {
  if (!HP.loaded) { HP.loaded = true; hpLoadStyles(); hpLoadRepos(); }
});

async function hpLoadRepos() {
  const box = $("#hpRepos");
  try {
    const d = await api("/api/homepage/repos");
    HP.repos = d.repos;
    $("#hpRepoHint").textContent = `${d.repos.length}개 · ${d.how === "gh" ? "GitHub CLI(gh) 로그인으로 불러옴" : "GitHub API 로 불러옴"}`;
    hpRenderRepos();
  } catch (e) {
    box.innerHTML = `<p class="hint error">${esc(e.title || e)}</p>`;
  }
}

function hpRenderRepos() {
  const q = $("#hpFilter").value.trim().toLowerCase();
  const list = HP.repos.filter((r) => !q || (r.nameWithOwner + " " + (r.description || "")).toLowerCase().includes(q));
  $("#hpRepos").innerHTML = list.map((r) => `
    <button class="hp-repo ${r.slug === HP.slug ? "on" : ""}" type="button" data-repo="${esc(r.nameWithOwner)}">
      <b>${esc(r.nameWithOwner.split("/")[1])}${r.visibility === "PRIVATE" ? " 🔒" : ""}${r.isArchived ? " (보관됨)" : ""}</b>
      <span>${esc(r.description || "설명 없음")}</span>
      ${r.render_url ? `<span class="live">● Render 게시됨</span>` : ""}
    </button>`).join("") || `<p class="hint">없음</p>`;
}
$("#hpFilter").addEventListener("input", hpRenderRepos);
$("#hpRepos").addEventListener("click", (e) => {
  const b = e.target.closest("[data-repo]");
  if (b) hpOpen(b.dataset.repo);
});
$("#hpOpenForm").addEventListener("submit", (e) => {
  e.preventDefault();
  if ($("#hpRepoInput").value.trim()) hpOpen($("#hpRepoInput").value.trim());
});

async function hpLoadStyles() {
  HP.styles = await api("/api/homepage/styles");
  $("#hpHero").innerHTML = `<option value="">스타일 기본</option>` + Object.entries(HP.styles.heroes).map(([k, v]) => `<option value="${k}">${esc(v)}</option>`).join("");
  $("#hpStructs").innerHTML = HP.styles.structures.length
    ? HP.styles.structures.map((s) => `<div><b>${esc(s.name)}</b><br><span class="hint">${esc(s.for || "")}</span><br>${s.steps.map(esc).join(" → ")}</div>`).join("")
    : `<p class="hint">templitselec 자료를 찾지 못했어요 (${esc(HP.styles.templit)})</p>`;
  hpRenderStyles();
}

function hpRenderStyles() {
  if (!HP.styles) return;
  const cur = HP.state ? HP.state.design.style : "";
  $("#hpStyles").innerHTML = HP.styles.styles.map((s) => `
    <div class="hp-style ${s.id === cur ? "on" : ""}" role="button" tabindex="0" data-style="${esc(s.id)}" title="${esc(s.desc)}">
      <span class="hp-sw">${s.colors.map((c) => `<i style="background:${esc(c)}"></i>`).join("")}</span>
      <b>${esc(s.name)}</b><small>${esc(s.desc)}</small>
      ${s.ref_url ? `<small><a href="${esc(s.ref_url)}" target="_blank" rel="noopener" data-ext>DESIGN.md ↗</a></small>` : ""}
    </div>`).join("");
}
$("#hpStyles").addEventListener("click", (e) => {
  const b = e.target.closest("[data-style]");
  if (!b || !HP.state || e.target.closest("[data-ext]")) return;
  HP.state.design.style = b.dataset.style;
  hpRenderStyles();
  hpSave(true);
});

async function hpOpen(repo) {
  try {
    const st = await postJSON("/api/homepage/open", { repo });
    hpShow(st);
  } catch (e) {
    toast(e.title || "열지 못했습니다");
  }
}

function hpShow(st) {
  HP.state = st; HP.slug = st.slug;
  $("#hpEmpty").hidden = true; $("#hpWork").hidden = false;
  const r = st.repo;
  $("#hpRepoKicker").textContent = r.full;
  $("#hpRepoTitle").textContent = r.name;
  $("#hpRepoMeta").innerHTML = `${r.private ? "🔒 비공개 · " : ""}${esc(r.language || "")} · 기본 브랜치 ${esc(r.default_branch)} · README ${st.has_readme ? "있음" : "없음"} · <a href="${esc(r.url)}" target="_blank" rel="noopener">GitHub ↗</a>`;
  $("#hpBranch").textContent = st.branch;
  const f = $("#hpForm"), d = st.design;
  for (const k of ["title", "tagline", "cta_text", "cta_url", "cta2_text", "cta2_url", "footer", "accent", "hero"]) f.elements[k].value = d[k] || "";
  f.elements.show_readme.checked = !!d.show_readme;
  if (/^#[0-9a-f]{6}$/i.test(d.accent || "")) $("#hpAccentPick").value = d.accent;
  hpShowImage(d);
  hpRenderStyles();
  hpRenderRepos();
  hpRenderJobs(st);
  hpReload();
  hpPoll();
}

function hpShowImage(d) {
  const img = $("#hpImg");
  img.hidden = !d.image;
  $("#hpDropHint").hidden = !!d.image;
  if (d.image) img.src = `/homepage/preview/${HP.slug}/${d.image}?v=${Date.now()}`;
}

function hpReload() {
  const url = `/homepage/preview/${HP.slug}/?v=${Date.now()}`;
  $("#hpFrame").src = url;
  $("#hpOpenPrev").href = url;
}

function hpDesign() {
  const f = $("#hpForm");
  const d = { style: HP.state.design.style, show_readme: f.elements.show_readme.checked };
  for (const k of ["title", "tagline", "cta_text", "cta_url", "cta2_text", "cta2_url", "footer", "accent", "hero"]) d[k] = f.elements[k].value.trim();
  return d;
}

async function hpSave(now) {
  clearTimeout(HP.saveT);
  const go = async () => {
    try {
      const r = await postJSON(`/api/homepage/${HP.slug}/design`, hpDesign());
      HP.state.design = r.design;
      hpReload();
    } catch (e) { toast(e.title || "저장 실패"); }
  };
  if (now) return go();
  HP.saveT = setTimeout(go, 600);
}
$("#hpForm").addEventListener("input", (e) => { if (e.target.id !== "hpAccentPick" && e.target.type !== "file") hpSave(); });
$("#hpForm").addEventListener("change", (e) => { if (e.target.name === "hero" || e.target.name === "show_readme") hpSave(true); });
$("#hpAccentPick").addEventListener("input", (e) => { $("#hpAccent").value = e.target.value; hpSave(); });
$("#hpForm").addEventListener("submit", (e) => e.preventDefault());

/* 프론트 이미지: 끌어다 놓기 · 고르기 · 붙여넣기 */
async function hpUpload(file) {
  if (!file || !file.type.startsWith("image/") || !HP.slug) return;
  const data = await new Promise((ok) => { const fr = new FileReader(); fr.onload = () => ok(fr.result); fr.readAsDataURL(file); });
  try {
    const r = await postJSON(`/api/homepage/${HP.slug}/image`, { image: data });
    HP.state.design = r.design;
    hpShowImage(r.design); hpReload(); toast("프론트 이미지를 바꿨어요");
  } catch (e) { toast(e.title || "이미지 저장 실패"); }
}
const hpDrop = $("#hpDrop");
hpDrop.addEventListener("click", () => $("#hpFile").click());
$("#hpPick").addEventListener("click", () => $("#hpFile").click());
$("#hpFile").addEventListener("change", (e) => { hpUpload(e.target.files[0]); e.target.value = ""; });
hpDrop.addEventListener("dragover", (e) => { e.preventDefault(); hpDrop.classList.add("over"); });
hpDrop.addEventListener("dragleave", () => hpDrop.classList.remove("over"));
hpDrop.addEventListener("drop", (e) => { e.preventDefault(); hpDrop.classList.remove("over"); hpUpload(e.dataTransfer.files[0]); });
document.addEventListener("paste", (e) => {
  if ($("#tab-homepage").hidden || !HP.slug) return;
  const f = [...(e.clipboardData?.files || [])].find((x) => x.type.startsWith("image/"));
  if (f) { e.preventDefault(); hpUpload(f); }
});
$("#hpImgDel").addEventListener("click", async () => {
  const r = await api(`/api/homepage/${HP.slug}/image`, { method: "DELETE" });
  HP.state.design = r.design; hpShowImage(r.design); hpReload();
});

$$("[data-hpw]").forEach((b) => b.addEventListener("click", () => ($("#hpFrame").style.width = b.dataset.hpw === "390" ? "390px" : "100%")));
$("#hpRefresh").addEventListener("click", async () => {
  try { hpShow(await postJSON(`/api/homepage/${HP.slug}/refresh`)); toast("README 를 다시 받았어요"); } catch (e) { toast(e.title || "실패"); }
});

/* 게시 */
async function hpPublish(reconnect) {
  const site = HP.state.site || {};
  const msg = `${HP.state.repo.full} 저장소의 '${HP.state.branch}' 브랜치에 홈페이지 파일(index.html · 프론트 이미지 · render.yaml)을 올립니다. main 브랜치는 그대로입니다.\n\n`
    + (site.render_url && !reconnect ? `Render(${site.render_url})가 자동으로 다시 게시합니다.` : "그다음 크롬(Claude in Chrome)으로 Render 무료 정적 사이트를 연결합니다. 결제 화면이 나오면 멈춥니다.")
    + "\n\n진행할까요?";
  if (!window.confirm(msg)) return;
  await hpSave(true);
  const btn = $("#hpPublish");
  btn.disabled = true; btn.textContent = "올리는 중…";
  try {
    await postJSON(`/api/homepage/${HP.slug}/publish`, { reconnect: !!reconnect });
    toast("올렸어요 — 아래에서 진행 상황을 보세요");
    hpPoll();
  } catch (e) {
    toast(e.title || "게시 실패");
    $("#hpSiteLine").innerHTML = `<span class="error">${esc(e.title || e)}</span>`;
  } finally {
    btn.disabled = false; btn.textContent = "🚀 Render로 게시";
  }
}
$("#hpPublish").addEventListener("click", () => hpPublish(false));
$("#hpReconnect").addEventListener("click", () => hpPublish(true));

function hpRenderJobs(st) {
  const site = st.site || {};
  $("#hpSiteLine").innerHTML = site.render_url
    ? `● 게시 주소: <a href="${esc(site.render_url)}" target="_blank" rel="noopener">${esc(site.render_url)}</a>${site.pushed ? ` · 마지막 올림 ${esc(site.pushed.replace("T", " ").slice(5, 16))}` : ""}`
    : site.pushed ? `브랜치에 올림 ${esc(site.pushed.replace("T", " ").slice(5, 16))} · Render 연결 전` : "아직 게시하지 않았어요.";
  $("#hpReconnect").hidden = !site.render_url;
  $("#hpJobs").innerHTML = (st.jobs || []).slice(0, 5).map((j) => `
    <li class="prog ${esc(j.status)}">
      <div class="prog-state">${ACTIVE.includes(j.status) ? "<span class='spin'>◐</span> " : ""}${esc(STATUS[j.status] || j.status)} <span class="hint">${esc((j.created || "").replace("T", " ").slice(5, 16))}</span></div>
      <div class="log">${(j.log || []).slice(-4).map(esc).join("<br>")}</div>
      ${j.result_url ? `<a class="btn ghost small" href="${esc(j.result_url)}" target="_blank" rel="noopener">사이트 열기 ↗</a>` : ""}
      ${j.status === "payment_needed" ? `<p class="hint error">결제 · 유료 플랜 화면이 나와 멈췄어요. 크롬 탭에서 무엇이 나왔는지 확인하고, 진행할지 직접 정해 주세요.</p>` : ""}
      ${j.status === "login_needed" ? `<p class="hint">크롬 탭에서 Render(GitHub로 로그인)를 끝낸 뒤 다시 「Render로 게시」를 누르세요.</p>` : ""}
    </li>`).join("");
}

async function hpPoll() {
  clearTimeout(HP.timer);
  if (!HP.slug || $("#tab-homepage").hidden) return;
  try {
    const st = await api(`/api/homepage/${HP.slug}`);
    HP.state.site = st.site; HP.state.jobs = st.jobs;
    hpRenderJobs(st);
    if ((st.jobs || []).some((j) => ACTIVE.includes(j.status))) HP.timer = setTimeout(hpPoll, 4000);
    else if (st.site && st.site.render_url) { const r = HP.repos.find((x) => x.slug === HP.slug); if (r && !r.render_url) { r.render_url = st.site.render_url; hpRenderRepos(); } }
  } catch { HP.timer = setTimeout(hpPoll, 8000); }
}
$('.tab[data-tab="homepage"]').addEventListener("click", () => HP.slug && hpPoll());
