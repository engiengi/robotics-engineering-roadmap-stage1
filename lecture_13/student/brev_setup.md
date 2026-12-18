# 13강 Brev 실습 준비

Brev의 **L40S GPU 서버**에서 실습을 실행하고, 내 컴퓨터의 브라우저로 Isaac Sim·RViz 창을 조작합니다. 이 강의의 기본 실행 경로입니다. 개인 PC에는 Brev CLI와 브라우저를 준비하며, GPU 드라이버·Docker 설치는 서버에서 진행합니다.

## 1. GPU 서버 만들기

앞 강의에서 사용한 서버가 있다면 **Start**하고 Running 상태를 기다립니다. 설치된 GPU 데스크톱을 그대로 사용할 수 있습니다. 새로 준비한다면 다음 조건으로 만듭니다.

1. [Brev 콘솔](https://brev.nvidia.com)에 로그인하고 새 인스턴스를 만듭니다.
2. 실행 방식 **VM**, GPU **L40S 1개**를 선택합니다.
3. Ubuntu 22.04 또는 24.04, RAM 64 GB 이상, 디스크 200 GB 이상을 선택합니다.
4. 시간당 요금과 저장 공간 요금을 확인하고 생성합니다. Running 상태가 되면 연결합니다.

아래의 `robot-course`는 예시 이름입니다. 다른 이름을 정했다면 명령에서도 자신의 인스턴스 이름으로 바꿉니다.

## 2. 같은 서버에서 13강 시작하기

- **11·12강을 마쳤다면** 이전 강의의 시뮬레이터와 컨테이너를 종료하세요. 세 강의를 함께 받았다면 다시 전송하거나 공통 환경을 재설치할 필요가 없습니다. 브라우저 데스크톱이 열려 있으면 터미널에서 `cd ~/lecture_13`을 실행하고 [13강 환경 설치](../매뉴얼.md#setup)로 이동하세요. 13강의 ROS 이미지는 처음 한 번 빌드합니다.
- **13강부터 시작하거나 폴더가 없다면** [공통 전송·압축 해제와 데스크톱 설치](../../lecture_11/student/brev_setup.md#transfer)를 진행하고 아래 3단계로 돌아오세요. 11강 MoveIt과 12강 AI 모델은 설치할 필요가 없습니다.

<a id="desktop"></a>
## 3. 브라우저 화면 열기

내 컴퓨터에서 다시 접속합니다.

```bash
brev shell --host robot-course
```

접속한 서버에서 데스크톱을 시작합니다. 이미 데스크톱이 실행 중이라면 `start`는 건너뛰고 `status`만 읽습니다.

```bash
cd ~/lecture_13
bash student/cloud_desktop.sh start
bash student/cloud_desktop.sh status
exit
```

상태의 OpenGL renderer가 NVIDIA인지 확인합니다. `llvmpipe`이면 [GUI 문제 해결](#gui-troubleshooting)을 먼저 따릅니다. 내 컴퓨터에서 포트 연결을 실행하고 이 터미널은 켜 둡니다. 기존 포트 연결이 살아 있다면 중복 실행하지 않습니다.

```bash
brev port-forward --host robot-course -p 6080:6080
```

브라우저에서 [실습 데스크톱](http://localhost:6080/vnc.html)을 열고 **Connect**를 누릅니다. 데스크톱 안의 **Applications → Terminal Emulator**로 터미널을 열어 실행합니다.

```bash
cd ~/lecture_13
docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

GPU 표가 나오면 [매뉴얼 1장 환경 설치](../매뉴얼.md#setup)로 이동합니다. 실습의 A·B 터미널은 **브라우저 데스크톱 안의 터미널**입니다. 내 컴퓨터의 포트 연결 창과 구분해 주세요. 새 터미널에서도 1부는 `~/lecture_13`, 2부는 `~/lecture_13/part2`로 먼저 이동합니다.

![3D RViz에서 확인할 낮은 상자의 점군](../docs/images/lidar_cloud_low.png)

이 화면은 매뉴얼에서 LiDAR 세션과 3D RViz를 연 뒤 낮은 상자 조건을 선택했을 때 비교할 모습입니다. Isaac Sim의 Stage·Property·Action Graph도 브라우저 안에서 직접 조작합니다. 결과 이미지와 영상은 파일 관리자에서 엽니다.

<a id="resume"></a>
### 다음 날 다시 접속하기

서버 Start → 데스크톱 start → 내 컴퓨터의 포트 연결 → 브라우저 Connect 순서로 진행합니다. 이미 실행 중인 단계는 반복하지 않습니다. 파일 전송·도구 설치·이미지 빌드도 매번 반복하지 않습니다. 데스크톱 안에서 [LiDAR 시작](../매뉴얼.md#lidar-start) 또는 [IMU 3-3 시작](../매뉴얼.md#practice-3)을 선택합니다.

## 4. 결과 가져오기와 종료

[매뉴얼 4장](../매뉴얼.md#finish)의 결과 보관·종료 순서를 마칩니다. 3-3에서 만든 그래프는 `part2/results/roll` 또는 자동으로 만들어진 `roll_run02` 등의 회차 폴더에 있습니다. 내 컴퓨터의 새 터미널에서 결과를 내려받습니다.

```bash
brev copy --host robot-course:~/lecture_13/results ./lecture13_results_01
brev copy --host robot-course:~/lecture_13/part2/results ./lecture13_imu_results_01
brev copy --host robot-course:~/lecture_13/part2/videos ./lecture13_imu_videos_01
```

실행하지 않아 폴더가 없는 항목은 건너뜁니다. 다시 받을 때는 로컬 폴더 이름을 바꿉니다. 이전 IMU 실행의 자료가 필요하면 `part2/archive_runs/`에서 해당 실행 폴더도 가져옵니다.

내 컴퓨터에서 파일을 열어 그래프·영상이 들어왔는지 확인한 뒤 Brev 콘솔의 **Stop → Stopped**를 확인합니다. 포트 연결 터미널은 Ctrl+C로 닫습니다. 브라우저를 닫는 것만으로 인스턴스가 정지하지는 않습니다. 정지 후에도 저장 공간 요금은 남을 수 있으므로 콘솔의 요금 안내를 확인합니다.

<a id="gui-troubleshooting"></a>
## GUI가 열리지 않을 때

- 이전 Xvfb 데스크톱을 사용했다면 기존 세션을 종료하거나 서버를 재시작한 뒤 `install` → `start` 순서로 진행합니다.
- 브라우저 데스크톱에서 `echo "$COURSE_HEADLESS"`의 결과가 `0`인지 확인합니다. `1`이면 해당 터미널에서 `export COURSE_HEADLESS=0` 후 강의 세션을 다시 실행합니다.
- Xorg 시작 실패는 `cat "$HOME/.cache/robot-course-desktop/Xorg.log"`로 확인합니다. `Failed to load module "nvidia"`이면 인스턴스의 NVIDIA 드라이버와 Xorg 드라이버 구성 요소를 설치한 후 재부팅합니다.
- 실습 종료 후 `bash student/cloud_desktop.sh stop`으로 브라우저 데스크톱을 닫습니다.

NVIDIA Xorg 모듈이 없다는 안내가 나오면 아래 명령으로 드라이버 계열을 확인하고 동일한 계열의 패키지를 설치합니다. 서버 드라이버 계열을 사용하는 경우 패키지 이름에도 `-server`를 붙입니다.

```bash
nvidia-smi --query-gpu=driver_version --format=csv,noheader
apt-cache search xserver-xorg-video-nvidia
# 예: 설치된 드라이버가 580 일반 계열일 때
sudo apt-get install -y xserver-xorg-video-nvidia-580
sudo reboot
```

GPU 화면 설정 참고: [NVIDIA Xorg 설정](https://download.nvidia.com/XFree86/Linux-x86_64/580.95.05/README/xconfigoptions.html).

접속 명령 참고: [Brev 접속·포트 연결](https://docs.nvidia.com/brev/latest/cli/connectivity). 브라우저 화면은 [noVNC](https://github.com/novnc/noVNC)를 사용합니다.
