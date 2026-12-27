"""ALLABOUTDEPLOY — 만든 콘텐츠를 여러 플랫폼에 배포하는 작업실.

  start.bat 더블클릭 (또는 python app.py) → http://127.0.0.1:8780

콘텐츠: makemusic · makelong · makeshort · higsmake · trendblog · 드라이브 writebetter · 직접 추가
배포처: platforms.py (유튜브 · 네이버/구글 블로그 · 틱톡 · 인스타 · 페북 · 스레드 · 메일 · 멜론 · 플레이스토어 · 쿠팡 …)
정보 수집: research.py (제미나이 웹/유튜브 + ego 브라우저 메타 AI → Claude 통합)
"""
import ipaddress
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import quote, urlencode

from flask import Flask, abort, jsonify, request, send_file, send_from_directory

ROOT = Path(__file__).resolve().parent


def _load_env():
    env = ROOT / ".env"
    if env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m and m.group(2) and not os.environ.get(m.group(1)):
                os.environ[m.group(1)] = m.group(2).strip().strip('"')


_load_env()

import homepage  # noqa: E402
import platforms  # noqa: E402
import research  # noqa: E402
import sources  # noqa: E402
import thumbgen  # noqa: E402
import thumbs  # noqa: E402
import tv  # noqa: E402
import tv_devices  # noqa: E402

app = Flask(__name__, static_folder=None)
DATA = ROOT / "data"
ACCOUNTS = DATA / "accounts.json"
DEPLOYS = DATA / "deploys.json"
PACKAGES = DATA / "packages"
PORT = int(os.getenv("PORT", 8780))
MEMO_DIR = Path(os.getenv("MEMO_DIR", str(sources.DRIVE / "allaboutdeploy")))
PROVIDER = os.getenv("ALLABOUT_PROVIDER", "claude")


# 에이전트가 쓸 브라우저 — 윈도우 노트북은 ego 브라우저, 리눅스 PC는 Claude in Chrome.
# 환경변수 AGENT_BROWSER=ego|chrome 으로 바꿀 수 있다.
AGENT_BROWSER = os.environ.get("AGENT_BROWSER") or ("ego" if os.name == "nt" else "chrome")


def pick_browser(text):
    """프롬프트의 <!--ego-->…<!--/ego--> · <!--chrome-->…<!--/chrome--> 중 이 PC 쪽만 남긴다."""
    drop = "chrome" if AGENT_BROWSER == "ego" else "ego"
    text = re.sub(rf"<!--{drop}-->\n.*?<!--/{drop}-->\n", "", text, flags=re.S)
    text = re.sub(rf"<!--/?{AGENT_BROWSER}-->\n", "", text)
    # 리눅스에는 `python` 명령이 없다 → 서버를 돌리는 파이썬(.venv)으로
    return text.replace("python tools/", f'"{sys.executable}" tools/').replace("{{PY}}", f'"{sys.executable}"')


BROWSER_NAME = "ego 브라우저" if AGENT_BROWSER == "ego" else "크롬"
# 썸네일 자동 제작(크롬 → 메타 AI · 제미나이)은 Claude in Chrome 을 쓰는 PC에서만
AUTO_THUMB = AGENT_BROWSER == "chrome"
# 처음에 체크해 둘 배포처 — 리눅스 PC는 네이버 · 인스타 · 스레드, 윈도우는 비움(= 에이전트 자동인 곳 모두)
DEFAULT_TARGETS = [x for x in os.getenv("ALLABOUT_DEFAULT_TARGETS", "" if os.name == "nt" else "naver_blog,instagram,threads").split(",") if x]
MODE = os.getenv("ALLABOUT_MODE", "")  # 비우면 에이전트가 명령마다 Paseo 앱에서 허가를 묻는다. auto 면 묻지 않음
COUPANG_NOTICE = "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
lock = threading.Lock()


def read_json(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def err(msg, code=400):
    return jsonify(error=msg), code


# ---------------- 접근 범위 ----------------
# 서버는 TV가 접속할 수 있게 0.0.0.0 에서 듣지만, TV·다른 기기는 보기 전용 주소만 쓸 수 있다.
REMOTE_OK = re.compile(r"^/(tv|tv\.js|style\.css|favicon\.ico|api/tv/state|api/board|api/research/[0-9-a-f]+|api/item|media/.+|thumbs/.+)$")


# 내 Tailscale 기기(폰 · 노트북)는 이 PC와 똑같이 전체를 쓸 수 있다. 같은 와이파이의 다른 기기는 여전히 보기 전용.
TAILSCALE_NETS = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))


def is_tailscale(addr):
    try:
        ip = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return any(ip in net for net in TAILSCALE_NETS)


@app.before_request
def guard():
    addr = request.remote_addr
    if not (tv.is_local(addr) or is_tailscale(addr)) and not REMOTE_OK.match(request.path):
        return err("이 PC에서만 쓸 수 있습니다.", 403)


# ---------------- 화면 ----------------
@app.get("/")
def index():
    return send_from_directory(ROOT / "static", "index.html")


@app.get("/<path:name>")
def static_file(name):
    if name == "favicon.ico":
        return "", 204
    if name in ("app.js", "style.css", "tv.js", "thumb.js", "homepage.js"):
        return send_from_directory(ROOT / "static", name)
    if name == "tv":
        return send_from_directory(ROOT / "static", "tv.html")
    abort(404)


@app.get("/media/<source>/<path:rel>")
def media(source, rel):
    p = sources.media_path(source, rel)
    if not p:
        abort(404)
    return send_file(p, conditional=True)  # Range 지원 → 영상 탐색 가능


@app.get("/thumbs/<path:rel>")
def thumb_file(rel):
    p = thumbs.file_path(rel)
    if not p:
        abort(404)
    return send_file(p, max_age=0)


@app.get("/templit/<name>")
def templit_file(name):
    p = thumbs.templit_image(name)
    if not p:
        abort(404)
    return send_file(p, max_age=86400)


# ---------------- 상태 ----------------
def paseo_cmd():
    if os.name == "nt":
        js = Path(os.environ.get("APPDATA", "")) / "npm" / "node_modules" / "@getpaseo" / "cli" / "bin" / "paseo"
        node = shutil.which("node")
        if js.is_file() and node:  # paseo.cmd 는 한글 인자가 깨져서 node 로 직접
            return [node, "--disable-warning=DEP0040", str(js)]
    exe = shutil.which("paseo")
    if not exe:
        raise RuntimeError("paseo CLI를 찾지 못했습니다 (npm install -g @getpaseo/cli)")
    return [exe]


@app.get("/api/config")
def config():
    try:
        paseo_cmd()
        paseo = True
    except RuntimeError:
        paseo = False
    return jsonify(
        gemini=bool(os.getenv("GEMINI_API_KEY")), claude=bool(os.getenv("ANTHROPIC_API_KEY")),
        ego=research.ego_alive(), paseo=paseo, mode=MODE or "default",
        memo_dir=str(MEMO_DIR), drive=sources.DRIVE.is_dir(), port=PORT,
        browser=AGENT_BROWSER, browser_name=BROWSER_NAME, auto_thumb=AUTO_THUMB, default_targets=DEFAULT_TARGETS,
    )


# ---------------- 콘텐츠 ----------------
def _slim(i):
    return {k: v for k, v in i.items() if k not in ("body",)} | {"has_body": bool(i.get("body")), "excerpt": (i.get("body") or "")[:300]}


@app.get("/api/items")
def items():
    data, errors = sources.collect()
    deploys = all_deploys()
    latest = {}
    for d in sorted(deploys, key=lambda d: (d["created"], d.get("order", 0))):
        if d["status"] != "skipped":
            latest[(d["item_id"], d["platform"])] = d
    for i in data:
        i["deploys"] = [{"platform": d["platform"], "status": d["status"], "url": d.get("result_url", "")}
                        for (iid, _), d in latest.items() if iid == i["id"]]
    return jsonify(items=[_slim(i) for i in data], errors=errors, sites=sources.SITES, kinds=platforms.KIND_LABEL)


