"""썸네일 제작 — 저장 · 콘텐츠에 붙이기 · 참고 자료 · 제미나이 조사/배경 생성.

- 화면(static/thumb.js)이 캔버스로 만든 이미지를 data/thumbs/<콘텐츠>/<시각>.jpg 로 저장하고,
  다시 고칠 수 있게 디자인(레이어 JSON)도 같이 저장한다.
- '이 콘텐츠 썸네일로 쓰기'를 하면 data/thumbs/index.json 에 기록 → sources.collect() 가 콘텐츠의
  files(role=thumb · cover)와 미리보기 thumb 를 이 이미지로 바꾼다 → 배포 에이전트가 이 파일을 올린다.
- 참고 자료: templitselec 프로젝트(data/sites.json · pool.json · structures.json)의 썸네일 자료.
- 제미나이: 구글 검색(요즘 썸네일 경향) + 유튜브 인기 영상 썸네일을 직접 보고 문구·배치 추천, 배경 이미지 생성.
"""
import base64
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

import research

ROOT = Path(__file__).resolve().parent
THUMBS = ROOT / "data" / "thumbs"
INDEX = THUMBS / "index.json"
# 윈도우 C:\Users\T470\templitselec · 리눅스 ~/templitselec (홈 폴더 기준, 환경변수로 바꿀 수 있음)
TEMPLIT = Path(os.getenv("TEMPLITSELEC_DIR") or Path(os.getenv("ALLABOUT_HOME") or Path.home()) / "templitselec")
SLOTS = ("thumb", "cover", "feed")  # thumb = 가로 대표 이미지, cover = 세로(숏폼·릴스) 커버, feed = 인스타·스레드 4:5
DATA_URL = re.compile(r"^data:image/(png|jpeg|jpg|webp);base64,(.+)$", re.S)
_lock = threading.Lock()
_jobs = {}


def _safe(item_id):
    return re.sub(r"[^0-9A-Za-z가-힣._-]+", "_", item_id)[:120] or "item"


def _read(path, default):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def url_for(path):
    return "/thumbs/" + Path(path).resolve().relative_to(THUMBS.resolve()).as_posix()


def file_path(rel):
    p = (THUMBS / rel).resolve()
    try:
        p.relative_to(THUMBS.resolve())
    except ValueError:
        return None
    return p if p.is_file() else None


def _decode(data_url):
    m = DATA_URL.match(data_url or "")
    if not m:
        raise ValueError("이미지 형식이 아닙니다 (png · jpg · webp)")
    return ("jpg" if m.group(1) in ("jpeg", "jpg") else m.group(1)), base64.b64decode(m.group(2))


# ---------------- 저장 · 목록 · 적용 ----------------
def save(item_id, image, design, preset, use_as=None, name=""):
    """image: 캔버스 data URL. design 안의 data URL 이미지(올린 사진 · 생성 배경)는 파일로 떼어 내 주소로 바꾼다."""
    ext, raw = _decode(image)
    if len(raw) > 15 * 1024 * 1024:
        raise ValueError("이미지가 너무 큽니다 (15MB 이하)")
    d = THUMBS / _safe(item_id)
    d.mkdir(parents=True, exist_ok=True)
    stem = datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    img = d / f"{stem}.{ext}"
    img.write_bytes(raw)

    def detach(node):
        if isinstance(node, dict):
            for k, v in list(node.items()):
                if k == "src" and isinstance(v, str) and v.startswith("data:image"):
                    try:
                        e, b = _decode(v)
                    except ValueError:
                        node[k] = ""
                        continue
                    f = d / "assets" / f"{uuid.uuid4().hex[:10]}.{e}"
                    f.parent.mkdir(exist_ok=True)
                    f.write_bytes(b)
                    node[k] = url_for(f)
                else:
                    detach(v)
        elif isinstance(node, list):
            for v in node:
                detach(v)

    design = design if isinstance(design, dict) else {}
    detach(design)
    meta = {"id": stem, "item_id": item_id, "name": (name or "")[:80], "preset": preset, "created": datetime.now().isoformat(timespec="seconds"),
            "file": str(img), "url": url_for(img), "size": len(raw), "design": design}
    _write(d / f"{stem}.json", meta)
    if use_as in SLOTS:
        use(item_id, stem, use_as)
    return meta


