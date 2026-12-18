# 선택 실습: 인식 위치로 집기



**장표 40**의 연결을 직접 실행합니다. 카메라가 측정한 상자의 XY를 `target.json`에 저장하고, 집기 프로그램이 그 값을 읽어 이동 목표에 넣습니다. 한 변이 5cm인 빨간 상자를 작업대에서 집는 예제입니다. 집기 높이와 그리퍼 방향은 정해두고 상자의 위치를 바꾸어 봅니다.

### 1단계. 같은 장면에서 카메라와 집기 준비하기

11강 기본 실습의 집기를 먼저 마칩니다. `lecture_11`과 `lecture_12`는 같은 상위 폴더에 둡니다. **lecture_12 폴더**에서 이전 세션을 종료합니다.

```bash
bash scripts/session.sh stop
```

**lecture_11 폴더**에서 터미널 A를 열고 상자를 `(0.48, −0.20)m`에 놓습니다.

```bash
bash scripts/containers.sh start
bash scripts/containers.sh sim --pick-lift --vision-pick --box-xy 0.48 -0.20
```

`LECTURE11_READY`와 빨간 상자가 나타나면 같은 **lecture_11 폴더**의 터미널 B에서 MoveIt을 실행합니다.

```bash
bash scripts/containers.sh ros env L11_PICK_LIFT=1 L11_VISION_PICK=1 ros2 launch launch/workcell_moveit.launch.py
```

A와 B에 모두 vision-pick 설정을 사용합니다. RViz와 제어기가 준비되면 다음 단계로 진행합니다.

### 2단계. 새 위치를 측정해 집기 프로그램에 전달하기

**lecture_12 폴더**에서 터미널 C를 열어 실행합니다. 실행 중인 11강 환경에 측정과 집기를 요청하는 명령입니다.

```bash
bash scripts/vision_pick.sh data/vision_pick/position01
```

다음 순서로 처리됩니다.

1. RGB에서 빨간 영역을 고르고 같은 촬영 시각의 Depth로 3차원 점을 구합니다.
2. 촬영 시각의 TF로 점들을 `panda_link0` 기준으로 옮깁니다.
3. 높이가 `0.05 ± 0.008m`인 윗면 점을 고릅니다. X와 Y 각각 양끝 5%를 제외한 범위의 가운데를 `pick_xy`로 저장합니다.
4. 집기 프로그램이 `target.json`을 읽고 그 XY를 접근·집기·들기 목표에 넣습니다.

![입력 RGB에서 상자 주변을 확대: 빨간 윗면의 위치를 측정합니다](images/vision_pick_target_detail.png)

사진의 빨간 상자처럼 윗면이 보여야 합니다. 이 예제의 영역 선택은 HSV 색상 분할을 사용합니다. 실행 화면에서는 로봇이 상자 위치로 접근한 뒤 잡고 들어 올리는지 봅니다.

![집기 결과 확대: 손가락에 잡혀 작업대에서 떨어진 상자](images/vision_pick_lift_detail.png)

### 3단계. 측정값이 이동 목표에 들어가는 위치 확인하기

결과는 **lecture_11의 `data/vision_pick/` 아래 자동 회차 폴더**에 저장됩니다. 터미널에 표시된 이번 폴더를 확인하세요. 아래 명령은 `position01`로 시작한 최신 회차를 읽습니다. C 터미널은 `lecture_12`에 둔 채 두 파일을 읽습니다.

```bash
python3 -m json.tool "$(python3 scripts/output_paths.py latest ../lecture_11/data/vision_pick/position01/target.json)"
python3 -m json.tool "$(python3 scripts/output_paths.py latest ../lecture_11/data/vision_pick/position01/pick/moveit/visual_target.json)"
```

첫 파일은 카메라가 저장한 측정값, 둘째 파일은 집기 프로그램이 읽어 보관한 값입니다. 두 파일의 `pick_xy`와 `stamp_s`가 같은지 비교합니다.

| 항목 | 의미 |
|---|---|
| `frame_id` | `panda_link0`: 로봇 베이스 기준 좌표 |
| `pick_xy` | 상자 윗면의 평면 위치 `[X, Y]`, 단위 m |
| `surface_z_m` | 베이스 기준 윗면 높이. 약 0.05m인지 확인 |
| `stamp_s` | 측정한 영상의 시뮬레이션 시각. 집기 시작 시 15초 이내의 값 사용 |
| `top_points` | 윗면으로 선택한 점 수. 30개 이상 필요 |

