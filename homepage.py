"""홈페이지 게시 — 내 GitHub 저장소를 골라 소개 홈페이지를 만들고 Render(무료 정적 사이트)로 게시한다.

흐름
  1) 저장소 고르기: `gh repo list` (없으면 GitHub 공개 API) — 주소를 직접 넣어도 된다
  2) 스타일 · 프론트 이미지: templitselec 의 홈페이지 스타일(templitselec 사이트 그대로 + getdesign.md DESIGN.md 참고 스타일)
     중 하나를 고르고, 맨 앞(히어로) 이미지를 바꾼다 → 미리보기
  3) 게시: 만든 페이지(index.html · 프론트 이미지 · render.yaml)를 그 저장소의 `homepage` 브랜치에만 올리고(main 은 건드리지 않음),
     Render 연결은 Paseo 에이전트가 **Claude in Chrome**(로그인된 내 크롬)으로 한다 (prompts/homepage.md).
     한 번 연결되면 다음부터는 브랜치에 올리기만 하면 Render 가 알아서 다시 게시한다.

PC 에만 있는 것: data/homepage/<저장소>/ (디자인 · 이미지 · 받아 둔 README · 올리기용 작업 폴더)
"""
import base64
import html
import json
import os
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
HOME = ROOT / "data" / "homepage"
BRANCH = os.getenv("HOMEPAGE_BRANCH", "homepage")
REMOTE = os.getenv("HOMEPAGE_REMOTE", "https://github.com/{full}.git")  # 시험할 때만 로컬 저장소로 바꾼다
TEMPLIT = Path(os.getenv("TEMPLITSELEC_DIR") or Path(os.getenv("ALLABOUT_HOME") or Path.home()) / "templitselec")
API = "https://api.github.com"
IMG_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif"}
NAME_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
PRETENDARD = "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css"

