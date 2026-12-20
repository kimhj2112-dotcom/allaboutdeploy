@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "EGO=C:\Program Files\Citro Labs\ego lite\Application\ego.exe"
set "PROFILE=%USERPROFILE%\writebase\.ego-profile"
if not exist "%PROFILE%" set "PROFILE=%~dp0.ego-profile"

rem 1) 메타 AI 검색용 작업 ego 창 (원격 디버깅 9222). writebase 와 같은 창을 같이 쓴다. 이미 켜져 있으면 건너뜀
curl -s -m 2 -o nul http://127.0.0.1:9222/json/version
if errorlevel 1 (
    echo [1/2] 작업용 ego 창을 엽니다 - meta.ai 에 한 번 로그인해 두세요
    start "" "%EGO%" --user-data-dir="%PROFILE%" --remote-debugging-port=9222 --no-first-run https://www.meta.ai/
) else (
    echo [1/2] 작업용 ego 창이 이미 켜져 있습니다
)

rem 2) 서버 (포트 8780). 이미 켜져 있으면 건너뜀
curl -s -m 3 -o nul http://127.0.0.1:8780/api/config
if errorlevel 1 (
    echo [2/2] 서버를 시작합니다. "ALLABOUTDEPLOY server" 창을 닫으면 꺼집니다
    start "ALLABOUTDEPLOY server" cmd /k "set PYTHONIOENCODING=utf-8&& python app.py"
) else (
    echo [2/2] 서버가 이미 실행 중입니다
)

for /l %%i in (1,1,60) do (
    curl -s -m 3 -o nul http://127.0.0.1:8780/api/config && goto ready
    ping -n 2 127.0.0.1 >nul
)
echo 서버가 2분 안에 뜨지 않았습니다. "ALLABOUTDEPLOY server" 창의 오류를 확인하세요.
pause
exit /b 1

:ready
echo 준비 완료: http://127.0.0.1:8780
start "" http://127.0.0.1:8780/