@app.get("/api/item")
def item_detail():
    i = sources.get(request.args.get("id", ""))
    return jsonify(i) if i else err("콘텐츠를 찾을 수 없습니다.", 404)


@app.post("/api/items/custom")
def add_custom():
    b = request.get_json(force=True) or {}
    title = (b.get("title") or "").strip()
    kind = b.get("kind")
    if not title:
        return err("제목을 입력해 주세요.")
    if kind not in platforms.KIND_LABEL:
        return err("종류를 골라 주세요.")
    files = []
    for raw in (b.get("files") or "").splitlines():
        raw = raw.strip().strip('"')
        if not raw:
            continue
        p = Path(raw)
        if not p.is_file():
            return err(f"파일이 없습니다: {raw}")
        role = {"mp3": "audio", "wav": "audio", "m4a": "audio", "mp4": "video", "mov": "video", "webm": "video",
                "png": "image", "jpg": "image", "jpeg": "image", "webp": "image"}.get(p.suffix.lower().lstrip("."), "file")
        files.append({"role": role, "path": str(p), "name": p.name, "size": p.stat().st_size})
    item = {
        "id": "custom:" + uuid.uuid4().hex[:8], "source": "custom", "kind": kind, "title": title[:200],
        "date": datetime.now().strftime("%Y-%m-%d"), "topic": (b.get("topic") or "")[:200],
        "description": (b.get("description") or "")[:5000], "body": (b.get("body") or "")[:200000],
        "hashtags": sources._tags(re.split(r"[\s,]+", b.get("hashtags") or "")),
        "ai_generated": bool(b.get("ai_generated")), "files": files,
        "folder": str(Path(files[0]["path"]).parent) if files else "", "thumb": "", "media": "",
    }
    sources.save_custom(item)
    return jsonify(item), 201


@app.delete("/api/items/custom/<item_id>")
def del_custom(item_id):
    sources.delete_custom(item_id)
    return jsonify(ok=True)


@app.post("/api/open-folder")
def open_folder():
    i = sources.get((request.get_json(force=True) or {}).get("id", ""))
    if not i or not i.get("folder") or not Path(i["folder"]).is_dir():
        return err("폴더를 찾을 수 없습니다.", 404)
    if os.name == "nt":
        os.startfile(i["folder"])  # 이 PC의 탐색기에서 열림 → 업로드 창에 끌어다 놓기
    elif shutil.which("xdg-open"):
        subprocess.Popen(["xdg-open", i["folder"]])
    else:  # 화면 없는 리눅스 서버
        return err(f"이 컴퓨터에서는 폴더 창을 열 수 없어요: {i['folder']}", 400)
    return jsonify(ok=True)


# ---------------- 배포처 · 계정 ----------------
def _seed_accounts():
    """처음 실행 때 makeshort · higsmake 에 저장해 둔 내 업로드 주소를 계정으로 가져온다."""
    acc = []
    for app_name in ("makeshort", "higsmake"):
        urls = read_json(sources.HOME / app_name / "data" / "settings.json", {}).get("upload_urls", {})
        for plat, url in urls.items():
            if plat == "facebook" and "/reel/" in url:  # 게시물 주소라 업로드 대상이 아님
                continue
            if platforms.check_url(plat, url) is None and not any(a["url"] == url for a in acc):
                acc.append({"id": uuid.uuid4().hex[:8], "platform": plat, "name": f"내 {platforms.BY_ID[plat]['name']} ({app_name}에서 가져옴)", "url": url})
    write_json(ACCOUNTS, acc)
    return acc


def accounts():
    return read_json(ACCOUNTS, None) if ACCOUNTS.exists() else _seed_accounts()


@app.get("/api/platforms")
def get_platforms():
    return jsonify(platforms=platforms.PLATFORMS, kinds=platforms.KIND_LABEL, accounts=accounts())


@app.post("/api/accounts")
def add_account():
    b = request.get_json(force=True) or {}
    plat, url, name = b.get("platform", ""), (b.get("url") or "").strip(), (b.get("name") or "").strip()
    if plat not in platforms.BY_ID:
        return err("플랫폼을 골라 주세요.")
    msg = platforms.check_url(plat, url)
    if msg:
        return err(msg)
    with lock:
        acc = accounts()
        acc.append({"id": uuid.uuid4().hex[:8], "platform": plat, "name": name or url, "url": url})
        write_json(ACCOUNTS, acc)
    return jsonify(accounts=acc), 201


@app.delete("/api/accounts/<acc_id>")
def del_account(acc_id):
    with lock:
        acc = [a for a in accounts() if a["id"] != acc_id]
        write_json(ACCOUNTS, acc)
    return jsonify(accounts=acc)


# ---------------- 올릴 문구 꾸러미 ----------------
def build_package(item, plat_id, target=""):
    p = platforms.BY_ID[plat_id]
    brief = research.latest_for(item["id"])
    tip = next((x for x in ((brief or {}).get("result") or {}).get("platforms", []) if x.get("platform") == plat_id), {})
    title = tip.get("title") or item["title"]
    tags = tip.get("hashtags") or item.get("hashtags") or []
    desc = tip.get("description") or item.get("description") or ""
    srcs = [s.get("url") for s in item.get("sources", []) if isinstance(s, dict) and s.get("url")]
    body = item.get("body", "")

    if plat_id == "youtube":
        if item["kind"] == "short" and "#shorts" not in title.lower():
            title = (title[:91] + " #shorts") if len(title) > 91 else title + " #shorts"
        title = title[:100]
        if srcs and "http" not in desc:
            desc += "\n\n[자료]\n" + "\n".join(srcs[:8])
        desc = (desc + "\n\n" + " ".join(tags)).strip()
    elif plat_id == "instagram":
        tags = tags[:5]
        desc = (f"{title}\n\n{desc}\n\n" + " ".join(tags)).strip()
    elif plat_id == "tiktok":
        desc = (f"{title} " + " ".join(tags))[:2200]
    elif plat_id in ("naver_blog", "blogger", "tistory"):
        desc = body or desc
    elif plat_id == "coupang_partners":
        desc = (desc + "\n\n" + COUPANG_NOTICE).strip()
        body = (body + "\n\n" + COUPANG_NOTICE).strip() if body else body
    elif plat_id == "threads":
        text = (desc or body or title) + ("\n\n" + " ".join(tags[:3]) if tags else "")
        parts, cur = [], ""
        for para in re.split(r"\n\s*\n", text):
            while len(para) > 480:
                parts.append(para[:480]); para = para[480:]
            if len(cur) + len(para) + 2 > 480 and cur:
                parts.append(cur.strip()); cur = ""
            cur += para + "\n\n"
        if cur.strip():
            parts.append(cur.strip())
        desc = "\n\n---\n\n".join(parts)

    pkg = {
        "platform": plat_id, "platform_name": p["name"], "mode": p["mode"], "item_id": item["id"], "kind": item["kind"],
        "title": title, "description": desc, "hashtags": tags, "body": body,
        "files": item.get("files", []), "folder": item.get("folder", ""), "target": target or p["url"],
        "ai_generated": bool(item.get("ai_generated") or item["source"] in ("makemusic", "makeshort", "higsmake", "makelong")),
        "already": (item.get("uploads") or {}).get(plat_id), "from_brief": bool(tip),
        "tips": tip.get("format_tips", []), "warnings": tip.get("warnings", []), "best_time": tip.get("best_time", ""),
    }
    if plat_id == "email":
        links = [f"{f['name']}: {f['path']}" for f in pkg["files"] if f["role"] in ("video", "audio")]
        mail_body = (desc + ("\n\n" + body if body and body != desc else "")).strip()
        if links:
            mail_body += "\n\n(파일은 드라이브 공유 링크로 바꿔 넣으세요)\n" + "\n".join(links)
        pkg["mail_body"] = mail_body
        to = target if "@" in (target or "") else ""
        q = urlencode({"view": "cm", "fs": "1", "to": to, "su": title, "body": mail_body[:1800]}, quote_via=quote)
        pkg["compose_url"] = "https://mail.google.com/mail/?" + q
        pkg["target"] = to or "(받는 사람 직접 입력)"
    return pkg


