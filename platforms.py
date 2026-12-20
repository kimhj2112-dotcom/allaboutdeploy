"""배포처 목록 + 올리기 전 사전 준비 안내.

mode
  agent    : Paseo → Claude 에이전트가 로그인된 ego 브라우저로 업로드 화면에 넣는다 (기본은 '게시' 직전에 멈춤)
  compose  : 이 사이트가 바로 작성 화면 주소를 만들어 연다 (메일)
  guide    : 자동으로 올릴 수 없거나 계약·심사가 필요한 곳. 준비물 · 순서 · 주소만 안내

kinds  : music(음악) · longform(롱폼) · short(숏폼) · blog(블로그 글) · text(작성된 글)
hosts  : 에이전트가 들어갈 수 있는 도메인. 사용자가 붙여넣은 계정 주소도 이 도메인만 받는다.
"""
from urllib.parse import urlparse

KIND_LABEL = {"music": "음악", "longform": "롱폼 영상", "short": "숏폼 영상", "blog": "블로그 글", "text": "작성된 글"}

PLATFORMS = [
    # ---------------- 영상 ----------------
    {
        "id": "youtube", "name": "유튜브", "group": "영상", "mode": "agent", "kinds": ["longform", "short"],
        "url": "https://studio.youtube.com", "hosts": ["youtube.com", "youtu.be"],
        "account_hint": "채널 업로드 주소 예: https://studio.youtube.com/channel/UC.../videos/upload",
        "prep": [
            "ego 브라우저에 업로드할 구글 계정으로 로그인 (채널이 여러 개면 위 '계정 주소'에 그 채널의 스튜디오 주소를 넣으세요).",
            "15분이 넘는 영상 · 맞춤 썸네일 · 외부 링크는 휴대폰 인증이 필요합니다: https://www.youtube.com/verify",
            "AI로 만든 사실적인 영상은 업로드 화면의 '변경되거나 합성된 콘텐츠'에 '예'를 고릅니다 (에이전트가 자동으로 켬).",
            "숏폼은 세로 9:16 · 3분 이하, 롱폼은 1920×1080 mp4 권장. 배경음이 직접 만든 곡이 아니면 저작권 확인.",
            "처음 몇 번은 공개 범위를 '비공개'로 올려 확인한 뒤 공개로 바꾸는 것을 권합니다.",
        ],
    },
    {
        "id": "tiktok", "name": "틱톡", "group": "영상", "mode": "agent", "kinds": ["short", "longform"],
        "url": "https://www.tiktok.com/tiktokstudio/upload", "hosts": ["tiktok.com"],
        "prep": [
            "ego 브라우저에 틱톡 로그인. 데스크톱 업로드는 TikTok Studio에서 합니다.",
            "AI 생성 영상은 'AI 생성 콘텐츠' 표시를 켭니다 (에이전트가 자동으로 켬).",
            "세로 9:16 · 10분 이하. 캡션은 2,200자 이내.",
        ],
    },
    {
        "id": "instagram", "name": "인스타그램", "group": "SNS", "mode": "agent", "kinds": ["short", "blog", "music"],
        "url": "https://www.instagram.com", "hosts": ["instagram.com"],
        "prep": [
            "ego 브라우저에 인스타그램 로그인. 릴스는 웹의 '만들기 → 게시물'로 올립니다.",
            "블로그 글은 대표 이미지 + 요약 캡션 + '프로필 링크' 안내로, 음악은 커버 이미지와 함께 짧은 영상으로 만들어 올리는 방식이 현실적입니다.",
            "해시태그는 5개 이내 권장. 비즈니스/크리에이터 계정이면 인사이트를 볼 수 있습니다.",
        ],
    },
    {
        "id": "facebook", "name": "페이스북", "group": "SNS", "mode": "agent", "kinds": ["short", "longform", "blog", "text"],
        "url": "https://www.facebook.com/reels/create", "hosts": ["facebook.com", "fb.com"],
        "account_hint": "페이지로 올리려면 페이지 주소(https://www.facebook.com/<페이지>)를 넣으세요.",
        "prep": [
            "ego 브라우저에 페이스북 로그인. 개인 프로필이 아니라 페이지에 올리려면 페이지 관리자 권한이 있어야 합니다.",
            "블로그 글 · 작성된 글은 링크 게시물로 올립니다 (글 주소가 먼저 있어야 미리보기가 생깁니다).",
        ],
    },
    {
        "id": "threads", "name": "스레드", "group": "SNS", "mode": "agent", "kinds": ["text", "blog", "short"],
        "url": "https://www.threads.com", "hosts": ["threads.com", "threads.net"],
        "prep": [
            "인스타그램 계정으로 스레드 로그인 (ego 브라우저).",
            "한 게시물 500자 이내. 긴 글은 에이전트가 이어지는 글(스레드)로 나눕니다.",
        ],
    },
    # ---------------- 블로그 ----------------
    {
        "id": "naver_blog", "name": "네이버 블로그", "group": "블로그", "mode": "agent", "kinds": ["blog", "text"],
        "url": "https://blog.naver.com/GoBlogWrite.naver", "hosts": ["blog.naver.com", "naver.com"],
        "account_hint": "다른 블로그면 https://blog.naver.com/<블로그ID> 를 넣으세요.",
        "prep": [
            "ego 브라우저에 네이버 로그인. 2단계 인증이 켜져 있으면 처음 한 번 휴대폰 승인이 필요합니다.",
            "trendblog 글은 trendblog 사이트의 '🚀 네이버에 자동 입력'도 쓸 수 있습니다 (같은 방식).",
            "이미지는 글마다 저작권 확인 (AI 생성 이미지 · 직접 만든 그래픽 권장). 쿠팡 파트너스 링크를 넣으면 고지 문구가 꼭 들어가야 합니다.",
            "네이버 블로그는 공식 글쓰기 API가 없어서 자동 입력 후 '발행'은 직접 확인하고 누르는 것이 안전합니다.",
        ],
    },
    {
        "id": "blogger", "name": "구글 블로그 (Blogger)", "group": "블로그", "mode": "agent", "kinds": ["blog", "text"],
        "url": "https://www.blogger.com", "hosts": ["blogger.com", "blogspot.com"],
        "account_hint": "블로그가 여러 개면 https://www.blogger.com/blog/posts/<블로그ID> 를 넣으세요.",
        "prep": [
            "https://www.blogger.com 에서 블로그를 하나 만들어 둡니다 (구글 계정으로 무료).",
            "ego 브라우저에 그 구글 계정으로 로그인.",
            "애드센스를 붙이려면 블로그 설정 › 수익에서 신청 (글 10~20개 이상 쌓인 뒤 권장).",
        ],
    },
    {
        "id": "tistory", "name": "티스토리", "group": "블로그", "mode": "agent", "kinds": ["blog", "text"],
        "url": "https://www.tistory.com", "hosts": ["tistory.com"],
        "account_hint": "https://<블로그이름>.tistory.com/manage/newpost 를 넣으면 바로 글쓰기 화면이 열립니다.",
        "prep": ["카카오 계정으로 티스토리 로그인 (ego 브라우저).", "티스토리 Open API는 종료돼서 브라우저 입력만 됩니다."],
    },
    # ---------------- 음악 ----------------
    {
        "id": "melon", "name": "멜론 등재 (음원 유통)", "group": "음악", "mode": "guide", "kinds": ["music"],
        "url": "https://routenote.com/kr/", "hosts": ["routenote.com", "melon.com", "distrokid.com"],
        "links": [
            ["루트노트 (멜론·지니·벅스·플로·바이브 발매)", "https://routenote.com/kr/"],
            ["루트노트 앨범 등록 가이드", "https://routenote.com/kr/blog/?p=2121"],
            ["멜론 파트너센터 (유통사·기획사용)", "https://partners.melon.com"],
            ["한국음악저작권협회 (작사·작곡 저작권 등록)", "https://www.komca.or.kr"],
        ],
        "prep": [
            "멜론은 개인이 직접 올릴 수 없습니다. 멜론과 계약된 음원 유통사(애그리게이터)를 거쳐야 합니다. 개인은 보통 루트노트 같은 무료 유통사를 씁니다.",
            "⚠ AI로 만든 곡: 루트노트는 2026-08-17 안내에서 AI 생성 콘텐츠를 국내 파트너(멜론 등)로 보내지 않는다고 밝혔습니다. makemusic 의 제미나이 · Suno 곡은 멜론 등재가 거절될 가능성이 큽니다. 가사 · 멜로디를 직접 쓰고 사람이 부른 곡만 신청하세요.",
            "준비물: 음원 WAV(16bit/44.1kHz 이상) · 앨범 커버 3000×3000 JPG(글자·로고·외부 URL 없이) · 곡명 · 아티스트명 · 작사/작곡/편곡자 실명 · 장르 · 발매 희망일(심사 때문에 2~4주 뒤로).",
            "가사를 멜론에 표시하려면 유통사 등록 화면에 가사를 함께 넣습니다. 성인 표현이 있으면 '19금' 표시.",
            "정산을 받으려면 본인 명의 계좌 · 신분 확인(국내 유통 정산은 주민등록번호가 필요한 경우가 많음)이 필요합니다.",
            "저작권료(작사·작곡)를 따로 받으려면 한국음악저작권협회에 회원 가입 후 작품을 신고합니다 (선택).",
        ],
    },
    {
        "id": "soundcloud", "name": "사운드클라우드", "group": "음악", "mode": "agent", "kinds": ["music"],
        "url": "https://soundcloud.com/upload", "hosts": ["soundcloud.com"],
        "prep": ["ego 브라우저에 사운드클라우드 로그인. 무료 계정은 총 3시간까지 업로드.", "AI 생성 곡은 설명에 'AI-generated'를 밝히는 것을 권장."],
    },
    # ---------------- 메일 ----------------
    {
        "id": "email", "name": "메일 보내기", "group": "메일", "mode": "compose", "kinds": ["music", "longform", "short", "blog", "text"],
        "url": "https://mail.google.com", "hosts": ["mail.google.com"],
        "account_hint": "받는 사람 메일 주소를 넣으세요 (여러 명은 쉼표).",
        "prep": [
            "Gmail 작성 화면이 제목·본문이 채워진 채로 열립니다. 첨부(영상·음원)는 크기 때문에 드라이브 링크로 넣는 것을 권합니다.",
            "보내기 버튼은 직접 누릅니다 (잘못 보낸 메일은 되돌릴 수 없어서).",
        ],
    },
    # ---------------- 스토어 · 커머스 ----------------
    {
        "id": "playstore", "name": "플레이스토어 (앱)", "group": "스토어", "mode": "guide", "kinds": ["music", "longform", "short", "blog", "text"],
        "url": "https://play.google.com/console", "hosts": ["play.google.com"],
        "links": [
            ["Google Play Console", "https://play.google.com/console"],
            ["개발자 계정 만들기 도움말", "https://support.google.com/googleplay/android-developer/answer/6112435?hl=ko"],
            ["신규 개인 계정 테스트 요건", "https://support.google.com/googleplay/android-developer/answer/14151465?hl=ko"],
        ],
        "prep": [
            "플레이스토어에는 '앱(AAB 파일)'만 올라갑니다. 영상·음악·글을 그대로 올릴 수는 없고, 그 콘텐츠를 보여 주는 앱(예: 이 사이트 콘텐츠를 모은 웹앱 → TWA로 포장)을 만들어야 합니다.",
            "개발자 계정 등록비 25달러(1회) · 본인 인증(신분증) · 연락처 인증.",
            "2023-11-13 이후 만든 개인 계정은 정식 출시 전에 비공개 테스트를 테스터 12명 이상, 14일 연속 진행해야 합니다.",
            "개인정보처리방침 URL · 앱 아이콘 512×512 · 스크린샷 2장 이상 · 콘텐츠 등급 설문 · 데이터 보안 양식이 필요합니다.",
            "전자책으로 팔고 싶다면 앱 대신 아래 'Google Play 도서'를 쓰세요.",
        ],
    },
    {
        "id": "playbooks", "name": "Google Play 도서 (전자책)", "group": "스토어", "mode": "guide", "kinds": ["blog", "text"],
        "url": "https://play.google.com/books/publish", "hosts": ["play.google.com"],
        "links": [["Play 도서 파트너 센터", "https://play.google.com/books/publish"]],
        "prep": [
            "블로그 글 · 작성된 글을 모아 EPUB 또는 PDF로 만들면 전자책으로 판매/무료 배포할 수 있습니다.",
            "파트너 센터 가입 · 판매하려면 결제 프로필(세금 정보 · 계좌)이 필요합니다. 표지 이미지(1:1.6 비율 권장).",
        ],
    },
    {
        "id": "coupang_partners", "name": "쿠팡 파트너스 (링크 수익)", "group": "커머스", "mode": "guide", "kinds": ["blog", "text", "short", "longform"],
        "url": "https://partners.coupang.com", "hosts": ["partners.coupang.com", "coupang.com", "link.coupang.com"],
        "links": [["쿠팡 파트너스", "https://partners.coupang.com"]],
        "prep": [
            "쿠팡 회원이면 가입할 수 있고, 블로그·유튜브 등 활동 채널 주소를 등록합니다. 수익 15만 원 이상 쌓이면 최종 승인 심사.",
            "링크 생성: 파트너스 › 링크 생성에서 상품을 검색해 단축 링크를 만듭니다.",
            "링크가 들어간 글·영상에는 반드시 '이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.' 문구를 눈에 띄게 넣어야 합니다 (공정위 지침). 이 사이트의 '준비'에서 문구를 자동으로 붙일 수 있습니다.",
        ],
    },
    {
        "id": "coupang_wing", "name": "쿠팡 판매 (WING)", "group": "커머스", "mode": "guide", "kinds": ["music", "longform", "short", "blog", "text"],
        "url": "https://wing.coupang.com", "hosts": ["wing.coupang.com", "coupang.com"],
        "links": [["쿠팡 WING 판매자센터", "https://wing.coupang.com"]],
        "prep": [
            "쿠팡은 실물 상품(또는 일부 e쿠폰) 판매처입니다. 영상·음악 파일을 그대로 팔 수는 없고, 굿즈 · 실물 음반 · 인쇄한 책 같은 상품이 있어야 합니다.",
            "판매자 가입 준비물: 사업자등록증 · 통신판매업 신고증 · 대표자 명의 정산 계좌 · 신분 확인.",
            "콘텐츠 홍보 목적이면 '쿠팡 파트너스'가 더 맞습니다.",
        ],
    },
]

BY_ID = {p["id"]: p for p in PLATFORMS}


def check_url(platform_id, url):
    """계정 주소 검사. 메일은 주소 형식, 나머지는 https + 그 플랫폼 도메인 (custom 은 https 아무 곳)."""
    url = (url or "").strip()
    if platform_id == "email":
        import re
        addrs = [a.strip() for a in url.split(",") if a.strip()]
        if not addrs or not all(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", a) for a in addrs):
            return "메일 주소 형식이 아닙니다 (예: someone@example.com)"
        return None
    u = urlparse(url)
    host = (u.hostname or "").lower()
    if u.scheme != "https" or not host:
        return "https:// 로 시작하는 주소를 넣어 주세요"
    if platform_id == "custom":
        return None
    p = BY_ID.get(platform_id)
    if not p:
        return "알 수 없는 플랫폼입니다"
    if not any(host == h or host.endswith("." + h) for h in p["hosts"]):
        return f"{p['name']} 주소가 아니에요 ({host})"
    return None
