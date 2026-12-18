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
ALLOWLIST = ['README.md', 'config/Dockerfile.ros', 'config/fastdds.xml', 'config/lab.json', 'config/lidar.rviz', 'config/scan.rviz', 'docs/DATA_INDEX.md', 'docs/EXECUTION.md', 'docs/TROUBLESHOOTING.md', 'docs/environment.md', 'docs/images/bias_comparison.png', 'docs/images/bias_experiment.png', 'docs/images/filter_gui.png', 'docs/images/imu_attitude_bias_comparison.png', 'docs/images/imu_bias_applied.png', 'docs/images/imu_ema_response.jpg', 'docs/images/imu_estimated_message.png', 'docs/images/imu_estimated_roll.png', 'docs/images/imu_filter_comparison.png', 'docs/images/imu_filter_initial.jpg', 'docs/images/imu_graph.png', 'docs/images/imu_gravity.png', 'docs/images/imu_live_controls.png', 'docs/images/imu_live_saved.png', 'docs/images/imu_message.png', 'docs/images/imu_prim.png', 'docs/images/imu_roll_end.png', 'docs/images/imu_rotation_plot.png', 'docs/images/imu_stationary.png', 'docs/images/imu_yaw_end.png', 'docs/images/imu_yaw_start.png', 'docs/images/interactive_lab.png', 'docs/images/lidar_2d_graph.png', 'docs/images/lidar_2d_settings.png', 'docs/images/lidar_3d_graph.png', 'docs/images/lidar_3d_settings.png', 'docs/images/lidar_cloud_low.png', 'docs/images/lidar_comparison.png', 'docs/images/lidar_graph.png', 'docs/images/lidar_live_cloud.png', 'docs/images/lidar_live_list.png', 'docs/images/lidar_live_scan.png', 'docs/images/lidar_low_box_side.png', 'docs/images/lidar_low_scan.jpg', 'docs/images/lidar_low_scene.jpg', 'docs/images/lidar_prim.png', 'docs/images/lidar_rviz_cloud_settings.png', 'docs/images/lidar_rviz_cloud_view.png', 'docs/images/lidar_rviz_scan_settings.png', 'docs/images/lidar_scan_low.png', 'docs/images/lidar_scan_message.png', 'docs/images/lidar_scan_tall.png', 'docs/images/lidar_stage.png', 'docs/images/lidar_tall_cloud.jpg', 'docs/images/lidar_tall_scan.jpg', 'docs/images/lidar_topics.png', 'docs/images/lidar_xy.png', 'docs/images/sampling_distance.png', 'docs/images/sampling_far.png', 'docs/images/sampling_gui.png', 'docs/images/sampling_hits.jpg', 'docs/images/sampling_near.png', 'docs/images/sampling_phase.png', 'docs/sources/Example_Rotary.usda', 'docs/sources/Example_Rotary_2D.usda', 'docs/videos/imu_bias_applied.mp4', 'docs/videos/imu_estimated_roll.mp4', 'docs/videos/imu_filter_comparison.mp4', 'docs/videos/imu_roll.mp4', 'docs/videos/imu_yaw.mp4', 'docs/videos/lidar_2d.mp4', 'docs/videos/lidar_3d.mp4', 'docs/videos/sampling_distance.mp4', 'docs/videos/sampling_phase.mp4', 'launch/README.md', 'part2/README.md', 'part2/config/fastdds_udp.xml', 'part2/docs/EXECUTION.md', 'part2/samples/README.md', 'part2/samples/roll_imu.jsonl', 'part2/samples/yaw_imu.jsonl', 'part2/scripts/analyze_results.py', 'part2/scripts/audit_cdr.py', 'part2/scripts/audit_results.py', 'part2/scripts/bias_experiment.py', 'part2/scripts/compare_orientation.py', 'part2/scripts/containers.sh', 'part2/scripts/control.py', 'part2/scripts/estimate_orientation.py', 'part2/scripts/filter_experiment.py', 'part2/scripts/focus_capture_ui.py', 'part2/scripts/imu_console.py', 'part2/scripts/make_videos.py', 'part2/scripts/output_paths.py', 'part2/scripts/plot_bias.py', 'part2/scripts/plot_case.py', 'part2/scripts/record_orientation.py', 'part2/scripts/session.sh', 'part2/src/collect_ros.py', 'part2/src/imu_lab.py', 'part2/src/imu_live.py', 'part2/src/live_readback.py', 'part2/src/output_paths.py', 'samples/sampling/README.md', 'samples/sampling/far.json', 'samples/sampling/near.json', 'scripts/analyze_results.py', 'scripts/audit_dataset.py', 'scripts/capture_cases.sh', 'scripts/capture_screen.sh', 'scripts/collect_sampling.py', 'scripts/containers.sh', 'scripts/control.py', 'scripts/focus_capture_ui.py', 'scripts/import_robot.py', 'scripts/interactive_lab.py', 'scripts/lab_ui.py', 'scripts/output_paths.py', 'scripts/prepare_robot.sh', 'scripts/probe_topics.sh', 'scripts/record_demo.sh', 'scripts/run_all_cases.sh', 'scripts/sampling_experiment.py', 'scripts/session.sh', 'scripts/set_sensor_height.py', 'scripts/terminal_evidence.sh', 'scripts/validate_usd.py', 'scripts/wait_ready.py', 'scripts/wait_topics.py', 'src/collect.py', 'src/lidar_math.py', 'src/output_paths.py', 'src/tf_node.py', 'src/workcell.py', 'student/README.md', 'student/brev_setup.md', 'student/cloud_desktop.sh', 'student/prepare_display.sh', 'student/setup_host.sh', 'student/verify_package.py', 'student/workstation_setup.md', 'tests/test_lidar_math.py', '매뉴얼.md']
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
