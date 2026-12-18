"""Project mailbox, acknowledged only by the real running simulator."""
import argparse,json,time,uuid
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('action');p.add_argument('--case');p.add_argument('--json',default='{}');p.add_argument('--timeout',type=float,default=25);a=p.parse_args()
r=Path(__file__).resolve().parents[1]/'runtime';token=uuid.uuid4().hex
request={'action':a.action,'case':a.case,'id':token,**json.loads(a.json)}
tmp=r/'request.tmp';tmp.write_text(json.dumps(request));tmp.replace(r/'request.json')
deadline=time.monotonic()+a.timeout
while time.monotonic()<deadline:
 try:
  reply=json.loads((r/'response.json').read_text())
  if reply.get('id')==token:
   print(json.dumps(reply,indent=2))
   result=reply.get('result',{})
   if isinstance(result,dict) and result.get('output_directory'):print('이번 기록:',result['output_directory'])
   raise SystemExit(0 if reply.get('ok') else 1)
 except (FileNotFoundError,json.JSONDecodeError):pass
 time.sleep(.1)
raise SystemExit('Simulator did not acknowledge request; check logs.')