def list_for(item_id):
    d = THUMBS / _safe(item_id)
    idx = _read(INDEX, {}).get(item_id, {})
    out = []
    for f in sorted(d.glob("*.json"), reverse=True) if d.is_dir() else []:
        if f.name == "ideas.json":
            continue
        m = _read(f, None)
        if not m or not Path(m.get("file", "")).is_file():
            continue
        m["used_as"] = [s for s in SLOTS if idx.get(s) == m["file"]]
        out.append(m)
    return out


def get(item_id, tid):
    if not re.match(r"^[0-9-]+[0-9a-f]{4}$", tid or ""):
        return None
    return _read(THUMBS / _safe(item_id) / f"{tid}.json", None)


def use(item_id, tid, slot):
    m = get(item_id, tid)
    if not m or slot not in SLOTS:
        raise ValueError("썸네일을 찾을 수 없습니다.")
    with _lock:
        idx = _read(INDEX, {})
        idx.setdefault(item_id, {})[slot] = m["file"]
        _write(INDEX, idx)
    return m


def unuse(item_id, slot):
    with _lock:
        idx = _read(INDEX, {})
        idx.get(item_id, {}).pop(slot, None)
        if item_id in idx and not idx[item_id]:
            del idx[item_id]
        _write(INDEX, idx)


def delete(item_id, tid):
    m = get(item_id, tid)
    if not m:
        return
    for s in SLOTS:
        if _read(INDEX, {}).get(item_id, {}).get(s) == m["file"]:
            unuse(item_id, s)
    for p in (Path(m["file"]), THUMBS / _safe(item_id) / f"{tid}.json"):
        try:
            p.unlink()
        except OSError:
            pass


def apply(items):
    """sources.collect() 결과에 직접 만든 썸네일을 덮어쓴다 (원본 파일은 그대로)."""
    idx = _read(INDEX, {})
    for i in items:
        sel = idx.get(i["id"])
        if not sel:
            continue
        i["original_thumb"] = i.get("thumb", "")
        for slot in SLOTS:
            p = Path(sel.get(slot) or "")
            if not sel.get(slot) or not p.is_file():
                continue
            files = [f for f in i.get("files", []) if f.get("role") != slot]
            files.append({"role": slot, "path": str(p), "name": p.name, "size": p.stat().st_size, "custom": True})
            i["files"] = files
            if slot == "thumb" or not sel.get("thumb"):
                i["thumb"] = url_for(p)
        i["custom_thumb"] = True
    return items


# ---------------- templitselec 참고 자료 ----------------
FALLBACK_SITES = [
    {"id": "canva-ko-thumbnail", "name": "Canva 유튜브 썸네일 템플릿", "url": "https://www.canva.com/ko_kr/templates/s/thumbnail/", "desc": "한국어로 검색되는 캔바 썸네일 템플릿", "free": "부분무료"},
    {"id": "miricanvas", "name": "미리캔버스", "url": "https://www.miricanvas.com/", "desc": "한국형 디자인 툴. 유튜브 썸네일 템플릿", "free": "부분무료"},
    {"id": "noonnu", "name": "눈누 (무료 한글 폰트)", "url": "https://noonnu.cc/", "desc": "상업적 이용 가능한 한글 폰트", "free": "무료"},
]
THUMB_WORDS = ("썸네일", "thumbnail", "폰트", "커버")


def references():
    sites, tips = [], []
    for name in ("sites.json", "pool.json"):
        for s in (_read(TEMPLIT / "data" / name, {}) or {}).get("sites", []):
            text = f"{s.get('category', '')} {s.get('name', '')} {s.get('desc', '')}".lower()
            if s.get("category") == "thumbnail" or any(w in text for w in THUMB_WORDS):
                if not any(x["id"] == s.get("id") for x in sites):
                    img = next((f for f in (TEMPLIT / "assets" / "thumbs").glob(f"{s.get('id')}.*")), None) if s.get("id") else None
                    sites.append({k: s.get(k, "") for k in ("id", "name", "url", "desc", "free", "category")}
                                 | {"image": f"/templit/{img.name}" if img else "", "pool": name == "pool.json"})
    for st in (_read(TEMPLIT / "data" / "structures.json", {}) or {}).get("structures", []):
        bits = [x["detail"] for x in st.get("steps", []) if "썸네일" in x.get("label", "") + x.get("detail", "")]
        if "썸네일" in st.get("tip", ""):
            bits.append(st["tip"])
        for b in bits:
            tips.append({"format": st.get("format", ""), "from": st.get("name", ""), "tip": b, "url": st.get("source_url", "")})
    sites.sort(key=lambda s: (s["category"] != "thumbnail", not s["image"], s["pool"]))
    return {"found": (TEMPLIT / "data").is_dir(), "dir": str(TEMPLIT), "sites": sites or FALLBACK_SITES, "tips": tips}


