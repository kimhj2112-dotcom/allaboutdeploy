# 네이버 블로그 (크롬) — 초안: 첫 작업에서 검증 후 고칠 것

- 시작 주소: 패키지 target (기본 https://blog.naver.com/GoBlogWrite.naver)
- 로그인 확인: 글쓰기 화면 대신 nid.naver.com 로그인 화면이 나오면 `login_needed`.

## 순서
1. 글쓰기 화면이 열리면 "작성 중인 글이 있습니다" 팝업 → **취소**(새로 쓰기). 도움말 패널이 덮으면 닫기.
2. 제목: 스마트에디터 ONE 제목 영역(`.se-title-text` / "제목" placeholder) 클릭 → 입력.
3. 본문: 본문 영역 클릭 → 문단별로 입력. `##` 소제목은 본문 서식 "소제목", `[이미지 n: 경로]` 줄은 그 자리에서 툴바 **사진** → `input[type=file]` 에 `file_upload`.
4. 대표 이미지: 패키지 files 의 role=thumb(custom) 이미지를 **본문 맨 위**에 사진으로 넣고, 사진 선택 → "대표" 지정.
5. 해시태그: 오른쪽 위 **발행** 버튼 → 발행 설정 패널의 태그 입력칸에 태그(# 없이) 입력, 엔터.
6. 게시 직전 멈춤이면 발행 설정 패널을 열어 둔 채(최종 **발행** 버튼 누르지 않음) `ready`.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 제목 | "제목 입력 영역" / `.se-title-text` | |
| 본문 | "본문 입력 영역" / `.se-component-content` | |
| 사진 | "툴바 사진 버튼" / `button.se-image-toolbar-button` | 그 뒤 input[type=file] |
| 발행 | "상단 발행 버튼" | 설정 패널이 열림 |

## 안 된 방법
- Claude in Chrome 이 blog.naver.com 을 "Claude cannot access this site" 로 막음 (2026-12-25, 2026-12-27 두 번). 도구가 다른 방법으로 들어가지 말라고 하므로 다시 시도하지 말고 바로 failed 로 남길 것. 크롬 확장 설정에서 사용자가 blog.naver.com 을 허용해야 함.

## 기록
- 2026-12-25 20261225-124352-4dd6-00: 약 2분 · 실패 — Claude in Chrome 이 blog.naver.com 을 "Claude cannot access this site" 로 차단(navigate 단계). 확장의 사이트 허용 설정이 필요. 화면 순서는 아직 미검증.
- 2026-12-27 20261227-195552-fa9b-02: 약 2분 · 실패 — 같은 사이트 차단(navigate 단계). 화면 순서는 아직 확인 못 함.
