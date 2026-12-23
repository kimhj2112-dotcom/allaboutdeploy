---
name: uploadskill
description: allaboutdeploy 배포 에이전트가 Claude in Chrome(리눅스 크롬)으로 플랫폼 업로드 화면을 빠르게 채우는 방법. 플랫폼별 검증된 순서는 references/ 에 있다.
---

# uploadskill (크롬판) — 빠른 업로드 작업 방식

윈도우 노트북은 ego 브라우저용 원본(`C:\Users\T470\.claude\skills\uploadskill`)을 쓰고,
리눅스 PC는 이 폴더(저장소 `skills/uploadskill`)를 쓴다. 고치면 git 으로 두 PC에 같이 간다.

## 1. 탭
- `tabs_context_mcp` → `tabs_create_mcp` 로 새 탭. **내가 만든 탭 id 만** 쓴다 (다른 배포 에이전트가 같은 크롬을 동시에 쓴다).
- 탭 id 를 잃으면 `tabs_context_mcp` 로 다시 찾는다. 다른 탭은 닫지 않는다.

## 2. 한 화면 = 도구 호출 최소
- 화면에 들어가면 `find`("제목 입력칸", "사진 추가 버튼" 등) 한 번으로 필요한 요소 ref 를 모두 받고, `form_input` 으로 몰아서 채운다.
- 글 편집기(contenteditable)는 `form_input` 이 안 먹으면 클릭 후 `computer` type, 길면 `javascript_tool` 로
  `document.execCommand('insertText', false, text)` (포커스 먼저).
- 확인은 screenshot 한 장. 매 단계 screenshot 을 찍지 않는다.

## 3. 파일
- `file_upload` 에 **절대 경로**. 파일 입력칸(`input[type=file]`)의 ref 는 `find` 로 찾는다 (버튼이 아니라 input).
- 업로드 진행 표시가 끝날 때까지 기다린 뒤 다음 단계.

## 4. 선택 항목 (썸네일 · 커버 · 위치 · 태그 사람)
- 2번 실패하면 건너뛰고 ready 노트에 적는다.

## 5. 멈춤 규칙
- 로그인 · 2단계 인증 · 캡차 → 탭을 그대로 두고 `login_needed`.
- confirm/alert 를 띄울 만한 버튼(나가기 · 삭제 · 임시저장 불러오기 팝업)은 피한다. 뜨면 크롬이 멈춘다.
- 결제 · 광고 · 홍보 · 유료 기능은 누르지 않는다.

## 6. 레퍼런스 작성 · 갱신 (필수)
작업이 끝나면 `references/<플랫폼>.md` 를 `_template.md` 형식으로 고친다.
- 실제로 된 **순서**, `find` 에 넣은 **이름**, 안 된 방법과 이유, 걸린 시간.
- 다음 에이전트가 탐색 없이 그대로 따라 할 수 있게 짧게. 다른 플랫폼 파일은 건드리지 않는다.
- `## 기록` 에 `날짜 작업ID: 걸린 시간 · 결과` 한 줄.