장표의 측정 예시는 [samples/vision_pick/target.json](../samples/vision_pick/target.json)에 있습니다. `pick_xy`는 약 `[0.4788, -0.1978]`입니다. 이 값을 집기 코드에 대입하면 아래 목표가 됩니다.

| 단계 | X (m) | Y (m) | Z (m) |
|---|---:|---:|---:|
| 접근 | 0.4788 | −0.1978 | 0.34 |
| 집는 위치로 이동 | 0.4788 | −0.1978 | 0.13 |
| 들어 올리기 | 0.4788 | −0.1978 | 0.43 |

**X와 Y는 측정값이고, Z는 집기 프로그램의 설정값입니다.** 표의 좌표는 `panda_hand`라는 손목 기준점의 목표입니다. 손가락은 그 기준점에서 아래로 뻗어 있으므로, 상자 윗면 높이인 `surface_z_m`을 손목의 목표 Z에 그대로 넣지 않습니다. 그리퍼 방향도 시작 자세의 설정을 사용합니다.

코드에서는 `lecture_11/src/pick_lift_demo.py`의 `run_pick()`에서 `pick_xy`를 읽고, `self.move([*pick_xy, .34], 'approach')`처럼 목표를 만듭니다. 여기서 `*pick_xy`는 저장된 X와 Y를 순서대로 넣는다는 뜻입니다. 자신의 실행에서는 위 표의 두 열이 자신의 측정값으로 바뀝니다.

마지막으로 같은 실행의 결과 파일을 엽니다.

```bash
python3 -m json.tool "$(python3 scripts/output_paths.py latest ../lecture_11/data/vision_pick/position01/pick/moveit/pick_lift_summary.json)"
```

`success`가 `true`인지, `lift_m`에 상자가 올라간 높이가 기록됐는지 확인합니다. `initial_box`는 실제 상자의 시작 위치이고, `pick_xy`는 카메라로 측정한 위치입니다. 두 XY를 비교하면 측정 위치가 실제 상자와 얼마나 가까운지도 볼 수 있습니다.

### 4단계. 상자 위치를 바꾸고 같은 코드로 다시 실행하기

B의 MoveIt을 Ctrl+C로 끝내고, **lecture_11 폴더**에서 `python3 scripts/sim_request.py stop`으로 시뮬레이터를 닫습니다. A의 시작 명령에서 `--box-xy`만 `0.50 -0.18`로 바꾸어 다시 실행하고, B도 같은 명령으로 켭니다. C에서는 새 결과 폴더를 사용합니다.

```bash
# lecture_12 / 터미널 C
bash scripts/vision_pick.sh data/vision_pick/position02
```

| 실행 | 지정한 상자 XY | 측정 `pick_xy` | 집기 프로그램의 `pick_xy` | `success` |
|---|---|---|---|---|
| position01 | (0.48, −0.20) | | | |
| position02 | (0.50, −0.18) | | | |

**집기 코드를 고치지 않아도 새 측정값으로 접근 위치가 바뀌는지** 확인합니다. 두 번째 실행에서는 새 폴더의 파일들을 비교합니다. 더 바꿔볼 때는 X=0.44–0.56m, Y=−0.24–−0.10m 안에서 선택하고, 매번 장면과 MoveIt을 새로 시작합니다.

| 오류 | 확인할 것 |
|---|---|
| `top face is not visible` | A·B의 vision-pick 설정과 카메라에서 상자 윗면이 보이는지 확인 |
| `stale` | 같은 명령으로 새 회차를 시작해 현재 영상에서 재측정 |
| `measured goal not reached` | 해당 실행의 `pick/moveit/*_feedback.json`에서 `target`과 `final_actual` 비교 |

실패하면 처음 안내한 상자 위치로 돌아가 장면과 MoveIt을 다시 켭니다.

**종료** — B에서 Ctrl+C를 누른 뒤 **lecture_11 폴더**에서 실행합니다.

```bash
python3 scripts/sim_request.py stop
bash scripts/containers.sh stop
```

Brev에서는 12강 결과와 함께 11강의 `data/vision_pick`도 가져옵니다. [결과 가져오기와 종료](../student/brev_setup.md#4-결과-가져오기와-종료)를 따릅니다.
