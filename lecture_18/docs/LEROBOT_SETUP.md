# LeRobot v3 CPU 실습 준비와 실행

기본 실습 3-5에서 영상과 행동의 시각 연결을 확인한 뒤 진행합니다. 원본 기록을 MP4·Parquet·메타데이터로 저장하고, 공식 `LeRobotDataset`과 PyTorch `DataLoader`에서 다시 읽습니다. GPU와 모델 가중치는 필요하지 않습니다.

## 1. 준비

Ubuntu 22.04/24.04의 x86_64 환경과 Python 3.12를 사용합니다. 개인 워크스테이션이나 Brev의 데스크톱 터미널에서 진행합니다. `python3.12 --version`으로 Python을 확인한 뒤 **`lecture_18` 폴더**에서 시작하세요. `requirements-lerobot.txt`는 이 Python·운영체제·CPU 휠 조합에 맞춰 고정되어 있습니다.

```bash
sudo apt-get update
sudo apt-get install -y build-essential linux-libc-dev ffmpeg
python3.12 -m venv .venv-lerobot
source .venv-lerobot/bin/activate
python -m pip install -r requirements-lerobot.txt
python -m pip check
python -c 'import torch; print(torch.__version__, "CUDA build:", torch.version.cuda)'
```

Python 3.12가 없다면 먼저 해당 버전을 설치합니다. 가상환경 생성 시 `ensurepip` 오류가 나면 설치한 Python 배포판의 venv 구성요소를 추가합니다. Ubuntu 24.04 기본 Python을 사용한다면 `sudo apt-get install python3.12-venv`로 준비합니다. 기존 계산 실습의 시스템 Python 패키지는 변경하지 않습니다.

마지막 출력은 `2.7.1+cpu CUDA build: None`입니다. 데이터셋은 LeRobot 0.4.4의 공식 v3 작성 API로 만들고, CPU AV1 인코더로 MP4를 저장합니다. PyAV 영상 라이브러리는 requirements에 포함됩니다. torchvision의 영상 API 사용 중단 예정 경고가 보이더라도, 고정된 버전에서 실행이 완료되고 `AUDIT PASS`가 나오는지 확인하세요.

## 2. 변환과 로딩

```bash
python scripts/export_lerobot.py --run samples/pick_run --output results/lerobot_sample --instruction '빨간 상자를 들어 옆에 내려놓기' --fps 2 --max-image-age 0.75 --max-gap 0.12
python scripts/inspect_lerobot.py --dataset results/lerobot_sample --run samples/pick_run --horizon 4 --batch-size 2 --output results/lerobot_sample_audit
```

같은 명령을 다시 실행하면 `lerobot_sample_run02`처럼 새 회차가 만들어집니다. 터미널의 **이번 기록:**에서 저장 위치를 확인하세요. 검사 명령은 `--dataset results/lerobot_sample`을 그대로 사용하면 최신 회차를 읽습니다. 과거 회차는 실제 폴더 이름으로 지정합니다. 다른 집기 기록은 `--run`을 해당 강의의 실행 폴더로 바꿉니다. 입력 파일 구조는 [예제 기록](../samples/pick_run/README.md)과 같습니다. JSON 변환 명령 `scripts/build_episode.py`도 계속 사용할 수 있습니다.

프로그램은 첫 카메라 시각부터 0.5초 간격으로 그리드를 만듭니다. 각 시각보다 같거나 앞선 RGB·상태, 같거나 뒤의 첫 명령을 고릅니다. RGB는 최대 0.75초, 상태·명령은 최대 0.12초 차이까지 허용합니다. 같은 RGB가 다시 사용될 수도 있으며 `provenance.json`에 원본 파일과 시각이 남습니다.

그리드의 어느 시점이 조건을 통과하지 못하면 앞뒤를 **별도 Episode**로 저장합니다. Episode 안의 상대 시각은 0부터 시작하지만, 원본 그리드 인덱스·시각과 제외 이유는 그대로 보관합니다. 여러 조각으로 나뉘어도 `source_group_id`가 같으면 동일한 원본 실행입니다. 학습·평가 분리 시 같은 그룹을 양쪽에 넣지 마세요.

```text
results/lerobot_sample/
├── data/chunk-000/file-000.parquet
├── videos/observation.images.wrist/chunk-000/file-000.mp4
├── meta/info.json
├── meta/stats.json
├── meta/tasks.parquet
├── meta/episodes/chunk-000/file-000.parquet
└── provenance.json
```

`provenance.json`에는 원본 파일 해시, 이미지 상대 경로, 원본 ROS 행 번호, 원본 시각·관절값, 그리드와 Episode 경계가 있습니다. Parquet의 `source.*_stamp_s`는 float64입니다. 공식 로더는 실수 값을 float32 텐서로 변환하므로 **정밀한 원본 시각 대조에는 Parquet 또는 provenance를 사용**합니다.

