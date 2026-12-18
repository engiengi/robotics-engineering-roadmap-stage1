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
ALLOWLIST = ['README.md', 'config/Dockerfile.ros', 'config/ros2/controllers.yaml', 'config/ros2/fastdds.xml', 'config/ros2/pick_lift.rviz', 'config/ros2/planning_compare.rviz', 'config/ros2/workcell.rviz', 'config/topic_map.yaml', 'docs/ARCHITECTURE.md', 'docs/ENVIRONMENT.md', 'docs/EXECUTION.md', 'docs/TROUBLESHOOTING.md', 'docs/images/camera_graph.png', 'docs/images/camera_viewer.png', 'docs/images/data_recording.png', 'docs/images/franka_properties.png', 'docs/images/isaac_ui.png', 'docs/images/joint_command_compare.jpg', 'docs/images/joint_command_plot.jpg', 'docs/images/joint_graph.png', 'docs/images/joint_monitor.png', 'docs/images/moveit_joints.png', 'docs/images/pick_lift.png', 'docs/images/plan_baseline.png', 'docs/images/plan_obstacle.png', 'docs/images/planner_context.png', 'docs/images/planning_baseline.png', 'docs/images/planning_obstacle.png', 'docs/images/pose_plan.png', 'docs/images/pose_rotation.png', 'docs/images/pose_start.png', 'docs/images/pose_translation.png', 'docs/images/practice_camera_target.png', 'docs/images/practice_camera_view.png', 'docs/images/practice_collider.png', 'docs/images/qos_comparison.png', 'docs/images/qos_incompatible.jpg', 'docs/images/qos_reconnected.jpg', 'docs/images/recording_replay.png', 'docs/images/reference_frames.png', 'docs/images/ros_basics_extra.png', 'docs/images/scene_editor.png', 'docs/images/terminal_actions.png', 'docs/images/terminal_clock.png', 'docs/images/terminal_joint.png', 'docs/images/terminal_kinematics.png', 'docs/images/terminal_model.png', 'docs/images/terminal_nodes.png', 'docs/images/terminal_tf.png', 'docs/images/terminal_topics.png', 'docs/images/terminal_trajectory.png', 'docs/images/wrist_camera.png', 'docs/videos/pick_lift.mp4', 'docs/videos/plan_baseline.mp4', 'docs/videos/plan_obstacle.mp4', 'docs/videos/pose_marker_plan.mp4', 'exercises/ros_ws/src/course_basics/course_basics/__init__.py', 'exercises/ros_ws/src/course_basics/course_basics/lab.py', 'exercises/ros_ws/src/course_basics/package.xml', 'exercises/ros_ws/src/course_basics/resource/course_basics', 'exercises/ros_ws/src/course_basics/setup.cfg', 'exercises/ros_ws/src/course_basics/setup.py', 'launch/workcell_moveit.launch.py', 'scripts/action_client.py', 'scripts/basics.sh', 'scripts/build_moveit.sh', 'scripts/collect_diagnostics.sh', 'scripts/containers.sh', 'scripts/output_paths.py', 'scripts/plot_command.py', 'scripts/plot_joint_data.py', 'scripts/plot_motion.py', 'scripts/prepare_rviz.py', 'scripts/report_motion.py', 'scripts/show_image.py', 'scripts/signal_exec.py', 'scripts/sim_request.py', 'scripts/start_observers.sh', 'scripts/stop_observers.sh', 'scripts/verify_bag.py', 'scripts/wait_ready.py', 'src/camera_viewer.py', 'src/capture_pick_target.py', 'src/inspect_planning_result.py', 'src/joint_command_demo.py', 'src/joint_data.py', 'src/joint_state_monitor.py', 'src/kinematics_demo.py', 'src/moveit_experiment.py', 'src/output_paths.py', 'src/pick_lift_capture.py', 'src/pick_lift_demo.py', 'src/planning_scene_demo.py', 'src/qos_camera_demo.py', 'src/scene_editor.py', 'src/verify_streams.py', 'src/visual_target.py', 'src/workcell.py', 'student/README.md', 'student/brev_setup.md', 'student/cloud_desktop.sh', 'student/prepare_display.sh', 'student/setup_host.sh', 'student/verify_package.py', 'student/workstation_setup.md', 'tests/test_joint_data.py', '매뉴얼.md']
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