# ---------------- 스타일 (templitselec 홈페이지 스타일) ----------------
# templitselec: templitselec 사이트(assets/style.css)의 색 · 글꼴 · 모서리를 그대로 옮김.
# 나머지: templitselec 의 「DESIGN.md」 자료(getdesign.md)에 적힌 분위기를 색 · 글꼴 · 히어로 배치로 옮긴 것 (브랜드 로고 · 그림은 쓰지 않음).
STYLES = [
    {"id": "templitselec", "name": "templitselec 기본", "ref": "", "hero": "split",
     "desc": "templitselec 사이트 그대로 — 따뜻한 종이색 + 주황 포인트 + Pretendard, 형광펜 강조",
     "v": {"bg": "#FAF7F2", "paper": "#FFFFFF", "ink": "#1C1917", "ink2": "#57534E", "line": "#E7E0D5",
           "accent": "#D95D24", "accent_ink": "#FFFFFF", "soft": "#fbe6dc", "radius": "14px", "font": "pretendard", "head": "pretendard"}},
    {"id": "stripe", "name": "Stripe 느낌", "ref": "stripe-design-md", "hero": "split", "grad": True,
     "v": {"bg": "#F6F9FC", "paper": "#FFFFFF", "ink": "#0A2540", "ink2": "#425466", "line": "#E3E8EE",
           "accent": "#635BFF", "accent_ink": "#FFFFFF", "soft": "#ECEBFF", "radius": "8px", "font": "pretendard", "head": "pretendard"}},
    {"id": "linear", "name": "Linear 느낌", "ref": "linear-design-md", "hero": "center",
     "v": {"bg": "#08090A", "paper": "#111214", "ink": "#F7F8F8", "ink2": "#8A8F98", "line": "#23252A",
           "accent": "#5E6AD2", "accent_ink": "#FFFFFF", "soft": "#1B1D33", "radius": "10px", "font": "pretendard", "head": "pretendard"}},
    {"id": "vercel", "name": "Vercel 느낌", "ref": "vercel-design-md", "hero": "center",
     "v": {"bg": "#FFFFFF", "paper": "#FAFAFA", "ink": "#000000", "ink2": "#666666", "line": "#EAEAEA",
           "accent": "#000000", "accent_ink": "#FFFFFF", "soft": "#F2F2F2", "radius": "6px", "font": "pretendard", "head": "mono"}},
    {"id": "apple", "name": "Apple 느낌", "ref": "apple-design-md", "hero": "full",
     "v": {"bg": "#FFFFFF", "paper": "#F5F5F7", "ink": "#1D1D1F", "ink2": "#6E6E73", "line": "#D2D2D7",
           "accent": "#0071E3", "accent_ink": "#FFFFFF", "soft": "#E8F1FC", "radius": "18px", "font": "pretendard", "head": "pretendard"}},
    {"id": "notion", "name": "Notion 느낌", "ref": "notion-design-md", "hero": "split",
     "v": {"bg": "#FFFFFF", "paper": "#F7F6F3", "ink": "#37352F", "ink2": "#787774", "line": "#E9E9E7",
           "accent": "#37352F", "accent_ink": "#FFFFFF", "soft": "#F1F1EF", "radius": "6px", "font": "pretendard", "head": "serif"}},
    {"id": "claude", "name": "Claude 느낌", "ref": "claude-design-md", "hero": "split",
     "v": {"bg": "#F5F0E8", "paper": "#FBF8F3", "ink": "#3D3929", "ink2": "#6B6556", "line": "#E2D9C8",
           "accent": "#C96442", "accent_ink": "#FFFFFF", "soft": "#F2E1D7", "radius": "12px", "font": "pretendard", "head": "serif"}},
    {"id": "spotify", "name": "Spotify 느낌", "ref": "spotify-design-md", "hero": "full",
     "v": {"bg": "#121212", "paper": "#181818", "ink": "#FFFFFF", "ink2": "#B3B3B3", "line": "#2A2A2A",
           "accent": "#1ED760", "accent_ink": "#000000", "soft": "#1A3324", "radius": "999px", "font": "pretendard", "head": "pretendard"}},
    {"id": "supabase", "name": "Supabase 느낌", "ref": "supabase-design-md", "hero": "center",
     "v": {"bg": "#1C1C1C", "paper": "#232323", "ink": "#EDEDED", "ink2": "#A0A0A0", "line": "#2E2E2E",
           "accent": "#3ECF8E", "accent_ink": "#0B2A1C", "soft": "#173A2A", "radius": "8px", "font": "pretendard", "head": "pretendard"}},
    {"id": "tesla", "name": "Tesla 느낌", "ref": "tesla-design-md", "hero": "full",
     "v": {"bg": "#FFFFFF", "paper": "#F4F4F4", "ink": "#171A20", "ink2": "#5C5E62", "line": "#E2E3E3",
           "accent": "#3E6AE1", "accent_ink": "#FFFFFF", "soft": "#E6ECFB", "radius": "4px", "font": "pretendard", "head": "pretendard"}},
]
BY_STYLE = {s["id"]: s for s in STYLES}
FONTS = {
    "pretendard": '"Pretendard Variable", Pretendard, -apple-system, "Apple SD Gothic Neo", "Malgun Gothic", system-ui, sans-serif',
    "serif": '"Nanum Myeongjo", Georgia, "Times New Roman", serif',
    "mono": '"JetBrains Mono", "D2Coding", ui-monospace, Consolas, monospace',
}
HEROES = {"split": "글 왼쪽 · 이미지 오른쪽", "full": "이미지를 화면 가득 + 글 위에", "center": "글 가운데 · 이미지 아래"}


def _templit_data():
    """templitselec 의 data/data.js (build.py 결과) — 없으면 빈 값."""
    p = TEMPLIT / "data" / "data.js"
    try:
        t = p.read_text(encoding="utf-8")
        return json.loads(t[t.find("{"):t.rstrip().rstrip(";").rfind("}") + 1])
    except (OSError, ValueError):
        return {}