@app.get("/api/package")
def package():
    item = sources.get(request.args.get("item", ""))
    plat = request.args.get("platform", "")
    if not item or plat not in platforms.BY_ID:
        return err("콘텐츠나 플랫폼이 올바르지 않습니다.", 404)
    target = ""
    acc_id = request.args.get("account")
    if acc_id:
        a = next((a for a in accounts() if a["id"] == acc_id), None)
        target = a["url"] if a else ""
    return jsonify(build_package(item, plat, target))


# ---------------- 썸네일 제작 ----------------
@app.get("/api/thumbs")
def thumbs_list():
    iid = request.args.get("item", "")
    return jsonify(thumbs=thumbs.list_for(iid) if iid else [], ideas=thumbs.last_ideas(iid) if iid else None)


@app.post("/api/thumbs")
def thumbs_save():
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    if not item:
        return err("콘텐츠를 골라 주세요.", 404)
    try:
        m = thumbs.save(item["id"], b.get("image", ""), b.get("design"), b.get("preset", ""), b.get("use_as"), b.get("name", ""))
    except ValueError as e:
        return err(str(e))
    return jsonify(m), 201


@app.get("/api/thumbs/one")
def thumbs_get():
    m = thumbs.get(request.args.get("item", ""), request.args.get("tid", ""))
    return jsonify(m) if m else err("썸네일을 찾을 수 없습니다.", 404)


@app.post("/api/thumbs/use")
def thumbs_use():
    b = request.get_json(force=True) or {}
    try:
        if b.get("tid"):
            thumbs.use(b.get("item_id", ""), b["tid"], b.get("slot", "thumb"))
        else:
            thumbs.unuse(b.get("item_id", ""), b.get("slot", "thumb"))
    except ValueError as e:
        return err(str(e), 404)
    return jsonify(ok=True)


@app.delete("/api/thumbs/one")
def thumbs_delete():
    thumbs.delete(request.args.get("item", ""), request.args.get("tid", ""))
    return jsonify(ok=True)


@app.get("/api/thumbs/refs")
def thumbs_refs():
    return jsonify(thumbs.references())


@app.post("/api/thumbs/ideas")
def thumbs_ideas():
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    if not item:
        return err("콘텐츠를 골라 주세요.", 404)
    if not os.getenv("GEMINI_API_KEY"):
        return err("GEMINI_API_KEY 가 없습니다 (사용자 환경변수 또는 .env)")
    return jsonify(thumbs.start_ideas(item, b.get("preset", "youtube"))), 201


@app.get("/api/thumbs/ideas/<jid>")
def thumbs_ideas_get(jid):
    j = thumbs.job(jid)
    return jsonify(j) if j else err("작업을 찾을 수 없습니다 (서버가 다시 켜졌을 수 있음).", 404)


@app.post("/api/thumbs/bg")
def thumbs_bg():
    b = request.get_json(force=True) or {}
    prompt = (b.get("prompt") or "").strip()
    if not prompt:
        return err("만들 배경을 적어 주세요.")
    aspect = b.get("aspect") if b.get("aspect") in ("16:9", "9:16", "1:1", "4:5", "3:2") else "16:9"
    try:
        return jsonify(image=thumbs.generate_bg(prompt[:1500], aspect))
    except Exception as e:
        return err(str(e), 502)


# ---------------- 정보 수집 (브리핑) ----------------
@app.post("/api/research")
def research_start():
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    if not item:
        return err("콘텐츠를 골라 주세요.", 404)
    plats = [p for p in b.get("platforms", []) if p in platforms.BY_ID] or \
            [p["id"] for p in platforms.PLATFORMS if item["kind"] in p["kinds"]]
    return jsonify(research.start(item, plats, bool(b.get("use_meta", True)), b.get("manual_meta", ""))), 201


@app.get("/api/research/<bid>")
def research_get(bid):
    b = research.load(bid)
    return jsonify(b) if b else err("브리핑을 찾을 수 없습니다.", 404)


@app.get("/api/research")
def research_list():
    return jsonify(briefs=research.list_briefs(request.args.get("item") or None))


@app.get("/api/meta-prompt")
def meta_prompt():
    item = sources.get(request.args.get("item", ""))
    return jsonify(prompt=research.meta_prompt(item)) if item else err("콘텐츠를 찾을 수 없습니다.", 404)


# ---------------- 배포: 체크한 곳 한 번에 → 대기열 → 플랫폼마다 에이전트 ----------------
# 상태 흐름: queued(대기) → starting(에이전트 시작) → running(올리는 중, 에이전트가 기록)
#            → ready(게시 직전 멈춤) / published / login_needed / failed / check(확인 필요)
#   compose(메일 작성 화면 열림) · manual(안내만 — 직접 진행) · skipped(이미 진행 중) 은 에이전트 없이 바로 정해짐
# 에이전트는 data/status/<작업ID>.json 에만 쓰고(tools/deploy_log.py), 서버는 deploys.json 에만 쓴다 → 서로 덮어쓰지 않음.
STATUS_DIR = DATA / "status"
PARALLEL = max(1, int(os.getenv("ALLABOUT_PARALLEL", "2")))   # 동시에 돌릴 에이전트 수 (ego 브라우저 하나를 같이 씀)
JOB_IDLE_LIMIT = int(os.getenv("ALLABOUT_IDLE_MINUTES", "60")) * 60     # 에이전트가 이 시간 동안 기록을 안 남기면 '확인 필요'
JOB_TIMEOUT = int(os.getenv("ALLABOUT_JOB_HOURS", "3")) * 3600          # 전체 상한 (자막·썸네일까지 하면 유튜브는 1시간 넘게 걸림)
ACTIVE = {"queued", "starting", "running"}
FINAL = {"ready", "published", "login_needed", "failed", "check", "compose", "manual", "skipped"}
_agent_cache = {"t": 0, "data": {}}
_wake = threading.Event()


def agent_statuses(force=False):
    import time
    if not force and time.time() - _agent_cache["t"] < 5:
        return _agent_cache["data"]
    data = {}
    try:
        r = subprocess.run(paseo_cmd() + ["ls", "-a", "--json", "--label", "app=allaboutdeploy"], capture_output=True,
                           timeout=20, encoding="utf-8", errors="replace", cwd=str(ROOT))
        for a in json.loads(r.stdout or "[]"):
            data[a["id"]] = a.get("status")
    except Exception as e:
        data["_error"] = str(e)
    _agent_cache.update(t=time.time(), data=data)
    return data


_perm_cache = {"t": 0, "data": {}}


def pending_permissions():
    """에이전트 id → 기다리는 허가(도구 이름). 기본 모드에서는 에이전트가 명령마다 Paseo 앱의 허가를 기다린다."""
    import time
    if time.time() - _perm_cache["t"] < 4:
        return _perm_cache["data"]
    data = {}
    try:
        r = subprocess.run(paseo_cmd() + ["permit", "ls", "--json"], capture_output=True, timeout=20,
                           encoding="utf-8", errors="replace", cwd=str(ROOT))
        for p_ in json.loads(r.stdout or "[]"):
            data.setdefault(p_.get("agentId", ""), []).append(p_.get("name", ""))
    except Exception:
        pass
    _perm_cache.update(t=time.time(), data=data)
    return data