def templit_image(name):
    base = (TEMPLIT / "assets" / "thumbs").resolve()
    p = (base / name).resolve()
    try:
        p.relative_to(base)
    except ValueError:
        return None
    return p if p.is_file() else None


# ---------------- 제미나이: 조사 · 추천 ----------------
def _yt_id(url):
    m = research.YT_RE.search(url or "")
    return m.group(1) if m else ""


def _thumb_bytes(vid):
    for size in ("maxresdefault", "hqdefault"):
        try:
            r = requests.get(f"https://i.ytimg.com/vi/{vid}/{size}.jpg", timeout=15)
            if r.ok and len(r.content) > 3000:  # 없는 maxres 는 작은 회색 이미지
                return r.content
        except requests.RequestException:
            pass
    return None


def _ideas_run(job, item, preset):
    about = research._about(item)
    shape = {"youtube": "16:9 유튜브 썸네일", "shorts": "9:16 숏폼·릴스 커버", "square": "1:1 인스타 피드", "portrait": "4:5 인스타 피드", "blog": "블로그 대표 이미지(1.91:1)"}.get(preset, "16:9 유튜브 썸네일")
    try:
        job["step"] = "구글 검색 · 유튜브에서 비슷한 인기 영상 찾는 중"

        def web():
            t, s = research._gemini([{"text": (
                f"오늘은 {datetime.now():%Y-%m-%d}. 구글 검색으로 최신 자료를 찾아 한국어로 답해: {about} 콘텐츠의 {shape}를 만들려고 한다.\n"
                "1. 이 주제·분야에서 요즘 클릭이 잘 되는 썸네일 패턴 (글자 수, 색, 얼굴/사물, 배치) — 근거 출처와 함께\n"
                "2. 피해야 할 것 (플랫폼 정책 위반 · 낚시성 · 작은 화면에서 안 읽히는 것)\n"
                "불릿 8개 이하, 확인 안 된 것은 지어내지 마.")}], grounded=True)
            return t.strip(), s[:10]

        def yt():
            t, _ = research._gemini([{"text": (
                f"유튜브에서 {about} 와 비슷한 주제로 최근 조회수가 많은 영상 6개를 찾아줘. 실제 존재하는 youtube.com 주소만. "
                'JSON 배열로만 답해: [{"title":"","url":"","channel":"","views":"","why":"썸네일이 눈에 띄는 이유 한 줄"}]')}], grounded=True)
            return [v for v in (research._json_in(t) or []) if _yt_id(v.get("url", ""))][:6]

        with ThreadPoolExecutor(max_workers=2) as ex:
            fw, fy = ex.submit(web), ex.submit(yt)
            try:
                trend, srcs = fw.result()
            except Exception as e:
                trend, srcs = f"(웹 검색 실패: {e})", []
            try:
                vids = fy.result()
            except Exception:
                vids = []
        for v in vids:
            v["id"] = _yt_id(v["url"])
            v["thumb"] = f"https://i.ytimg.com/vi/{v['id']}/hqdefault.jpg"
        job["partial"] = {"trend": trend, "sources": srcs, "refs": vids}

        job["step"] = f"제미나이가 인기 썸네일 {len(vids)}개를 직접 보고 추천 만드는 중"
        parts = []
        with ThreadPoolExecutor(max_workers=4) as ex:
            imgs = list(ex.map(lambda v: _thumb_bytes(v["id"]), vids))
        for v, b in zip(vids, imgs):
            if b:
                parts.append({"text": f"참고 썸네일: {v.get('title', '')} ({v.get('channel', '')}, {v.get('views', '')})"})
                parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(b).decode()}})
        parts.append({"text": (
            f"너는 유튜브 썸네일 디자이너다. 위 참고 썸네일들과 아래 경향을 보고, {about} 의 {shape} 구성을 4가지 추천해. "
            "참고 썸네일을 베끼지 말고 공통 원리만 써. 문구는 한국어, 큰 글자(headline)는 12자 이내 1~2줄(줄바꿈은 \\n), 강조할 단어 1개(highlight).\n"
            f"요즘 경향:\n{trend[:3000]}\n\n"
            "layout 은 다음 중 하나: big_left(큰 글자 왼쪽+사진 오른쪽), center_impact(가운데 한 방), number(큰 숫자 강조), "
            "versus(좌우 비교 VS), stamp(사물+한 단어 평가 도장), news_bar(아래 자막바), minimal(깔끔한 블로그형), vertical_cover(세로 위아래 글자).\n"
            "JSON 으로만 답해: {\"patterns\":[\"참고 썸네일들의 공통점 한 줄\", ...4개], \"concepts\":[{\"name\":\"\",\"layout\":\"\",\"headline\":\"\","
            "\"highlight\":\"\",\"sub\":\"\",\"badge\":\"작은 딱지 글자(없으면 빈칸)\",\"text_color\":\"#ffffff\",\"accent\":\"#ffdd00\","
            "\"bg_top\":\"#\",\"bg_bottom\":\"#\",\"bg_prompt\":\"배경 이미지 생성용 영어 프롬프트(글자 없이)\",\"why\":\"\"}]}")})
        t, _ = research._gemini(parts, timeout=240)
        res = research._json_in(t, "{") or {}
        result = {"trend": trend, "sources": srcs, "refs": vids, "patterns": res.get("patterns", [])[:6],
                  "concepts": [c for c in res.get("concepts", []) if isinstance(c, dict)][:6], "preset": preset,
                  "created": datetime.now().isoformat(timespec="seconds")}
        _write(THUMBS / _safe(item["id"]) / "ideas.json", result)
        job.update(status="done", step="완료", result=result)
    except Exception as e:
        job.update(status="error", step="실패", error=str(e))


