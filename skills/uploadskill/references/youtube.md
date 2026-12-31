# 유튜브 (크롬)

- 시작 주소: https://studio.youtube.com → 로그인돼 있으면 `/channel/<채널 ID>` 대시보드로 바뀐다.
- 로그인 확인 방법: 「채널 대시보드」가 보이면 로그인된 상태.

## 순서
(1~2 는 확인됨. 파일을 넣은 뒤의 화면은 아직 해 보지 못했다.)
1. 대시보드 주소 뒤에 `/videos/upload?d=ud` 를 붙여 연다 → 「동영상 업로드」 창이 바로 뜬다.
2. 화면이 멈출 때까지 10초쯤 기다린 뒤 `find "upload dialog file input (input[type=file])"` → `file-input (hidden)` ref.
3. 그 ref 에 `file_upload` 로 영상을 넣는다. **아래 「막힌 곳」을 먼저 본다.**

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 영상 파일 | `file-input (hidden)` / `input[type=file]` | 업로드 창에 1개뿐 |

## 막힌 곳 (시작 전에 확인)
- 영상이 `~/makeshort/...` 에 있으면 `file_upload` 가 "only files this session is allowed to read" 로 거부한다. 사용자가 그 폴더를 세션에 공유해야 한다 (`/add-dir`, 또는 에이전트를 띄울 때 폴더 추가).
- `file_upload` 는 도구 설명상 한 번에 합계 10MB 까지다. 쇼츠 원본(71MB)은 폴더를 공유해도 걸릴 수 있다 (실제로 시험하지는 않음).
- 프로젝트 안으로 복사하거나 조각내어 넣는 방법은 사용자 승인을 받지 못해 쓰지 않았다. 사용자가 허락했을 때만 한다.
- 다른 길: 사용자가 업로드 창에서 직접 파일을 고르고, 에이전트가 문구부터 이어서 한다.

## 안 된 방법
- 페이지를 연 직후의 도구 호출: "Couldn't determine which page this action targets" · 스크립트 시간 초과. 10초쯤 기다리면 풀린다.
- 콘텐츠 목록(`ytcp-video-row`)으로 중복 확인: 여는 중이라 빈 값만 나왔다. 빈 값을 「중복 없음」으로 보지 않는다.

## 기록
- 2026-12-31 20261231-164958-7088-00: failed · 영상 파일 넣기에서 막힘 (폴더 미공유 · 10MB 한도), 게시 안 함