def _merged(job):
    """deploys.json 의 작업 + 에이전트가 남긴 상태 파일."""
    st = read_json(STATUS_DIR / f"{job['id']}.json", None)
    if st:
        job = dict(job)
        # '확인 필요'로 바꾼 뒤에도 에이전트가 새로 기록하면 그 상태를 따른다
        newer = st.get("updated", "") > (job.get("updated") or "")
        if st.get("status") and (job.get("status") != "check" or newer):
            job["status"] = st["status"]
        if st.get("url"):
            job["result_url"] = st["url"]
        # 둘 다 "HH:MM 내용" 형식 → 시간순으로 합친다 (시각 없는 줄은 맨 앞)
        both = (job.get("log") or []) + (st.get("log") or [])
        job["log"] = sorted(both, key=lambda x: x[:5] if re.match(r"^\d\d:\d\d ", x) else "")
    # 썸네일 작업: 「확인 후 올리기」면 사용자가 「이대로 올리기」를 누를 때까지 '확인 대기'
    if job.get("platform") == "thumbnail" and job.get("review") and not job.get("approved") and job.get("status") == "published":
        job = dict(job, status="review")
    return job


def all_deploys():
    return [_merged(j) for j in read_json(DEPLOYS, [])]


def _update_job(job_id, **kw):
    with lock:
        jobs = read_json(DEPLOYS, [])
        for j in jobs:
            if j["id"] == job_id:
                note = kw.pop("note", None)
                j.update(kw)
                if note:
                    j.setdefault("log", []).append(f"{datetime.now():%H:%M} {note}")
                j["updated"] = datetime.now().isoformat(timespec="seconds")
        write_json(DEPLOYS, jobs)


HOME_PLATFORM = "homepage"    # 홈페이지 게시 (GitHub 저장소 → Render) — homepage.py · prompts/homepage.md
THUMB_PLATFORM = "thumbnail"   # 썸네일 자동 제작 작업 (배포처가 아님 — 같은 묶음의 배포 작업들이 이 작업을 기다린다)


def thumb_slots(item, plats):
    """올릴 곳 → 만들 썸네일 크기. 사용자가 직접 만든(custom) slot 은 빼고."""
    kind = item["kind"]
    want = []
    if "youtube" in plats:
        want.append("thumb:youtube")
    elif {"naver_blog", "blogger", "tistory"} & set(plats):
        want.append("thumb:blog")
    if "instagram" in plats:
        want.append("cover" if kind in ("short", "longform") else "feed")
    if {"threads", "facebook"} & set(plats) and "feed" not in want:
        want.append("feed")
    if "tiktok" in plats and "cover" not in want:
        want.append("cover")
    custom = {f.get("role") for f in item.get("files", []) if f.get("custom")}
    return [w for w in want if w.split(":")[0] not in custom]


def _fill(prompt, values):
    for k, v in values.items():
        prompt = prompt.replace("{{" + k + "}}", str(v))
    return prompt


def _launch(job):
    """대기열에서 꺼낸 작업 하나를 Paseo 에이전트로 실행."""
    is_thumb = job["platform"] == THUMB_PLATFORM
    is_home = job["platform"] == HOME_PLATFORM
    p = {"name": "썸네일 제작"} if is_thumb else {"name": "홈페이지"} if is_home else platforms.BY_ID[job["platform"]]
    if job.get("after") and not is_thumb:
        # 썸네일 작업이 붙인 이미지가 들어가도록 패키지를 지금 다시 만든다
        item = sources.get(job["item_id"])
        if item:
            pkg = build_package(item, job["platform"], job.get("target", ""))
            pkg["privacy"] = job.get("privacy", "private")
            write_json(Path(job["package"]), pkg)
            thumbs_in = [f["role"] for f in pkg["files"] if f.get("custom")]
            if thumbs_in:
                _update_job(job["id"], note="새 썸네일을 넣어 패키지 갱신: " + ", ".join(thumbs_in))
    if os.getenv("ALLABOUT_DRYRUN") == "1":  # 시험 모드: 대기열·진행 표시만 확인 (실제 업로드 없음)
        _update_job(job["id"], status="starting", agent_id="dry-" + job["id"], started=datetime.now().isoformat(timespec="seconds"),
                    note="시험 모드 — 에이전트를 실행하지 않음 (tools/deploy_log.py 로 상태를 바꿔 보세요)")
        return
    if is_home:
        pkg = read_json(Path(job["package"]), {})
        # 홈페이지 게시는 PC와 상관없이 Claude in Chrome 으로 (prompts/homepage.md 는 크롬판만 있음)
        prompt = _fill(pick_browser((ROOT / "prompts" / "homepage.md").read_text(encoding="utf-8")), {
            "JOB_ID": job["id"], "REPO": pkg.get("repo", ""), "REPO_URL": pkg.get("repo_url", ""), "BRANCH": pkg.get("branch", ""),
            "BRANCH_URL": pkg.get("branch_url", ""), "SITE_NAME": pkg.get("site_name", ""), "COMMIT": pkg.get("commit", ""),
            "RENDER_URL": pkg.get("render_url") or "(아직 없음 — 처음 연결)", "PACKAGE": job["package"]})
    elif is_thumb:
        work = DATA / "thumbwork" / job["id"]
        work.mkdir(parents=True, exist_ok=True)
        prompt = _fill(pick_browser((ROOT / "prompts" / "thumb.md").read_text(encoding="utf-8")), {
            "JOB_ID": job["id"], "ITEM_ID": job["item_id"], "PACKAGE": job["package"], "SLOTS": ",".join(job["slots"]),
            "TARGETS": job.get("targets_label", "") or "(없음 — 썸네일만 다시 만들기)", "WORK_DIR": work, "TEMPLIT": thumbs.TEMPLIT,
            "USER_NOTE": job.get("redo_note") or "(없음)", "PREV": job.get("prev_design") or "(첫 제작)"})
    else:
        prompt = _fill(pick_browser((ROOT / "prompts" / "deploy.md").read_text(encoding="utf-8")), {
            "JOB_ID": job["id"], "PLATFORM": job["platform"], "PLATFORM_NAME": p["name"], "TARGET_URL": job["target"],
            "PACKAGE": job["package"], "FINISH": job["finish"], "SKILL_DIR": ROOT / "skills" / "uploadskill"})
    try:
        r = subprocess.run(paseo_cmd() + [
            "run", "--no-wait", "--json", "--provider", PROVIDER, *(["--mode", MODE] if MODE else []),
            "--title", f"{'썸네일' if is_thumb else '홈페이지 게시' if is_home else '배포 ' + p['name']} · {job['title'][:30]}",
            "--label", "app=allaboutdeploy", "--label", f"job={job['id']}", "--label", f"batch={job.get('batch', '')}",
            "--cwd", str(ROOT), prompt,
        ], capture_output=True, timeout=90, encoding="utf-8", errors="replace", cwd=str(ROOT))
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[:500])
        out = r.stdout
        info = json.loads(out[out.find("{"):]) if "{" in out else {}
        _update_job(job["id"], status="starting", agent_id=info.get("agentId") or info.get("id") or "",
                    started=datetime.now().isoformat(timespec="seconds"), note="에이전트 시작")
    except Exception as e:
        _update_job(job["id"], status="failed", note=f"Paseo 실행 실패: {e}")
    _agent_cache["t"] = 0