def start_ideas(item, preset):
    jid = uuid.uuid4().hex[:10]
    job = {"id": jid, "status": "running", "step": "시작", "item_id": item["id"], "started": time.time()}
    _jobs[jid] = job
    threading.Thread(target=_ideas_run, args=(job, item, preset), daemon=True).start()
    return job


def job(jid):
    return _jobs.get(jid)


def last_ideas(item_id):
    return _read(THUMBS / _safe(item_id) / "ideas.json", None)


# ---------------- 제미나이: 배경 이미지 생성 ----------------
def generate_bg(prompt, aspect="16:9"):
    import gemini_gate as gate
    # 이미지 생성은 유료(장당 약 0.04달러) → 대시보드 「제미나이 결제 승인」을 받은 결제 키로만
    try:
        key = gate.paid_key("allaboutdeploy", "썸네일 배경 이미지 1장", "약 0.04달러", detail=prompt[:120])
    except (gate.NeedApproval, gate.NoKey) as e:
        raise RuntimeError(str(e)) from None
    model = os.getenv("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    body = {"contents": [{"parts": [{"text": (
        f"{prompt}\nYouTube thumbnail background, aspect ratio {aspect}, bold high-contrast composition, "
        "leave clean empty space for large headline text, NO text, NO letters, NO logos, NO watermark.")}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": aspect}}}
    r = requests.post(research.GEMINI.format(model=model), params={"key": key}, json=body, timeout=180)
    if r.status_code == 400 and "imageConfig" in r.text:  # 비율 설정을 모르는 모델
        body["generationConfig"].pop("imageConfig")
        r = requests.post(research.GEMINI.format(model=model), params={"key": key}, json=body, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"제미나이 이미지 오류 {r.status_code}: {r.text[:200]} (모델: {model}, .env 의 GEMINI_IMAGE_MODEL 로 바꿀 수 있음)")
    for c in r.json().get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            d = p.get("inlineData") or p.get("inline_data")
            if d and d.get("data"):
                return f"data:{d.get('mimeType') or d.get('mime_type') or 'image/png'};base64,{d['data']}"
    raise RuntimeError("제미나이가 이미지를 돌려주지 않았습니다 (안전 필터일 수 있음 — 프롬프트를 바꿔 보세요)")
