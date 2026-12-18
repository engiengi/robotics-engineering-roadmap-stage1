"""Build a clean, self-contained course source package from an explicit allowlist."""
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = ROOT.name.split('_')[-1]
OUT = ROOT / 'deliverables'
OUT.mkdir(exist_ok=True)
ALLOWLIST = ['README.md', 'docs/DATA_INDEX.md', 'docs/EXECUTION.md', 'docs/LEROBOT_SETUP.md', 'docs/TROUBLESHOOTING.md', 'docs/images/actions_comparison.png', 'docs/images/actions_terminal.png', 'docs/images/alignment_controls.png', 'docs/images/attention_comparison.png', 'docs/images/attention_experiment.png', 'docs/images/attention_mask_output.jpg', 'docs/images/attention_terminal.png', 'docs/images/chunk_time.jpg', 'docs/images/compare_alignment.png', 'docs/images/compare_attention.png', 'docs/images/compare_chunk.png', 'docs/images/compare_learning.png', 'docs/images/compare_lora.png', 'docs/images/compare_quantization.png', 'docs/images/comparison_gui.png', 'docs/images/episode_comparison.png', 'docs/images/episode_terminal.png', 'docs/images/interactive_lab.png', 'docs/images/learning_comparison.png', 'docs/images/learning_controls.png', 'docs/images/learning_terminal.png', 'docs/images/lerobot_action_chunk_mask.png', 'docs/images/lerobot_rgb_comparison.png', 'docs/images/lerobot_terminal.png', 'docs/images/lora_rank.jpg', 'docs/images/quantization_bins.jpg', 'docs/images/quantization_boundary.jpg', 'docs/images/training_terminal.png', 'docs/videos/compare_alignment.mp4', 'docs/videos/compare_attention.mp4', 'docs/videos/compare_chunk.mp4', 'docs/videos/compare_learning.mp4', 'docs/videos/compare_lora.mp4', 'docs/videos/compare_quantization.mp4', 'docs/관찰기록.md', 'requirements-lerobot.txt', 'samples/pick_run/README.md', 'samples/pick_run/camera/frame_stamps.json', 'samples/pick_run/camera/frames/000000.jpg', 'samples/pick_run/camera/frames/000005.jpg', 'samples/pick_run/camera/frames/000010.jpg', 'samples/pick_run/camera/frames/000015.jpg', 'samples/pick_run/camera/frames/000020.jpg', 'samples/pick_run/camera/frames/000025.jpg', 'samples/pick_run/camera/frames/000030.jpg', 'samples/pick_run/camera/frames/000035.jpg', 'samples/pick_run/camera/frames/000040.jpg', 'samples/pick_run/camera/frames/000045.jpg', 'samples/pick_run/camera/frames/000050.jpg', 'samples/pick_run/camera/frames/000055.jpg', 'samples/pick_run/camera/frames/000060.jpg', 'samples/pick_run/camera/frames/000065.jpg', 'samples/pick_run/camera/frames/000070.jpg', 'samples/pick_run/camera/frames/000075.jpg', 'samples/pick_run/camera/frames/000080.jpg', 'samples/pick_run/camera/frames/000085.jpg', 'samples/pick_run/camera/frames/000090.jpg', 'samples/pick_run/camera/frames/000095.jpg', 'samples/pick_run/camera/frames/000100.jpg', 'samples/pick_run/camera/frames/000105.jpg', 'samples/pick_run/camera/frames/000110.jpg', 'samples/pick_run/camera/frames/000115.jpg', 'samples/pick_run/camera/frames/000120.jpg', 'samples/pick_run/camera/frames/000125.jpg', 'samples/pick_run/camera/frames/000130.jpg', 'samples/pick_run/camera/frames/000135.jpg', 'samples/pick_run/camera/frames/000140.jpg', 'samples/pick_run/camera/frames/000145.jpg', 'samples/pick_run/camera/frames/000150.jpg', 'samples/pick_run/camera/frames/000155.jpg', 'samples/pick_run/camera/frames/000160.jpg', 'samples/pick_run/camera/frames/000165.jpg', 'samples/pick_run/camera/frames/000170.jpg', 'samples/pick_run/camera/frames/000175.jpg', 'samples/pick_run/camera/frames/000180.jpg', 'samples/pick_run/camera/frames/000185.jpg', 'samples/pick_run/camera/frames/000190.jpg', 'samples/pick_run/camera/frames/000195.jpg', 'samples/pick_run/camera/frames/000200.jpg', 'samples/pick_run/camera/frames/000205.jpg', 'samples/pick_run/camera/frames/000210.jpg', 'samples/pick_run/camera/frames/000215.jpg', 'samples/pick_run/camera/frames/000220.jpg', 'samples/pick_run/camera/frames/000225.jpg', 'samples/pick_run/camera/frames/000230.jpg', 'samples/pick_run/camera/frames/000235.jpg', 'samples/pick_run/camera/frames/000240.jpg', 'samples/pick_run/camera/frames/000245.jpg', 'samples/pick_run/camera/frames/000250.jpg', 'samples/pick_run/camera/frames/000255.jpg', 'samples/pick_run/camera/frames/000260.jpg', 'samples/pick_run/camera/frames/000265.jpg', 'samples/pick_run/camera/frames/000270.jpg', 'samples/pick_run/camera/frames/000275.jpg', 'samples/pick_run/camera/frames/000280.jpg', 'samples/pick_run/camera/frames/000285.jpg', 'samples/pick_run/camera/frames/000290.jpg', 'samples/pick_run/camera/frames/000295.jpg', 'samples/pick_run/camera/frames/000300.jpg', 'samples/pick_run/camera/frames/000305.jpg', 'samples/pick_run/camera/frames/000310.jpg', 'samples/pick_run/camera/frames/000315.jpg', 'samples/pick_run/camera/frames/000320.jpg', 'samples/pick_run/camera/frames/000325.jpg', 'samples/pick_run/camera/frames/000330.jpg', 'samples/pick_run/camera/frames/000335.jpg', 'samples/pick_run/camera/frames/000340.jpg', 'samples/pick_run/camera/frames/000345.jpg', 'samples/pick_run/camera/frames/000350.jpg', 'samples/pick_run/camera/frames/000355.jpg', 'samples/pick_run/camera/frames/000360.jpg', 'samples/pick_run/camera/frames/000365.jpg', 'samples/pick_run/camera/frames/000370.jpg', 'samples/pick_run/camera/frames/000375.jpg', 'samples/pick_run/camera/frames/000380.jpg', 'samples/pick_run/camera/frames/000385.jpg', 'samples/pick_run/camera/frames/000390.jpg', 'samples/pick_run/camera/frames/000395.jpg', 'samples/pick_run/camera/frames/000400.jpg', 'samples/pick_run/camera/frames/000405.jpg', 'samples/pick_run/camera/frames/000410.jpg', 'samples/pick_run/camera/frames/000415.jpg', 'samples/pick_run/camera/frames/000420.jpg', 'samples/pick_run/camera/frames/000425.jpg', 'samples/pick_run/camera/frames/000430.jpg', 'samples/pick_run/camera/frames/000435.jpg', 'samples/pick_run/camera/frames/000440.jpg', 'samples/pick_run/camera/frames/000445.jpg', 'samples/pick_run/camera/frames/000450.jpg', 'samples/pick_run/moveit/pick_lift_summary.json', 'samples/pick_run/ros/messages.jsonl', 'scripts/build_episode.py', 'scripts/calculate.py', 'scripts/compare.py', 'scripts/experiment.py', 'scripts/export_lerobot.py', 'scripts/inspect_lerobot.py', 'scripts/interactive_lab.py', 'scripts/lab_ui.py', 'scripts/lerobot_recording.py', 'scripts/output_paths.py', 'scripts/visualize.py', 'student/GUI_SETUP.md', 'student/SETUP.md', 'student/cpu_desktop.sh', 'tests/test_lerobot_recording.py', '매뉴얼.md']
paths = {ROOT / name for name in ALLOWLIST}
shared_guides = [ROOT.parent / 'README.md', ROOT.parent / '매뉴얼.md']
assert all(path.is_file() for path in shared_guides)
assert all(path.is_file() for path in paths), "Missing allowlisted source file"