def _queue_tick():
    jobs = all_deploys()
    live = [j for j in jobs if j["status"] in ("starting", "running")]
    if live:
        _perm_cache["t"] = 0
        pending_permissions()  # 화면 요청은 이 결과(캐시)만 읽는다
        st = agent_statuses(force=True)
        if "_error" not in st:
            for j in live:
                a = st.get(j.get("agent_id", ""))
                started = datetime.fromisoformat(j.get("started") or j["created"])
                st_file = read_json(STATUS_DIR / f"{j['id']}.json", {})
                last = max(started, datetime.fromisoformat(st_file["updated"])) if st_file.get("updated") else started
                waiting = bool(pending_permissions().get(j.get("agent_id", "")))  # 사용자의 허가를 기다리는 시간은 빼고
                now = datetime.now()
                idle = not waiting and (now - last).total_seconds() > JOB_IDLE_LIMIT
                too_long = not waiting and (now - started).total_seconds() > JOB_TIMEOUT
                # 에이전트가 끝났는데(idle/closed/error) 결과를 남기지 않았거나, 오래 소식이 없으면 '확인 필요'
                if a in ("idle", "closed", "error") or idle or too_long:
                    _update_job(j["id"], status="check", note=(
                        f"에이전트가 결과를 남기지 않고 끝났습니다 — Paseo 앱과 {BROWSER_NAME} 창에서 확인하세요" if a in ("idle", "closed", "error")
                        else f"{JOB_IDLE_LIMIT // 60}분 동안 진행 기록이 없습니다 — Paseo 앱에서 확인하세요" if idle
                        else f"{JOB_TIMEOUT // 3600}시간이 지나도 끝나지 않았습니다 — Paseo 앱에서 확인하세요"))
            jobs = all_deploys()
            live = [j for j in jobs if j["status"] in ("starting", "running")]
    checks = [j for j in jobs if j["status"] == "check" and j.get("agent_id") and not j["agent_id"].startswith("dry-")]
    if checks:
        st = agent_statuses()
        for j in checks:
            sf = read_json(STATUS_DIR / f"{j['id']}.json", {})
            # 에이전트가 아직 일하고 있고, '확인 필요' 이후에 새 기록을 남겼다면 다시 진행 중으로
            if st.get(j["agent_id"]) == "running" and sf.get("updated", "") > (j.get("updated") or ""):
                _update_job(j["id"], status="running", note="에이전트가 다시 기록을 남겨 진행 중으로 되돌림")
    by_id = {j["id"]: j for j in jobs}

    def waiting(j):  # 같은 묶음의 썸네일 작업이 아직 안 끝났으면 기다린다 (실패해도 원래 썸네일로 진행)
        dep = by_id.get(j.get("after") or "")
        if not dep:
            return False
        if dep["status"] in ACTIVE:
            return True
        # 「확인 후 올리기」면 실패했을 때도 사용자가 고르게 (고쳐서 다시 / 원래 썸네일로 올리기)
        return bool(dep.get("review")) and not dep.get("approved") and dep["status"] in ("review", "failed", "check", "login_needed")

    queued = sorted((j for j in jobs if j["status"] == "queued" and not waiting(j)), key=lambda j: (j["created"], j.get("order", 0)))
    for j in queued[:max(0, PARALLEL - len(live))]:
        _launch(j)


def _queue_worker():
    while True:
        try:
            _queue_tick()
        except Exception as e:  # 대기열이 멈추지 않게
            print("[대기열 오류]", e)
        _wake.wait(5)
        _wake.clear()


@app.get("/api/deploys")
def deploys():
    jobs = all_deploys()
    item = request.args.get("item")
    if item:
        jobs = [j for j in jobs if j["item_id"] == item]
    batch = request.args.get("batch")
    if batch:
        jobs = [j for j in jobs if j.get("batch") == batch]
    queued = sorted((j for j in jobs if j["status"] == "queued"), key=lambda j: (j["created"], j.get("order", 0)))
    for n, j in enumerate(queued, 1):
        j["queue_pos"] = n
    if any(j["status"] in ("starting", "running") for j in jobs):
        perms = _perm_cache["data"]  # 대기열 작업자가 5초마다 갱신 (여기서 Paseo 를 부르면 응답이 10초씩 걸림)
        for j in jobs:
            if j["status"] in ("starting", "running") and perms.get(j.get("agent_id", "")):
                j["waiting_permission"] = perms[j["agent_id"]]
    return jsonify(deploys=sorted(jobs, key=lambda j: (j["created"], j.get("order", 0)), reverse=True)[:150], parallel=PARALLEL,
                   mode=MODE or "default")


def _thumb_job(item, slots, batch, names="", review=False, note=""):
    """썸네일 자동 제작 작업 하나 (배포 묶음의 맨 앞, 또는 「AI로 다시 만들기」 단독)."""
    tid = f"{batch}-th"
    pkg_path = PACKAGES / f"{tid}.json"
    write_json(pkg_path, {"item_id": item["id"], "title": item["title"], "kind": item["kind"], "description": item.get("description", ""),
                          "hashtags": item.get("hashtags", []), "body": (item.get("body") or "")[:4000], "files": item.get("files", []),
                          "slots": slots})
    first = f"썸네일을 먼저 만들고{' 확인을 받은 뒤' if review else ''} {names}에 올립니다" if names else "썸네일만 다시 만듭니다"
    return {"id": tid, "batch": batch, "order": -1, "item_id": item["id"], "title": item["title"], "platform": THUMB_PLATFORM,
            "platform_name": "🎨 썸네일 자동 제작", "mode": "thumb", "finish": "크롬 · 메타 AI · 제미나이",
            "target": " · ".join(slots), "slots": slots, "targets_label": names, "package": str(pkg_path), "review": review,
            "redo_note": note, "prev_design": _prev_design(item["id"]),
            "created": datetime.now().isoformat(timespec="seconds"), "status": "queued",
            "log": [f"{datetime.now():%H:%M} {first}"] + ([f"{datetime.now():%H:%M} 요청: {note}"] if note else [])}


def _make_jobs(item, targets, finish, privacy, auto_thumb=False, review=True):
    """targets: [{"platform", "account"}] → 플랫폼마다 작업 하나. 에이전트 작업은 대기열로."""
    batch = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    finish_label = "끝까지 게시" if finish == "publish" else "게시 직전에 멈춤"
    privacy = privacy if privacy in ("private", "unlisted", "public") else "private"
    current = all_deploys()
    acc = accounts()
    new, seen = [], set()
    for n, t in enumerate(targets):
        plat = t.get("platform", "")
        if plat not in platforms.BY_ID or plat in seen:
            continue
        seen.add(plat)
        p = platforms.BY_ID[plat]
        target = ""
        if t.get("account"):
            a = next((a for a in acc if a["id"] == t["account"] and a["platform"] == plat), None)
            if not a:
                raise ValueError(f"{p['name']}: 계정을 찾을 수 없습니다.")
            target = a["url"]
        job_id = f"{batch}-{n:02d}"
        job = {"id": job_id, "batch": batch, "order": n, "item_id": item["id"], "title": item["title"], "platform": plat,
               "platform_name": p["name"], "mode": p["mode"], "finish": finish_label,
               "created": datetime.now().isoformat(timespec="seconds"), "log": []}
        busy = next((j for j in current if j["item_id"] == item["id"] and j["platform"] == plat and j["status"] in ACTIVE), None)
        if p["mode"] == "guide":
            job.update(status="manual", target=p["url"], log=["자동으로 올릴 수 없는 곳 — 「사전 준비」를 보고 직접 진행하세요"])
        elif busy:
            job.update(status="skipped", target=busy.get("target", ""), log=["같은 곳에 올리는 작업이 이미 진행 중이라 건너뜀"])
        else:
            pkg = build_package(item, plat, target)
            job["target"] = pkg["target"]
            if p["mode"] == "compose":
                job.update(status="compose", compose_url=pkg.get("compose_url", ""), log=["Gmail 작성 화면을 열었습니다 — 받는 사람 확인 후 직접 보내세요"])
            else:
                pkg["privacy"] = privacy
                pkg_path = PACKAGES / f"{job_id}.json"
                write_json(pkg_path, pkg)
                job.update(status="queued", package=str(pkg_path), privacy=privacy)
        new.append(job)
    if not new:
        raise ValueError("올릴 곳을 하나 이상 체크해 주세요.")
    agent_jobs = [j for j in new if j["status"] == "queued"]
    slots = thumb_slots(item, [j["platform"] for j in agent_jobs]) if auto_thumb and AUTO_THUMB and agent_jobs else []
    if slots:
        names = ", ".join(j["platform_name"] for j in agent_jobs)
        th = _thumb_job(item, slots, batch, names, review)
        tid = th["id"]
        new.insert(0, th)
        for j in agent_jobs:
            j["after"] = tid
            j["log"].append(f"{datetime.now():%H:%M} 썸네일 제작이 끝나면 시작합니다")
    with lock:
        jobs = read_json(DEPLOYS, [])
        jobs += new
        write_json(DEPLOYS, jobs)
    _wake.set()  # 대기열 바로 확인
    return batch, new


