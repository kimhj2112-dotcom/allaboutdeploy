"""각 작업실(makemusic · makelong · makeshort · higsmake · trendblog)과 드라이브에서 만들어진 결과물 모으기.

콘텐츠 하나 = {
  id: "makeshort:2026-12-02-xxx", source, kind(music|longform|short|blog|text), title, date,
  description, hashtags, body(글 본문 마크다운), files: [{"role": "video|audio|image|thumb|text", "path"}],
  thumb(미디어 주소), media(미리보기 주소), folder(열 수 있는 폴더)
}
"""
import json
import os
import re
from pathlib import Path

HOME = Path(os.getenv("ALLABOUT_HOME") or Path.home())
DRIVE = Path(os.getenv("DRIVE_ROOT", r"G:\내 드라이브" if os.name == "nt" else Path.home() / "GoogleDrive"))
ROOT = Path(__file__).resolve().parent
CUSTOM_FILE = ROOT / "data" / "custom_items.json"

# 미디어 주소로 열 수 있는 폴더 (이 밖의 파일은 서버가 내보내지 않는다)
MEDIA_ROOTS = {
    "makemusic": DRIVE / "music",
    "makelong": HOME / "makelong" / "videos",
    "makeshort": HOME / "makeshort" / "shorts",
    "higsmake": HOME / "higsmake" / "shorts",
    "trendblog": HOME / "trendblog" / "posts",
    "writebetter": DRIVE / "writebetter",
}
SITES = {
    "makemusic": ("음악 · makemusic", "http://localhost:8774"),
    "makelong": ("롱폼 · makelong", "http://localhost:8773"),
    "makeshort": ("숏폼 · makeshort", "http://localhost:8771"),
    "higsmake": ("숏폼 · higsmake", "http://localhost:8772"),
    "trendblog": ("블로그 · trendblog", "http://localhost:8770"),
    "writebetter": ("작성된 글 · writebetter", ""),
    "custom": ("직접 추가", ""),
}


