#!/usr/bin/env python3
import csv,json,math
from pathlib import Path
root=Path(__file__).resolve().parents[2];d=root/'samples/thor-sdk'
r=json.loads((d/'direct-result.json').read_text());t0=r['motion_t0_ns'];end=r['duration_s']
rows=list(csv.DictReader((d/'direct-feedback.csv').open()))
for axis,node in [(0,'02'),(2,'04')]:
 x=[v for v in rows if int(v['axis'])==axis and 0<=(int(v['monotonic_ns'])-t0)/1e9<=end]
 actual=[math.degrees(float(v['position_rad'])) for v in x]
 error=[math.degrees(float(v['position_rad'])-float(v['reference_rad'])) for v in x]
 rms=math.sqrt(sum(e*e for e in error)/len(error))
 print(f'Phact {node}: {len(x)} samples; span={max(actual)-min(actual):.2f} deg; RMS={rms:.3f} deg')
