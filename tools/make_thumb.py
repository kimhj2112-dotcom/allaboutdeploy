"""썸네일 자동 제작 (썸네일 에이전트가 실행) — 배경 이미지 + 문구 → 플랫폼별 크기 썸네일 → 콘텐츠에 붙이기.

  <python> tools/make_thumb.py --item <콘텐츠ID> --bg <배경 이미지 경로> --headline "요즘 뜨는\\n새벽 감성" \
      [--sub "작은 글"] [--accent "새벽"] [--layout big_left] [--color "#ffdd00"] \
      --slots thumb:blog,feed,cover [--check]

- layout: big_left(큰 글자 왼쪽) · center_impact(가운데 한 방) · number(큰 숫자) · news_bar(아래 자막바)
          · minimal(깔끔한 블로그형) · vertical_cover(세로 위아래 글자) — 썸네일 제작 탭의 구성 이름과 같다.
- slots: thumb:blog(1200×630) · thumb:youtube(1280×720) · feed(인스타·스레드 4:5, 1080×1350) · cover(숏폼·릴스 9:16, 1080×1920)
- 결과는 data/thumbs/<콘텐츠>/ 에 저장되고 '이 콘텐츠 썸네일로 쓰기'까지 된다 (배포 패키지 files 의 role=thumb/feed/cover).
- --check 면 저장하지 않고 data/thumbs/_preview/ 에 미리보기만 만든다 (에이전트가 눈으로 확인할 때).
출력: JSON 한 줄 {"ok": true, "slots": {"thumb": "<파일>", ...}}
"""
import argparse
import base64
import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402

SIZES = {"thumb:blog": (1200, 630), "thumb:youtube": (1280, 720), "thumb": (1200, 630),
         "feed": (1080, 1350), "cover": (1080, 1920)}
PRESET = {"thumb:blog": "blog", "thumb:youtube": "youtube", "thumb": "blog", "feed": "portrait", "cover": "shorts"}
LAYOUTS = ("big_left", "center_impact", "number", "news_bar", "minimal", "vertical_cover")


# ---------------- 글꼴 (PC마다 다름) ----------------
def _font_candidates():
    if os.getenv("THUMB_FONT"):
        yield os.environ["THUMB_FONT"], None
    if os.name == "nt":
        win = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
        for n in ("malgunbd.ttf", "malgun.ttf"):
            yield str(win / n), None
    else:
        for n in ("NotoSansCJK-Black.ttc", "NotoSansCJK-Bold.ttc"):
            for d in ("/usr/share/fonts/opentype/noto", "/usr/share/fonts/noto-cjk", "/usr/share/fonts/google-noto-cjk"):
                yield f"{d}/{n}", "KR"
        for n in ("NanumGothicExtraBold.ttf", "NanumGothicBold.ttf"):
            yield f"/usr/share/fonts/truetype/nanum/{n}", None


def _find_font():
    for path, want in _font_candidates():
        if not Path(path).is_file():
            continue
        if not want:
            return path, 0
        for i in range(10):  # .ttc 안에서 한국어(KR) 글꼴 고르기
            try:
                f = ImageFont.truetype(path, 20, index=i)
            except OSError:
                break
            if want in " ".join(f.getname()):
                return path, i
        return path, 0
    raise SystemExit("한글 글꼴을 찾지 못했습니다 (THUMB_FONT 환경변수로 지정하세요)")


FONT_PATH, FONT_INDEX = _find_font()


def font(size):
    return ImageFont.truetype(FONT_PATH, max(8, int(size)), index=FONT_INDEX)


