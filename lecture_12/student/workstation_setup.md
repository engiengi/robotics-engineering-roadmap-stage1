# 12강 워크스테이션 준비

12강은 11강에서 만든 로봇 모델·MoveIt 패키지를 함께 사용합니다. **같은 컴퓨터에서 11강의 첫 실행을 마쳤다면 2단계의 폴더 확인부터** 진행해 주세요. 새 컴퓨터라면 아래 준비 순서를 먼저 따릅니다.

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

## 2. 11강과 12강 폴더 나란히 두기

[시작 안내](../../README.md#실습-코드-받기)에 따라 저장소를 받은 뒤 `lecture_12`을 엽니다. 11강에서 사용한 저장소가 있다면 그 안의 `lecture_12`를 사용하세요.


```text
강의 폴더/
├── lecture_11/
│   ├── assets/
│   └── moveit/ros_ws/install/local_setup.bash
└── lecture_12/
    ├── 매뉴얼.md
    ├── scripts/
    ├── samples/vision_frame/
    ├── docs/images/
    ├── docs/videos/
    └── student/
```

**처음 설치하는 컴퓨터**라면 [11강 워크스테이션 준비](../../lecture_11/student/workstation_setup.md)로 드라이버·Docker·GPU 도구를 설치하고 [11강 1장 환경 설치](../../lecture_11/매뉴얼.md#setup)의 MoveIt 빌드와 첫 실행까지 마칩니다. 11강의 종료 순서로 프로그램을 모두 닫고 돌아옵니다. 파일을 복사하는 것만으로 빌드된 환경이 생기지는 않습니다.

11강의 `bash student/setup_host.sh`는 Docker 그룹 등록과 NVIDIA Container Toolkit 설정을 포함합니다. 설치·로그아웃·로그인과 GPU 컨테이너 확인을 마쳤다면 같은 컴퓨터에서 호스트 설치나 `usermod`를 반복하지 않습니다.

## 3. 연결 파일 확인하고 첫 실행하기

`lecture_12` 폴더에서 마우스 오른쪽 버튼 → **터미널에서 열기**를 선택합니다.

```bash
ls ../lecture_11/moveit/ros_ws/install/local_setup.bash
nvidia-smi
```

첫 명령에 파일 이름이 나오고 두 번째 명령에 GPU 표가 나오면 [12강 매뉴얼 1-3](../매뉴얼.md#setup)의 첫 빌드로 이동합니다. 파일이 없다고 나오면 11강의 `scripts/build_moveit.sh`를 완료했는지 확인합니다.

ROS2·Isaac Sim은 컨테이너 안에서 실행합니다. `results/`와 `runtime/` 등은 실행 중 생성되므로 처음 내려받은 폴더에는 없어도 됩니다. AI 환경·모델 설치는 매뉴얼 1-3에서 한 번 진행합니다. 3-3·3-4를 시작하기 전에 설치와 모델 준비를 마칩니다.

![12강 실행 후 확인할 RGB·Depth 화면](../docs/images/rgbd_view.png)

RGB·Depth 화면에서는 왼쪽 색 영상과 오른쪽 깊이에서 같은 물체를 찾습니다. 실습의 영상 비교는 매뉴얼 3-1의 명령과 관찰 순서를 따릅니다.

<a id="resume"></a>
## 4. 다음 날 다시 시작하기

Xorg 데스크톱에서 기존 `lecture_12` 폴더의 터미널을 엽니다. 설치와 빌드는 반복하지 않습니다.

- 카메라 조건을 비교하려면 [1부 다시 시작하기](../매뉴얼.md#resume-camera)를 따릅니다.
- AI 설치를 이미 마쳤다면 [2부 다시 시작하기](../매뉴얼.md#resume-vision)의 통합 세션을 켭니다.
- 저장 프레임만 보려면 [3-5의 제공 기록 부분](../매뉴얼.md#practice-5)을 따릅니다.

**마치기** — [4장 결과 보관과 종료](../매뉴얼.md#finish)의 순서를 사용합니다. 자동으로 만들어진 회차 폴더에서 결과를 확인합니다. 설치·실행 오류는 [문제 해결](../docs/TROUBLESHOOTING.md)을 확인합니다.