def styles():
    """화면에 보일 스타일 목록 + templitselec 의 홈페이지 섹션 구성 (참고)."""
    d = _templit_data()
    refs = {s.get("id"): s for s in (d.get("sites", []) + d.get("pool", []))}
    out = []
    for s in STYLES:
        r = refs.get(s["ref"]) or {}
        out.append({"id": s["id"], "name": s["name"], "hero": s["hero"], "desc": s.get("desc") or r.get("desc", ""),
                    "ref_url": r.get("url", ""), "colors": [s["v"]["bg"], s["v"]["ink"], s["v"]["accent"]]})
    structs = [{"name": x.get("name"), "for": x.get("for"), "steps": [st.get("label") for st in x.get("steps", [])], "tip": x.get("tip", "")}
               for x in d.get("structures", []) if x.get("format") == "homepage"]
    return {"styles": out, "heroes": HEROES, "structures": structs, "templit": str(TEMPLIT), "found": bool(d)}


# ---------------- GitHub ----------------
def _gh():
    return shutil.which("gh")


def _run(cmd, cwd=None, timeout=120):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout, encoding="utf-8", errors="replace")


_token = {"v": None}


def token():
    if _token["v"] is None:
        t = os.getenv("GITHUB_TOKEN", "")
        if not t and _gh():
            try:
                t = _run([_gh(), "auth", "token"], timeout=20).stdout.strip()
            except Exception:
                t = ""
        _token["v"] = t
    return _token["v"]


def _get(path, **kw):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "allaboutdeploy"}
    if token():
        h["Authorization"] = f"Bearer {token()}"
    h.update(kw.pop("headers", {}))
    return requests.get(API + path, headers=h, timeout=20, **kw)


def owner_guess():
    """GITHUB_USER, 없으면 이 저장소(allaboutdeploy)의 origin 주인."""
    if os.getenv("GITHUB_USER"):
        return os.getenv("GITHUB_USER")
    try:
        url = _run(["git", "remote", "get-url", "origin"], cwd=ROOT, timeout=10).stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+)/", url)
        return m.group(1) if m else ""
    except Exception:
        return ""


def list_repos():
    """내 저장소 목록. gh → GitHub API(토큰) → 공개 API 순서."""
    how, repos = "", []
    if _gh():
        r = _run([_gh(), "repo", "list", "--limit", "200", "--json",
                  "nameWithOwner,description,url,visibility,homepageUrl,updatedAt,isFork,isArchived"], timeout=60)
        if r.returncode == 0:
            repos, how = json.loads(r.stdout or "[]"), "gh"
    if not how:
        user = owner_guess()
        path = "/user/repos?per_page=100&sort=updated" if token() else f"/users/{user}/repos?per_page=100&sort=updated"
        res = _get(path)
        if res.ok:
            how = "api"
            repos = [{"nameWithOwner": x["full_name"], "description": x.get("description") or "", "url": x["html_url"],
                      "visibility": "PRIVATE" if x.get("private") else "PUBLIC", "homepageUrl": x.get("homepage") or "",
                      "updatedAt": x.get("updated_at", ""), "isFork": x.get("fork"), "isArchived": x.get("archived")} for x in res.json()]
        else:
            raise RuntimeError(f"저장소 목록을 못 불러왔습니다 (GitHub {res.status_code}). `gh auth login` 을 한 번 하거나 주소를 직접 넣으세요.")
    repos.sort(key=lambda x: x.get("updatedAt") or "", reverse=True)
    for x in repos:
        x["slug"] = slug(x["nameWithOwner"])
        st = read(x["slug"], "site.json", {})
        x["render_url"] = st.get("render_url", "")
        x["published"] = st.get("published", "")
    return {"repos": repos, "how": how}


def parse_repo(text):
    """'owner/repo' 또는 https://github.com/owner/repo(...) → 'owner/repo'."""
    t = (text or "").strip()
    m = re.match(r"^(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s#?]+)", t)
    full = f"{m.group(1)}/{m.group(2)}" if m else t
    full = re.sub(r"\.git$", "", full)
    if not NAME_RE.match(full):
        raise ValueError("GitHub 저장소 주소가 올바르지 않습니다 (예: https://github.com/내아이디/저장소).")
    return full


def slug(full):
    return full.replace("/", "__")