# ---------------- 도우미 ----------------
def cover_fit(img, w, h):
    """이미지를 w×h 에 꽉 차게 (가운데 자르기)."""
    s = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def wrap(text, f, max_w, draw):
    """줄바꿈(\\n)은 지키고, 넘치는 줄은 단어(없으면 글자) 단위로 나눈다."""
    out = []
    for para in text.split("\n"):
        words = para.split(" ")
        cur = ""
        for w_ in words:
            cand = (cur + " " + w_).strip()
            if draw.textlength(cand, font=f) <= max_w:
                cur = cand
                continue
            if cur:
                out.append(cur)
            cur = ""
            for ch in w_:  # 한 단어가 너무 길면 글자 단위
                if draw.textlength(cur + ch, font=f) > max_w and cur:
                    out.append(cur)
                    cur = ""
                cur += ch
        out.append(cur)
    return out


def fit_text(text, box_w, box_h, start, draw, min_size=20, line_gap=1.12):
    size = start
    while size > min_size:
        f = font(size)
        lines = wrap(text, f, box_w, draw)
        if len(lines) * size * line_gap <= box_h and all(draw.textlength(l, font=f) <= box_w for l in lines):
            return f, lines, size
        size = int(size * 0.92)
    f = font(min_size)
    return f, wrap(text, f, box_w, draw), min_size


def draw_lines(draw, lines, f, size, x, y, align, box_w, fill, accent, accent_color, stroke, line_gap=1.12, shadow=True):
    """accent 에 든 단어는 accent_color 로."""
    acc = [a for a in (accent or "").split(",") if a.strip()]
    for i, line in enumerate(lines):
        lw = draw.textlength(line, font=f)
        lx = x if align == "left" else x + (box_w - lw) / 2
        ly = y + i * size * line_gap
        # 조각 나누기 (강조 단어)
        parts, rest = [], line
        while rest:
            hit = min(((rest.find(a.strip()), a.strip()) for a in acc if rest.find(a.strip()) >= 0), default=None)
            if not hit:
                parts.append((rest, fill)); break
            pos, word = hit
            if pos:
                parts.append((rest[:pos], fill))
            parts.append((word, accent_color))
            rest = rest[pos + len(word):]
        cx = lx
        for seg, color in parts:
            if shadow:
                draw.text((cx + size * 0.04, ly + size * 0.05), seg, font=f, fill=(0, 0, 0, 150))
            draw.text((cx, ly), seg, font=f, fill=color, stroke_width=stroke, stroke_fill=(0, 0, 0))
            cx += draw.textlength(seg, font=f)


def gradient(w, h, direction, alpha_from, alpha_to):
    g = Image.new("L", (w, h))
    px = g.load()
    n = w if direction == "x" else h
    for i in range(n):
        a = int(alpha_from + (alpha_to - alpha_from) * i / max(1, n - 1))
        if direction == "x":
            for j in range(h):
                px[i, j] = a
        else:
            for j in range(w):
                px[j, i] = a
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    layer.putalpha(g)
    return layer


def hex_rgb(c, default=(255, 221, 0)):
    c = (c or "").lstrip("#")
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) if len(c) == 6 else default
    except ValueError:
        return default


