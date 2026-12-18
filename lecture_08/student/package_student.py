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
ALLOWLIST = ['README.md', 'docs/DATA_INDEX.md', 'docs/EXECUTION.md', 'docs/HARDWARE.md', 'docs/PHACT_PHORCE.md', 'docs/images/angle_experiment.png', 'docs/images/commutation_direction.jpg', 'docs/images/datasheet_terminal.png', 'docs/images/design_controls.png', 'docs/images/design_experiment.png', 'docs/images/foc_basics.png', 'docs/images/foc_clarke.png', 'docs/images/foc_park.png', 'docs/images/foc_reverse.jpg', 'docs/images/foc_terminal.png', 'docs/images/gear_terminal.png', 'docs/images/interactive_lab.png', 'docs/images/load_controls.png', 'docs/images/maxon_666602_catalog.png', 'docs/images/phact-phorce/current-tracking.png', 'docs/images/phact-phorce/hand-original-edited.png', 'docs/images/phact-phorce/hand-replay-only.png', 'docs/images/phact-phorce/hand-target-actual.png', 'docs/images/phact-phorce/pcm-connectors.jpg', 'docs/images/phact-phorce/pcm-setup.jpg', 'docs/images/phact-phorce/phact-device.png', 'docs/images/phact-phorce/phact-modes.png', 'docs/images/phact-phorce/phact-sensors.png', 'docs/images/phact-phorce/phact-settings.png', 'docs/images/phact-phorce/phact-tuning.png', 'docs/images/phact-phorce/phorce-axis.png', 'docs/images/phact-phorce/phorce-builder.png', 'docs/images/phact-phorce/phorce-playback.png', 'docs/images/phact-phorce/phorce-servo-off.png', 'docs/images/phact-phorce/phorce-validation.png', 'docs/images/phact-phorce/phorce-zero.png', 'docs/images/phact-phorce/position-afc.png', 'docs/images/phact-phorce/position-only.png', 'docs/images/pwm_controls.png', 'docs/videos/commutation_playback.mp4', 'docs/videos/phact-phorce/phact-current.mp4', 'docs/videos/phact-phorce/phact-position-afc.mp4', 'docs/videos/phact-phorce/phact-position-pid.mp4', 'docs/videos/phact-phorce/phact-temperature.mp4', 'docs/videos/phact-phorce/phact-voltage.mp4', 'samples/phact-phorce/README.md', 'samples/phact-phorce/current.csv', 'samples/phact-phorce/hand-edited.csv', 'samples/phact-phorce/hand-original.csv', 'samples/phact-phorce/hand-replay.csv', 'samples/phact-phorce/position-afc.csv', 'samples/phact-phorce/position-pid.csv', 'scripts/foc_lab.py', 'scripts/foc_model.py', 'scripts/interactive_lab.py', 'scripts/lab_ui.py', 'scripts/read_actuator_samples.py', 'student/GUI_SETUP.md', 'student/PACKAGE_FILES.txt', 'student/SETUP.md', 'student/cpu_desktop.sh', '매뉴얼.md']
ALLOWLIST += ["docs/images/thor-sdk/connection-slide.png","docs/images/thor-sdk/control-slide.png","docs/images/thor-sdk/direct-comparison.png","docs/images/thor-sdk/direct-detailed.png","docs/images/thor-sdk/pcm-and-two-axes.jpg","docs/images/thor-sdk/sdk-terminal.png","docs/images/thor-sdk/stored-comparison.png","docs/images/thor-sdk/stored-sdk-terminal.png","docs/videos/thor-sdk/direct-large.mp4","docs/videos/thor-sdk/direct-sdk-terminal.mp4","docs/videos/thor-sdk/stored-sdk-terminal.mp4","docs/videos/thor-sdk/stored07.mp4","samples/thor-sdk/direct-applied.csv","samples/thor-sdk/direct-commands.csv","samples/thor-sdk/direct-feedback.csv","samples/thor-sdk/direct-measurement-summary.json","samples/thor-sdk/direct-result.json","samples/thor-sdk/stored-feedback.csv","samples/thor-sdk/stored-measurement-summary.json","samples/thor-sdk/stored-result.json","student/thor-sdk/Dockerfile","student/thor-sdk/README.md","student/thor-sdk/analyze.py","student/thor-sdk/bridge.sh","student/thor-sdk/operator.env.example","student/thor-sdk/profile.json","student/thor-sdk/slot07-source.csv","student/thor-sdk/stored_motion.py","student/thor-sdk/trajectory.py","student/thor-sdk/two_axis.py","student/thor-sdk/PACKAGE_FILES.txt","docs/images/phact-phorce/manual/thor-finish.png","docs/images/phact-phorce/manual/thor-limits.png","docs/images/phact-phorce/manual/thor-mode2.png","docs/images/phact-phorce/manual/thor-servo-confirm.png","docs/images/phact-phorce/manual/thor-slot-check.png","docs/images/phact-phorce/manual/thor-usb-released.png","docs/images/phact-phorce/20261210-setup-connections.png","docs/images/phact-phorce/20261210-phact-back-01.jpg","docs/images/phact-phorce/20261210-phact-usb-picker.png","docs/images/phact-phorce/manual/phact-devices.png","docs/images/phact-phorce/manual/phact-navigation.png","docs/images/phact-phorce/manual/phact-report-modes.png","docs/images/phact-phorce/manual/phact-current-inputs.png","docs/images/phact-phorce/manual/phact-current-result.png","docs/images/phact-phorce/manual/phact-position-signal.png","docs/images/phact-phorce/20261210-phorce-port-connect.png","docs/images/phact-phorce/20261210-phorce-axis-02-04.png","docs/images/phact-phorce/20261210-phorce-zero-02-04.png","docs/images/phact-phorce/20261210-phorce-limits-02.png","docs/images/phact-phorce/20261210-phorce-save-vs-send.png","docs/images/phact-phorce/manual/phorce-builder-empty.png","docs/images/phact-phorce/manual/phorce-builder-points.png","docs/images/phact-phorce/manual/phorce-builder-two-axes.png","docs/images/phact-phorce/manual/phorce-preview.png","docs/images/phact-phorce/manual/phorce-save.png","docs/images/phact-phorce/manual/phorce-saved.png","docs/images/phact-phorce/manual/phorce-hand-monitor.png","docs/images/phact-phorce/manual/phorce-create-import.png","docs/videos/phact-phorce/20261210-dual40-ui.mp4"]
paths = {ROOT / name for name in ALLOWLIST}
shared_guides = [ROOT.parent / 'README.md', ROOT.parent / '매뉴얼.md']
assert all(path.is_file() for path in shared_guides)
assert all(path.is_file() for path in paths), "Missing allowlisted source file"

forbidden = re.compile(r'/home/[^/\s]+|/Users/[^/\s]+|-----BEGIN .*PRIVATE KEY-----', re.I)
text_types = {'.html', '.md', '.py', '.sh', '.json', '.yaml', '.yml', '.xml', '.txt', '.csv', '.rviz', '.toml', '.usda'}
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
