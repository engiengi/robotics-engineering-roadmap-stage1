# 12강 Brev 실습 준비

Brev의 **L40S GPU 서버**에서 실행하고 내 컴퓨터의 브라우저로 Isaac Sim·RViz·카메라 창을 조작합니다. 11강을 진행한 서버를 이어서 사용하면 설치와 모델 빌드를 다시 할 필요가 없습니다.

실시간 경로는 같은 저장소의 `lecture_11`과 `lecture_12`를 같은 상위 폴더에 둡니다. 3-5의 제공 기록 1~3단계만 볼 때는 `lecture_12` 폴더만 있으면 됩니다. 이 경우 GPU 서버 준비 대신 [CPU 기록 실습 준비](../매뉴얼.md#setup)로 이동합니다.

## 1. GPU 서버 만들기

기존 서버가 있으면 Brev 콘솔에서 **Start**하고 Running 상태를 기다립니다. 새로 시작한다면 [11강 Brev 안내](../../lecture_11/student/brev_setup.md)의 **VM·L40S 1개·RAM 64 GB 이상·디스크 200 GB 이상·Ubuntu 22.04 또는 24.04** 조건으로 준비하고, 브라우저 데스크톱 설치와 11강 1장의 설치와 2장의 첫 실행까지 마칩니다.

11강을 마친 뒤 MoveIt·시뮬레이터·컨테이너는 종료합니다. **브라우저 데스크톱은 그대로 사용**할 수 있습니다. 아래의 `robot-course`는 예시이므로 다른 이름을 썼다면 자신의 인스턴스 이름으로 바꾸세요.

## 2. 11강 서버에서 12강 시작하기

11강에서 세 강의를 함께 준비했다면 **다운로드와 파일 전송을 건너뜁니다.** 브라우저 데스크톱이 열려 있으면 그 안의 터미널에서 아래 명령을 실행하세요. 서버를 다시 켰다면 3단계에서 화면을 연 뒤 실행하세요.

```bash
cd ~/lecture_12 && ls ../lecture_11/moveit/ros_ws/install/local_setup.bash
```

파일 경로가 표시되면 [12강 설치](../매뉴얼.md#setup)에서 12강 컨테이너와 AI 모델을 준비합니다. `lecture_12`가 없으면 [공통 전송 및 압축 해제](../../lecture_11/student/brev_setup.md#transfer)로 빠진 폴더를 추가하세요. `local_setup.bash`가 없으면 [11강 MoveIt 설치와 첫 실행](../../lecture_11/매뉴얼.md#setup)을 마치세요.

## 3. 브라우저 화면 열기

11강에서 사용하던 브라우저 데스크톱이 열려 있다면 그대로 사용합니다. 서버를 다시 켰다면 내 컴퓨터에서 접속합니다.

```bash
brev shell --host robot-course
```

접속한 서버에서 데스크톱을 시작하고 상태를 읽습니다.

```bash
cd ~/lecture_12
bash student/cloud_desktop.sh start
bash student/cloud_desktop.sh status
exit
```

데스크톱이 이미 실행 중이면 `start`를 반복하지 않고 `status`만 확인합니다. OpenGL renderer가 NVIDIA인지 봅니다. 내 컴퓨터에서 아래 포트 연결을 켜 둡니다. 기존 포트 연결이 살아 있다면 중복 실행하지 않습니다.

```bash
brev port-forward --host robot-course -p 6080:6080
```

브라우저의 [실습 데스크톱](http://localhost:6080/vnc.html)에서 **Connect**를 누릅니다. 데스크톱의 **Applications → Terminal Emulator**로 터미널을 열고 실행합니다.

```bash
cd ~/lecture_12
```

이제 [매뉴얼 1장 환경 설치](../매뉴얼.md#setup)을 따릅니다. 실습의 A·B·C·D는 **브라우저 데스크톱 안의 터미널**입니다. 새 창에서도 `cd ~/lecture_12`를 먼저 입력합니다. 포트 연결을 유지하는 내 컴퓨터의 터미널과 구분해 주세요.

![실시간 비전 demo에서 확인할 결과 창과 RViz](../docs/images/vision_rviz.png)

이 화면은 2-3의 AI 통합 세션을 켜고 3-3의 대상 찾기를 진행할 때 참고할 모습입니다. 창을 나란히 배치해 RGB·Depth와 RViz를 비교합니다.

<a id="resume"></a>
### 다음 날 다시 접속하기

서버를 Start → 데스크톱 start → 내 컴퓨터의 포트 연결 → 브라우저 Connect 순서로 진행합니다. 이미 실행 중인 단계는 반복하지 않습니다. 데스크톱 안의 `lecture_12`에서 [1부 재개](../매뉴얼.md#resume-camera) 또는 [2부 재개](../매뉴얼.md#resume-vision)를 선택합니다. 파일 전송·빌드·AI 설치는 매번 반복하지 않습니다.

## 4. 결과 가져오기와 종료

[매뉴얼 4장](../매뉴얼.md#finish)의 순서로 프로그램을 종료합니다. 내 컴퓨터의 새 터미널에서 결과를 받습니다. `lecture12_results_01`은 새 로컬 폴더 이름입니다.

```bash
brev copy --host robot-course:~/lecture_12/results ./lecture12_results_01
```

부록 선택 실습의 인식 기반 집기를 했다면 그 결과는 **11강 폴더**에 있습니다. 다음 명령으로 따로 받습니다.

```bash
brev copy --host robot-course:~/lecture_11/data/vision_pick ./lecture12_vision_pick_01
```

실행하지 않아 결과 폴더가 없는 항목은 건너뜁니다. 내 컴퓨터의 파일 관리자에서 이미지·JSON·영상이 들어왔는지 확인합니다. 그다음 Brev 콘솔에서 **Stop → Stopped**를 확인하고 포트 연결 터미널도 Ctrl+C로 닫습니다. 브라우저를 닫는 것만으로 서버가 정지되지는 않습니다. 정지 후에도 저장 공간 요금은 남을 수 있으므로 콘솔의 요금 안내를 확인합니다.

## GUI가 열리지 않을 때

[11강 GUI 문제 해결](../../lecture_11/student/brev_setup.md#gui-troubleshooting)에서 데스크톱·NVIDIA 렌더러·포트 연결 순서로 확인합니다. 두 강의는 같은 브라우저 데스크톱을 사용합니다. `DISPLAY` 오류가 나면 실습 명령을 SSH 접속 창 대신 브라우저 데스크톱의 터미널에서 실행했는지 먼저 확인해 주세요.

접속 명령 참고: [NVIDIA Brev 연결 안내](https://docs.nvidia.com/brev/latest/cli/connectivity).
