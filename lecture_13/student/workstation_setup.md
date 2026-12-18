# 13강 워크스테이션 준비

이번 강의는 1부 LiDAR와 2부 IMU를 같은 환경에서 진행합니다. 앞 강의에서 이 컴퓨터의 Docker·GPU·화면 준비를 마쳤다면 폴더를 준비하고 3단계의 환경 확인부터 진행합니다. **13강 전용 ROS2 이미지 빌드는 매뉴얼 1-3에서 한 번** 실행합니다.

## 1. 실행 환경 선택

| 항목 | 준비 조건 |
|---|---|
| 운영체제 | Ubuntu 24.04, X11 데스크톱 |
| CPU | x86-64, Intel Core i7 7세대 또는 AMD Ryzen 5급 이상, 4코어 이상·8코어 권장 |
| GPU | NVIDIA RTX 4080급 이상, RT 코어 지원, VRAM 16 GB 이상 |
| 메모리 | RAM 32 GB 이상, 64 GB 권장 |
| 저장 공간 | 여유 SSD 200 GB 권장 |
| NVIDIA 드라이버 | 580.95.05 이상 |
| 인터넷 | 컨테이너 이미지와 로봇 자산 다운로드에 필요 |

개인 워크스테이션이 위 조건을 충족하면 아래 순서로 진행합니다. 사양이 부족하거나 Ubuntu 설치가 어려우면 [Brev L40S 실습](brev_setup.md)을 선택합니다. Brev에서는 브라우저로 Isaac Sim·RViz 창을 열고 조작합니다. CPU·GPU·메모리·드라이버 조건은 [Isaac Sim 요구사항](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/installation/requirements.html)을 기준으로 합니다.

## 2. 강의 파일과 도구 준비

[시작 안내](../../README.md#실습-코드-받기)에 따라 저장소를 받은 뒤 `lecture_13`을 엽니다.

```text
lecture_13/
├── 매뉴얼.md
├── scripts/
├── config/
├── src/
├── docs/images/
├── docs/videos/
├── part2/
│   ├── scripts/
│   └── samples/yaw_imu.jsonl
└── student/
```

`scene/`, `results/`, `runtime/`은 실행 중 생기므로 처음에는 없어도 됩니다. 13강은 자체 로봇 자산을 준비하며 다른 강의 폴더를 옆에 둘 필요는 없습니다.

처음 설치하는 컴퓨터에서는 다음 순서로 진행합니다.

1. Ubuntu의 **소프트웨어 및 업데이트 → 추가 드라이버**에서 조건을 충족하는 NVIDIA 드라이버를 설치하고 재부팅합니다.
2. 로그인 화면에서 사용자 선택 후 톱니바퀴 → **Ubuntu on Xorg**로 로그인합니다.
3. 파일 관리자에서 `lecture_13`을 열고 **터미널에서 열기**를 선택합니다.

```bash
nvidia-smi
bash student/setup_host.sh
```

첫 명령에서 GPU 이름과 드라이버 표가 나오는지 확인합니다. 설치 스크립트는 Docker, NVIDIA Container Toolkit, Python 그래프 도구, 영상 도구를 준비합니다. 완료 후 **로그아웃했다가 다시 로그인**해야 Docker 그룹 권한이 적용됩니다. ROS2와 Isaac Sim은 별도로 설치하지 않습니다.

설치 스크립트가 Docker 그룹 등록까지 하므로 `sudo usermod -aG docker "$USER"`를 따로 실행하지 않습니다. 기존 GPU 드라이버는 설치·교체하지 않습니다. NVIDIA Container Toolkit과 Docker GPU 실행 설정을 추가하며, 필요한 경우 Docker를 재시작합니다. 실행 중인 컨테이너 작업을 마친 뒤 설치하세요. 공통 도구 패키지는 설치 과정에서 업데이트될 수 있습니다.

## 3. GPU 컨테이너와 화면 확인

Xorg 데스크톱의 `lecture_13`에서 터미널을 다시 엽니다.

```bash
docker ps
docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2
docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

컨테이너에서도 GPU 표가 나오면 [매뉴얼 1-3](../매뉴얼.md#setup)의 빌드와 [2-3](../매뉴얼.md#resume)의 세션 시작 → RViz 열기를 진행합니다. Docker 권한 오류가 나오면 다시 로그인했는지 먼저 확인합니다. GPU 표 확인만으로 GUI 실습을 시작한 것은 아닙니다.

![LiDAR 실습에서 열릴 Isaac Sim 화면](../docs/images/lidar_stage.png)

매뉴얼의 시작 명령 후 이와 같은 통로와 로봇이 보이고, RViz 두 창에 스캔과 점군이 나타나면 센서 실습 준비가 끝납니다.

<a id="resume"></a>
## 4. 다음 날 다시 시작하기

파일과 설치가 준비되어 있다면 다운로드와 빌드를 반복하지 않습니다.

- **LiDAR:** `lecture_13`에서 [2-3의 세션 시작](../매뉴얼.md#lidar-start)을 따릅니다. 빌드는 이미 마쳤다면 건너뜁니다.
- **IMU:** 1부 세션이 종료되었는지 확인하고 `lecture_13/part2`에서 [3-3 IMU 회전·기울임](../매뉴얼.md#practice-3)을 따릅니다. 이전 결과는 `part2/archive_runs/`로 이동합니다.
- **바이어스·필터 비교:** `lecture_13`에서 [3-4](../매뉴얼.md#practice-4)을 진행합니다. 시뮬레이터와 GPU는 필요 없습니다.

종료는 [4장 결과 보관과 종료](../매뉴얼.md#finish)를 따릅니다. 3-3의 IMU 그래프 창을 닫고 `part2`에서 `bash scripts/session.sh stop`을 실행합니다. 오류가 생기면 [문제 해결](../docs/TROUBLESHOOTING.md)을 확인합니다.

설치 도구 참고: [Docker](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
