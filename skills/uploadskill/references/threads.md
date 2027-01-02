# 스레드 (크롬)

- 시작 주소: https://www.threads.com/ (구 threads.net)
- 로그인 확인: 페이지를 열자마자 screenshot(scale 0.5) 한 장. 가운데 "Threads에서 소통해보세요" 팝업 + "Instagram으로 계속하기" 버튼이 보이면 로그인 안 된 상태 → 탭 그대로 두고 `login_needed` (2026-12-27 확인).

## 순서 (1~4 는 2027-01-02 확인, 이미지 첨부 · 게시는 미검증)
0. **먼저 볼 것**: 이미지가 세션에서 읽을 수 있는 폴더에 있어야 한다. `allaboutdeploy` 밖(예: `whatareaidoing`)에서 띄운 세션은 `data/thumbs/...` 도 거부된다 → 아래 「막힌 곳」.
1. `navigate https://www.threads.com/` → 3초 wait → screenshot. 피드와 "새로운 소식을 공유해보세요." 칸이 보이면 로그인됨.
2. 왼쪽 사람 아이콘(프로필) 클릭 → `get_page_text` 로 계정과 이전 게시물(중복) 확인.
3. 프로필의 "새로운 소식을 공유해보세요." 클릭 → 2초 wait → 바로 `computer type` (커서가 이미 본문에 있다). 빈 줄은 `key Enter` 2번.
4. 해시태그를 치면 주제 태그 추천이 뜬다. **Enter 를 누르지 말고** 추천 상자 오른쪽 위 x 를 누르면 글자 그대로 남는다.
5. 작성 창이 열린 뒤 `find "file input (input type=file) in compose dialog"` → 숨은 file-input ref 에 `file_upload` 로 role=feed 이미지.
6. description 에 `---` 가 있으면 "스레드에 추가"로 다음 조각(각 480자 이하).
7. 확인: `[role=dialog] [contenteditable=true]` 의 innerText 를 읽고 screenshot 한 장. 끝까지 게시면 창 안의 **게시**, 아니면 `ready`.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 작성 | "새로운 소식을 공유해보세요." | 클릭하면 작성 창 |
| 본문 | `[role=dialog] [contenteditable=true]` | `computer type` 됨 |
| 사진 | `file-input (hidden)` | 작성 창이 열려야 찾힘 |
| 이어쓰기 | "스레드에 추가" | 미검증 |

## 막힌 곳
- 2027-01-02: `file_upload` 가 feed 이미지를 "only files this session is allowed to read" 로 거부. 사용자가 `/add-dir` 로 폴더를 공유하거나 에이전트를 allaboutdeploy 폴더에서 띄워야 한다. 꼭 넣을 이미지(`custom: true`)가 빠지면 게시하지 않고 `ready` 로 남긴다.

## 안 된 방법
- 2026-12-30: navigate 는 됐지만(탭 제목 Threads) 그 탭에 screenshot·get_page_text·find 가 모두 "Couldn't determine which page this action targets" 로 실패. 그룹의 선택 탭이 다른 탭(빈 새 탭)으로 남아 있어서인 듯 — 다음엔 navigate 직후 2~3초 wait 후 시도, 그래도 안 되면 크롬 창에서 해당 탭을 앞으로 가져오도록 사용자에게 알림.

- 2026-12-31: 같은 오류("Couldn't determine which page…")가 navigate 직후에 또 났지만, `tabs_context_mcp` 를 다시 부른 뒤 `browser_batch`(wait 2초 → screenshot 0.5 → find)로 하니 화면이 읽혔다. 선택 탭이 다른 탭이어도 됐다. → 이 오류가 나면 바로 이 순서로 한 번 더.

## 기록
- 2026-12-27 20261227-174753-560a-01: 약 2분 · login_needed (리눅스 크롬 스레드 로그아웃 상태, 작성 단계 미검증)
- 2026-12-30 20261230-065744-72e0-02: 약 3분 · failed (크롬 확장이 탭 내용을 못 읽음, 로그인 여부 미확인)
- 2026-12-31 20261231-164958-7088-02: 약 2분 · login_needed ("Instagram으로 계속하기" 팝업, 작성 단계 여전히 미검증)
- 2027-01-02 20270102-203403-dbe9-01: 문구 입력까지 됨 · ready (이미지 첨부 거부, 게시 안 함 · 걸린 시간은 재지 않음)
