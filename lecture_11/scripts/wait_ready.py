#!/usr/bin/env python3
import json
from pathlib import Path
import time
path=Path(__file__).resolve().parents[1]/'runtime/sim_status.json'
end=time.monotonic()+120
while time.monotonic()<end:
    try:
        value=json.loads(path.read_text())
        if value.get('ready') and value.get('playing') and time.time()-value['wall_time']<4:
            print('Simulator ready; sim_time=',value['sim_time']);break
    except (FileNotFoundError,KeyError,json.JSONDecodeError):pass
    time.sleep(.25)
else:raise SystemExit('Simulator did not become ready within 120 seconds')
