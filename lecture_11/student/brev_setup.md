# Brev에서 실습하기

이 강의의 기본 실행 환경은 Brev의 **L40S GPU 서버**입니다. 내 컴퓨터의 브라우저로 서버 화면을 조작합니다. 개인 PC의 GPU 드라이버나 Docker는 설치·변경하지 않습니다. Isaac Sim·RViz·카메라 창을 모두 브라우저 안의 데스크톱에서 엽니다.

| 지금 상태 | 시작할 곳 |
|---|---|
| 처음 준비합니다 | 아래 1→2→3 순서로 진행합니다. |
| 서버는 있지만 11강 파일·GUI 준비는 아직입니다 | 2단계부터 진행합니다. |
| 11강 설치를 이미 끝냈습니다 | [다시 접속하기](#resume)로 이동합니다. |

`robot-course`는 아래 안내에서 사용하는 예시 이름입니다. 다른 이름으로 만들었다면 모든 명령에서 자신의 인스턴스 이름으로 바꾸세요.

## 1. GPU 서버 만들기

1. [Brev 콘솔](https://brev.nvidia.com)에 로그인하고 새 인스턴스를 만듭니다. 앞 강의에서 만든 서버가 조건을 충족하면 새로 만들지 않아도 됩니다.
2. 이름은 `robot-course`, 실행 방식은 **VM**, GPU는 **L40S 1개**를 선택합니다.
3. Ubuntu 22.04 또는 24.04, RAM 64 GB 이상, 디스크 200 GB 이상을 선택합니다.
4. 표시된 시간당 요금과 저장 공간 요금을 확인하고 생성합니다. **Running**이 되면 다음 단계로 이동합니다.

<a id="transfer"></a>
## 2. 11·12·13강 파일을 함께 보내고 공통 환경 준비하기

**같은 서버에서는 처음 한 번만 진행합니다.** 세 폴더와 데스크톱이 준비되어 있다면 3단계로 이동하세요. 기존 서버에 일부 강의만 있다면 아래 전송과 압축 해제로 빠진 폴더만 추가할 수 있습니다. 이전 버전의 폴더는 자동으로 갱신되지 않습니다.

### 내 컴퓨터에서 세 폴더 보내기

[시작 안내](../../README.md#실습-코드-받기)로 받은 `robot-course` 폴더에서 터미널을 여세요. [Brev CLI](https://docs.nvidia.com/brev/latest/cli/getting-started)가 필요합니다. Windows에서는 WSL을 사용하세요. `brev ls`에 표시된 서버 이름이 다르면 명령의 `robot-course`만 실제 이름으로 바꾸세요.

```bash
brev login
brev ls
```

아래 명령은 현재 커밋의 세 폴더를 압축해 한 번에 전송하고 서버에 접속합니다. 개인 PC에서 수정해 커밋하지 않은 파일은 포함되지 않습니다.

```bash
git archive --format=tar.gz -o robot-course-11-13.tar.gz HEAD lecture_11 lecture_12 lecture_13 &&
brev copy --host robot-course-11-13.tar.gz robot-course:~/ &&
brev shell --host robot-course
```

### 서버에서 처음 한 번 압축 풀기

**접속한 서버 터미널**에서 다음 블록을 통째로 실행하세요. 기존 폴더와 실습 결과는 그대로 둡니다.

```bash
(
  set -e
  cd "$HOME"
  for lesson in lecture_11 lecture_12 lecture_13; do
    if [ ! -e "$lesson" ] && [ ! -L "$lesson" ]; then
      tar -xzf robot-course-11-13.tar.gz "$lesson"
    fi
    test -f "$lesson/매뉴얼.md" && test -f "$lesson/scripts/containers.sh" || {
      echo "$lesson 폴더가 불완전합니다. 기존 결과를 백업하고 폴더 이름을 바꾼 뒤 압축을 다시 푸세요."
      exit 1
    }
    echo "$lesson 확인 완료"
  done
)
```

세 강의 모두 **확인 완료**가 표시되면 다음으로 넘어갑니다. 기존 폴더와 현재 배포 버전이 다르면 결과를 백업하고 그 폴더의 이름을 바꾼 뒤 위 블록을 다시 실행하세요.

### 공통 도구와 브라우저 데스크톱 설치

기존 서버에서 이미 설치했다면 `exit`으로 접속을 끝내고 3단계로 이동합니다. 처음 설치할 때만 **서버 터미널**에서 실행하세요.

```bash
cd ~/lecture_11 &&
bash student/setup_host.sh &&
bash student/cloud_desktop.sh install &&
exit
```

설치가 끝나면 연결이 닫힙니다. 다시 접속하면 Docker 그룹 권한이 적용됩니다. NVIDIA Xorg 모듈 오류가 나오면 [GUI 문제 해결](#gui-troubleshooting)을 확인하세요. 13강부터 시작한다면 [13강 화면 열기](../../lecture_13/student/brev_setup.md#desktop)로 돌아갑니다.

## 3. 브라우저 화면 열기

**실행 위치: 내 컴퓨터의 터미널**

```bash
brev shell --host robot-course
```

**실행 위치: 접속한 Brev 서버의 터미널**

```bash
cd ~/lecture_11
bash student/cloud_desktop.sh start
bash student/cloud_desktop.sh status
exit
```

준비 완료 메시지와 `status`의 OpenGL renderer를 확인합니다. NVIDIA GPU가 표시되어야 합니다. `llvmpipe`이면 [GUI 문제 해결](#gui-troubleshooting)로 이동합니다.

다시 내 컴퓨터의 터미널에서 포트를 연결합니다.

```bash
brev port-forward --host robot-course -p 6080:6080
```

이 터미널은 켜 둡니다. 내 컴퓨터의 브라우저에서 [실습 데스크톱](http://localhost:6080/vnc.html)을 열고 **Connect**를 누릅니다. 데스크톱이 나오면 **Applications → Terminal Emulator**로 터미널을 엽니다.

**실행 위치: 브라우저 안의 실습 데스크톱 터미널**

```bash
cd ~/lecture_11
docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2
docker run --rm --gpus all --entrypoint nvidia-smi nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

GPU 표가 나오면 [매뉴얼 1장 환경 설치](../매뉴얼.md#setup)로 이동합니다. 이후 실습의 A·B·C·D는 모두 **이 데스크톱 안에서 새로 연 터미널**입니다. 새 창에서도 `cd ~/lecture_11`을 먼저 실행합니다. 포트 연결을 유지하는 내 컴퓨터의 터미널에는 실습 명령을 입력하지 않습니다.

![실습 실행 후 확인하는 Isaac Sim 작업셀](../docs/images/isaac_ui.png)

![별도 창으로 열리는 RViz](../docs/images/pose_start.png)

이 사진들은 매뉴얼 2-3의 실행을 마친 뒤 확인할 화면입니다. 창 크기를 조절해 나란히 배치하세요. Stage·Property·Action Graph를 브라우저에서 직접 조작할 수 있습니다. 저장된 이미지와 영상은 데스크톱의 파일 관리자에서 엽니다.

<a id="resume"></a>
### 다음 날 다시 접속하기

Brev 콘솔에서 서버를 **Start**하고 Running 상태를 기다립니다. 파일 전송과 설치는 반복하지 않습니다.

1. 내 컴퓨터에서 `brev shell --host robot-course`로 접속합니다.
2. 서버에서 `cd ~/lecture_11` 후 `bash student/cloud_desktop.sh start`를 실행합니다. 서버를 정지하지 않아 데스크톱이 이미 실행 중이라면 start를 반복하지 않고 `bash student/cloud_desktop.sh status`로 확인합니다.
3. `exit`으로 나온 뒤 내 컴퓨터에서 `brev port-forward --host robot-course -p 6080:6080`을 실행하고 유지합니다.
4. 브라우저의 [실습 데스크톱](http://localhost:6080/vnc.html)에 연결합니다.
5. 데스크톱 안에서 터미널을 열고 `cd ~/lecture_11` 후 [매뉴얼 2장 다시 시작하기](../매뉴얼.md#resume)를 따릅니다.

## 4. 결과 가져오기와 종료

매뉴얼의 종료 순서로 카메라·MoveIt·Isaac Sim·컨테이너를 먼저 닫습니다. 생성한 결과가 `data/`에 있는지 확인한 뒤 내 컴퓨터의 **새 터미널**에서 받습니다. `lecture11_results_01`은 새 로컬 폴더 이름입니다.

```bash
brev copy --host robot-course:~/lecture_11/data ./lecture11_results_01
```

파일 관리자에서 받은 폴더를 열어 결과가 있는지 확인합니다. 아직 결과를 생성하지 않았다면 복사는 건너뜁니다. 직접 편집한 `assets/practice_scene.usd`도 보관하려면 서버를 정지하기 전에 따로 가져옵니다.

```bash
brev copy --host robot-course:~/lecture_11/assets/practice_scene.usd ./practice_scene.usd
```

Brev 콘솔에서 해당 인스턴스의 **Stop**을 누르고 **Stopped**를 확인합니다. 이후 포트 연결 터미널도 Ctrl+C로 끝냅니다. 브라우저나 터미널을 닫는 것만으로 서버가 정지되지는 않습니다. 인스턴스를 정지해도 저장 공간 요금은 남을 수 있으므로 콘솔의 요금 안내를 확인합니다.

<a id="gui-troubleshooting"></a>
## GUI가 열리지 않을 때

| 증상 | 확인하고 다시 진행하기 |
|---|---|
| 브라우저에서 접속되지 않음 | 서버에서 데스크톱을 시작했는지, 내 컴퓨터에서 포트 연결 명령을 켜 두었는지 확인합니다. |
| `화면 :99가 사용 중` | 데스크톱이 이미 열려 있다면 그대로 사용합니다. 다시 시작해야 한다면 실습을 종료한 뒤 서버 터미널에서 `bash student/cloud_desktop.sh stop` → `start` 순서로 진행합니다. |
| `DISPLAY` 또는 화면 인증 오류 | SSH 접속 창이 아닌 브라우저 데스크톱 안의 터미널에서 실습 명령을 실행합니다. |
| 창이 뜨지 않고 실행만 됨 | 데스크톱 터미널에서 `echo "$COURSE_HEADLESS"`를 확인합니다. 1이면 `export COURSE_HEADLESS=0` 후 실습을 다시 실행합니다. |
| OpenGL renderer가 `llvmpipe` | NVIDIA 드라이버와 Xorg 모듈을 확인하고 데스크톱을 다시 시작합니다. |

Xorg 오류는 서버 터미널에서 `cat "$HOME/.cache/robot-course-desktop/Xorg.log"`로 읽습니다. `Failed to load module "nvidia"`라면 다음 안내를 따릅니다.

NVIDIA Xorg 모듈이 없다는 안내가 나오면 아래 명령으로 드라이버 계열을 확인하고 동일한 계열의 패키지를 설치합니다. 서버 드라이버 계열을 사용하는 경우 패키지 이름에도 `-server`를 붙입니다.

```bash
nvidia-smi --query-gpu=driver_version --format=csv,noheader
apt-cache search xserver-xorg-video-nvidia
# 예: 설치된 드라이버가 580 일반 계열일 때
sudo apt-get install -y xserver-xorg-video-nvidia-580
sudo reboot
```

GPU 화면 설정 참고: [NVIDIA Xorg 설정](https://download.nvidia.com/XFree86/Linux-x86_64/580.95.05/README/xconfigoptions.html).

연결 명령 참고: [NVIDIA Brev 접속·포트 연결](https://docs.nvidia.com/brev/latest/cli/connectivity). 브라우저 화면은 [noVNC](https://github.com/novnc/noVNC)를 사용합니다.
