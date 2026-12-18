"""Move a simulated scene object visibly while real RGB-D inference keeps running."""
import argparse
import json
import math
import time
from pathlib import Path
from output_paths import new_dir, new_file, latest_path

ROOT = Path(__file__).resolve().parents[1]
HOME = {'Cup': [.46, .12, .002], 'Bottle': [.30, .02, .037], 'RedBlock': [.50, -.12, .025]}


def move_object(name, center, amplitude, period, cycles, output):
    request = ROOT / 'runtime/sim_request.json'
    records = []
    start = time.monotonic()
    duration = period * cycles
    while True:
        elapsed = min(time.monotonic() - start, duration)
        pos = list(center)
        pos[0] += amplitude * math.sin(2 * math.pi * elapsed / period)
        deadline = time.monotonic() + 5
        while request.exists() and time.monotonic() < deadline:
            time.sleep(.01)
        if request.exists():
            raise TimeoutError('Simulator stopped responding')
        payload = {'action': 'object_motion', 'object': name, 'position': pos}
        temporary = request.with_suffix('.tmp')
        temporary.write_text(json.dumps(payload))
        temporary.replace(request)
        records.append({'wall_time': time.time(), 'elapsed_s': elapsed, 'position_m': pos})
        if elapsed >= duration:
            break
        time.sleep(.04)
    target = new_file(output)
    target.write_text(json.dumps({'object': name, 'amplitude_m': amplitude, 'period_wall_s': period,
                                  'cycles': cycles, 'commands': records}, indent=2))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--object', choices=list(HOME), default='Cup')
    p.add_argument('--center', nargs=3, type=float)
    p.add_argument('--amplitude', type=float, default=.12)
    p.add_argument('--period', type=float, default=9.)
    p.add_argument('--cycles', type=float, default=3.)
    p.add_argument('--output', default='results/measurements/cup_motion_commands.json')
    args = p.parse_args()
    if not 0 <= args.amplitude <= .15 or args.period < 4 or args.cycles <= 0:
        raise ValueError('Use 0 <= amplitude <= 0.15, period >= 4, and cycles > 0')
    move_object(args.object, args.center or HOME[args.object], args.amplitude,
                args.period, args.cycles, args.output)


if __name__ == '__main__':
    main()
