# 워크스테이션 준비

Isaac Sim에서 로봇을 움직이고 ROS2·MoveIt·RViz를 함께 실행할 준비를 하겠습니다. 처음 설치하는 날에는 아래 순서대로 진행하고, 설치를 마친 뒤에는 [다시 시작하기](#resume)만 따라 주세요.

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

개인 워크스테이션이 위 조건을 충족하면 아래 순서로 진행합니다. 사양이 부족하거나 Ubuntu 설치가 어려우면 [Brev L40S 실습](brev_setup.md)을 선택합니다. Brev에서는 브라우저로 Isaac Sim·RViz·카메라 창을 열고 조작합니다. CPU·GPU·메모리·드라이버 조건은 [Isaac Sim 요구사항](https://docs.isaacsim.omniverse.nvidia.com/6.0.0/installation/requirements.html)을 기준으로 합니다.

## 2. 강의 파일과 드라이버 준비

### 강의 파일 내려받기

[시작 안내](../../README.md#실습-코드-받기)에 따라 저장소를 받은 뒤 `lecture_11`을 엽니다.

```text
lecture_11/
├── 매뉴얼.md
├── scripts/
├── src/
├── config/
├── launch/
├── docs/
│   ├── images/
│   └── videos/
└── student/
```

`assets/`, `data/`, `runtime/` 등은 실행 중 만들어집니다. 처음 내려받았을 때 없어도 됩니다. 12강에서도 이 폴더를 사용하므로 그대로 보관해 주세요.

### 드라이버와 화면 준비하기

Ubuntu의 **소프트웨어 및 업데이트 → 추가 드라이버**에서 조건을 충족하는 NVIDIA 드라이버를 설치하고 재부팅합니다. 이미 설치되어 있으면 다음 단계로 이동합니다. 로그인 화면에서 사용자 선택 후 톱니바퀴 → **Ubuntu on Xorg**를 선택합니다.

`lecture_11` 폴더 안에서 마우스 오른쪽 버튼 → **터미널에서 열기**를 누르고 확인합니다.

```bash
nvidia-smi
```

GPU 이름·Driver Version·Memory 표가 나오는지 봅니다. 명령을 찾지 못하거나 GPU를 읽지 못한다면 드라이버 설치부터 확인해 주세요.

## 3. 컨테이너 실행 도구 설치하기 — 처음 한 번

같은 터미널에서 실행합니다.

```bash
bash student/setup_host.sh
```

Docker, NVIDIA Container Toolkit, 영상·그래프 도구를 설치합니다. `sudo`가 암호를 물으면 자신의 Ubuntu 로그인 암호를 입력합니다. 입력 중 글자가 보이지 않아도 됩니다. ROS2와 Isaac Sim은 제공된 컨테이너 안에서 실행하므로 호스트에 따로 설치할 필요는 없습니다.

이 스크립트는 현재 사용자를 Docker 그룹에도 등록하므로 `sudo usermod -aG docker "$USER"`를 별도로 반복하지 않습니다. 기존 GPU 드라이버는 설치·교체하지 않습니다. NVIDIA Container Toolkit과 Docker GPU 실행 설정을 추가하며, 설정을 적용할 때 Docker를 재시작합니다. 실행 중인 컨테이너 작업을 마친 뒤 설치하세요. 공통 도구 패키지는 설치 과정에서 업데이트될 수 있습니다.

설치가 끝나면 **로그아웃 후 다시 로그인**합니다. Docker 그룹 권한을 적용하는 과정입니다. `lecture_11`에서 터미널을 다시 열고 확인합니다.

```bash
docker ps
docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2
docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

`docker ps`는 실행 목록을 표시합니다. 두 번째 명령은 큰 이미지를 내려받으므로 완료될 때까지 기다립니다. 세 번째 명령에서 GPU 표가 나오면 컨테이너에서도 GPU를 사용할 수 있습니다. 오류가 나면 [설치 문제 해결](../docs/TROUBLESHOOTING.md)을 확인합니다.

이제 [매뉴얼 1-3의 실행 환경 설치](../매뉴얼.md#setup)로 이동합니다. 실제 시작 화면은 아래처럼 Isaac Sim 작업셀과 RViz 창으로 확인합니다.

![Isaac Sim 작업셀 실행 후 확인할 화면](../docs/images/isaac_ui.png)

사진의 작업셀은 설치 명령만으로 열리지 않습니다. 매뉴얼 2-3에서 `sim`을 실행한 뒤 확인할 화면입니다.

<a id="resume"></a>
## 4. 다음 날 다시 시작하기

워크스테이션의 Xorg 데스크톱에 로그인하고 기존 `lecture_11` 폴더에서 터미널을 엽니다. [매뉴얼 2장 다시 시작하기](../매뉴얼.md#resume)의 `containers.sh start` → Isaac Sim → MoveIt 순서로 진행합니다. 설치와 빌드는 반복하지 않습니다.

**마치기** — 매뉴얼의 종료 순서대로 MoveIt·시뮬레이터·컨테이너를 닫습니다. 결과는 `data/`에 남으며, 다시 실행하면 새 회차가 만들어집니다. 터미널에서 이번 저장 위치를 확인합니다.

설치 도구 참고: [Docker](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
