"""배포 전 정보 수집 → 하나의 '배포 브리핑'으로 통합.

1) 제미나이 + 구글 검색: 고른 플랫폼들의 최신 업로드 규정 · 잘 되는 형식 · 이 주제의 웹 반응
2) 제미나이 + 유튜브: 같은 주제의 인기 영상 (제목 · 해시태그 · 길이) — 상위 영상은 제미나이가 직접 보고 요약
3) ego 브라우저 → meta.ai: 스레드 · 인스타그램 · 페이스북에서 이 주제에 대해 오가는 이야기
4) Claude(ANTHROPIC_API_KEY, 없으면 제미나이)가 1~3을 합쳐 플랫폼별 제목 · 설명 · 해시태그 · 올릴 시간 · 주의점을 만든다

브리핑은 data/briefs/<id>.json 에 저장. 단계마다 상태를 남겨 화면이 진행 상황을 보여 준다.
"""
import json
import os
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

import requests

import platforms

ROOT = Path(__file__).resolve().parent
BRIEFS = ROOT / "data" / "briefs"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
YT_RE = re.compile(r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/)|youtu\.be/)([\w-]{11})")
ID_RE = re.compile(r"^[0-9]{8}-[0-9]{6}-[0-9a-f]{4}$")
_lock = threading.Lock()


# ---------------- 저장 ----------------
def _path(bid):
    return BRIEFS / f"{bid}.json"


