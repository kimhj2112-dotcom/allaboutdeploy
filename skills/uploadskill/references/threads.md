# 스레드 (크롬) — 초안: 첫 작업에서 검증 후 고칠 것

- 시작 주소: https://www.threads.com/ (구 threads.net)
- 로그인 확인: 페이지를 열자마자 screenshot(scale 0.5) 한 장. 가운데 "Threads에서 소통해보세요" 팝업 + "Instagram으로 계속하기" 버튼이 보이면 로그인 안 된 상태 → 탭 그대로 두고 `login_needed` (2026-12-27 확인).

## 순서
1. 상단 "새로운 소식이 있나요?" 입력칸(또는 왼쪽 + 버튼) 클릭 → 작성 창.
2. 패키지 description 을 `---` 로 나눈 조각들을 차례로: 첫 조각 입력 → role=feed 이미지 첨부(작성 창의 사진 아이콘 → input[type=file]) → "스레드에 추가"로 다음 조각.
3. 각 조각은 480자 이하(패키지에서 이미 나눔).
4. 게시 직전 멈춤이면 **게시** 누르지 않고 `ready`.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 작성 | "새 스레드 작성 입력칸" | contenteditable |
| 사진 | "미디어 첨부 버튼" → `input[type=file]` | |
| 이어쓰기 | "스레드에 추가" | |

## 안 된 방법
- 2026-12-30: navigate 는 됐지만(탭 제목 Threads) 그 탭에 screenshot·get_page_text·find 가 모두 "Couldn't determine which page this action targets" 로 실패. 그룹의 선택 탭이 다른 탭(빈 새 탭)으로 남아 있어서인 듯 — 다음엔 navigate 직후 2~3초 wait 후 시도, 그래도 안 되면 크롬 창에서 해당 탭을 앞으로 가져오도록 사용자에게 알림.

- 2026-12-31: 같은 오류("Couldn't determine which page…")가 navigate 직후에 또 났지만, `tabs_context_mcp` 를 다시 부른 뒤 `browser_batch`(wait 2초 → screenshot 0.5 → find)로 하니 화면이 읽혔다. 선택 탭이 다른 탭이어도 됐다. → 이 오류가 나면 바로 이 순서로 한 번 더.

## 기록
- 2026-12-27 20261227-174753-560a-01: 약 2분 · login_needed (리눅스 크롬 스레드 로그아웃 상태, 작성 단계 미검증)
- 2026-12-30 20261230-065744-72e0-02: 약 3분 · failed (크롬 확장이 탭 내용을 못 읽음, 로그인 여부 미확인)
- 2026-12-31 20261231-164958-7088-02: 약 2분 · login_needed ("Instagram으로 계속하기" 팝업, 작성 단계 여전히 미검증)
