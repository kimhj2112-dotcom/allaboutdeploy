"""배포 작업 상태 기록 (에이전트가 실행). 사이트의 진행 목록에 바로 보인다.

  python tools/deploy_log.py <job_id> --status running --note "유튜브 스튜디오 여는 중"
  python tools/deploy_log.py <job_id> --status published --url https://youtu.be/...

서버가 쓰는 data/deploys.json 은 건드리지 않고 data/status/<job_id>.json 에만 쓴다 (동시에 써서 기록이 사라지는 것 방지).
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
STATUSES = ["running", "ready", "published", "login_needed", "payment_needed", "failed"]  # payment_needed: 결제 화면이 나와 멈춤 (사용자 승인 필요)

ap = argparse.ArgumentParser()
ap.add_argument("job_id")
ap.add_argument("--status", choices=STATUSES)
ap.add_argument("--url")
ap.add_argument("--note")
a = ap.parse_args()

try:
    jobs = json.loads((DATA / "deploys.json").read_text(encoding="utf-8"))
except (OSError, ValueError):
    jobs = []
if not any(j["id"] == a.job_id for j in jobs):
    raise SystemExit(f"작업 {a.job_id} 이 없습니다")

path = DATA / "status" / f"{a.job_id}.json"
path.parent.mkdir(parents=True, exist_ok=True)
try:
    st = json.loads(path.read_text(encoding="utf-8"))
except (OSError, ValueError):
    st = {"log": []}
if a.status:
    st["status"] = a.status
if a.url:
    st["url"] = a.url
if a.note:
    st.setdefault("log", []).append(f"{datetime.now():%H:%M} {a.note}")
st["updated"] = datetime.now().isoformat(timespec="seconds")
tmp = path.with_suffix(".tmp")
tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")
tmp.replace(path)
print(f"{a.job_id}: {st.get('status', '')} {st.get('url', '')}")