def full_of(s):
    if not re.match(r"^[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+$", s or ""):
        raise ValueError("저장소 이름이 올바르지 않습니다.")
    return s.replace("__", "/", 1)


def folder(s):
    full_of(s)
    p = HOME / s
    p.mkdir(parents=True, exist_ok=True)
    return p


def read(s, name, default):
    try:
        return json.loads((HOME / s / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write(s, name, data):
    p = folder(s) / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def _abs_links(body, full, branch):
    """README 안의 상대 경로 이미지 · 링크 → GitHub 주소 (게시된 페이지에서도 열리게)."""
    raw = f"https://raw.githubusercontent.com/{full}/{branch}/"
    blob = f"https://github.com/{full}/blob/{branch}/"

    def fix(m):
        attr, q, url = m.group(1), m.group(2), m.group(3)
        if re.match(r"^(https?:|mailto:|#|data:|//)", url):
            return m.group(0)
        return f'{attr}={q}{(raw if attr == "src" else blob)}{url.lstrip("./")}{q}'
    return re.sub(r'\b(src|href)=(["\'])([^"\']+)\2', fix, body)


def fetch_repo(full, refresh=False):
    """저장소 정보 + README(HTML) 를 받아 data/homepage/<저장소>/repo.json 에 둔다."""
    s = slug(full)
    cached = read(s, "repo.json", None)
    if cached and not refresh:
        return cached
    r = _get(f"/repos/{full}")
    if r.status_code == 404:
        raise ValueError(f"{full} 저장소를 찾을 수 없습니다 (비공개면 `gh auth login` 이 필요합니다).")
    r.raise_for_status()
    j = r.json()
    branch = j.get("default_branch") or "main"
    readme_md, readme_html = "", ""
    rm = _get(f"/repos/{full}/readme", headers={"Accept": "application/vnd.github.raw"})
    if rm.ok:
        readme_md = rm.text
        h = {"Accept": "application/vnd.github+json", "User-Agent": "allaboutdeploy"}
        if token():
            h["Authorization"] = f"Bearer {token()}"
        md = requests.post(API + "/markdown", json={"text": readme_md, "mode": "gfm", "context": full}, headers=h, timeout=30)
        readme_html = md.text if md.ok else "<pre>" + html.escape(readme_md) + "</pre>"
        readme_html = _abs_links(readme_html, full, branch)
    info = {"full": full, "name": j.get("name"), "description": j.get("description") or "", "url": j.get("html_url"),
            "homepage": j.get("homepage") or "", "private": j.get("private", False), "default_branch": branch,
            "topics": j.get("topics", []), "language": j.get("language") or "", "stars": j.get("stargazers_count", 0),
            "readme_md": readme_md, "readme_html": readme_html, "fetched": datetime.now().isoformat(timespec="seconds")}
    write(s, "repo.json", info)
    return info


# ---------------- 디자인 ----------------
def default_design(info):
    return {"style": "templitselec", "hero": "", "title": info.get("name", ""), "tagline": info.get("description", ""),
            "cta_text": "GitHub에서 보기", "cta_url": info.get("url", ""), "cta2_text": "", "cta2_url": "",
            "accent": "", "image": "", "show_readme": True, "footer": ""}


def get_design(s):
    info = fetch_repo(full_of(s))
    d = default_design(info)
    d.update(read(s, "design.json", {}))
    return d


def save_design(s, b):
    d = get_design(s)
    for k in ("style", "hero", "title", "tagline", "cta_text", "cta_url", "cta2_text", "cta2_url", "accent", "footer"):
        if k in b:
            d[k] = str(b[k] or "")[:600]
    if "show_readme" in b:
        d["show_readme"] = bool(b["show_readme"])
    if d["style"] not in BY_STYLE:
        d["style"] = "templitselec"
    if d["hero"] and d["hero"] not in HEROES:
        d["hero"] = ""
    if d["accent"] and not re.match(r"^#[0-9A-Fa-f]{6}$", d["accent"]):
        d["accent"] = ""
    for k in ("cta_url", "cta2_url"):
        if d[k] and not re.match(r"^https?://", d[k]):
            d[k] = ""
    write(s, "design.json", d)
    return d


def save_image(s, data_url):
    """프론트(히어로) 이미지 바꾸기. data URL(끌어다 놓기 · 붙여넣기 · 파일)."""
    m = re.match(r"^data:(image/[a-z]+);base64,(.+)$", data_url or "", re.S)
    if not m or m.group(1) not in IMG_EXT:
        raise ValueError("이미지(jpg · png · webp · gif)만 올릴 수 있습니다.")
    raw = base64.b64decode(m.group(2))
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("이미지가 너무 큽니다 (8MB 까지).")
    p = folder(s)
    for old in p.glob("hero.*"):
        old.unlink()
    name = f"hero.{IMG_EXT[m.group(1)]}"
    (p / name).write_bytes(raw)
    d = get_design(s)
    d["image"] = name
    write(s, "design.json", d)
    return d


def clear_image(s):
    p = folder(s)
    for old in p.glob("hero.*"):
        old.unlink()
    d = get_design(s)
    d["image"] = ""
    write(s, "design.json", d)
    return d


def image_path(s):
    d = read(s, "design.json", {})
    name = d.get("image", "")
    p = HOME / s / name
    return p if name and re.match(r"^hero\.(jpg|png|webp|gif)$", name) and p.is_file() else None


def _e(t):
    return html.escape(t or "", quote=True)


def build_html(s):
    """한 장짜리 index.html (CSS 포함). 이미지는 같은 폴더의 hero.* 를 가리킨다."""
    info = fetch_repo(full_of(s))
    d = get_design(s)
    st = BY_STYLE.get(d["style"], STYLES[0])
    v = dict(st["v"])
    if d.get("accent"):
        v["accent"] = d["accent"]
    hero = d.get("hero") or st["hero"]
    img = d["image"] if image_path(s) else ""
    if hero == "full" and not img:
        hero = "center"
    dark = int(v["bg"][1:3], 16) + int(v["bg"][3:5], 16) + int(v["bg"][5:7], 16) < 200
    title = d["title"] or info["name"]
    words = title.split()
    # templitselec 처럼 제목의 마지막 낱말을 형광펜으로 강조
    title_html = _e(" ".join(words[:-1])) + (" " if len(words) > 1 else "") + f"<em>{_e(words[-1])}</em>" if words else ""
    ctas = []
    if d["cta_text"] and d["cta_url"]:
        ctas.append(f'<a class="cta" href="{_e(d["cta_url"])}">{_e(d["cta_text"])}</a>')
    if d["cta2_text"] and d["cta2_url"]:
        ctas.append(f'<a class="cta ghost" href="{_e(d["cta2_url"])}">{_e(d["cta2_text"])}</a>')
    chips = "".join(f"<span>{_e(t)}</span>" for t in ([info["language"]] if info.get("language") else []) + info.get("topics", [])[:6])
    readme = info.get("readme_html", "") if d.get("show_readme") else ""
    # README 맨 앞의 큰 제목은 히어로와 겹치므로 뺀다
    readme = re.sub(r"^\s*(<div[^>]*>\s*)?<h1[^>]*>.*?</h1>", r"\1", readme, count=1, flags=re.S)
    img_tag = f'<img class="hero-img" src="{_e(img)}" alt="">' if img else ""
    grad = "background: radial-gradient(1200px 500px at 80% -10%, color-mix(in srgb, var(--accent) 28%, transparent), transparent 60%), var(--bg);" if st.get("grad") else ""
    full_bg = f"background: linear-gradient(180deg, rgba(0,0,0,.15), rgba(0,0,0,.6)), url('{_e(img)}') center/cover no-repeat;" if hero == "full" else ""
    footer = _e(d.get("footer") or f"© {datetime.now().year} {info['full'].split('/')[0]}")
    css = f"""
:root {{ --bg:{v['bg']}; --paper:{v['paper']}; --ink:{v['ink']}; --ink2:{v['ink2']}; --line:{v['line']};
  --accent:{v['accent']}; --accent-ink:{v['accent_ink']}; --soft:{v['soft']}; --radius:{v['radius']};
  --font:{FONTS[v['font']]}; --head:{FONTS[v['head']]}; color-scheme:{'dark' if dark else 'light'}; }}
* {{ box-sizing:border-box; }}
html {{ scroll-behavior:smooth; -webkit-text-size-adjust:100%; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font-family:var(--font); font-size:16px; line-height:1.65; -webkit-font-smoothing:antialiased; }}
a {{ color:inherit; }}
.wrap {{ max-width:1120px; margin:0 auto; padding:0 22px; }}
.top {{ position:sticky; top:0; z-index:5; background:color-mix(in srgb, var(--bg) 86%, transparent); backdrop-filter:blur(10px); border-bottom:1px solid var(--line); }}
.top .wrap {{ display:flex; align-items:center; gap:14px; height:60px; }}
.logo {{ display:flex; align-items:center; gap:10px; font-weight:800; letter-spacing:-.02em; text-decoration:none; font-size:17px; }}
.logo-mark {{ width:30px; height:30px; border-radius:9px; background:var(--ink); color:var(--bg); display:grid; place-items:center; font-weight:800; transform:rotate(-6deg); }}
.top nav {{ margin-left:auto; display:flex; gap:6px; }}
.top nav a {{ text-decoration:none; color:var(--ink2); font-weight:600; font-size:14px; padding:7px 12px; border-radius:999px; }}
.top nav a:hover {{ background:var(--soft); color:var(--ink); }}
.hero {{ {grad} }}
.hero .wrap {{ display:grid; gap:40px; padding-top:72px; padding-bottom:64px; align-items:center; }}
.hero.split .wrap {{ grid-template-columns:1.05fr .95fr; }}
.hero.center .wrap {{ text-align:center; justify-items:center; }}
.hero.full {{ {full_bg} color:#fff; }}
.hero.full .wrap {{ min-height:78vh; align-content:end; padding-bottom:80px; }}
.hero.full .sub, .hero.full .chips span {{ color:rgba(255,255,255,.88); }}
.kicker {{ font:600 12px var(--font); letter-spacing:.14em; text-transform:uppercase; color:var(--accent); margin:0 0 14px; }}
h1 {{ font-family:var(--head); font-size:clamp(34px,5.4vw,62px); line-height:1.1; letter-spacing:-.035em; margin:0 0 18px; font-weight:800; }}
h1 em {{ font-style:normal; color:var(--accent); background:linear-gradient(transparent 64%, var(--soft) 64%); }}
.hero.full h1 em {{ color:#fff; background:linear-gradient(transparent 64%, color-mix(in srgb, var(--accent) 70%, transparent) 64%); }}
.sub {{ color:var(--ink2); font-size:clamp(16px,1.6vw,19px); margin:0 0 28px; max-width:620px; }}
.hero.center .sub {{ margin-left:auto; margin-right:auto; }}
.ctas {{ display:flex; flex-wrap:wrap; gap:12px; }}
.hero.center .ctas {{ justify-content:center; }}
.cta {{ display:inline-flex; align-items:center; gap:8px; background:var(--accent); color:var(--accent-ink); text-decoration:none; font-weight:800;
  padding:13px 22px; border-radius:var(--radius); box-shadow:0 8px 24px -12px color-mix(in srgb, var(--accent) 70%, transparent); }}
.cta:hover {{ filter:brightness(1.07); }}
.cta.ghost {{ background:transparent; color:inherit; border:1.5px solid var(--line); box-shadow:none; }}
.hero.full .cta.ghost {{ border-color:rgba(255,255,255,.6); }}
.chips {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:24px; }}
.hero.center .chips {{ justify-content:center; }}
.chips span {{ font-size:13px; color:var(--ink2); background:var(--soft); padding:4px 11px; border-radius:999px; }}
.hero-img {{ width:100%; border-radius:calc(var(--radius) + 6px); border:1px solid var(--line); box-shadow:0 30px 60px -30px rgba(0,0,0,.35); display:block; object-fit:cover; max-height:560px; }}
.hero.center .hero-img {{ max-width:960px; margin-top:8px; }}
.content {{ padding:24px 0 80px; }}
.card {{ background:var(--paper); border:1px solid var(--line); border-radius:calc(var(--radius) + 4px); padding:clamp(22px,4vw,48px); }}
.readme h1, .readme h2, .readme h3 {{ font-family:var(--head); letter-spacing:-.02em; line-height:1.25; }}
.readme h2 {{ font-size:26px; margin:42px 0 14px; padding-top:22px; border-top:1px solid var(--line); }}
.readme h2:first-child {{ border-top:0; padding-top:0; margin-top:0; }}
.readme h3 {{ font-size:19px; margin:28px 0 10px; }}
.readme img {{ max-width:100%; border-radius:10px; }}
.readme a {{ color:var(--accent); }}
.readme code {{ font-family:{FONTS['mono']}; font-size:.88em; background:var(--soft); padding:2px 6px; border-radius:6px; }}
.readme pre {{ background:{'#0b0c0e' if dark else '#1C1917'}; color:#f4f1ea; padding:18px; border-radius:12px; overflow:auto; }}
.readme pre code {{ background:none; padding:0; color:inherit; }}
.readme table {{ border-collapse:collapse; width:100%; display:block; overflow:auto; }}
.readme th, .readme td {{ border:1px solid var(--line); padding:8px 12px; text-align:left; }}
.readme blockquote {{ margin:0; padding:4px 18px; border-left:4px solid var(--accent); color:var(--ink2); background:var(--soft); border-radius:0 10px 10px 0; }}
.readme .anchor, .readme .octicon {{ display:none; }}
footer {{ border-top:1px solid var(--line); color:var(--ink2); font-size:14px; }}
footer .wrap {{ display:flex; justify-content:space-between; gap:12px; padding-top:26px; padding-bottom:40px; flex-wrap:wrap; }}
@media (max-width:820px) {{ .hero.split .wrap {{ grid-template-columns:1fr; }} .hero .wrap {{ padding-top:44px; }} .top nav a.hide-m {{ display:none; }} }}
"""
    hero_inner = f"""<div>
      <p class="kicker">{_e(info['full'].split('/')[0])} · {_e(info['name'])}</p>
      <h1>{title_html}</h1>
      <p class="sub">{_e(d['tagline'])}</p>
      <div class="ctas">{''.join(ctas)}</div>
      {f'<div class="chips">{chips}</div>' if chips else ''}
    </div>"""
    hero_html = (hero_inner + (img_tag if hero in ("split", "center") else ""))
    body = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_e(title)}</title>
<meta name="description" content="{_e(d['tagline'])}">
<meta property="og:title" content="{_e(title)}">
<meta property="og:description" content="{_e(d['tagline'])}">
{f'<meta property="og:image" content="{_e(img)}">' if img else ''}
<link rel="stylesheet" href="{PRETENDARD}">
{'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nanum+Myeongjo:wght@700;800&display=swap">' if 'serif' in (v['font'], v['head']) else ''}
<style>{css}</style>
</head>
<body>
<header class="top"><div class="wrap">
  <a class="logo" href="#"><span class="logo-mark">{_e((info['name'] or '?')[:1].upper())}</span><span>{_e(info['name'])}</span></a>
  <nav>{'<a class="hide-m" href="#about">소개</a>' if readme else ''}<a href="{_e(info['url'])}">GitHub</a></nav>
</div></header>
<section class="hero {hero}"><div class="wrap">
    {hero_html}
</div></section>
{f'<main class="content" id="about"><div class="wrap"><article class="card readme">{readme}</article></div></main>' if readme else ''}
<footer><div class="wrap"><span>{footer}</span><a href="{_e(info['url'])}">{_e(info['full'])}</a></div></footer>
</body>
</html>
"""
    return body


def render_yaml(s):
    name = site_name(s)
    return f"""# allaboutdeploy 가 만든 Render 정적 사이트 설정 (무료 · 이 브랜치만 게시)
services:
  - type: web
    runtime: static
    name: {name}
    branch: {BRANCH}
    buildCommand: ""
    staticPublishPath: .
    pullRequestPreviewsEnabled: false
"""


def site_name(s):
    return re.sub(r"[^a-z0-9-]+", "-", full_of(s).split("/")[1].lower()).strip("-")[:40] or "homepage"


# ---------------- GitHub 브랜치에 올리기 ----------------
def _git(args, cwd, timeout=180):
    helper = []
    if _gh():
        # gh 로그인을 그대로 쓴다 (전역 git 설정은 바꾸지 않음)
        helper = ["-c", "credential.helper=", "-c", f'credential.helper=!"{Path(_gh()).as_posix()}" auth git-credential']
    r = _run(["git", *helper, *args], cwd=cwd, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"git {args[0]} 실패: {(r.stderr or r.stdout).strip()[-400:]}")
    return r.stdout


def _rm(p):
    """data/homepage/<저장소>/work 만 지운다 (윈도우는 .git 안 파일이 읽기 전용이라 풀고 지움)."""
    if not p.exists() or p.name != "work" or HOME.resolve() not in p.resolve().parents:
        return

    def unlock(func, path, _):
        os.chmod(path, 0o700)
        func(path)
    shutil.rmtree(p, onerror=unlock)


def push(s):
    """만든 페이지를 저장소의 BRANCH 브랜치에 올린다 (main 은 건드리지 않음, 강제 push 없음).
    BRANCH 가 없으면 기존 코드와 섞이지 않게 빈(orphan) 브랜치로 새로 만든다."""
    full = full_of(s)
    work = folder(s) / "work"
    _rm(work)  # 지난번 올리기 때 받은 작업 폴더 (이 기능이 만든 것만)
    url = REMOTE.format(full=full)
    base = ["clone", "--depth", "1", "--single-branch"]
    try:
        _git(base + ["--branch", BRANCH, url, str(work)], cwd=folder(s))
        new_branch = False
    except RuntimeError:
        _rm(work)
        _git(base + [url, str(work)], cwd=folder(s))
        _git(["checkout", "--orphan", BRANCH], cwd=work)
        _git(["rm", "-rf", "-q", "--ignore-unmatch", "."], cwd=work)
        new_branch = True
    # 이 브랜치에서 우리가 만드는 파일만 바꾼다
    for old in work.glob("hero.*"):
        old.unlink()
    (work / "index.html").write_text(build_html(s), encoding="utf-8")
    (work / "render.yaml").write_text(render_yaml(s), encoding="utf-8")
    img = image_path(s)
    if img:
        shutil.copy2(img, work / img.name)
    _git(["add", "-A"], cwd=work)
    if _run(["git", "diff", "--cached", "--quiet"], cwd=work).returncode == 0 and not new_branch:
        commit = _git(["rev-parse", "--short", "HEAD"], cwd=work).strip()
        changed = False
    else:
        _git(["-c", "user.name=" + (_run(["git", "config", "user.name"], cwd=ROOT).stdout.strip() or "allaboutdeploy"),
              "-c", "user.email=" + (_run(["git", "config", "user.email"], cwd=ROOT).stdout.strip() or "allaboutdeploy@users.noreply.github.com"),
              "commit", "-q", "-m", "Homepage: update from allaboutdeploy"], cwd=work)
        commit = _git(["rev-parse", "--short", "HEAD"], cwd=work).strip()
        _git(["push", "-u", "origin", BRANCH], cwd=work)
        changed = True
    st = read(s, "site.json", {})
    st.update(branch=BRANCH, commit=commit, pushed=datetime.now().isoformat(timespec="seconds"),
              branch_url=f"https://github.com/{full}/tree/{BRANCH}")
    write(s, "site.json", st)
    return {"commit": commit, "changed": changed, "new_branch": new_branch, "branch": BRANCH, **st}


def set_render_url(s, url):
    st = read(s, "site.json", {})
    st.update(render_url=url, published=datetime.now().isoformat(timespec="seconds"))
    write(s, "site.json", st)
