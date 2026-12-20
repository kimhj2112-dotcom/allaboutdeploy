// TV 브라우저(삼성 Tizen, LG webOS)는 오래된 엔진일 수 있어 ?. ?? 화살표 함수 같은 최신 문법은 쓰지 않는다.
(function () {
  var STATUS = { queued: "대기 중", starting: "에이전트 시작", running: "올리는 중", ready: "게시 직전 멈춤", published: "게시됨",
    login_needed: "로그인 필요", failed: "실패", check: "확인 필요", compose: "메일 작성 화면 열림", manual: "직접 진행", skipped: "건너뜀" };
  var KIND = { music: "음악", longform: "롱폼 영상", short: "숏폼 영상", blog: "블로그 글", text: "작성된 글" };
  var lastTs = null, boardTimer = null;
  var main = document.getElementById("main");
  var live = document.getElementById("live");

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function getJSON(url, cb) {
    var x = new XMLHttpRequest();
    x.open("GET", url);
    x.timeout = 8000;
    x.onload = function () { cb(x.status === 200 ? JSON.parse(x.responseText) : null); };
    x.onerror = x.ontimeout = function () { cb(null); };
    x.send();
  }
  function list(items, cls) {
    if (!items || !items.length) return "";
    return "<ul" + (cls ? ' class="' + cls + '"' : "") + ">" + items.map(function (f) { return "<li>" + esc(f) + "</li>"; }).join("") + "</ul>";
  }

  function renderBrief(b) {
    var r = b.result || {};
    var plats = (r.platforms || []).slice().sort(function (a, c) { return (a.priority || 9) - (c.priority || 9); });
    var html = '<p class="kicker">DEPLOY BRIEF · ' + esc(KIND[b.kind] || "") + "</p><h1>" + esc(b.title) + "</h1>";
    if (r.headline) html += '<p class="lead"><b>' + esc(r.headline) + "</b></p>";
    if (r.summary) html += '<p class="lead">' + esc(r.summary) + "</p>";
    html += "<h2>플랫폼별 올릴 문구</h2><div class='grid'>" + plats.map(function (p) {
      return '<div class="cardw"><div class="card"><span class="pr">우선 ' + esc(p.priority || "-") + "</span><h3>" + esc(p.name || p.platform) + "</h3>" +
        '<p class="t">' + esc(p.title) + '</p><div class="d">' + esc(p.description) + "</div>" +
        '<p class="tags">' + esc((p.hashtags || []).join(" ")) + "</p>" +
        (p.best_time ? '<p class="time">🕒 ' + esc(p.best_time) + "</p>" : "") +
        list(p.format_tips) + list(p.warnings, "w") + "</div></div>";
    }).join("") + "</div>";
    if (r.social_pulse && r.social_pulse.length) html += "<h2>스레드 · 인스타 · 페북 반응</h2>" + list(r.social_pulse);
    if (r.youtube_patterns && r.youtube_patterns.length) html += "<h2>비슷한 유튜브에서 잘 된 점</h2>" + list(r.youtube_patterns);
    if (r.checklist && r.checklist.length) html += "<h2>올리기 전 확인</h2>" + list(r.checklist);
    main.innerHTML = html;
  }

  function renderItem(i) {
    var media = "";
    var hasVideo = false, hasAudio = false;
    (i.files || []).forEach(function (f) { if (f.role === "video") hasVideo = true; if (f.role === "audio") hasAudio = true; });
    if (i.media && hasVideo) media = '<video src="' + esc(i.media) + '" controls autoplay muted poster="' + esc(i.thumb) + '"></video>';
    else if (i.media && hasAudio) media = (i.thumb ? '<img src="' + esc(i.thumb) + '">' : "") + '<audio src="' + esc(i.media) + '" controls></audio>';
    else if (i.thumb) media = '<img src="' + esc(i.thumb) + '">';
    var html = '<p class="kicker">' + esc(KIND[i.kind] || "") + " · " + esc(i.source) + (i.date ? " · " + esc(i.date) : "") + "</p>";
    html += '<div class="hero">' + (media ? '<div class="media">' + media + "</div>" : "") + '<div class="info"><h1>' + esc(i.title) + "</h1>" +
      (i.description ? '<p class="lead">' + esc(i.description) + "</p>" : "") +
      '<p class="tags">' + esc((i.hashtags || []).join(" ")) + "</p></div></div>";
    if (i.body) html += "<h2>본문</h2><div class='body'>" + esc(i.body) + "</div>";
    main.innerHTML = html;
  }

  function renderBoard(d) {
    var html = '<p class="kicker">DEPLOY BOARD</p><h1>배포 현황판</h1>';
    html += "<table><tr><th>시각</th><th>콘텐츠</th><th>배포처</th><th>상태</th></tr>" + (d.deploys || []).map(function (j) {
      return "<tr><td>" + esc((j.created || "").replace("T", " ").slice(5, 16)) + "</td><td>" + esc(j.title) + "</td><td>" + esc(j.platform_name) +
        '</td><td class="st ' + esc(j.status) + '">' + esc(STATUS[j.status] || j.status) + "</td></tr>";
    }).join("") + "</table>";
    if (!(d.deploys || []).length) html += '<p class="lead">아직 배포 기록이 없습니다.</p>';
    main.innerHTML = html;
  }

  function show(st) {
    clearInterval(boardTimer);
    if (st.kind === "brief") {
      getJSON("/api/research/" + st.id, function (b) { if (b) { lastTs = st.ts; renderBrief(b); window.scrollTo(0, 0); } });
    } else if (st.kind === "item") {
      getJSON("/api/item?id=" + encodeURIComponent(st.id), function (i) { if (i) { lastTs = st.ts; renderItem(i); window.scrollTo(0, 0); } });
    } else if (st.kind === "board") {
      var load = function () { getJSON("/api/board", function (d) { if (d) { lastTs = st.ts; renderBoard(d); } }); };
      load();
      boardTimer = setInterval(load, 10000);  // 현황판은 계속 새로 고침
    }
  }

  function tick() {
    getJSON("/api/tv/state", function (st) {
      if (!st) {
        live.textContent = "노트북 연결 끊김 — 재시도 중";
        live.className = "live err";
        return;
      }
      live.className = "live";
      live.textContent = "● 연결됨";
      if (st.kind && st.ts !== lastTs) show(st);
    });
  }
  tick();
  setInterval(tick, 3000);

  // 리모컨 방향키로 스크롤
  document.addEventListener("keydown", function (e) {
    var k = e.key || e.keyCode;
    var step = window.innerHeight * 0.6;
    if (k === "ArrowDown" || k === 40 || k === "PageDown" || k === 34) { window.scrollBy(0, step); e.preventDefault(); }
    if (k === "ArrowUp" || k === 38 || k === "PageUp" || k === 33) { window.scrollBy(0, -step); e.preventDefault(); }
  });
})();
