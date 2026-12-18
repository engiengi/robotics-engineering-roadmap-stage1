[기본 실습과 결과 경로](../매뉴얼.md#finish)에서 현재 실행 흐름을 확인합니다. 아래는 제공된 데이터·참고 그림의 위치입니다.

# 12강 결과 파일 찾기

출력 폴더는 실행 명령의 이름과 맞추어 찾습니다. 표는 매뉴얼의 예시 이름이며 다른 이름을 썼다면 자신의 폴더를 열어 주세요.

| 실습 | 결과 위치 | 먼저 열 파일 |
|---|---|---|
| 실습 RGB-D 수신 | `results/images/practice_rgbd` | `latest_panel.png`, 같은 번호의 RGB·Depth·JSON |
| 실습·5 조건 비교 | `results/images/practice_*` | `latest_rgb.png`, `scene_state.json` |
| 실습 촬영 시각 | `results/measurements` | `sensor_timing_probe.json` |
| 실습 보정 | `results/measurements/calibration` | `pose_*_corners.png`, `calibration.json` |
| 실습 저장 프레임 | `results/images/frame_exercise` | `box.png`, `mask.png`, `letterbox.png`, `result.json` |
| 실습 실시간 demo | 각 demo의 출력 폴더 | `vision_pipeline.mp4`, `results.json`, `summary.json` |
| 실습 세 물체 좌표 | `results/images/object_positions01` | `object_detections.png`, `object_positions.png`, `object_positions.json` |
| 실습 인식 기반 집기 | **11강** `data/vision_pick/position01` | `target.json`, `pick/moveit/visual_target.json`, `pick/moveit/pick_lift_summary.json` |

같은 촬영 시점의 RGB·Depth·CameraInfo·TF를 한 묶음으로 읽습니다. 촬영·처리 시각은 JSON에서 확인하며, 보기용 MP4의 재생 속도로 실행 시간을 측정하지 않습니다.

실시간 통합 세션의 로그는 `logs/session_sim.log`, `session_tf.log`, `session_ai.log`, `session_rviz.log`에 있습니다. [매뉴얼](../매뉴얼.md) · [문제 해결](TROUBLESHOOTING.md).

장표 40의 측정 예시는 [samples/vision_pick/target.json](../samples/vision_pick/target.json)에서 읽습니다. 자신의 실행 결과는 위 표의 `data/vision_pick`에서 확인합니다.
