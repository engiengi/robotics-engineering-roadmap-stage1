"""Read supplied actuator recordings offline. Does not connect to a motor."""
import argparse
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / 'samples/phact-phorce'

def load(name):
    with (SAMPLES / name).open() as stream:
        return list(csv.DictReader(stream))

def summary(name, actual, reference, scale=1.0, time_key='timeS', start=0.0, end=None):
    rows = [r for r in load(name) if float(r[time_key]) >= start and (end is None or float(r[time_key]) <= end)]
    if not rows:
        raise SystemExit('선택 구간에 샘플이 없습니다. 기록 범위 안에서 시작·끝 시각을 정하세요.')
    values = [float(r[actual]) * scale for r in rows]
    errors = [(float(r[reference]) - float(r[actual])) * scale for r in rows]
    return dict(samples=len(rows), min=min(values), max=max(values),
                rms_error=math.sqrt(sum(x*x for x in errors)/len(errors)),
                peak_error=max(map(abs, errors)))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment', choices=['current', 'position', 'hand'])
    parser.add_argument('--start', type=float, help='분석 시작 시각 [s]')
    parser.add_argument('--end', type=float, help='분석 끝 시각 [s]')
    args = parser.parse_args()
    selected = args.start is not None or args.end is not None
    start = args.start if args.start is not None else 0.0
    if not math.isfinite(start) or start < 0 or (args.end is not None and (not math.isfinite(args.end) or args.end <= start)):
        parser.error('시작은 0 이상, 끝은 시작보다 큰 유한한 시각이어야 합니다.')
    if args.experiment == 'current':
        result = {'unit': 'A', 'current': summary('current.csv', 'actual', 'reference', start=start, end=args.end)}
    elif args.experiment == 'position':
        result = {'unit': 'deg', 'note': 'Single trials; initial positions differ.'}
        for name in ['pid', 'afc']:
            for window_start in ([start] if selected else [0.0, 2.0]):
                window_end = args.end if selected else (10.0 if window_start else None)
                result[f'{name}_from_{window_start:g}s'] = summary(f'position-{name}.csv', 'actual', 'reference',180/math.pi,start=window_start,end=window_end)
    else:
        result = {'unit': 'deg', 'note': 'Edited playback; not original hand size/speed.'}
        for name in ['original', 'edited']:
            rows = load(f'hand-{name}.csv')
            q = [float(r['q1_deg']) for r in rows]
            result[name] = dict(duration_s=float(rows[-1]['t_s'])-float(rows[0]['t_s']),min=min(q),max=max(q))
        result['replay'] = summary('hand-replay.csv','pos_rad_1','pos_ref_1',180/math.pi,'time_from_window_start_s',start=start,end=args.end)
    if selected:
        result['selected_interval_s'] = {'start': start, 'end': args.end}
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