# ---------------- 구성 ----------------
def render(bg, w, h, layout, headline, sub, accent, color):
    img = cover_fit(bg.convert("RGB"), w, h).convert("RGBA")
    d = ImageDraw.Draw(img)
    vertical = h > w * 1.2
    if vertical and layout in ("big_left", "versus"):
        layout = "vertical_cover"
    acc_rgb = hex_rgb(color)
    white = (255, 255, 255)
    pad = int(min(w, h) * 0.06)
    big = int(h * (0.16 if not vertical else 0.085))

    if layout == "big_left":
        img.alpha_composite(gradient(w, h, "x", 215, 0))
        d = ImageDraw.Draw(img)
        bw = int(w * 0.58) - pad
        f, lines, s = fit_text(headline, bw, h * 0.62, big, d)
        th = len(lines) * s * 1.12
        y = (h - th) / 2 - (h * 0.05 if sub else 0)
        draw_lines(d, lines, f, s, pad, y, "left", bw, white, accent, acc_rgb, max(2, s // 18))
        if sub:
            fs, sl, ss = fit_text(sub, bw, h * 0.14, int(s * 0.38), d)
            draw_lines(d, sl, fs, ss, pad, y + th + s * 0.25, "left", bw, acc_rgb, "", acc_rgb, max(1, ss // 20))

    elif layout in ("center_impact", "number"):
        img.alpha_composite(Image.new("RGBA", (w, h), (0, 0, 0, 95)))
        d = ImageDraw.Draw(img)
        bw = w - pad * 2
        top = pad
        if layout == "number" and sub:  # sub = 큰 숫자
            fn, nl, ns = fit_text(sub, bw, h * 0.42, int(h * (0.42 if not vertical else 0.2)), d)
            draw_lines(d, nl, fn, ns, pad, top, "center", bw, acc_rgb, "", acc_rgb, max(3, ns // 16))
            top += len(nl) * ns * 1.05
            sub = ""
        f, lines, s = fit_text(headline, bw, h - top - pad - (h * 0.12 if sub else 0), big, d)
        th = len(lines) * s * 1.12
        y = top + (h - top - pad - th - (h * 0.1 if sub else 0)) / 2
        draw_lines(d, lines, f, s, pad, y, "center", bw, white, accent, acc_rgb, max(3, s // 14))
        if sub:
            fs, sl, ss = fit_text(sub, bw, h * 0.1, int(s * 0.36), d)
            draw_lines(d, sl, fs, ss, pad, y + th + s * 0.2, "center", bw, acc_rgb, "", acc_rgb, max(1, ss // 18))

    elif layout == "news_bar":
        bar_h = int(h * (0.3 if not vertical else 0.2))
        img.alpha_composite(gradient(w, h, "y", 0, 120))
        d = ImageDraw.Draw(img)
        d.rectangle((0, h - bar_h, w, h), fill=(*acc_rgb, 240))
        bw = w - pad * 2
        f, lines, s = fit_text(headline, bw, bar_h * 0.8, int(bar_h * 0.6), d)
        th = len(lines) * s * 1.12
        dark = sum(acc_rgb) > 450
        draw_lines(d, lines, f, s, pad, h - bar_h + (bar_h - th) / 2, "center", bw, (20, 20, 30) if dark else white,
                   accent, (200, 20, 30) if dark else (255, 240, 120), 0, shadow=False)
        if sub:
            fs = font(int(bar_h * 0.22))
            tw = d.textlength(sub, font=fs)
            d.rounded_rectangle((pad, pad, pad + tw + bar_h * 0.3, pad + bar_h * 0.36), radius=int(bar_h * 0.08), fill=(225, 30, 40))
            d.text((pad + bar_h * 0.15, pad + bar_h * 0.06), sub, font=fs, fill=white)

    elif layout == "minimal":
        img = img.convert("RGB").filter(ImageFilter.GaussianBlur(max(2, w // 200))).convert("RGBA")
        img.alpha_composite(Image.new("RGBA", (w, h), (0, 0, 0, 60)))
        d = ImageDraw.Draw(img)
        bx_w, bx_h = int(w * 0.78), int(h * (0.62 if not vertical else 0.4))
        bx, by = (w - bx_w) // 2, (h - bx_h) // 2
        d.rounded_rectangle((bx, by, bx + bx_w, by + bx_h), radius=int(min(w, h) * 0.03), fill=(255, 255, 255, 235))
        ip = int(bx_w * 0.07)
        f, lines, s = fit_text(headline, bx_w - ip * 2, bx_h * (0.62 if sub else 0.8), int(bx_h * 0.3), d)
        th = len(lines) * s * 1.12
        sub_h = bx_h * 0.18 if sub else 0
        y = by + (bx_h - th - sub_h) / 2
        draw_lines(d, lines, f, s, bx + ip, y, "center", bx_w - ip * 2, (22, 26, 40), accent, acc_rgb if sum(acc_rgb) < 600 else (230, 60, 40), 0, shadow=False)
        if sub:
            fs, sl, ss = fit_text(sub, bx_w - ip * 2, sub_h, int(s * 0.42), d)
            draw_lines(d, sl, fs, ss, bx + ip, y + th + s * 0.15, "center", bx_w - ip * 2, (90, 96, 110), "", (90, 96, 110), 0, shadow=False)

    else:  # vertical_cover: 위에 큰 제목, 아래 작은 글
        img.alpha_composite(gradient(w, h, "y", 200, 0).crop((0, 0, w, h)))
        img.alpha_composite(gradient(w, h, "y", 0, 170))
        d = ImageDraw.Draw(img)
        bw = w - pad * 2
        top = h * (0.12 if vertical else 0.08)  # 숏폼은 위쪽 상태 표시줄 자리 비움
        f, lines, s = fit_text(headline, bw, h * 0.36, int(w * (0.14 if vertical else 0.09)), d)
        draw_lines(d, lines, f, s, pad, top, "center", bw, white, accent, acc_rgb, max(3, s // 14))
        if sub:
            fs, sl, ss = fit_text(sub, bw, h * 0.12, int(s * 0.45), d)
            ty = h * (0.66 if vertical else 0.78)  # 숏폼 아래 버튼·설명 자리는 비운다
            draw_lines(d, sl, fs, ss, pad, ty, "center", bw, acc_rgb, "", acc_rgb, max(2, ss // 16))
    return img.convert("RGB")


def to_jpeg(img, limit=1_900_000):
    q = 92
    while True:
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= limit or q <= 55:
            return buf.getvalue()
        q -= 7


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--item", required=True)
    ap.add_argument("--bg", required=True, help="배경 이미지 경로 (제미나이 · 메타 AI 로 만든 것 / 원래 썸네일)")
    ap.add_argument("--headline", required=True, help="큰 글자. 줄바꿈은 \\n")
    ap.add_argument("--sub", default="", help="작은 글 (number 구성에서는 큰 숫자)")
    ap.add_argument("--accent", default="", help="강조할 단어 (쉼표로 여러 개)")
    ap.add_argument("--layout", default="big_left", choices=LAYOUTS)
    ap.add_argument("--color", default="#ffdd00", help="강조색")
    ap.add_argument("--slots", default="thumb:blog", help="thumb:blog · thumb:youtube · feed · cover (쉼표로)")
    ap.add_argument("--template", default="", help="고른 참고 템플릿 이름 (기록용)")
    ap.add_argument("--check", action="store_true", help="저장하지 않고 미리보기만")
    a = ap.parse_args()

    headline = a.headline.replace("\\n", "\n")
    bg_path = Path(a.bg).expanduser()
    if not bg_path.is_file():
        raise SystemExit(f"배경 이미지가 없습니다: {bg_path}")
    bg = Image.open(bg_path)
    bg.load()

    out = {}
    for slot in [s.strip() for s in a.slots.split(",") if s.strip()]:
        if slot not in SIZES:
            raise SystemExit(f"모르는 slot: {slot} (thumb:blog · thumb:youtube · feed · cover)")
        w, h = SIZES[slot]
        img = render(bg, w, h, a.layout, headline, a.sub, a.accent, a.color)
        raw = to_jpeg(img)
        base = slot.split(":")[0]
        if a.check:
            p = ROOT / "data" / "thumbs" / "_preview" / f"{base}.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
            out[base] = str(p)
            continue
        import thumbs  # 저장 + '이 콘텐츠 썸네일로 쓰기'
        design = {"auto": True, "preset": PRESET[slot], "layout": a.layout, "headline": headline, "sub": a.sub,
                  "accent": a.accent, "color": a.color, "bg_file": str(bg_path), "template": a.template}
        m = thumbs.save(a.item, "data:image/jpeg;base64," + base64.b64encode(raw).decode(), design, PRESET[slot],
                        use_as=base, name=f"자동 · {a.template or a.layout}")
        out[base] = m["file"]
    print(json.dumps({"ok": True, "check": a.check, "slots": out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
