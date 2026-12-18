# Thor에서 Phorce SDK로 두 축 움직이기

> **8강 3부 실습 안내**
>
> 이번 강의에서는 엔젤로보틱스의 Phact와 Phorce를 활용하여 실제 액추에이터를 제어하는 과정을 다룹니다.
>
> 실물 실습에는 해당 제품과 전용 소프트웨어가 필요하며, 정식 출시 이후 제품 구매 방법과 소프트웨어 다운로드 경로가 확정되면 추가로 안내해 드리겠습니다.
>
> 별도 장비가 없는 경우에는 강의 영상을 통해 제어 과정을 살펴보고, 함께 제공되는 측정 데이터와 분석 코드를 활용해 제어 결과를 비교해 볼 수 있습니다.
>
> 장비나 SDK가 없다면 설치 단계를 건너뛰고 [6. 장비 없이 데이터 확인](#offline)부터 진행하세요.

강의자료 57B–57C의 실습입니다. 사용자 프로그램이 두 관절의 목표각을 보내고, PCM에서 돌아온 실제 각도를 기록합니다. 저장 모션을 호출하는 방법도 별도로 확인합니다.

<br>

## 실습 권장 환경

| 경로 | 준비 조건 |
|---|---|
| 실물 제어 | ARM64 Jetson Thor, 제조사 가이드에 맞춘 RT·CPU·IRQ·NIC 환경, Docker, PCM·Phact 두 축 |
| GUI 설정 | Windows의 Phorce Studio, PCM Studio USB. 강의 사용 버전 v0.1.0 |
| 제공 데이터 분석 | 워크스테이션 또는 Brev, Python 3.10 이상. 장비·SDK 불필요 |

[8강 3부 목차](../../docs/PHACT_PHORCE.md) · [두 축의 실습 기록](../../samples/thor-sdk/direct-measurement-summary.json)

## 어디서 시작할까요?

처음이면 [1. 환경 설치](#host-setup), 설치를 마쳤으면 [2. 다시 시작하기](#resume)에서 진행합니다. 실물 없이 결과만 확인하려면 [오프라인 분석](#offline)을 엽니다.

[직접 목표각 제어](#direct-control) · [결과 보관과 종료](#finish) · [저장 모션 호출](#stored-motion) · [문제 해결](#troubleshooting)

<br>

<a id="host-setup"></a>
## 1. 처음 환경 설치하기

실물 제어에는 PCM에 직접 LAN을 연결할 수 있는 준비된 Jetson Thor가 필요합니다. 개인 워크스테이션 또는 Brev에서는 제공된 CSV의 오프라인 분석을 할 수 있습니다. 클라우드에서 인터넷을 통해 EtherCAT 케이블 연결을 대신하지 않습니다.

1. 제조사가 제공하는 해당 BSP의 Thor 설치 가이드에 따라 RT 커널·실시간 권한·NIC·CPU/IRQ 환경을 준비합니다. Docker와 ARM64용 제조사 SDK 설치 폴더도 필요합니다. 가이드와 SDK를 확보하지 못했다면 설치·실물 제어를 진행하지 않고 [제공 데이터 분석](#offline)을 진행하세요.
2. PCM의 통신 계약을 확인합니다. 이 예제는 **PCM 0x0013 / SDK 367f940** 조합입니다. SDK는 제조사가 배포한 `0.1.0+git20261113.367f940`의 `relbuild/install` 폴더를 사용합니다. 최신 패키지라는 이유만으로 0x0014용 패키지를 섞지 않습니다. 바이너리는 이 배포물에 포함하지 않았습니다. 아래 설치 절차는 해당 버전의 제조사 ZIP을 보유한 경우에만 진행하세요.
3. Thor 유선 포트 → PCM EtherCAT IN, PCM → 두 Phact의 전원·CAN-FD 하네스를 연결합니다. Windows의 Phorce Studio USB는 설정·서보 조작용 별도 연결입니다. Phact Studio의 직접 USB 접속은 종료합니다.
4. 전원을 켜고 Studio에서 실제 축 구성·영점·장치 등록·한계를 조회합니다. 제공 구동 예제는 **wire axis 0 = 0x02, wire axis 2 = 0x04**인 구성만 지원합니다. ID 숫자를 배열 인덱스로 그대로 쓰지 않습니다. 다른 축 구성에서는 설정 파일의 번호만 바꾸어 실행하지 말고 오프라인 분석으로 학습합니다.
5. 예제 `profile.json`의 위치 범위·속도·가속도를 실제 저장값에 맞춥니다. 예제 범위는 02 ±180°, 04 ±75°, 속도 50°/s, 계획 가속도 80°/s²입니다. 이 파일 편집은 PCM 설정을 바꾸지 않습니다. 현장 조건과 읽은 값이 맞으면 `hardware_readback_pending`을 `false`로 바꿉니다.

### 1단계. 호스트 준비 결과 확인하기

Thor의 RT 커널 설치·CPU 격리·IRQ 배치·EtherCAT NIC 준비는 위 제조사 가이드의 해당 BSP 절차를 완료합니다. 이 예제의 기준 환경은 Ubuntu 24.04, NVIDIA R38.2.2, `6.8.12-rt-tegra`입니다. 다른 BSP에 커널·부팅 설정을 그대로 복사하지 않습니다.

> 실행 위치: Thor 터미널

```bash
uname -m
uname -r
ip -br link
docker version
```

ARM64의 `aarch64`, 준비한 RT 커널, PCM에 연결할 유선 인터페이스, Docker 서버 응답을 확인합니다. EtherCAT에는 인터넷이나 SSH에 쓰는 포트와 다른 전용 포트를 사용하세요. 워크스테이션에서 SSH로 접속해도 아래 프로그램은 Thor에서 실행합니다.

### 2단계. 제조사 SDK 폴더 배치하기

파일 관리자에서 제조사 ZIP의 `deb-367f940/relbuild/install`을 찾습니다. 그 `install` 폴더를 강의 폴더의 `lecture_08/student/thor-sdk`로 복사하고 이름을 `sdk-install`로 바꿉니다. `.deb` 파일만 놓는 구조가 아닙니다.

```text
lecture_08/student/thor-sdk/
├── Dockerfile
├── bridge.sh
├── profile.json
├── operator.env.example
├── two_axis.py
├── stored_motion.py
└── sdk-install/
    ├── local_setup.bash
    ├── agx_phorce_bridge/
    ├── agx_motion_slot/
    └── ...
```

이후 명령은 모두 `lecture_08/student/thor-sdk` 폴더에서 실행합니다. 파일 관리자에서 이 폴더를 열고 ‘터미널에서 열기’를 선택합니다.

### 3단계. 호스트 값 입력하고 컨테이너 이미지 만들기

`operator.env.example`을 복사한 뒤 텍스트 편집기에서 `operator.env`를 엽니다. `NIC`는 방금 확인한 EtherCAT 인터페이스, `RT_CPU`는 실시간 통신 작업의 CPU, `IO_CPU`는 입출력 작업의 CPU, `APP_CPUS`는 사용자 프로그램에 할당한 CPU 목록입니다. 제조사 가이드에서 지정한 값을 사용합니다. 아래 조회 명령의 CPU 목록·격리 상태·해당 NIC의 IRQ 배치를 준비 과정과 대조하세요. 번호를 추측해서 입력하지 않습니다. `ROS_DOMAIN_ID=77`과 `AXES_MASK=5`는 이 예제의 고정 설정입니다.

> 실행 위치: Thor 터미널 · `lecture_08/student/thor-sdk`

```bash
cp -n operator.env.example operator.env
ip -br link
lscpu -e=CPU,ONLINE
cat /sys/devices/system/cpu/isolated
cat /proc/interrupts
# operator.env의 NIC와 CPU 번호를 준비된 장비 값으로 편집
# Docker 사용 권한과 SDK 읽기/실행 권한을 준비한 뒤:
chmod a+r ./*.py ./*.json
docker build -t lesson-phorce:367f940 -f Dockerfile sdk-install
```

브리지와 진단 도구는 같은 NIC의 잠금 파일을 공유합니다. 둘을 종료한 상태에서 아래 명령으로 호스트의 잠금 파일과 재부팅 시 생성 규칙을 준비합니다. `NIC`는 앞에서 입력한 실제 인터페이스명입니다. 이 단계는 모터에 명령을 보내지 않습니다.

```bash
source ./operator.env
printf 'f /run/agr-ethercat-nic.lock 0660 root %s -\nf /run/agr-ethercat-%s.lock 0660 root %s -\n' \
  "$(id -gn)" "$NIC" "$(id -gn)" | \
  sudo tee /etc/tmpfiles.d/lecture-phorce-locks.conf >/dev/null
sudo systemd-tmpfiles --create /etc/tmpfiles.d/lecture-phorce-locks.conf
ls -l /run/agr-ethercat-nic.lock "/run/agr-ethercat-$NIC.lock"
```

두 경로 모두 일반 파일로 표시되는지 확인합니다. 실행 중인 브리지의 잠금 파일을 지우거나 교체하지 않습니다. 컨테이너는 이 파일을 공유하므로, 다른 브리지·진단 프로그램을 함께 실행하지 않습니다.

![장비 연결과 USB·EtherCAT의 서로 다른 역할](../../docs/images/thor-sdk/connection-slide.png)

관찰할 결과: 이미지 빌드가 끝나면 다음 명령으로 예제 SDK가 들어 있는지 확인합니다. 이 단계는 모터를 움직이지 않습니다.

```bash
docker run --rm lesson-phorce:367f940 python3 -c "import phorce; print('SDK import OK')"
```

<br>

<a id="resume"></a>
## 2. 다음 날 다시 시작하기

설치를 반복하지 않고 PCM·두 Phact의 전원과 하네스, Thor–PCM LAN, Windows–PCM USB를 확인합니다. Phact Studio의 직접 접속은 종료합니다. Phorce Studio에서 두 축·영점·한계·서보 OFF를 읽습니다.

![Studio에서 축별 한계의 실제 저장값 확인](../../docs/images/phact-phorce/manual/thor-limits.png)

`profile.json`을 텍스트 편집기로 열고 `wire_axis`가 순서대로 0·2, 주소가 0x02·0x04인지 확인합니다. 각도 범위와 속도·가속도는 실제 PCM 저장값에 맞춥니다. `amplitude_deg`는 현재 PCM 기준각에서 더하고 빼는 값입니다. 예를 들어 04번 한계가 ±45°이고 기준각이 +10°라면 진폭은 최대 35° 이내이며 실제 기구의 안전 여유도 고려해 더 작게 정합니다. §21의 설정을 유지한다면 ±60° 예제를 그대로 사용하지 않습니다. 위치 한계를 임의로 늘리지 않습니다. 조건이 맞으면 `hardware_readback_pending`을 `false`로 바꾸어 저장합니다. 확인하지 않은 상태에서 이 플래그만 바꾸지 않습니다.

| 터미널 | 맡는 일 | 언제 사용하는가 |
|---|---|---|
| A | EtherCAT 브리지 | 두 실습 모두 계속 열어둠 |
| B | 상태 읽기·직접 제어 / 저장 모션 서버 | 직접 제어와 저장 모션에서 역할이 달라짐 |
| C | 저장 모션 요청·결과 회수 | 저장 모션 실습 |

각 터미널에서 같은 `lecture_08/student/thor-sdk` 폴더를 엽니다. 터미널 A의 브리지가 실행 중일 때 명령 입력 표시가 돌아오지 않는 것은 정상입니다.

<br>

<a id="direct-control"></a>
## 3. 직접 목표각 제어

### 1단계. 방식 2를 저장하고 상태 읽기

Studio 왼쪽 `01 설정`의 `제어 방식`을 펼칩니다. `2 · 실시간 위치 · 설정 임피던스`를 선택하고 `저장`합니다. 서보를 꺼 둡니다.

![방식 2와 저장 완료 표시](../../docs/images/phact-phorce/manual/thor-mode2.png)

터미널 A에서:

```bash
bash bridge.sh direct
```

터미널 B에서, 같은 실습 폴더를 연 뒤:

```bash
bash bridge.sh exec python3 /lesson/two_axis.py --inspect \
  --profile /lesson/profile.json --output /tmp/inspect
```

`INITIAL`에 두 축의 실제 각도·PCM 기준각·전류·전압·게인이 표시됩니다. 읽기 예제는 서보를 켜거나 위치 명령을 보내지 않습니다.

### 2단계. 서보를 켜고 두 축 목표각 보내기

출력축의 이동 범위와 배선을 확인하고 비상정지를 준비합니다. Studio에서 `서보 켜기`를 누릅니다. 부팅 자세 이동 안내를 읽고 현재 자세와 차이를 확인한 뒤 재확인을 누릅니다. 서보가 켜지고 준비된 상태를 확인합니다.

![서보 켜기 재확인에는 부팅 자세 이동이 포함될 수 있음](../../docs/images/phact-phorce/manual/thor-servo-confirm.png)
 위치 목표는 현재 PCM 기준각에서 시작합니다. 다음 명령은 02 ±120°, 04 ∓60° 왕복을 한 번 수행합니다. 계획 범위가 `profile.json`을 벗어나면 시작하지 않습니다.

```bash
bash bridge.sh exec python3 /lesson/two_axis.py \
  --profile /lesson/profile.json --output /tmp/lesson-result \
  --consent operator-ready
```

코드에서 읽을 핵심은 `two_axis.py`의 `Demo.send()`입니다.

```python
msg = PhorceCommand()
msg.interface_version = PhorceCommand.INTERFACE_VERSION
values = [0.0] * 12
values[0] = math.radians(q02_deg)
values[2] = math.radians(q04_deg)
msg.position_rad = values
publisher.publish(msg)
```

전체 예제는 순번·시각·세션 시작/종료와 피드백 검사를 함께 처리합니다. 단위는 rad이며 100 Hz로 두 축 목표를 동시에 보냅니다. `trajectory.py`는 정지 상태에서 시작·끝나는 5차 곡선으로 위치·속도·가속도 조건을 계산합니다.

### 3단계. 완료 출력과 결과 확인

강의의 기본 설정에서는 약 25.9초 후 `TRAJECTORY COMPLETE`와 성공 결과가 표시됩니다. 설정을 조정하면 동작 시간도 달라집니다. `commands.csv`는 프로그램 목표, `feedback.csv`는 PCM 기준각·엔코더 실제각·전류·상태, `applied.csv`는 브리지에서 적용한 명령입니다.

```bash
bash bridge.sh collect direct
```

![SDK 직접 제어의 실제 터미널 출력](../../docs/images/thor-sdk/sdk-terminal.png)

![목표와 실제 관절각 비교](../../docs/images/thor-sdk/direct-comparison.png)

[실물 영상](../../docs/videos/thor-sdk/direct-large.mp4) · [터미널 영상](../../docs/videos/thor-sdk/direct-sdk-terminal.mp4)

<br>

<a id="finish"></a>
## 4. 직접 제어 종료

같은 컨테이너에서 실행하면 `/tmp/inspect`와 `/tmp/lesson-result`가 남아 있으므로 재실행할 때는 결과를 회수하고 서보 OFF 후 브리지를 종료한 다음 새로 시작합니다. `collect direct` 또는 `collect stored`는 새 회차 폴더를 만들어 이전 결과를 보존합니다.

프로그램의 세션 종료는 **서보 OFF와 별개**입니다. Studio의 서보 끄기 또는 PCM의 정상 정지 조작으로 서보 OFF를 확인한 뒤 브리지를 종료합니다. 비정상 동작 때는 물리 비상정지를 사용합니다.

```bash
bash bridge.sh stop
```

`collect`와 `stop`은 `operator.env`가 없거나 잘못되어도 사용할 수 있습니다. `stop`은 브리지 컨테이너를 종료하는 명령이며 서보 OFF를 대신하지 않습니다.

<br>

<a id="stored-motion"></a>
## 5. PCM 저장 모션 호출

### 1단계. 방식 1과 저장 슬롯 준비

서보 OFF에서 방식 1을 저장합니다. Studio에서 `slot07-source.csv`를 시간열 CSV로 가져오고 축 0·2, 시작/끝 자세와 한계를 확인한 뒤 빈 슬롯 07에 저장합니다. 예제 코드는 슬롯 7만 허용합니다. 07에 기존 모션이 있으면 덮어쓰지 않습니다. 다른 슬롯을 호출하는 코드는 제공하지 않습니다. 07번을 사용할 수 없다면 이 실물 실습을 건너뛰고 제공 영상과 데이터를 확인합니다. CSV를 SD용 `motion_07.csv`로 단순 이름 변경하지 않습니다. Studio가 모션 표현으로 변환해야 합니다.

![Studio의 저장 모션 검사 화면](../../docs/images/phact-phorce/manual/thor-slot-check.png)

이 화면은 위치·속도·가속도·정지는 통과하고 저장 오차에 경고가 남은 예입니다. 경고 수치와 실제 조건을 읽고 저장합니다.

### 2단계. 저장 모션용 브리지와 서버 실행

직접 제어 브리지를 종료한 뒤 터미널 A에서 실행합니다.

```bash
bash bridge.sh stored
```

터미널 B에서 다음 서버를 실행하고 켜 둡니다.

```bash
bash bridge.sh exec ros2 run agx_motion_slot motion_action_server --ros-args -p backend:=ecat
```

### 3단계. 서보 ON 후 Studio 제어권 해제

Studio에서 서보를 켠 뒤 **연결 종료 → 끊기**로 USB 제어권을 해제합니다. 이 동작은 서보를 끄지 않습니다. 연결 시작 화면으로 돌아왔는지 확인합니다.

![USB 연결을 해제했지만 서보는 켜져 있을 수 있는 상태](../../docs/images/phact-phorce/manual/thor-usb-released.png)

### 4단계. SDK에서 슬롯 7 요청

새 터미널 C에서 실행합니다.

```bash
bash bridge.sh exec python3 /lesson/stored_motion.py \
  --profile /lesson/profile.json --output /tmp/lesson-result \
  --slot 7 --consent operator-ready
```

핵심 API는 `robot.motions()`로 PCM 적재 슬롯을 조회하고 `robot.play_async(7)`로 요청한 뒤 `handle.wait()`로 완료를 확인하는 것입니다. 목록에서 이름이 없어도 슬롯 적재 여부는 확인할 수 있습니다. `physical_idle=false`이면 Studio 작업과 제어권을 확인합니다. 이 예제의 시작은 0° 유지 구간이며, 현재 자세에서 초기 조정이 생길 수 있습니다.

![SDK 저장 모션 요청과 완료 결과](../../docs/images/thor-sdk/stored-sdk-terminal.png)

성공은 `SUCCEEDED`, `completed_count=1`로 확인합니다. 이어 Studio를 다시 연결하고 서보를 끕니다. 데이터를 수집한 뒤 브리지를 종료합니다. SDK의 요청 취소·시간 초과·프로세스 종료를 물리 정지로 취급하지 않습니다.

### 5단계. Studio 재연결·서보 OFF·결과 회수

Studio 시작 화면에서 PCM에 다시 연결하고 `서보 끄기`를 누릅니다. 서보·교시 OFF와 재생 대기를 확인합니다. 그다음 터미널 C에서 결과를 회수합니다.

```bash
bash bridge.sh collect stored
bash bridge.sh stop
```

모션 서버 터미널 B가 남아 있으면 `Ctrl+C`로 종료합니다. 명령이 출력한 `results/stored_...` 폴더를 열어 `feedback.csv`와 `result.json`을 확인하고 PC로 보관합니다. 브리지 컨테이너의 `/tmp`는 컨테이너 종료 시 사라지므로 회수를 먼저 합니다.

![Studio 재연결 후 최종 서보 상태 확인](../../docs/images/phact-phorce/manual/thor-finish.png)

[저장 모션 터미널 영상](../../docs/videos/thor-sdk/stored-sdk-terminal.mp4) · [저장 모션 실측](../../docs/images/thor-sdk/stored-comparison.png) · [실물 영상](../../docs/videos/thor-sdk/stored07.mp4)

<br>

<a id="offline"></a>
## 6. 장비 없이 데이터 확인

워크스테이션 또는 Brev에서 Python 3.10 이상만 준비하면 됩니다. 이 명령은 SDK·장비 연결 없이 같은 회차의 원시 CSV를 읽습니다.

```bash
python3 analyze.py
```

02번 축의 이동 범위는 235.34°, 04번 축은 111.67°입니다. PCM 목표각 대비 RMS 오차는 각각 1.402°와 2.734°입니다. 영상과 CSV는 같은 시험 회차지만 하드웨어 트리거로 프레임까지 동기화한 자료는 아닙니다. 전류 열에는 모터 권선에 흐르는 상전류가 기록됩니다. 전원공급기에서 읽은 DC 입력 전류와 값이 다를 수 있습니다.

<br>

<a id="troubleshooting"></a>
## 7. 실행이 막힐 때

| 증상 | 확인·해결 | 다시 시작할 곳 |
|---|---|---|
| `Set NIC in operator.env first` | EtherCAT용 실제 인터페이스 이름을 입력 | 환경 설치 3단계 |
| Docker 서버 연결/권한 오류 | Thor의 Docker 서비스와 현재 사용자 사용 권한 확인 | 환경 설치 1단계 |
| SDK import 실패 | `sdk-install/local_setup.bash`와 ARM64 SDK 버전을 확인하고 이미지 다시 빌드 | 환경 설치 2단계 |
| NIC 잠금 파일 없음/이미 사용 중 | 환경 설치 3단계의 잠금 파일 생성 명령 확인, 같은 NIC를 쓰는 다른 브리지·진단 도구 종료 | 다시 시작하기 |
| PCM 계약·PDO 크기 불일치 | PCM 0x0013에는 367f940을 사용하세요. 0x0014용 배포본의 규격 값을 강제로 바꾸지 마세요. | 환경 설치 |
| `hardware_readback_pending` | Studio에서 실제 축·영점·한계를 조회해 profile과 대조한 뒤 완료 표시 | 다시 시작하기 |
| `physical_idle=false` | 방식 1·재생 상태·Studio의 연결 종료→끊기를 확인 | 저장 모션 1–3단계 |
| 슬롯 7 미적재 | Studio의 SD 저장 완료와 실제 로봇 목록을 확인 | 저장 모션 1단계 |
| 시작 자세 차이/범위 초과 | 현재 각도와 PCM 기준각·영점·계획 범위를 대조. 제한만 늘리지 않고 목표/자세 정렬 | 직접 제어 또는 저장 모션 준비 |
| `/tmp/lesson-result` 이미 존재 | 먼저 collect로 이전 결과 보관. 서보 OFF·브리지 종료 후 새 실습 시작 | 다시 시작하기 |

해결 후 먼저 상태 조회를 실행합니다. 오류가 났더라도 구동 상태는 Studio와 실물에서 별도로 확인합니다.

[8강 3부 24절로 돌아가기](../../docs/PHACT_PHORCE.md#section-24)
