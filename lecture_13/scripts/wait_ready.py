import json,time
from pathlib import Path
root=Path(__file__).resolve().parents[1];deadline=time.monotonic()+600
while time.monotonic()<deadline:
 try:
  if json.loads((root/'runtime/sim_status.json').read_text()).get('state')=='ready':
   print('Isaac Sim 준비 완료. 센서 연결을 확인합니다.');break
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(1)
else:raise SystemExit('Simulator startup timeout: logs/sim.log')
