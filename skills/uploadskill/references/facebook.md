# 페이스북 (크롬)

- 시작 주소: 패키지 `target` (기본 https://www.facebook.com/reels/create)
- 로그인 확인 방법: 들어가자마자 주소가 `facebook.com/login.php?next=...` 로 바뀌고 탭 제목이 「Facebook에 로그인」이면 로그아웃 상태 → 탭 그대로 두고 `login_needed`.

## 순서
1. `tabs_create_mcp` → target 으로 `navigate` → screenshot(scale 0.5) 한 장으로 로그인 여부 확인.
2. (로그인된 화면 순서는 아직 확인 못 함 — 다음 작업에서 채울 것)

## 주의 (확인 전 메모)
- `reels/create` 는 영상이 필요하다. 패키지 `kind: blog`·`text` 처럼 영상 파일이 없으면 릴스로는 못 올림 → 홈(https://www.facebook.com/)의 「무슨 생각을 하고 계신가요?」 글쓰기로 사진(`role: feed` 우선, 없으면 `thumb`) + 문구를 올리는 쪽을 검토.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 로그인 확인 | 탭 URL `login.php` | screenshot 없이 navigate 결과의 탭 URL 로도 판단 가능 |

## 안 된 방법

## 기록
- 2026-12-30 20261230-065744-72e0-01: 약 2분 · login_needed (로그아웃 상태, blog 글이라 영상 없음)
