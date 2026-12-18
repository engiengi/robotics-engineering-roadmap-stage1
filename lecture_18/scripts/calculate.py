#!/usr/bin/env python3
"""Lecture 18: small numerical examples from the slides (standard library only)."""
from output_paths import new_file
import argparse
import json
import math


def softmax(values):
    z = [math.exp(v - max(values)) for v in values]
    return [v / sum(z) for v in z]


def attention():
    q = k = v = [[1., 0.], [0., 1.]]
    score = [[sum(a*b for a, b in zip(qi, kj)) for kj in k] for qi in q]
    scaled = [[x / math.sqrt(2) for x in row] for row in score]
    weights = [softmax(row) for row in scaled]
    output = [[sum(w[j] * v[j][c] for j in range(2)) for c in range(2)] for w in weights]
    return dict(score=score, scaled=scaled, weights=weights, row_sums=[sum(r) for r in weights], output=output)


def learning():
    x, w, target, lr = 2., 2., 6., .1
    y = w * x
    gradient = (y - target) * x
    new_w = w - lr * gradient
    return dict(x=x, target=target, before=dict(w=w, y=y, loss=(y-target)**2/2),
                gradient=gradient, learning_rate=lr,
                after=dict(w=new_w, y=new_w*x, loss=(new_w*x-target)**2/2))


def actions():
    # Four illustrative bins, unrelated to a released model's vocabulary.
    edges = [-4., -2., 0., 2., 4.]
    value = .8
    index = next(i for i in range(4) if edges[i] <= value < edges[i+1])
    noise, target, step = -.4, .6, .5
    velocity = target-noise
    return dict(illustrative_bins_cm=edges, input_cm=value, bin_index=index,
                reconstructed=(edges[index]+edges[index+1])/2,
                reconstruction_error_cm=.2, correct_token_probability=.70, token_loss=-math.log(.70),
                flow_velocity=velocity, euler_positions=[noise, noise+step*velocity, noise+2*step*velocity],
                chunk_times_s=[0., .05, .10, .15], chunk_duration_s=.20)


def training():
    probability = softmax([2., 0.])[0]
    full = 1024*1024
    low_rank = 8*1024 + 1024*8
    return dict(clip_probability=probability, cross_entropy=-math.log(probability),
                samples=1200, batch=24, steps_per_epoch=1200//24, epochs=3, total_steps=150,
                W_parameters=full, AB_parameters=low_rank, trainable_percent=100*low_rank/full)


def episode():
    # Authored example: these are not measurements from a robot or public dataset.
    rgb_time = .200
    state_times = [.195, .205]
    nearest = min(state_times, key=lambda t: (round(abs(t-rgb_time), 9), t))
    actions = [[.01, 0., 0., 0., 0., 0., 1.],
               [.01, 0., 0., 0., 0., 0., 1.],
               [0., 0., .02, 0., 0., 0., 0.],
               [0., 0., .02, 0., 0., 0., 0.]]
    return dict(source='authored numeric example', rgb_time_s=rgb_time, state_time_s=nearest,
                time_difference_ms=round((rgb_time-nearest)*1000, 6),
                action_times_s=[.2, .3, .4, .5], action_shape=[4, 7],
                columns=['dx_m', 'dy_m', 'dz_m', 'drx_rad', 'dry_rad', 'drz_rad', 'gripper'],
                coordinate_frame='robot base', gripper_convention='0 closed, 1 open (example only)',
                actions=actions)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exercise', choices=['attention', 'learning', 'actions', 'training', 'episode'])
    parser.add_argument('--output', help='Write JSON to a new file; existing files are preserved.')
    args = parser.parse_args()
    result = globals()[args.exercise]()
    print('LECTURE 18 | ' + args.exercise.upper())
    for key, value in result.items():
        print(f'{key}: {json.dumps(value, ensure_ascii=False)}')
    if args.output:
        with new_file(args.output).open('w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
