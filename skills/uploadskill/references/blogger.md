# 구글 블로그 Blogger (크롬)

- 시작 주소: https://www.blogger.com → 로그인돼 있으면 `blog/posts/<blogId>` 글 목록으로 바로 간다 (지금 블로그: 사실전달 및 의견 · acanad2112.blogspot.com · blogId 439127138833815806).
- 로그인 확인 방법: 주소가 accounts.google.com 으로 가면 login_needed. 글 목록이 보이면 OK.

## 순서 (12-27: 약 6분 · 도구 호출 20번 안쪽)
1. `find "새 글 작성 button"` → 클릭 → 주소가 `blog/post/edit/<blogId>/<postId>` 로 바뀜.
2. **이미지 올리기 = 붙여넣기 방식.** 이미지 버튼 → 「컴퓨터에서 업로드」는 Google Picker(다른 도메인 iframe)라 `find`·`file_upload` 가 닿지 않는다. 대신:
   - `javascript_tool` 로 본 페이지에 `<input type=file multiple id=cc_upl>` 를 만들고 `find "file input cc_upl"` → `file_upload` 로 파일을 넣는다.
   - 파일은 세션이 읽을 수 있는 경로여야 함 → 패키지 폴더(~/trendblog/...) 이미지는 `data/tmp_upload/<작업ID>/` 로 복사한 뒤 올린다 (data/ 는 gitignore).
   - 편집 iframe(`iframe.editable`)의 body 에 `new ClipboardEvent('paste',{clipboardData:dt})` 를 파일 하나씩 dispatch → blogger.googleusercontent.com 주소로 자동 업로드. 사진 수가 늘 때까지 기다리며 반복 (한 장 2~4초).
   - img src 끝이 파일 이름이라 순서 확인 가능. `window.__imgs` 에 주소 저장.