def load(bid):
    if not ID_RE.match(bid or ""):
        return None
    try:
        return json.loads(_path(bid).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _save(brief):
    BRIEFS.mkdir(parents=True, exist_ok=True)
    with _lock:
        tmp = _path(brief["id"]).with_suffix(".tmp")
        tmp.write_text(json.dumps(brief, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(_path(brief["id"]))


def list_briefs(item_id=None, limit=30):
    out = []
    for f in sorted(BRIEFS.glob("*.json"), reverse=True) if BRIEFS.is_dir() else []:
        try:
            b = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if item_id and b.get("item_id") != item_id:
            continue
        out.append({k: b.get(k) for k in ("id", "item_id", "title", "status", "created", "platforms")})
        if len(out) >= limit:
            break
    return out


def latest_for(item_id):
    for b in list_briefs(item_id, limit=5):
        if b["status"] == "done":
            return load(b["id"])
    return None


# ---------------- 제미나이 ----------------
def _gemini(parts, grounded=False, timeout=180):
    import gemini_gate as gate
    # 글 · 조사는 무료 키로만 (gemini_gate.py). 무료 키를 아직 안 넣었으면 대시보드 승인을 받는다
    try:
        key = gate.text_key("allaboutdeploy", "정보 수집 · 썸네일 아이디어")
    except (gate.NeedApproval, gate.NoKey) as e:
        raise RuntimeError(str(e)) from None
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
    if gate.is_paid_model(model):  # .env 로 유료 모델을 골라 두었어도 무료 모델로
        model = "gemini-flash-latest"
    body = {"contents": [{"parts": parts}]}
    if grounded:
        body["tools"] = [{"google_search": {}}]
    r = requests.post(GEMINI.format(model=model), params={"key": key}, json=body, timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f"제미나이 오류 {r.status_code}: {r.text[:200]}")
    cand = (r.json().get("candidates") or [{}])[0]
    text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    srcs = [{"title": c["web"].get("title", ""), "url": c["web"].get("uri", "")}
            for c in cand.get("groundingMetadata", {}).get("groundingChunks", []) if "web" in c]
    return text, srcs


def _json_in(text, kind="["):
    """글 속의 JSON. '{' 는 처음 나오는 객체, '[' 는 마지막으로 나오는 '객체 배열'(질문에 넣은 예시 형식은 제외).
    정규식으로 처음 [ 부터 마지막 ] 까지 잡으면 화면의 다른 글자가 섞여 실패하므로 위치마다 디코딩해 본다."""
    text = (text or "").replace("```json", "").replace("```", "")
    dec = json.JSONDecoder()
    found = None
    i = text.find(kind)
    while i != -1:
        try:
            val, end = dec.raw_decode(text, i)
        except json.JSONDecodeError:
            i = text.find(kind, i + 1)
            continue
        if kind == "{" and isinstance(val, dict):
            return val
        if kind == "[" and isinstance(val, list) and all(isinstance(x, dict) for x in val):
            if not any("|" in str(x.get("platform", "")) for x in val):  # 질문 속 예시 형식
                found = val
        i = text.find(kind, end if isinstance(val, (list, dict)) else i + 1)
    return found


def _about(item):
    return f"'{item['title']}' ({platforms.KIND_LABEL.get(item['kind'], item['kind'])}, 주제: {item.get('topic') or item.get('description', '')[:80]})"


def web_research(item, plat_names):
    today = datetime.now().strftime("%Y-%m-%d")
    prompt = (
        f"오늘은 {today}. 나는 {_about(item)} 콘텐츠를 {', '.join(plat_names)} 에 올리려고 한다. 구글 검색으로 최신 정보를 찾아 한국어로 답해:\n"
        "1. 플랫폼별 최근(가장 최근 6개월) 업로드 규정 변경 · 길이/크기 제한 · AI 생성 콘텐츠 표시 규정\n"
        "2. 이 주제와 형식에서 요즘 잘 되는 제목 · 썸네일 · 해시태그 패턴\n"
        "3. 이 주제에 대한 최근 뉴스 · 블로그 반응 (날짜와 함께)\n"
        "4. 한국 기준 플랫폼별 올리기 좋은 요일 · 시간대 (근거가 있으면 출처와 함께)\n"
        "확인되지 않은 내용은 '확인 안 됨'이라고 적고 지어내지 마."
    )
    text, srcs = _gemini([{"text": prompt}], grounded=True)
    return {"text": text.strip(), "sources": srcs[:12]}


def youtube_research(item, limit=5, deep=2):
    prompt = (
        f"유튜브에서 {_about(item)} 와 비슷한 주제의 영상을 최근 · 조회수 많은 순으로 {limit}개 찾아줘. 실제 존재하는 youtube.com 주소만. "
        'JSON 배열로만 답해: [{"title":"","url":"","channel":"","date":"","views":"","why":"잘 된 이유 한 줄","tags":["#..."]}]'
    )
    text, _ = _gemini([{"text": prompt}], grounded=True)
    vids = [v for v in (_json_in(text) or []) if isinstance(v, dict) and YT_RE.search(v.get("url", ""))][:limit]

    def look(v):
        try:
            t, _ = _gemini([{"file_data": {"file_uri": v["url"]}}, {"text":
                "이 영상의 첫 5초 훅, 구성(장면 순서), 제목·자막 스타일, 끝맺음(구독 유도 등)을 한국어 불릿 4~6개로. 본 것만 적어."}], timeout=240)
            return t.strip()
        except Exception:
            return ""

    with ThreadPoolExecutor(max_workers=max(1, deep)) as ex:
        looks = list(ex.map(look, vids[:deep]))
    for i, v in enumerate(vids):
        v["analysis"] = looks[i] if i < len(looks) else ""
    return vids


# ---------------- 메타 AI (ego 브라우저) ----------------
META_URL = os.getenv("META_AI_URL", "https://www.meta.ai/")
# textarea 는 화면이 뜨기 전 자리표시(보이지 않음)라 실제 입력창(contenteditable)을 먼저 찾는다
INPUT_SELECTORS = ["div[contenteditable='true'][role='textbox']", "div[contenteditable='true']", "textarea"]
GATE_TEXTS = ("생년월일을 입력", "Enter your birthday", "로그인하여 계속", "Log in to continue")


WORK_NAME = "작업용 ego 창" if os.name == "nt" else "작업용 크롬 창(9222)"


def ego_alive():
    cdp = os.getenv("EGO_CDP_URL", "http://127.0.0.1:9222")
    try:
        return requests.get(cdp.rstrip("/") + "/json/version", timeout=1.5).ok
    except requests.RequestException:
        return False


def meta_prompt(item):
    return (
        f"스레드(Threads) · 인스타그램 · 페이스북에서 {_about(item)} 와 관련해 최근 사람들이 올린 게시물과 반응을 웹 검색으로 찾아줘. "
        "게시물마다 플랫폼, 작성자, 주소, 내용 요약, 많이 쓰인 해시태그를 적어. 실제로 찾은 것만, 못 찾았으면 빈 배열. "
        '다른 말 없이 JSON 배열로만: [{"platform":"threads|instagram|facebook","author":"","url":"","summary":"","hashtags":["#.."]}]'
    )


WORK_CHROME_PROFILE = Path(__file__).resolve().parent / ".chrome-profile"


def start_work_chrome(wait=12):
    """리눅스: 작업용 크롬 창(원격 디버깅 9222, 전용 프로필 .chrome-profile)을 띄운다. 윈도우는 start.bat 이 ego 를 띄운다.
    크롬은 기본 프로필에서 원격 디버깅을 막으므로 전용 프로필을 쓴다 → 처음 한 번 그 창에서 meta.ai 로그인이 필요하다."""
    if os.name == "nt" or ego_alive():
        return ego_alive()
    import shutil
    import subprocess
    import time
    exe = next((shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser") if shutil.which(n)), None)
    if not exe:
        return False
    port = os.getenv("EGO_CDP_URL", "http://127.0.0.1:9222").rstrip("/").rsplit(":", 1)[-1]
    subprocess.Popen([exe, f"--remote-debugging-port={port}", f"--user-data-dir={WORK_CHROME_PROFILE}",
                      "--no-first-run", "--no-default-browser-check", META_URL],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(wait * 2):
        time.sleep(0.5)
        if ego_alive():
            return True
    return False


def meta_research(item, timeout=150):
    if not ego_alive() and not start_work_chrome():
        raise RuntimeError("ego 브라우저(원격 디버깅 9222)가 꺼져 있습니다. start.bat 이 여는 작업용 ego 창을 켜 두세요." if os.name == "nt"
                           else "작업용 크롬(원격 디버깅 9222)을 띄우지 못했습니다. google-chrome 이 설치돼 있는지 확인하세요.")
    from playwright.sync_api import sync_playwright

    prompt = meta_prompt(item)
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(os.getenv("EGO_CDP_URL", "http://127.0.0.1:9222"))
        ctx = browser.contexts[0] if browser.contexts else browser.new_context()
        page = ctx.new_page()
        try:
            page.goto(META_URL, wait_until="domcontentloaded", timeout=60000)
            box = None
            for sel in INPUT_SELECTORS:
                try:
                    loc = page.locator(sel).last
                    loc.wait_for(state="visible", timeout=15000)
                    box = loc
                    break
                except Exception:
                    continue
            if box is None:
                raise RuntimeError(f"meta.ai 입력창을 찾지 못했습니다. {WORK_NAME}에서 meta.ai 로그인 상태를 확인하세요.")
            box.click()
            page.keyboard.insert_text(prompt)
            page.keyboard.press("Enter")
            deadline, last, stable = time.time() + timeout, None, 0
            while time.time() < deadline:
                time.sleep(2)
                for t in GATE_TEXTS:
                    if page.get_by_text(t).count():
                        raise RuntimeError(f"meta.ai 첫 사용 설정(생년월일·로그인)이 필요합니다. {WORK_NAME}에서 한 번 해 주세요.")
                main = page.locator("main")
                body = (main.first.inner_text() if main.count() else page.inner_text("body")).replace(prompt, "")
                posts = _json_in(body)
                if posts is not None and body == last:
                    stable += 1
                    if stable >= 3:
                        return [x for x in posts if isinstance(x, dict)]
                else:
                    stable = 0
                last = body
            raise RuntimeError("meta.ai 응답을 시간 안에 받지 못했습니다.")
        finally:
            page.close()  # 사용자의 브라우저는 닫지 않는다


def parse_manual_meta(text):
    out = []
    for block in re.split(r"\n\s*\n", text or ""):
        block = block.strip()
        if block:
            url = (re.search(r"https?://\S+", block) or [""])[0]
            plat = "instagram" if "instagram" in url else "facebook" if "facebook" in url else "threads"
            out.append({"platform": plat, "author": "", "url": url, "summary": block.replace(url, "").strip()[:800], "manual": True})
    return out


# ---------------- 통합 (Claude) ----------------
SCHEMA = """{
 "headline": "이 콘텐츠 배포 전략 한 줄",
 "summary": "수집한 자료에서 나온 핵심 3~4문장",
 "platforms": [
  {"platform": "<플랫폼 id>", "name": "", "title": "그 플랫폼용 제목", "description": "그대로 붙여넣을 설명/캡션",
   "hashtags": ["#.."], "best_time": "올리기 좋은 때와 근거", "format_tips": ["형식 · 길이 · 썸네일 팁"],
   "warnings": ["규정 · 저작권 · AI 표시 · 광고 고지 등 주의"], "priority": 1}
 ],
 "social_pulse": ["스레드·인스타·페이스북에서 보인 반응 요약 (출처 플랫폼 표시)"],
 "youtube_patterns": ["비슷한 유튜브 영상에서 공통으로 잘 된 점"],
 "checklist": ["올리기 전 마지막 확인 항목"]
}"""


def _synth_prompt(item, plats, web, yt, meta):
    plat_lines = "\n".join(f"- {p['id']}: {p['name']} (방식 {p['mode']})" for p in plats)
    return (
        "너는 1인 크리에이터의 배포 담당자다. 아래 콘텐츠를 여러 플랫폼에 올리기 전에 모은 자료를 합쳐, 플랫폼마다 바로 붙여넣을 수 있는 문구와 전략을 만든다.\n"
        "규칙: 자료에 없는 사실 · 수치는 만들지 않는다. 플랫폼 규정이 자료에서 확인되지 않으면 warnings 에 '확인 필요'로 적는다. "
        "AI 생성 콘텐츠면 각 플랫폼의 AI 표시 의무를 warnings 에 넣는다. 쿠팡 파트너스면 고지 문구를 description 끝에 넣는다. "
        "말투는 한국어 존댓말, 과장 · 낚시성 표현 금지. priority 는 이 콘텐츠에 가장 맞는 플랫폼이 1.\n\n"
        f"## 콘텐츠\n종류: {platforms.KIND_LABEL.get(item['kind'])}\n제목: {item['title']}\n주제: {item.get('topic', '')}\n"
        f"설명: {item.get('description', '')[:1500]}\n해시태그: {' '.join(item.get('hashtags', []))}\n"
        f"본문 앞부분: {item.get('body', '')[:2500]}\nAI 생성 여부: {'예' if item.get('ai_generated') or item['source'] in ('makemusic', 'makeshort', 'higsmake', 'makelong') else '모름'}\n\n"
        f"## 올릴 플랫폼\n{plat_lines}\n\n"
        f"## 1. 웹 검색 (제미나이)\n{(web or {}).get('text', '(없음)')[:6000]}\n출처: {json.dumps((web or {}).get('sources', []), ensure_ascii=False)[:2000]}\n\n"
        f"## 2. 비슷한 유튜브 영상\n{json.dumps(yt or [], ensure_ascii=False)[:5000]}\n\n"
        f"## 3. 스레드 · 인스타그램 · 페이스북 (메타 AI)\n{json.dumps(meta or [], ensure_ascii=False)[:5000]}\n\n"
        f"출처 주소는 적지 마(따로 붙인다). 다른 말 없이 아래 형식의 JSON 객체 하나로만 답해.\n{SCHEMA}"
    )


def synthesize(item, plats, web, yt, meta):
    prompt = _synth_prompt(item, plats, web, yt, meta)
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        client = anthropic.Anthropic()
        msg = client.messages.create(model=os.getenv("CLAUDE_MODEL", "claude-opus-5-5"), max_tokens=16000,
                                     messages=[{"role": "user", "content": prompt}])
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        engine = "Claude"
    else:
        text, _ = _gemini([{"text": prompt}], timeout=240)
        engine = "Gemini (ANTHROPIC_API_KEY 없음)"
    data = _json_in(text, "{")
    if not isinstance(data, dict):
        raise RuntimeError("통합 결과를 JSON으로 읽지 못했습니다: " + text[:200])
    data["engine"] = engine
    # 출처는 모델에게 베끼게 하지 않고(긴 주소 때문에 답이 잘림) 수집 단계의 실제 출처를 붙인다
    srcs = list((web or {}).get("sources", []))
    srcs += [{"title": f"유튜브 · {v.get('title', '')}", "url": v.get("url", "")} for v in (yt or [])]
    srcs += [{"title": f"{m.get('platform', '')} · {m.get('author', '')}", "url": m.get("url", "")} for m in (meta or []) if m.get("url")]
    data["sources"] = srcs
    return data


# ---------------- 실행 ----------------
STEPS = [("web", "제미나이 웹검색"), ("youtube", "제미나이 유튜브"), ("meta", "메타 AI (스레드·인스타·페북)"), ("synth", "Claude 통합")]


def start(item, plat_ids, use_meta=True, manual_meta=""):
    bid = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    plats = [platforms.BY_ID[p] for p in plat_ids if p in platforms.BY_ID]
    brief = {
        "id": bid, "item_id": item["id"], "title": item["title"], "kind": item["kind"], "thumb": item.get("thumb", ""),
        "platforms": [p["id"] for p in plats], "status": "running", "created": datetime.now().isoformat(timespec="seconds"),
        "steps": {k: {"label": label, "status": "waiting"} for k, label in STEPS}, "raw": {}, "result": None,
    }
    if not use_meta and not manual_meta.strip():
        brief["steps"]["meta"]["status"] = "skipped"
    _save(brief)
    threading.Thread(target=_run, args=(brief, item, plats, use_meta, manual_meta), daemon=True).start()
    return brief


def _step(brief, key, fn):
    brief["steps"][key]["status"] = "running"
    _save(brief)
    t0 = time.time()
    try:
        out = fn()
        brief["steps"][key].update(status="done", secs=round(time.time() - t0))
        return out
    except Exception as e:
        brief["steps"][key].update(status="error", error=str(e)[:400], secs=round(time.time() - t0))
        return None
    finally:
        _save(brief)


def _run(brief, item, plats, use_meta, manual_meta):
    names = [p["name"] for p in plats] or ["여러 플랫폼"]
    with ThreadPoolExecutor(max_workers=3) as ex:
        f_web = ex.submit(_step, brief, "web", lambda: web_research(item, names))
        f_yt = ex.submit(_step, brief, "youtube", lambda: youtube_research(item))
        if use_meta:
            f_meta = ex.submit(_step, brief, "meta", lambda: meta_research(item) + parse_manual_meta(manual_meta))
        web, yt = f_web.result(), f_yt.result()
        meta = f_meta.result() if use_meta else None
    if not use_meta and manual_meta.strip():
        meta = _step(brief, "meta", lambda: parse_manual_meta(manual_meta))
    if use_meta and meta is None and manual_meta.strip():
        meta = parse_manual_meta(manual_meta)
    brief["raw"] = {"web": web, "youtube": yt, "meta": meta}
    result = _step(brief, "synth", lambda: synthesize(item, plats, web, yt, meta))
    brief["result"] = result
    brief["status"] = "done" if result else "failed"
    brief["finished"] = datetime.now().isoformat(timespec="seconds")
    _save(brief)
