# Brev에서 실습 창 열기

이미 강의용 GPU 데스크톱을 준비했다면 그 화면에서 이 강의를 실행합니다. CPU 계산 실습만 하는 서버에는 아래의 CPU 데스크톱을 사용할 수 있습니다.

## 처음 설치

Brev 콘솔에서 Ubuntu 서버를 선택하고 요금·사양을 확인한 뒤 시작합니다. 개인 PC에는 [Brev CLI](https://docs.nvidia.com/brev/latest/cli/getting-started)를 설치합니다. `robot-course`는 예시 이름으로, 자신의 서버 이름으로 바꿉니다.

[시작 안내](../../README.md#실습-코드-받기)에 따라 내 컴퓨터에 코드를 받습니다. [Brev CLI](https://docs.nvidia.com/brev/latest/cli/getting-started)를 설치한 터미널에서 저장소 최상위 폴더(`robot-course`)를 엽니다. Windows에서는 WSL을 사용하세요.

**내 컴퓨터에서** 아래 명령으로 Git에 저장된 강의 폴더만 묶어 서버에 보냅니다. 개인 PC에서 수정한 파일은 포함되지 않습니다. 이미 서버에 같은 버전의 폴더가 있다면 전송과 압축 해제를 건너뛰세요.

```bash
brev login
brev ls
git archive --format=tar.gz -o lecture_18.tar.gz HEAD lecture_18 && brev copy --host lecture_18.tar.gz robot-course:~/
brev shell --host robot-course
```

**접속한 서버에서** 처음 한 번만 파일을 풉니다. 기존 폴더가 있으면 덮어쓰지 않습니다. 다른 버전의 폴더라면 먼저 기존 결과를 백업하고 폴더를 다른 위치에 보관하세요.

```bash
cd ~
if [ ! -e lecture_18 ]; then tar -xzf lecture_18.tar.gz; fi
test -f lecture_18/매뉴얼.md && echo "강의 폴더 확인 완료"
```

‘강의 폴더 확인 완료’가 표시되면 같은 서버 터미널에서 계속합니다.

```bash
cd lecture_18
bash student/cpu_desktop.sh install
bash student/cpu_desktop.sh start
```

> 실행 위치: 개인 PC에서 새로 연 터미널. 포트 연결은 실습 중 유지합니다.

```bash
brev port-forward --host robot-course -p 6081:6081
```

개인 PC 브라우저에서 [실습 화면](http://localhost:6081/vnc.html)을 열고 Connect를 누릅니다. 서버 데스크톱의 파일 관리자에서 `lecture_18`을 찾아 **터미널에서 열기**를 선택하고 [매뉴얼 1-3](../매뉴얼.md#setup)의 Python 도구를 설치합니다.

## 다음 날

Brev 콘솔에서 서버를 시작합니다. 개인 PC에서 `brev shell --host robot-course`로 접속한 뒤 서버의 `lecture_18`에서 `bash student/cpu_desktop.sh start`를 실행합니다. 이미 화면이 실행 중이면 `status`로 확인하고 그대로 사용합니다. 개인 PC의 포트 연결을 다시 켜고 브라우저 화면에 접속합니다.

## 결과 회수와 종료

> 실행 위치: 서버 접속을 끝낸 개인 PC의 터미널.

```bash
brev copy --host robot-course:~/lecture_18/results ./lecture18_results_01
```

복사된 폴더에서 PNG·JSON을 확인합니다. 다음에는 `02`처럼 새 폴더명을 사용합니다. 서버에서 앱을 닫고 `bash student/cpu_desktop.sh stop`으로 CPU 데스크톱을 종료합니다. Brev 콘솔에서 Stop을 누르고 Stopped 상태를 확인합니다.

화면이 열리지 않으면 서버에서 `bash student/cpu_desktop.sh status`를 실행합니다. 정상 화면인데 브라우저만 연결되지 않으면 개인 PC의 포트 연결 터미널이 켜져 있는지 확인합니다.
