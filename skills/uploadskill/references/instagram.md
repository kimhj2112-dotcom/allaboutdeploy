# 인스타그램 (크롬) — 만들기 창 열기까지 검증 (2027-01-02), 파일 올리기 이후는 미검증

- 시작 주소: https://www.instagram.com/
- 로그인 확인: 왼쪽 메뉴에 "만들기"가 없고 로그인 폼(「Instagram으로 로그인」 · 전화번호/사용자 이름 칸)이 보이면 `login_needed`. 첫 화면 screenshot(scale 0.5) 한 장이면 판별된다 (2026-12-27 확인).

## 순서
0. 프로필(`/kimhj2112/`)을 먼저 열어 최근 게시물에 같은 콘텐츠가 있는지 본다.
1. 왼쪽 메뉴 **게시물**(`svg[aria-label="게시물"]` 을 감싼 `a[href="#"]`)을 `javascript_tool` 로 click → "새 게시물 만들기" 창이 바로 열린다. 좁은 창에서는 "만들기" 글자가 안 보인다 (로그아웃 아님).
2. "컴퓨터에서 선택" 창의 `input[type=file]` 에 `file_upload`:
   - 숏폼/영상 콘텐츠 → 영상 파일(릴스로 올라감). 커버는 편집 단계의 "커버 사진" → role=cover 이미지.
   - 글 · 블로그 · 음악 → role=feed(4:5) 이미지. 자르기 단계에서 비율 **4:5** 선택.
3. **다음** → (필터) **다음** → 캡션 칸에 패키지 description 입력.
4. AI 생성(패키지 ai_generated) 이면 "고급 설정" → "AI 레이블 추가" 켜기.
5. 게시 직전 멈춤이면 **공유하기** 누르지 않고 `ready`.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 만들기 | `svg[aria-label="게시물"]` → `closest('a[href="#"]')` | 2027-01-02 확인 |
| 파일 | "파일 input" → file-input 이 3개 나온다. 만들기 창을 연 뒤 새로 생긴 것(ref 번호가 가장 큰 것)으로 추정 | 올리기 미검증 |
| 캡션 | "문구 입력" / `div[aria-label="문구를 입력하세요..."]` | contenteditable |

## 안 된 방법
- `file_upload` 가 "only files this session is allowed to read can be uploaded" 로 거부 (2027-01-02). 세션 작업 폴더가 `~/github/whatareaidoing` 이라 `~/github/allaboutdeploy/data/thumbs/` 파일이 허용 범위 밖이었다. 사용자가 `/add-dir` 로 폴더를 허용해야 한다. 복사 등으로 우회하지 말고 `failed` 로 남긴다.
- 탭을 만든 직후 screenshot 이 "Couldn't determine which page" 오류 → `tabs_context_mcp` 한 번 부르고 다시 찍으면 된다.
- (미검증 · 주의) `file_upload` 도구 설명에 한 번에 합계 10MB 미만 제한이 있다. 숏폼 final.mp4 는 71MB 였다 (2026-12-31) → 로그인 후에도 영상 올리기가 막힐 수 있으니 파일 크기를 먼저 본다.

## 파일 고르기 메모
- 블로그 글 패키지에 role=feed 가 없을 수 있다 (2026-12-30 확인). 그때는 role=thumb(custom) 이미지를 쓰고 자르기에서 원본 비율 · 4:5 중 고른다.

## 기록
- 2026-12-27 20261227-174753-560a-00: 약 1분 · login_needed (리눅스 크롬 로그아웃 상태, 업로드 순서는 아직 미검증)
- 2026-12-30 20261230-065744-72e0-00: 약 1분 · login_needed (리눅스 크롬 여전히 로그아웃, 업로드 순서 미검증)
- 2026-12-31 20261231-164958-7088-01: 약 1분 · login_needed (리눅스 크롬 로그아웃, 업로드 순서 미검증)
- 2027-01-02 20270102-203403-dbe9-00: 시간 미측정 · failed (로그인 정상 · 만들기 창 열림 · 세션 폴더 권한으로 파일 올리기 거부)