## 3. 관찰할 결과

기본 예제는 83프레임·1 Episode입니다. `AUDIT PASS`와 다음 배열 크기를 확인하세요.

| 항목 | 기본 형태와 의미 |
|---|---|
| `observation.images.wrist` | `[2,3,480,640]`, RGB float32, 0~1 |
| `observation.state` | `[2,7]`, 현재 관절 상태 |
| `action` | `[2,4,7]`, 현재부터 0·0.5·1.0·1.5초의 관절 목표 |
| `action_is_pad` | `[2,4]`, `True`는 Episode 밖을 마지막 행동으로 채운 행 |
| `~action_is_pad` | 유효 행동 Mask. 학습 손실에서는 패딩 행을 제외 |
| `task` | Batch의 각 표본에 대응하는 작업 지시 문자열 |

상태·행동 순서는 `panda_joint1`부터 `panda_joint7`이며 단위는 rad입니다. 행동은 절대 관절 목표각이고 그리퍼는 포함하지 않습니다. 로더 검사는 모든 표본의 상태·행동을 원본과 비교하며, 허용 오차는 float32 변환을 고려한 `1e-6 rad`입니다.

![원본 RGB와 공식 로더의 디코딩 비교](images/lerobot_rgb_comparison.png)

왼쪽은 원본 JPEG, 가운데는 실제 DataLoader가 읽은 RGB, 오른쪽은 채널 평균 절댓값 차이입니다. 압축 영상이므로 픽셀이 완전히 같지는 않습니다. 기본 검사는 모든 프레임에서 PSNR 28dB 이상·평균 절댓값 오차 8/255 이하를 요구하며, 별도 MP4 디코더의 시각·프레임과도 대조합니다. 품질 수치만으로 프레임의 정체를 판단하지 않습니다.

![실제 행동 Chunk와 패딩 Mask](images/lerobot_action_chunk_mask.png)

위는 움직임이 큰 구간에서 읽은 실제 4×7 행동입니다. 아래는 Episode 끝부분입니다. 마지막 행동이 반복되어도 모두 유효한 정답은 아닙니다. 오른쪽 표의 숫자와 `is_pad=1`인 위치를 함께 확인하세요.

![실제 터미널의 변환·DataLoader 출력](images/lerobot_terminal.png)

`audit.json`에는 전체 검사 결과가, `batch.json`에는 첫 Batch가, `motion_batch.json`에는 움직임 구간의 Batch가 저장됩니다. `boundary_batch.json`에서 기본 1 Episode의 마지막 두 표본(index `81·82`)의 패딩을 읽고, `image_quality.json`에서 프레임별 품질을 확인합니다. 여러 Episode로 나뉘면 첫 구간 말미와 다음 구간 시작(index `2·4`)을 `episode_index`와 함께 비교합니다.

### 누락 구간과 여러 실행을 비교하기

```bash
python scripts/export_lerobot.py --run samples/pick_run --output results/lerobot_gaps --instruction '빨간 상자를 들어 옆에 내려놓기' --fps 2 --max-image-age 0.2 --max-gap 0.12
python scripts/inspect_lerobot.py --dataset results/lerobot_gaps --run samples/pick_run --horizon 4 --batch-size 2 --output results/lerobot_gaps_audit
```

`2 FPS`·생성 길이 `4`를 유지하고 RGB 허용 시간을 `0.75 → 0.2초`로 줄이면 이 예제에서는 42프레임이 20개 Episode로 나뉩니다. 제외된 41개 그리드 시점과 `source_grid_start`·`source_grid_end`를 비교하세요. 짧은 Episode는 패딩 비중이 높으므로 학습 데이터로 쓸 때도 유효 행동 수를 확인합니다. `action_is_pad=True`인 행동은 현재 Episode의 마지막 행동을 반복한 값입니다. 다음 구간의 실제 행동이 아니므로 정답으로 쓰지 않고 학습 손실에서 제외합니다.

서로 다른 실행 두 개를 합치려면 `--run`을 두 번 지정하고, 검사할 때도 두 원본을 전달합니다. 작업이 다르면 `--instruction`도 실행 순서대로 두 번 지정하세요. 동일 기록의 전체 RGB 버전과 간격을 줄인 버전을 별도 시연처럼 중복 입력하면 오류로 알려줍니다. 시각이 초기화된 기록은 하나의 폴더에서 이어 붙이지 말고 실행별 폴더로 분리합니다.

## 4. 종료

명령은 자동으로 종료됩니다. 결과 폴더를 보관하고 `deactivate`로 가상환경을 닫습니다. 다음 실행에서는 `lecture_18`에서 `source .venv-lerobot/bin/activate`로 다시 시작합니다.

공식 형식과 API: [LeRobotDataset v3](https://huggingface.co/docs/lerobot/v0.4.4/lerobot-dataset-v3).