forbidden = re.compile(r'/home/[^/\s]+|/Users/[^/\s]+|-----BEGIN .*PRIVATE KEY-----', re.I)
text_types = {'.html', '.md', '.py', '.sh', '.json', '.jsonl', '.yaml', '.yml', '.xml', '.txt', '.csv', '.rviz', '.toml', '.usda'}
entries = []
for path in sorted(paths):
    data = path.read_bytes()
    if path.suffix in text_types:
        assert not forbidden.search(data.decode()), f'Private information: {path.relative_to(ROOT)}'
    entries.append({'path': str(path.relative_to(ROOT)), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
target = OUT / f'Lecture{NUMBER}_student.zip'
temporary = target.with_suffix('.zip.tmp')
with zipfile.ZipFile(temporary, 'w', zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(paths):
        info = zipfile.ZipInfo(str(Path(ROOT.name) / path.relative_to(ROOT)))
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, path.read_bytes())
    for path in shared_guides:
        info = zipfile.ZipInfo(path.name)
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, path.read_bytes())
    info = zipfile.ZipInfo(f'{ROOT.name}/FILE_MANIFEST.json')
    info.external_attr = 0o100644 << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    archive.writestr(info, json.dumps(entries, indent=2))
with zipfile.ZipFile(temporary) as archive:
    assert archive.testzip() is None
    names = set(archive.namelist())
    for name in names:
        if not name.endswith('.md'): continue
        for link in re.findall(r'\]\(([^)]+)\)', archive.read(name).decode()):
            if '://' in link or link.startswith('#'): continue
            import posixpath
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(name), link.split('#')[0]))
            # Shared guides also link to the separately supplied lesson folders.
            if resolved.startswith('lecture_') and not resolved.startswith(ROOT.name + '/'):
                assert (ROOT.parent / resolved).is_file(), f'Missing companion source: {resolved}'
                continue
            assert resolved in names, f'Broken package link: {name} -> {link}'
temporary.replace(target)
report = {'file': target.name, 'files': len(entries) + 1 + len(shared_guides), 'bytes': target.stat().st_size,
          'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'private_text_scan': 'pass',
          'relative_links': 'pass', 'zip_crc': 'pass'}
(OUT / 'student_package_validation.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, indent=2))
