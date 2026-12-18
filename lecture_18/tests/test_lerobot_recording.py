"""Alignment regression tests using the included real recording, not generated demonstrations."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from lerobot_recording import ARM, align, read_recording


class RecordedAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = read_recording(ROOT/'samples/pick_run')

    def test_default_grid_and_causality(self):
        plan = align(self.rec, 2, .75, .12)
        self.assertEqual([len(s) for s in plan['segments']], [83])
        self.assertEqual(plan['rejected'], [])
        for i, row in enumerate(plan['segments'][0]):
            self.assertEqual(row['grid_index'], i)
            self.assertEqual(row['grid_stamp_s'], plan['origin_s']+i/2)
            self.assertLessEqual(row['rgb_stamp_s'], row['grid_stamp_s'])
            self.assertLessEqual(row['state_stamp_s'], row['grid_stamp_s'])
            self.assertGreaterEqual(row['action_stamp_s'], row['grid_stamp_s'])
            self.assertEqual(len(row['action']), 7)

    def test_missing_intervals_are_split_not_compressed(self):
        plan = align(self.rec, 2, .2, .12)
        self.assertEqual(sum(map(len, plan['segments'])), 42)
        self.assertEqual(len(plan['segments']), 20)
        self.assertEqual(len(plan['rejected']), 41)
        valid = set()
        for segment in plan['segments']:
            indices = [r['grid_index'] for r in segment]
            self.assertEqual(indices, list(range(indices[0], indices[-1]+1)))
            valid.update(indices)
        rejected = {r['grid_index'] for r in plan['rejected']}
        self.assertFalse(valid & rejected)
        self.assertEqual(valid | rejected, set(range(83)))

    def test_clock_reset_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); (root/'camera').mkdir()
            stamps=self.rec['stamps'].copy(); stamps[10]=0
            (root/'camera/frame_stamps.json').write_text(json.dumps(stamps))
            with self.assertRaisesRegex(ValueError, 'reset'):
                read_recording(root)

    def test_joint_order_comes_from_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'recording';shutil.copytree(ROOT/'samples/pick_run', root)
            path=root/'ros/messages.jsonl';records=[json.loads(s) for s in path.read_text().splitlines()]
            for record in records:
                record['message']['name'].reverse()
                record['message']['position'].reverse()
            path.write_text('\n'.join(json.dumps(r) for r in records)+'\n')
            reordered=read_recording(root)
            self.assertEqual(self.rec['states'],reordered['states'])
            self.assertEqual(self.rec['actions'],reordered['actions'])
            self.assertEqual(self.rec['manifest']['source_group_id'], reordered['manifest']['source_group_id'])
            self.assertEqual(ARM,[f'panda_joint{i}' for i in range(1,8)])

    def test_bad_limits_are_rejected(self):
        for fps,age,gap in [(0,.75,.12),(2,0,.12),(2,.75,float('nan'))]:
            with self.assertRaises(ValueError):align(self.rec,fps,age,gap)


if __name__ == '__main__':
    unittest.main()
