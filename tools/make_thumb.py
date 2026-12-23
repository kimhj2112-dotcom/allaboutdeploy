"""썸네일 자동 제작 (썸네일 에이전트가 실행) — 배경 이미지 + 문구 → 플랫폼별 크기 썸네일 → 콘텐츠에 붙이기.

  <python> tools/make_thumb.py --item <콘텐츠ID> --bg <배경 이미지 경로> --headline "요즘 뜨는\\n새벽 감성" \
      [--sub "작은 글"] [--accent "새벽"] [--layout big_left] [--color "#ffdd00"] \
      --slots thumb:blog,feed,cover [--check]

- layout: big_left(큰 글자 왼쪽) · center_impact(가운데 한 방) · number(큰 숫자) · news_bar(아래 자막바)
          · minimal(깔끔한 블로그형) · vertical_cover(세로 위아래 글자)
- slots: thumb:blog(1200×630) · thumb:youtube(1280×720) · feed(인스타·스레드 4:5) · cover(숏폼·릴스 9:16)
- --check 면 저장하지 않고 data/thumbs/_preview/ 에 미리보기만 만든다 (에이전트가 눈으로 확인할 때).
그리는 코드는 thumbgen.py (사이트의 「문구 · 이미지 수정」도 같은 코드).
출력: JSON 한 줄 {"ok": true, "slots": {"thumb": "<파일>", ...}}
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import thumbgen  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--item", required=True)
    ap.add_argument("--bg", required=True, help="배경 이미지 경로 (제미나이 · 메타 AI 로 만든 것 / 원래 썸네일)")
    ap.add_argument("--headline", required=True, help="큰 글자. 줄바꿈은 \\n")
    ap.add_argument("--sub", default="", help="작은 글 (number 구성에서는 큰 숫자)")
    ap.add_argument("--accent", default="", help="강조할 단어 (쉼표로 여러 개)")
    ap.add_argument("--layout", default="big_left", choices=thumbgen.LAYOUTS)
    ap.add_argument("--color", default="#ffdd00", help="강조색")
    ap.add_argument("--slots", default="thumb:blog", help="thumb:blog · thumb:youtube · feed · cover (쉼표로)")
    ap.add_argument("--template", default="", help="고른 참고 템플릿 이름 (기록용)")
    ap.add_argument("--check", action="store_true", help="저장하지 않고 미리보기만")
    a = ap.parse_args()
    try:
        res = thumbgen.make(a.item, a.bg, a.headline, a.sub, a.accent, a.layout, a.color, a.slots, a.template, check=a.check)
    except (ValueError, RuntimeError) as e:
        raise SystemExit(str(e))
    out = {}
    for base, v in res.items():
        if a.check:
            p = ROOT / "data" / "thumbs" / "_preview" / f"{base}.jpg"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(v)
            out[base] = str(p)
        else:
            out[base] = v["file"]
    print(json.dumps({"ok": True, "check": a.check, "slots": out}, ensure_ascii=False))


if __name__ == "__main__":
    main()