def _read(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _media(source, path):
    try:
        rel = Path(path).resolve().relative_to(MEDIA_ROOTS[source].resolve())
    except (ValueError, KeyError, OSError):
        return ""
    return f"/media/{source}/" + rel.as_posix()


def _tags(tags):
    out = []
    for t in tags or []:
        t = str(t).strip()
        if t:
            out.append(t if t.startswith("#") else "#" + t)
    return out


def _file(role, path):
    p = Path(path)
    return {"role": role, "path": str(p), "name": p.name, "size": p.stat().st_size} if p.is_file() else None


def _finish(item):
    item["files"] = [f for f in item.get("files", []) if f]
    item.setdefault("hashtags", [])
    item.setdefault("description", "")
    item.setdefault("body", "")
    item["site"] = SITES.get(item["source"], ("", ""))[1]
    return item


# ---------------- 영상 ----------------
def _shorts(source):
    base = MEDIA_ROOTS[source]
    idx = _read(base / "index.json", {}) or {}
    out = []
    for s in idx.get("shorts", []):
        slug = s.get("slug", "")
        d = base / slug
        detail = _read(d / "short.json", {}) or {}
        video = d / "final.mp4"
        if not video.is_file():
            continue
        out.append(_finish({
            "id": f"{source}:{slug}", "source": source, "kind": "short", "slug": slug,
            "title": detail.get("title") or s.get("title", slug), "date": s.get("date", ""),
            "topic": s.get("topic", ""), "description": detail.get("description", ""),
            "hashtags": _tags(detail.get("hashtags") or s.get("hashtags")),
            "sources": detail.get("sources", []), "platform_copy": detail.get("platform_copy"),
            "uploads": detail.get("uploads") or s.get("uploads") or {},
            "files": [_file("video", video), _file("thumb", d / "thumb.jpg"), _file("text", d / "captions.srt")],
            "thumb": _media(source, d / "thumb.jpg") if (d / "thumb.jpg").is_file() else "",
            "media": _media(source, video), "folder": str(d),
        }))
    return out


def _longform():
    base = MEDIA_ROOTS["makelong"]
    out = []
    if not base.is_dir():
        return out
    for d in sorted(base.iterdir(), reverse=True):
        v = _read(d / "video.json")
        video = d / "final.mp4"
        if not v or not video.is_file():
            continue
        out.append(_finish({
            "id": f"makelong:{d.name}", "source": "makelong", "kind": "longform", "slug": d.name,
            "title": v.get("title", d.name), "date": v.get("date", ""), "topic": v.get("topic", ""),
            "description": v.get("description", ""), "hashtags": _tags(v.get("hashtags")),
            "sources": v.get("sources", []), "uploads": v.get("uploads", {}),
            "files": [_file("video", video), _file("thumb", d / "thumb.jpg"), _file("text", d / "captions.srt")],
            "thumb": _media("makelong", d / "thumb.jpg") if (d / "thumb.jpg").is_file() else "",
            "media": _media("makelong", video), "folder": str(d),
        }))
    return out


# ---------------- 블로그 ----------------
def post_markdown(post):
    """trendblog post.json → 블로그에 붙여넣을 마크다운."""
    lines = [f"# {post.get('title', '')}"]
    if post.get("subtitle"):
        lines += ["", post["subtitle"]]
    if post.get("summary"):
        lines += ["", "## 한눈에 보기"] + [f"- {s}" for s in post["summary"]]
    n_img = 0

    def txt(x):
        if isinstance(x, str):
            return x
        if isinstance(x, dict):
            head = " ".join(str(x.get(k, "")) for k in ("time", "value", "suffix", "title", "label") if x.get(k) not in (None, ""))
            body = x.get("text", "")
            return f"**{head.strip()}** {body}".strip() if head.strip() else body
        return str(x)

    for sec in post.get("sections", []):
        lines += ["", f"## {sec.get('heading', '')}"]
        for b in sec.get("blocks", []):
            t = b.get("type")
            if t == "p":
                lines += ["", b.get("text", "")]
            elif t == "h3":
                lines += ["", f"### {b.get('text', '')}"]
            elif t in ("quote", "callout"):
                lines += ["", "> " + b.get("text", "") + (f" — {b['cite']}" if b.get("cite") else "")]
            elif t in ("ul", "ol", "list", "checklist", "steps", "timeline", "stat"):
                ordered = t in ("ol", "steps") or b.get("ordered") in (True, "True", "true")
                lines += [""] + [(f"{i + 1}. " if ordered else "- ") + txt(x) for i, x in enumerate(b.get("items", []))]
            elif t == "compare":
                for side in ("left", "right"):
                    s = b.get(side) or {}
                    lines += ["", f"**{s.get('title', '')}**"] + [f"- {txt(x)}" for x in s.get("items", [])]
            elif t == "table":
                heads = b.get("headers") or []
                if heads:
                    lines += ["", "| " + " | ".join(map(str, heads)) + " |", "|" + "---|" * len(heads)]
                lines += ["| " + " | ".join(map(str, r)) + " |" for r in b.get("rows", [])]
            elif t in ("image", "img"):
                n_img += 1
                lines += ["", f"[이미지 {n_img}: {b.get('src') or b.get('image', '')}] {b.get('caption', '')}"]
            elif b.get("text"):
                lines += ["", b["text"]]
    for f in post.get("faq", []) or []:
        if isinstance(f, dict):
            lines += ["", f"**Q. {f.get('q', '')}**", f"A. {f.get('a', '')}"]
    if post.get("sources"):
        lines += ["", "## 출처"]
        for s in post["sources"]:
            lines.append(f"- {s.get('title', '')} {s.get('url', '')}" if isinstance(s, dict) else f"- {s}")
    return "\n".join(lines).strip() + "\n"


def _blogs():
    base = MEDIA_ROOTS["trendblog"]
    idx = _read(base / "index.json", {}) or {}
    out = []
    for p in idx.get("posts", []):
        slug = p.get("slug", "")
        d = base / slug
        post = _read(d / "post.json")
        if not post:
            continue
        imgs = sorted((d / "images").glob("*.*")) if (d / "images").is_dir() else []
        h = post.get("hero")
        hero = d / ((h.get("src") if isinstance(h, dict) else h) or "images/hero.png")
        out.append(_finish({
            "id": f"trendblog:{slug}", "source": "trendblog", "kind": "blog", "slug": slug,
            "title": post.get("title", slug), "date": post.get("date", ""), "topic": post.get("category", ""),
            "description": post.get("subtitle", ""), "hashtags": _tags(post.get("hashtags")),
            "body": post_markdown(post), "sources": post.get("sources", []),
            "files": [_file("image", i) for i in imgs if i.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif")],
            "thumb": _media("trendblog", hero) if hero.is_file() else "",
            "media": "", "folder": str(d), "site_url": f"http://localhost:8770/post.html?slug={slug}",
        }))
    return out


# ---------------- 음악 ----------------
def _music():
    folder = MEDIA_ROOTS["makemusic"]
    meta = _read(HOME / "makemusic" / "data" / "songs.json", {}) or {}
    out = []
    if not folder.is_dir():
        return out
    for f in sorted(folder.glob("*.mp3"), key=lambda p: p.stat().st_mtime, reverse=True):
        spec = (meta.get(f.name) or {}).get("spec", {})
        m = re.match(r"^(\d{4}-\d{2}-\d{2})\s+(.*)$", f.stem)
        # 파일 이름이 makemusic 에서 저장한 최종 제목 (spec.title 은 프롬프트 문장일 때가 있음)
        title = (m.group(2) if m else f.stem) or spec.get("title", "")
        lyrics = spec.get("lyrics", "")
        md = f.with_suffix(".md")
        cover = next((c for c in (f.with_suffix(".jpg"), f.with_suffix(".png")) if c.is_file()), None)
        out.append(_finish({
            "id": f"makemusic:{f.name}", "source": "makemusic", "kind": "music", "slug": f.stem,
            "title": title, "date": m.group(1) if m else "", "topic": " · ".join(x for x in (spec.get("genre"), spec.get("mood")) if x),
            "description": f"{title} — 장르 {spec.get('genre', '')}, 분위기 {spec.get('mood', '')}".strip(),
            "body": lyrics, "engine": spec.get("engine", ""), "ai_generated": spec.get("engine") in ("gemini", "suno", "local", None, ""),
            "files": [_file("audio", f), _file("text", md), _file("image", cover) if cover else None],
            "thumb": _media("makemusic", cover) if cover else "", "media": _media("makemusic", f), "folder": str(folder),
        }))
    return out


# ---------------- 글 ----------------
def _writings():
    folder = MEDIA_ROOTS["writebetter"]
    out = []
    if not folder.is_dir():
        return out
    for f in sorted(folder.glob("*.md"), key=lambda p: p.stat().st_mtime, reverse=True)[:80]:
        try:
            text = f.read_text(encoding="utf-8")
        except OSError:
            continue
        first = next((l.lstrip("# ").strip() for l in text.splitlines() if l.strip()), f.stem)
        out.append(_finish({
            "id": f"writebetter:{f.name}", "source": "writebetter", "kind": "text", "slug": f.stem,
            "title": first[:120], "date": "", "body": text,
            "files": [_file("text", f)], "folder": str(folder), "thumb": "", "media": "",
        }))
    return out


def custom_items():
    return _read(CUSTOM_FILE, []) or []


def save_custom(item):
    items = custom_items()
    items = [i for i in items if i["id"] != item["id"]] + [item]
    CUSTOM_FILE.parent.mkdir(parents=True, exist_ok=True)
    CUSTOM_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def delete_custom(item_id):
    items = [i for i in custom_items() if i["id"] != item_id]
    CUSTOM_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")


def collect():
    items, errors = [], {}
    for name, fn in (("makemusic", _music), ("makelong", _longform), ("makeshort", lambda: _shorts("makeshort")),
                     ("higsmake", lambda: _shorts("higsmake")), ("trendblog", _blogs), ("writebetter", _writings)):
        try:
            items += fn()
        except Exception as e:  # 한 작업실이 깨져도 나머지는 보이게
            errors[name] = str(e)
    for c in custom_items():
        items.append(_finish(dict(c)))
    items.sort(key=lambda i: i.get("date") or "", reverse=True)
    try:
        import thumbs  # 썸네일 제작 탭에서 '이 콘텐츠 썸네일로 쓰기' 한 이미지로 바꾼다
        thumbs.apply(items)
    except Exception as e:
        errors["thumbs"] = str(e)
    return items, errors


def get(item_id):
    items, _ = collect()
    return next((i for i in items if i["id"] == item_id), None)


def media_path(source, rel):
    base = MEDIA_ROOTS.get(source)
    if not base:
        return None
    p = (base / rel).resolve()
    try:
        p.relative_to(base.resolve())
    except ValueError:
        return None
    return p if p.is_file() else None
