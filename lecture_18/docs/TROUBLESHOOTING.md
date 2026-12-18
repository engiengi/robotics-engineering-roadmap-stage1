# 18강 문제 해결

정상 진행 중에는 이 문서를 건너뜁니다. 오류를 해결한 뒤 진행하던 실습으로 돌아가세요. 명령은 압축을 푼 `lecture_18`에서 실행합니다. `ls scripts`로 실행하려는 Python 파일이 있는지 먼저 확인합니다.

| 증상 | 해결 방법 |
|---|---|
| python3 명령을 찾지 못함 | [설치 안내](../student/SETUP.md)에 따라 Python을 설치하고 `python3 --version`으로 확인합니다. |
| scripts/interactive_lab.py 파일이 없음 | 파일 관리자의 `lecture_18`에서 터미널을 다시 엽니다. 상위 폴더나 `scripts` 안에서 실행하지 않습니다. |
| results 폴더를 찾지 못함 | GUI의 PNG·조건 저장을 누르면 `results/interactive/회차/`가 생깁니다. 창 아래의 저장 안내를 확인합니다. |
| FileExistsError | 같은 명령을 실행하면 새 회차를 만듭니다. 현재 배포본의 파일을 사용 중인지 확인합니다. |
| matplotlib를 찾지 못함 | 1-3의 Python 패키지를 설치하고 안내대로 `python3 -s scripts/interactive_lab.py attention`을 실행합니다. |
| NumPy·Matplotlib 버전 충돌(기본 계산·그래프) | 사용자 패키지 대신 시스템 패키지를 사용하도록 그래프 명령에 `-s`를 붙입니다. LeRobot 가상환경을 켜 둔 상태라면 `deactivate`로 나옵니다. LeRobot 변환·검증은 별도 환경을 그대로 사용합니다. |
| 그래프 창이 안 열림 | 실습을 실행하는 컴퓨터의 그래픽 데스크톱에서 명령을 실행합니다. Brev에서는 브라우저 데스크톱의 터미널을 사용하고 [화면 준비](../student/GUI_SETUP.md)를 확인합니다. |
| frame_stamps.json 또는 messages.jsonl이 없음 | `--run`은 기록 하나의 최상위 폴더를 가리켜야 합니다. `camera`·`ros` 폴더가 그 안에 있는지 확인합니다. |
| Missing recorded state or command | RGB만으로는 변환할 수 없습니다. 같은 실행의 `joint_state`와 `arm_command`, 7개 팔 관절 값이 필요합니다. |
| No aligned samples | 해당 시각의 이미지와 관절 메시지가 있는지 확인합니다. 시각 차이 기준이 너무 엄격하거나 `--run`이 다른 실행을 가리키는지 봅니다. |
| JSON 변환 명령에서 stride를 바꿨더니 skipped가 늘어남 | 제공 예제는 원본 5프레임 간격 이미지입니다. `--stride 5` 또는 `15`를 사용합니다. |
| max-gap을 줄여도 표본 수가 같음 | 3-5 GUI의 오차 0초에서는 0.12초·0.03초 모두 제외 0장으로 정상입니다. 0.01초에서는 4장이 제외됩니다. 프레임 위치 0.256에서 EXCLUDED를 확인한 뒤 0.12초로 복원합니다. |
| success가 null | 결과 폴더에 성공 여부 파일이 없으면 판단을 만들지 않고 null로 둡니다. 이미지가 있다는 이유만으로 true로 바꾸지 않습니다. |

## LeRobot v3 변환·DataLoader 확인

| 화면·메시지 | 확인할 것과 다음 행동 | 돌아갈 절 |
|---|---|---|
| `python3.12: command not found` 또는 가상환경 생성 실패 | Python 3.12와 해당 venv 구성요소를 준비합니다. Ubuntu 24.04 기본 Python은 python3.12-venv를 확인합니다. | [CPU 환경 안내](LEROBOT_SETUP.md#1-준비) |
| `No module named 'lerobot'`, `torch` 등 | `lecture_18`에서 `source .venv-lerobot/bin/activate` 후 `python -m pip check`를 실행합니다. 설치를 하지 않았다면 requirements-lerobot.txt로 준비합니다. | [변환과 로딩](LEROBOT_SETUP.md#2-변환과-로딩) |
| `Output already exists` 또는 `Output exists` | 현재 배포본은 같은 명령을 다시 실행하면 새 회차를 만듭니다. 검사 명령은 기본 데이터셋 이름으로 최신 회차를 읽습니다. | [변환과 로딩](LEROBOT_SETUP.md#2-변환과-로딩) |
| `No valid fixed-FPS segment` | 원본 이미지와 관절 기록의 경로, 시계와 허용 시간 차이를 확인합니다. 제외된 시간 구간을 임의로 연결하지 않습니다. | [변환과 로딩](LEROBOT_SETUP.md#2-변환과-로딩) |
| `Duplicate source recording` | 같은 원본 실행의 이미지 간격만 바꾼 기록을 중복 전달하지 않습니다. | [여러 실행 비교](LEROBOT_SETUP.md#누락-구간과-여러-실행을-비교하기) |
| `Source files changed after export` / `Missing matching source run` | 변환에 사용한 원본 실행 폴더를 검사에도 동일하게 지정합니다. 원본을 변경했다면 같은 명령으로 다시 변환해 새 회차를 만듭니다. | [변환과 로딩](LEROBOT_SETUP.md#2-변환과-로딩) |
| `RGB quality below limit` 또는 원본 대응 검사 실패 | 실패 메시지의 표본과 원본 프레임·시각을 확인합니다. 오류를 해결한 뒤 변환 및 검증을 다시 진행합니다. | [변환과 로딩](LEROBOT_SETUP.md#2-변환과-로딩) |

`torchvision` 영상 API 사용 중단 예정 경고만 출력되는 경우에는 고정된 환경에서 마지막 `AUDIT PASS`를 확인합니다. 검사를 통과하지 못한 데이터셋을 학습용으로 사용하지 않습니다.

## Episode 입력을 확인하는 순서

내 기록을 사용한다면 아래의 `practice01`을 실제 실행 폴더 이름으로 바꿉니다. 제공 예제만 확인할 때는 `samples/pick_run`에서 같은 파일을 봅니다.

```bash
ls ../lecture_11/data/pick_lift/practice01/camera/frame_stamps.json
ls ../lecture_11/data/pick_lift/practice01/camera/frames
ls ../lecture_11/data/pick_lift/practice01/ros/messages.jsonl
```

시뮬레이션 재시작으로 시간이 다시 0부터 시작한 기록을 서로 섞지 않습니다. 하나의 실행에서 나온 RGB·관절 상태·관절 명령을 사용합니다. 변환 전에 원본을 임의로 채우거나 시각을 바꾸지 않습니다.

[3-5 시각 맞추기](../매뉴얼.md#practice-5) · [선택 LeRobot 변환](LEROBOT_SETUP.md)
