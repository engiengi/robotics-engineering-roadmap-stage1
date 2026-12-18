# 13강 문제 해결

먼저 **1부 명령은 `lecture_13`, 2부 명령은 `lecture_13/part2`**에서 실행했는지 확인합니다. 같은 `scripts/session.sh`라는 이름을 사용하지만 시작하는 실습은 다릅니다.

| 증상 | 먼저 확인할 것 |
|---|---|
| Docker permission denied | 설치 후 로그아웃했다가 다시 로그인했는지 확인합니다. 같은 터미널을 계속 쓰면 그룹 권한이 반영되지 않을 수 있습니다. |
| DISPLAY 오류·창이 보이지 않음 | 워크스테이션은 Xorg 데스크톱, Brev는 브라우저 데스크톱 안의 터미널에서 실행합니다. [Brev GUI 확인](../student/brev_setup.md#gui-troubleshooting)을 따릅니다. |
| 처음 시작할 때 오래 걸림 | `READY` 전에는 로봇 변환·렌더링 준비가 진행 중일 수 있습니다. 아래 로그에서 오류와 진행 상황을 확인합니다. |
| RViz가 비어 있음 | `Fixed Frame=world`, 2D 토픽 `/scan`, 3D 토픽 `/point_cloud`, 센서 Reliability=`Best Effort`를 확인합니다. |
| 5 cm 상자를 놓아도 2D가 그대로임 | 기본 높이 20 cm에서는 상자 위로 빔이 지나갑니다. 3D의 낮은 상자 점과 높은 상자 조건을 함께 비교합니다. |
| 거리 값 대신 배열 개수만 나옴 | `--no-arr`가 배열을 접고 있습니다. `bash scripts/containers.sh ros ros2 topic echo --once /scan --field ranges` 명령으로 실제 값을 읽습니다. |
| 도착 빈도가 10 Hz와 다름 | 반복 발행·실시간 실행 속도와 새 센서 측정 주기를 구분합니다. 저장 결과의 `scan_stamp_hz`와 `scan_arrival_hz`를 비교합니다. |
| 결과 폴더가 이미 있다고 나옴 | 같은 명령으로 실행하면 이전 결과를 남기고 새 회차를 만듭니다. 터미널에서 이번 저장 위치를 확인합니다. |
| 센서 높이 변경이 거부됨 | 1부 세션을 `stop`한 뒤 높이를 바꾸고 다시 `start`합니다. 실행 중인 위치와 TF를 따로 바꾸지 않습니다. |
| IMU 로봇 자산을 찾지 못함 | 1부 첫 실행을 완료하고 종료한 뒤 2부로 이동합니다. `lecture_13/scene/`을 유지합니다. |
| IMU의 그래프가 실시간으로 열리지 않음 | `start`는 Isaac Sim과 수집기를 엽니다. 3-3의 회전 명령 완료 후 `python3 -s scripts/plot_case.py --case roll`로 그래프를 엽니다. |
| finish에서 특정 실험을 먼저 하라고 나옴 | `finish`는 stationary·yaw·roll 세 조건의 일괄 분석용입니다. 기본 3-3의 회전 비교는 `plot_case.py`로 저장하고 `stop`으로 종료합니다. |
| IMU의 이전 결과가 없어 보임 | 새 `start`는 기존 결과를 `part2/archive_runs/`로 옮깁니다. 해당 실행 시각 폴더를 확인합니다. |
| 바이어스 보정 입력이 거부됨 | 입력 기록의 처음에 정지 구간이 있어야 합니다. 보정 시간이 실제 회전 구간까지 포함하지 않는지 확인합니다. |
| 그래프 명령에서 matplotlib를 찾지 못함 | 1-3의 Python 패키지 설치를 마칩니다. 기록 비교는 `lecture_13`에서 `python3 -s scripts/interactive_lab.py filter`로 실행합니다. |

## 1부 로그와 화면 확인

**실행 위치: `lecture_13`**

```bash
bash scripts/session.sh status
tail -n 50 logs/sim.log
```

첫 로봇 준비에서 막혔다면 `logs/import_robot.log`도 확인합니다. 준비 메시지가 나온 뒤 RViz 설정을 다시 열려면 다음을 사용합니다.

```bash
bash scripts/session.sh rviz scan
bash scripts/session.sh rviz lidar
```

설정 변경 후 재시작이 필요하면 `bash scripts/session.sh stop`으로 끝내고 [2-3](../매뉴얼.md#lidar-start)로 돌아갑니다. 결과 폴더는 그대로 보관합니다.

## 2부 수집·분석 확인

**실행 위치: `lecture_13/part2`**

```bash
bash scripts/session.sh status
tail -n 50 logs/simulator.log
tail -n 50 logs/recorder.log
```

실험 명령의 `ok: true`를 기다리지 않고 다른 실험을 시작했는지, 수집기 오류가 있었는지 확인합니다. 이번 회차 폴더의 `manifest.json`에 저장된 명령 축·각도·시간과 `physics.jsonl`을 같은 시행의 그래프와 대조합니다. 회전 시간에 따라 표본 수가 달라지므로 모든 시행이 같은 개수일 필요는 없습니다.

재실험하려면 `bash scripts/session.sh stop` 후 [3-3](../매뉴얼.md#practice-3)의 회전 조건을 차례로 실행합니다. 다시 시작할 때 이전 결과가 `archive_runs/`로 옮겨집니다.

오래된 이미지에서 `scipy`가 없다는 오류가 발생했다면 먼저 2부 세션을 종료합니다. **1부 폴더 `lecture_13`에서** 이미지를 다시 빌드하고, 종료된 2부 ROS 컨테이너를 제거합니다. 결과 파일은 강의 폴더에 남습니다.

```bash
bash scripts/containers.sh build
docker rm lecture13-imu-ros
```

그다음 `part2`에서 3-3을 다시 진행합니다. 컨테이너가 실행 중이라고 나오면 2부 종료부터 확인하고 강제 제거하지 않습니다.

[LiDAR 3-1](../매뉴얼.md#practice-1) · [IMU 3-3](../매뉴얼.md#practice-3)
