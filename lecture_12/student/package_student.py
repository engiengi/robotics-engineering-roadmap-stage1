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
ALLOWLIST = ['README.md', 'config/Dockerfile.ros', 'config/ai-freeze-tested.txt', 'config/ai-requirements.txt', 'config/camera_presets.yaml', 'config/model_config.yaml', 'config/ros2/camera_tf.rviz', 'config/ros2/fastdds.xml', 'config/ros2/vision.rviz', 'config/ros2/vision_presentation.rviz', 'config/ros2/workcell.rviz', 'config/topics.yaml', 'docs/ARCHITECTURE.md', 'docs/DATA_INDEX.md', 'docs/ENVIRONMENT.md', 'docs/EXECUTION.md', 'docs/TROUBLESHOOTING.md', 'docs/VISION_PICK.md', 'docs/camera_selection.csv', 'docs/camera_selection.md', 'docs/images/calibration.png', 'docs/images/camera_properties.png', 'docs/images/camera_tf.png', 'docs/images/coordinates_view.png', 'docs/images/focal_comparison.png', 'docs/images/frame_box.png', 'docs/images/frame_letterbox.png', 'docs/images/frame_mask.png', 'docs/images/frame_overlay.png', 'docs/images/grabcut_controls.png', 'docs/images/gray_view.png', 'docs/images/isaac_workcell.png', 'docs/images/lighting.png', 'docs/images/mount_views.png', 'docs/images/object_detections.png', 'docs/images/object_positions.png', 'docs/images/photo_comparison.png', 'docs/images/photo_controls.png', 'docs/images/photo_false_positive.png', 'docs/images/photo_open_dialog.png', 'docs/images/photo_sample_menu.png', 'docs/images/pixel_selection.png', 'docs/images/prompt_input.png', 'docs/images/prompt_running.png', 'docs/images/resolution_view.jpg', 'docs/images/rgbd_bright.jpg', 'docs/images/rgbd_dim.jpg', 'docs/images/rgbd_view.png', 'docs/images/sensor_12.png', 'docs/images/sensor_24.png', 'docs/images/terminal_camera_info.png', 'docs/images/terminal_timing.png', 'docs/images/tracking_running.png', 'docs/images/vision_pick_lift.jpg', 'docs/images/vision_pick_lift_detail.png', 'docs/images/vision_pick_target.png', 'docs/images/vision_pick_target_detail.png', 'docs/images/vision_rviz.png', 'docs/images/wrist_running.png', 'docs/videos/cup_tracking.mp4', 'docs/videos/object_motion.mp4', 'docs/videos/prompt_change.mp4', 'docs/videos/wrist_tf.mp4', 'launch/vision_tf.launch.py', 'samples/photos/README.md', 'samples/photos/astronaut.png', 'samples/photos/chelsea.png', 'samples/photos/coffee.png', 'samples/vision_frame/README.md', 'samples/vision_frame/depth.npy', 'samples/vision_frame/frame.json', 'samples/vision_frame/grounding.json', 'samples/vision_frame/rgb.png', 'samples/vision_pick/target.json', 'scripts/ai.sh', 'scripts/animate_object.py', 'scripts/audit_rosbag.py', 'scripts/benchmark_session.sh', 'scripts/calibrate_camera.py', 'scripts/camera_experiments.py', 'scripts/camera_observe.py', 'scripts/capture_screen.sh', 'scripts/containers.sh', 'scripts/grabcut_from_grounding.py', 'scripts/image_compare.py', 'scripts/inspect_frame.py', 'scripts/output_paths.py', 'scripts/pixel_lab.py', 'scripts/plot_object_positions.py', 'scripts/prepare_workspace.sh', 'scripts/preprocessing_demo.py', 'scripts/probe_ai.py', 'scripts/probe_sensor_timing.py', 'scripts/segment_lab.py', 'scripts/session.sh', 'scripts/setup_ai_venv.sh', 'scripts/signal_exec.py', 'scripts/sim_request.py', 'scripts/vision_basics.py', 'scripts/vision_pick.sh', 'scripts/wait_ready.py', 'src/geometry.py', 'src/joint_data.py', 'src/model_runner.py', 'src/output_paths.py', 'src/photo_results.py', 'src/prompt_console.py', 'src/rgbd_capture.py', 'src/scene_setup.py', 'src/vision_node.py', 'src/workcell.py', 'src/wrist_motion.py', 'student/README.md', 'student/brev_setup.md', 'student/cloud_desktop.sh', 'student/prepare_display.sh', 'student/setup_host.sh', 'student/verify_package.py', 'student/workstation_setup.md', 'tests/test_geometry.py', '매뉴얼.md']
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
