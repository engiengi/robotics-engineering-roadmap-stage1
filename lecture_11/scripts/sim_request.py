#!/usr/bin/env python3
"""Control only this workcell's runtime mailbox; all replies come from Isaac."""
import argparse
import json
from pathlib import Path
import time
p=argparse.ArgumentParser();p.add_argument('action');p.add_argument('--json',default='{}');p.add_argument('--timeout',type=float,default=15)
a=p.parse_args(); runtime=Path(__file__).resolve().parents[1]/'runtime'; reply=runtime/'sim_response.json'
reply.unlink(missing_ok=True)
request={'action':a.action,**json.loads(a.json)}
tmp=runtime/'request.tmp';tmp.write_text(json.dumps(request));tmp.replace(runtime/'sim_request.json')
end=time.monotonic()+a.timeout
while time.monotonic()<end:
    if reply.exists(): print(reply.read_text());break
    time.sleep(.1)
else: raise SystemExit('Simulator did not acknowledge request')