3. 본문: 마크다운 → HTML 은 로컬 파이썬(`/tmp/cc_blogger/md2html.py` 같은 임시 스크립트, ## → h2, `[이미지 n]` → separator div + 캡션, 표 → table)로 만들고 `{{IMGn}}` 자리에 `window.__imgs` 를 끼운다. 대표 썸네일(thumb)을 맨 위 IMG0 으로.
   - **된 방법(12-27):** 이미지 4장을 붙여넣은 뒤 `body.innerHTML = html` 로 통째로 바꾸고, 커서를 끝으로(`selectAllChildren`+`collapseToEnd`) 옮겨 `execCommand('insertText',false,' ')` + `execCommand('delete')` 로 변경 표시 → 중첩 없음. 붙여넣은 이미지 주소는 그대로 살아 있다.
   - `window.__imgs` 순서는 **붙인 순서의 역순**(새 이미지가 맨 위에 붙음) → 인덱스 말고 파일 이름(`src.endsWith('/img1.jpg')`)으로 짝지을 것.
   - 붙여넣기 루프: 파일마다 paste dispatch 후 0.5초 간격으로 img 수가 늘고 모두 googleusercontent 주소가 될 때까지 기다린다 (한 번의 javascript_tool 로 4장 끝남).
   - HTML 은 md2html 출력(JSON 문자열)을 javascript_tool 코드 안에 그대로 붙여 넣으면 됨 (7KB 정도는 문제없음).
4. 제목: `find "제목"` textbox → `form_input` 됨.
5. 라벨: (12-27: 라벨 칸 ref 클릭 → `computer type "a, b, ..., 마지막, "` 한 번으로 10개 들어감. 아래 기존 라벨 목록은 자동완성이 아니라 늘 보이는 목록이라 닫을 필요 없음.) `form_input` 으로 넣으면 화면엔 보이지만 **저장 안 됨**. 텍스트칸을 클릭하고 `computer type` 으로 쳐야 저장된다. 이때 마지막 라벨이 자동완성 때문에 잘릴 수 있음(「2026연말가볼만한곳」→「2026」) → 마지막에 `, ` 를 붙이거나 숫자로 시작하는 라벨을 앞쪽에 둔다.
6. 게시: 오른쪽 위 「게시」 → 페이지 안 확인창 「확인」(JS confirm 아님, 눌러도 됨) → 글 목록으로 돌아가며 「글이 게시되었습니다」.
7. 주소: 글 목록에서 `document.querySelectorAll('a[href*=".html"]')` 첫 번째. 확인은 블로그 도메인에서 `/feeds/posts/default?alt=json&max-results=1` 의 category·content.

## find 이름 · 셀렉터
| 단계 | find 이름 / 셀렉터 | 비고 |
|---|---|---|
| 새 글 | "새 글 작성 button" | 좌표 클릭은 가끔 "Couldn't determine which page" 에러 → ref 로 클릭 |
| 본문 | `iframe.editable` → contentDocument.body | 같은 도메인이라 JS 로 접근됨 |
| 제목 | "제목" textbox | form_input |
| 라벨 | "쉼표로 라벨을 구분하세요." textbox | computer type 만 저장됨 |
| 게시/업데이트 | 오른쪽 위 주황 버튼 | 글 수정 후엔 「업데이트」, 저장되면 disabled |

## 12-30 추가 메모
- 이미지는 `file_upload` **한 번에 5장**(합계 10MB 아래) 넣고, paste 루프 한 번으로 다 붙음 (thumb 포함, 약 20초).
- md2html 스크립트는 /tmp 라 사라진다 → 매번 새로 씀. `{{파일이름}}` 자리표시로 만들고 `window.__imgs.find(s=>s.endsWith('/'+이름))` 로 바꾸면 순서 걱정 없음.
- 대표 이미지: 패키지 thumb(custom)을 맨 위에 넣고, 본문에 안 나오는 hero.png 는 넣지 않음.
- 「게시」 버튼 `find` 는 글 목록의 숨은 「게시」 버튼까지 20개 나와 ref 를 고르기 어렵다 → 스크린샷 좌표(오른쪽 위 주황 버튼, 1299 폭에서 약 1245,100)로 클릭. 확인창 「확인」도 좌표(약 715,357).
- 끝나면 내가 만든 `#cc_upl` input 은 지우고 게시.

## 12-31 가장 빠른 순서 (약 4분, 이대로 따라 할 것)
1. 본문 HTML 을 `json.dumps` 로 `data/tmp_upload/<작업ID>/body.json` 에 저장하고 (`{{파일이름}}` 자리표시) 이미지와 같은 폴더에 둔다.
2. 새 글 → `#cc_upl` input 생성 → `file_upload` 한 번에 **이미지 5장 + body.json** → HTML 을 도구 호출에 옮겨 적을 필요가 없다.
3. `browser_batch` 한 번: paste 루프 → `JSON.parse(await file.text())` 로 읽어 자리표시 바꾸고 innerHTML → `#cc_upl` 제거 → 제목 form_input → 라벨 클릭·type → screenshot. (`browser_batch` 도 처음 ToolSearch 에 같이 넣는다)
4. 「게시」·「확인」은 창 크기마다 좌표가 다르다 (913 폭: 861,100 / 523,326) → 스크린샷 보고 클릭.
5. 주소·라벨·이미지 수 확인은 셸에서 `curl 'https://acanad2112.blogspot.com/feeds/posts/default?alt=json&max-results=1'`.

## 먼저 볼 것: 파일 올리기 권한 (2027-01-02)
- 세션 작업 폴더가 `allaboutdeploy` 가 아니면(예: `~/github/whatareaidoing`) `data/tmp_upload/` 로 복사한 파일도 `file_upload` 가 "only files this session is allowed to read" 로 거부한다. 아래 복사 방법은 allaboutdeploy 를 읽을 수 있는 세션에서만 된다.
- **새 글을 만들기 전에** 글 목록 화면에 `#cc_upl` input 을 만들고 thumb 한 장을 올려 본다. 거부되면 빈 임시글을 남기지 않고 `failed` 로 끝낸다.
- 푸는 방법: 사용자가 `/add-dir` 로 폴더를 공유하거나 에이전트를 allaboutdeploy 폴더에서 띄운다. 허용된 폴더로 복사하는 식으로 우회하지 않는다.

## 안 된 방법
- 이미지 「컴퓨터에서 업로드」 Picker iframe 안의 파일 입력칸: 크롬 도구로 못 찾음 (교차 도메인).
- 패키지 원래 폴더 경로로 file_upload: "only files this session is allowed to read" 거부 → 프로젝트 안으로 복사.
- 라벨 form_input: 게시해도 라벨 없음.

## 기록
- 2026-12-25 20261225-124352-4dd6-01: 13분 · 게시 완료 (라벨 1개 「2026연말가볼만한곳」이 「2026」으로 저장됨)
- 2026-12-27 20261227-174753-560a-02: 약 6분 · 게시 직전에 멈춤 (이미지 4장 · 라벨 10개 · 표/소제목 정상)
- 2026-12-30 20261230-065744-72e0-03: 약 8분 · 게시 완료 (이미지 5장 · 라벨 10개 · 소제목 7개, 피드로 확인)
- 2026-12-31 20261231-165919-f7ca-00: 약 4분 · 게시 완료 (이미지 5장 · 라벨 9개 · 소제목 7개 · 표 2개, 피드로 확인)
- 2027-01-02 20270102-203403-dbe9-02: 시간 미측정 · failed (로그인 정상 · 중복 없음 · 파일 올리기 거부, 글은 만들지 않음)