@app.post("/api/deploy/batch")
def deploy_batch():
    """체크한 곳에 한 번에 올리기: {"item_id", "targets": [{"platform", "account"}], "finish": "stop|publish", "privacy"}"""
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    if not item:
        return err("콘텐츠를 찾을 수 없습니다.", 404)
    try:
        batch, jobs = _make_jobs(item, b.get("targets") or [], b.get("finish"), b.get("privacy"), bool(b.get("auto_thumb")),
                                 b.get("thumb_review", True) is not False)
    except ValueError as e:
        return err(str(e))
    return jsonify(batch=batch, deploys=jobs, parallel=PARALLEL), 201


@app.post("/api/deploy")
def deploy():
    """한 곳만 올리기 (준비 화면의 「에이전트로 올리기」) — 대기열을 같이 쓴다."""
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    plat = b.get("platform", "")
    if not item or plat not in platforms.BY_ID:
        return err("콘텐츠나 플랫폼이 올바르지 않습니다.", 404)
    if platforms.BY_ID[plat]["mode"] != "agent":
        return err(f"{platforms.BY_ID[plat]['name']}은(는) 자동으로 올릴 수 없습니다. '준비' 화면의 안내를 따라 주세요.")
    try:
        batch, jobs = _make_jobs(item, [{"platform": plat, "account": b.get("account")}], b.get("finish"), b.get("privacy"))
    except ValueError as e:
        return err(str(e))
    if jobs[0]["status"] == "skipped":
        return err("같은 곳에 올리는 작업이 이미 진행 중입니다.", 409)
    return jsonify(jobs[0]), 201


@app.post("/api/deploys/<job_id>/cancel")
def cancel_deploy(job_id):
    """아직 시작 안 한(대기) 작업 빼기."""
    with lock:
        jobs = read_json(DEPLOYS, [])
        for j in jobs:
            if j["id"] == job_id and j["status"] == "queued":
                j["status"] = "failed"
                j.setdefault("log", []).append(f"{datetime.now():%H:%M} 대기 중에 취소함")
        write_json(DEPLOYS, jobs)
    return jsonify(ok=True)


@app.post("/api/deploys/<job_id>/mark")
def mark_deploy(job_id):
    """수동으로 올린 것도 기록 (준비 화면 · 진행 목록의 '올렸어요')."""
    b = request.get_json(force=True) or {}
    with lock:
        jobs = read_json(DEPLOYS, [])
        if job_id == "new":
            item = sources.get(b.get("item_id", ""))
            plat = b.get("platform", "")
            if not item or plat not in platforms.BY_ID:
                return err("콘텐츠나 플랫폼이 올바르지 않습니다.", 404)
            jobs.append({"id": datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4], "item_id": item["id"],
                         "title": item["title"], "platform": plat, "platform_name": platforms.BY_ID[plat]["name"],
                         "target": b.get("target", ""), "finish": "직접 올림", "status": "published",
                         "result_url": (b.get("url") or "").strip(), "created": datetime.now().isoformat(timespec="seconds"), "log": ["직접 올렸다고 표시"]})
        else:
            for j in jobs:
                if j["id"] == job_id and b.get("status") in ("published", "failed"):
                    j["status"] = b["status"]
                    if b.get("url"):
                        j["result_url"] = b["url"].strip()
                    j.setdefault("log", []).append(f"{datetime.now():%H:%M} 직접 '{'게시됨' if b['status'] == 'published' else '실패'}'으로 표시")
                    # 에이전트 상태 파일보다 직접 표시가 우선
                    sf = STATUS_DIR / f"{job_id}.json"
                    st = read_json(sf, {})
                    st["status"] = b["status"]
                    if b.get("url"):
                        st["url"] = b["url"].strip()
                    write_json(sf, st)
        write_json(DEPLOYS, jobs)
    return jsonify(ok=True)


# ---------------- 자동 썸네일: 확인 · 문구/이미지 수정 · 다시 만들기 ----------------
def _auto_state(item_id):
    """지금 이 콘텐츠에 붙어 있는 썸네일(크기별)과 마지막 자동 디자인."""
    used = {}
    for t in thumbs.list_for(item_id):
        for slot in t["used_as"]:
            used.setdefault(slot, t)
    latest = max((t for t in used.values() if (t.get("design") or {}).get("auto")), key=lambda t: t["created"], default=None)
    sizes = []
    for slot, t in used.items():
        d = t.get("design") or {}
        sizes.append(d.get("slot") or {"thumb": "thumb:youtube" if t.get("preset") == "youtube" else "thumb:blog"}.get(slot, slot))
    return used, (latest or {}).get("design"), sizes


def _prev_design(item_id):
    d = _auto_state(item_id)[1]
    if not d:
        return ""
    return f"구성 {d.get('layout')} · 큰 글자 \"{d.get('headline', '').replace(chr(10), ' / ')}\" · 작은 글 \"{d.get('sub', '')}\" · 강조색 {d.get('color')} · 템플릿 {d.get('template') or '-'}"


def _thumb_jobs(item_id):
    return sorted((j for j in all_deploys() if j["item_id"] == item_id and j["platform"] == THUMB_PLATFORM), key=lambda j: j["created"])


@app.get("/api/autothumb")
def autothumb_get():
    item = sources.get(request.args.get("item", ""))
    if not item:
        return err("콘텐츠를 찾을 수 없습니다.", 404)
    used, design, sizes = _auto_state(item["id"])
    job = (_thumb_jobs(item["id"]) or [None])[-1]
    originals = [f["path"] for f in item.get("files", []) if f.get("role") in ("thumb", "image") and not f.get("custom")]
    if not originals and item.get("original_thumb"):
        originals = [item["original_thumb"]]
    return jsonify(images={s: {"url": t["url"], "id": t["id"], "auto": bool((t.get("design") or {}).get("auto"))} for s, t in used.items()},
                   design=design, sizes=sizes or (job or {}).get("slots") or ["thumb:blog"], job=job,
                   has_original=any(Path(o).is_file() for o in originals), layouts=list(thumbgen.LAYOUTS),
                   auto_ok=AUTO_THUMB)


def _bg_for(item, choice, design):
    """배경: current(지금 배경) · original(콘텐츠 원래 이미지) · data URL(내가 올린 사진)."""
    if choice and str(choice).startswith("data:image"):
        ext, raw = thumbs._decode(choice)
        if len(raw) > 15 * 1024 * 1024:
            raise ValueError("이미지가 너무 큽니다 (15MB 이하)")
        d = thumbs.THUMBS / thumbs._safe(item["id"]) / "assets"
        d.mkdir(parents=True, exist_ok=True)
        f = d / f"bg-{uuid.uuid4().hex[:8]}.{ext}"
        f.write_bytes(raw)
        return f
    if choice == "original":
        for f in item.get("files", []):
            if f.get("role") in ("thumb", "image") and not f.get("custom") and Path(f["path"]).is_file():
                return Path(f["path"])
        raise ValueError("콘텐츠에 원래 이미지가 없습니다. 사진을 올려 주세요.")
    bg = (design or {}).get("bg_file")
    if bg and Path(bg).is_file():
        return Path(bg)
    raise ValueError("지금 배경 이미지를 찾을 수 없습니다. 원래 이미지나 내 사진을 골라 주세요.")


def _autothumb_args(b):
    item = sources.get(b.get("item_id", ""))
    if not item:
        raise LookupError("콘텐츠를 찾을 수 없습니다.")
    _, design, sizes = _auto_state(item["id"])
    slots = thumbgen.parse_slots(b.get("slots") or sizes or ["thumb:blog"])
    bg = _bg_for(item, b.get("bg") or "current", design)
    return item, dict(bg_path=bg, headline=b.get("headline", ""), sub=(b.get("sub") or "")[:40], accent=(b.get("accent") or "")[:40],
                      layout=b.get("layout") or "big_left", color=b.get("color") or "#ffdd00", slots=slots,
                      template=(design or {}).get("template", ""))


@app.post("/api/autothumb/preview")
def autothumb_preview():
    import base64
    try:
        item, kw = _autothumb_args(request.get_json(force=True) or {})
        res = thumbgen.make(item["id"], check=True, **kw)
    except LookupError as e:
        return err(str(e), 404)
    except (ValueError, RuntimeError) as e:
        return err(str(e))
    return jsonify(images={s: "data:image/jpeg;base64," + base64.b64encode(v).decode() for s, v in res.items()})


@app.post("/api/autothumb/save")
def autothumb_save():
    b = request.get_json(force=True) or {}
    try:
        item, kw = _autothumb_args(b)
        res = thumbgen.make(item["id"], by="user", **kw)
    except LookupError as e:
        return err(str(e), 404)
    except (ValueError, RuntimeError) as e:
        return err(str(e))
    job = (_thumb_jobs(item["id"]) or [None])[-1]
    if job:
        _update_job(job["id"], note=f"직접 수정해 다시 붙임: {', '.join(res)} · {kw['layout']}")
    return jsonify(images={s: {"url": m["url"], "id": m["id"]} for s, m in res.items()})


@app.post("/api/autothumb/redo")
def autothumb_redo():
    """AI(크롬 · 제미나이 · 메타 AI)로 다시 만들기. 진행 중인 묶음의 썸네일 작업이면 그 작업을 다시 돌리고(배포는 계속 기다림), 아니면 새로."""
    b = request.get_json(force=True) or {}
    item = sources.get(b.get("item_id", ""))
    if not item:
        return err("콘텐츠를 찾을 수 없습니다.", 404)
    if not AUTO_THUMB:
        return err("AI 썸네일 제작은 크롬을 쓰는 PC(리눅스)에서만 됩니다.")
    note = (b.get("note") or "").strip()[:500]
    _, _, sizes = _auto_state(item["id"])
    job = (_thumb_jobs(item["id"]) or [None])[-1]
    if job and job["status"] in ACTIVE:
        return err("썸네일 작업이 이미 진행 중입니다.", 409)
    if job and job["status"] in ("review", "published", "failed", "check", "login_needed"):
        waiting_deploys = any(j.get("after") == job["id"] and j["status"] == "queued" for j in all_deploys())
        if waiting_deploys or job["status"] == "review":
            try:
                (STATUS_DIR / f"{job['id']}.json").unlink()
            except OSError:
                pass
            _update_job(job["id"], status="queued", approved=False, agent_id="", redo_note=note, prev_design=_prev_design(item["id"]),
                        attempt=job.get("attempt", 1) + 1, note="AI로 다시 만들기" + (f" — 요청: {note}" if note else ""))
            _wake.set()
            return jsonify(job_id=job["id"], reused=True)
    batch = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    slots = thumbgen.parse_slots(b.get("slots") or sizes or (job or {}).get("slots") or ["thumb:blog"])
    th = _thumb_job(item, slots, batch, note=note)
    with lock:
        jobs = read_json(DEPLOYS, [])
        jobs.append(th)
        write_json(DEPLOYS, jobs)
    _wake.set()
    return jsonify(job_id=th["id"], reused=False), 201


@app.post("/api/deploys/<job_id>/approve")
def approve_thumb(job_id):
    """「이대로 올리기」: 확인 대기 중인 썸네일을 승인 → 기다리던 배포 작업이 시작된다."""
    with lock:
        jobs = read_json(DEPLOYS, [])
        for j in jobs:
            if j["id"] == job_id and j.get("platform") == THUMB_PLATFORM:
                j["approved"] = True
                j.setdefault("log", []).append(f"{datetime.now():%H:%M} 썸네일 확인 — 배포 시작")
        write_json(DEPLOYS, jobs)
    _wake.set()
    return jsonify(ok=True)


@app.get("/api/board")
def board():
    """TV 현황판: 최근 배포 + 콘텐츠별 배포 수."""
    jobs = sorted(all_deploys(), key=lambda j: (j["created"], j.get("order", 0)), reverse=True)[:30]
    return jsonify(deploys=jobs, briefs=research.list_briefs(limit=8))


# ---------------- 메모지 (구글 드라이브 allaboutdeploy 폴더) ----------------
@app.post("/api/memo")
def memo_save():
    b = request.get_json(force=True) or {}
    title, body = (b.get("title") or "").strip(), b.get("body") or ""
    if not title:
        return err("제목을 입력해 주세요.")
    if not body.strip():
        return err("본문을 입력해 주세요.")
    if len(title) > 200 or len(body) > 200_000:
        return err("제목 또는 본문이 너무 깁니다.")
    if not MEMO_DIR.parent.is_dir():
        return err(f"구글 드라이브를 찾을 수 없습니다: {MEMO_DIR.parent} (Google Drive 데스크톱 앱 실행 여부 확인)", 500)
    MEMO_DIR.mkdir(exist_ok=True)
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", title)
    name = re.sub(r"\s+", " ", name).strip()[:80].strip(" .") or "메모"
    path, n = MEMO_DIR / f"{name}.md", 2
    while path.exists():  # 덮어쓰지 않고 번호를 붙인다
        path, n = MEMO_DIR / f"{name}_{n}.md", n + 1
    lines = [f"# {title}", "", f"- 작성: {datetime.now():%Y-%m-%d %H:%M}"]
    item = sources.get(b.get("item_id") or "") if b.get("item_id") else None
    if item:
        lines.append(f"- 콘텐츠: {item['title']} ({item['source']})")
    lines += ["", body.rstrip(), ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return jsonify(path=str(path), name=path.name)


# ---------------- TV로 보기 ----------------
@app.post("/api/tv/cast")
def tv_cast():
    b = request.get_json(force=True) or {}
    kind = b.get("kind")
    if kind == "brief" and not research.load(b.get("id", "")):
        return err("브리핑을 찾을 수 없습니다.", 404)
    if kind == "item" and not sources.get(b.get("id", "")):
        return err("콘텐츠를 찾을 수 없습니다.", 404)
    if kind not in ("brief", "item", "board"):
        return err("보낼 화면이 올바르지 않습니다.")
    return jsonify(tv.cast(kind, b.get("id")))


@app.get("/api/tv/state")
def tv_state():
    return jsonify(tv.state(request.remote_addr))


@app.get("/api/tv/info")
def tv_info():
    return jsonify(tv.info())


@app.post("/api/tv/setup")
def tv_setup():
    try:
        tv.run_setup()
    except RuntimeError as e:
        return err(str(e))
    return jsonify(ok=True)


@app.get("/api/tv/devices")
def tv_devices_list():
    return jsonify(tv_devices.discover())


@app.post("/api/tv/connect")
def tv_connect():
    dev = (request.get_json(force=True) or {}).get("device") or {}
    if not re.match(r"^\d{1,3}(\.\d{1,3}){3}$", dev.get("ip", "")):
        return err("TV IP 주소가 올바르지 않습니다 (예: 192.168.0.23).")
    return jsonify(tv_devices.start_connect(dev))


@app.get("/api/tv/connect/<cid>")
def tv_connect_status(cid):
    job = tv_devices.get_connect(cid)
    return jsonify(job) if job else err("연결 작업을 찾을 수 없습니다.", 404)


@app.post("/api/tv/mirror")
def tv_mirror():
    try:
        tv.open_mirroring()
    except RuntimeError as e:
        return err(str(e))
    return jsonify(ok=True)


# ---------------- 홈페이지 게시 (GitHub 저장소 → Render) ----------------
def _home_jobs(s):
    full = homepage.full_of(s)
    jobs = [j for j in all_deploys() if j.get("platform") == HOME_PLATFORM and j["item_id"] == f"github:{full}"]
    jobs.sort(key=lambda j: j["created"], reverse=True)
    # 에이전트가 남긴 Render 주소를 저장소 기록에 옮긴다 → 다음부터는 브랜치에 올리기만 하면 됨
    done = next((j for j in jobs if j["status"] == "published" and (j.get("result_url") or "").startswith("https://")), None)
    if done and homepage.read(s, "site.json", {}).get("render_url") != done["result_url"]:
        homepage.set_render_url(s, done["result_url"])
    return jobs


def _home_state(s):
    info = homepage.fetch_repo(homepage.full_of(s))
    jobs = _home_jobs(s)  # 먼저 — Render 주소를 site.json 에 옮긴 뒤 읽는다
    return {"slug": s, "repo": {k: v for k, v in info.items() if k not in ("readme_md", "readme_html")},
            "has_readme": bool(info.get("readme_html")), "design": homepage.get_design(s),
            "site": homepage.read(s, "site.json", {}), "jobs": jobs[:10], "branch": homepage.BRANCH}


def _home_call(fn):
    try:
        return fn()
    except ValueError as e:
        return err(str(e))
    except Exception as e:  # 네트워크 · GitHub · git
        return err(f"{type(e).__name__}: {e}"[:600], 502)


@app.get("/api/homepage/repos")
def home_repos():
    return _home_call(lambda: jsonify(homepage.list_repos()))


@app.get("/api/homepage/styles")
def home_styles():
    return jsonify(homepage.styles())


@app.post("/api/homepage/open")
def home_open():
    """{"repo": "owner/repo" 또는 GitHub 주소}"""
    b = request.get_json(force=True) or {}
    return _home_call(lambda: jsonify(_home_state(homepage.slug(homepage.parse_repo(b.get("repo", ""))))))


@app.get("/api/homepage/<s>")
def home_get(s):
    return _home_call(lambda: jsonify(_home_state(s)))


@app.post("/api/homepage/<s>/refresh")
def home_refresh(s):
    def go():
        homepage.fetch_repo(homepage.full_of(s), refresh=True)
        return jsonify(_home_state(s))
    return _home_call(go)


@app.post("/api/homepage/<s>/design")
def home_design(s):
    b = request.get_json(force=True) or {}
    return _home_call(lambda: jsonify(design=homepage.save_design(s, b)))


@app.post("/api/homepage/<s>/image")
def home_image(s):
    b = request.get_json(force=True) or {}
    return _home_call(lambda: jsonify(design=homepage.save_image(s, b.get("image", ""))))


@app.delete("/api/homepage/<s>/image")
def home_image_del(s):
    return _home_call(lambda: jsonify(design=homepage.clear_image(s)))


@app.get("/homepage/preview/<s>/")
def home_preview(s):
    return _home_call(lambda: (homepage.build_html(s), 200, {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}))


@app.get("/homepage/preview/<s>/<name>")
def home_preview_file(s, name):
    try:
        img = homepage.image_path(s)
    except ValueError:
        abort(404)
    if not img or img.name != name:
        abort(404)
    return send_file(img, max_age=0)


@app.post("/api/homepage/<s>/publish")
def home_publish(s):
    """만든 페이지를 저장소의 homepage 브랜치에 올리고, Render 연결이 필요하면 크롬 에이전트를 띄운다.
    {"reconnect": true} 면 Render 주소가 있어도 에이전트로 다시 확인."""
    b = request.get_json(force=True) or {}

    def go():
        full = homepage.full_of(s)
        item_id = f"github:{full}"
        if any(j["status"] in ACTIVE for j in _home_jobs(s)):
            return err("이 저장소의 게시 작업이 이미 진행 중입니다.", 409)
        res = homepage.push(s)
        site = homepage.read(s, "site.json", {})
        batch = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        job_id = f"{batch}-hp"
        now = datetime.now()
        pushed = (f"{now:%H:%M} {homepage.BRANCH} 브랜치에 올림 (커밋 {res['commit']}{', 새 브랜치' if res['new_branch'] else ''}"
                  f"{'' if res['changed'] else ', 바뀐 것 없음'})")
        job = {"id": job_id, "batch": batch, "order": 0, "item_id": item_id, "title": full, "platform": HOME_PLATFORM,
               "platform_name": "🌐 홈페이지 (Render)", "finish": "Render 무료 정적 사이트", "target": res["branch_url"],
               "created": now.isoformat(timespec="seconds"), "log": [pushed]}
        if site.get("render_url") and not b.get("reconnect"):
            job.update(mode="auto", status="published", result_url=site["render_url"],
                       log=job["log"] + [f"{now:%H:%M} Render 자동 배포가 브랜치를 받아 1~3분 안에 다시 게시합니다"])
        else:
            pkg_path = PACKAGES / f"{job_id}.json"
            write_json(pkg_path, {"repo": full, "repo_url": f"https://github.com/{full}", "branch": homepage.BRANCH,
                                  "branch_url": res["branch_url"], "commit": res["commit"], "site_name": homepage.site_name(s),
                                  "render_url": site.get("render_url", ""), "publish_dir": ".", "build_command": ""})
            job.update(mode="agent", status="queued", package=str(pkg_path),
                       log=job["log"] + [f"{now:%H:%M} 크롬(Claude in Chrome)으로 Render 연결을 시작합니다"])
        with lock:
            jobs = read_json(DEPLOYS, [])
            jobs.append(job)
            write_json(DEPLOYS, jobs)
        _wake.set()
        return jsonify(job=job, push=res), 201
    return _home_call(go)


def port_in_use(port):
    import socket
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


if __name__ == "__main__":
    if port_in_use(PORT):
        print(f"\n[중단] {PORT} 포트에서 이미 다른 서버가 실행 중입니다. 기존 'ALLABOUTDEPLOY server' 창을 닫고 다시 실행하세요.\n")
        raise SystemExit(1)
    print(f"ALLABOUTDEPLOY → http://127.0.0.1:{PORT}  (메모 저장: {MEMO_DIR}, 동시 업로드 {PARALLEL}개)")
    threading.Thread(target=_queue_worker, daemon=True).start()
    # 0.0.0.0 = 같은 와이파이의 TV에서 /tv 를 열 수 있게. 다른 기기는 보기 전용 주소만 허용(guard).
    app.run(host=os.getenv("HOST", "0.0.0.0"), port=PORT, debug=False, threaded=True)
