# 11강 문제 해결

먼저 오류가 나온 터미널과 마지막 메시지를 확인합니다. 아래 명령은 `lecture_11` 폴더에서 실행합니다. Brev의 실습 명령은 브라우저 데스크톱 안의 터미널을 사용하세요.

## 설치·화면 접속

| 증상 | 확인과 해결 |
|---|---|
| `scripts/containers.sh` 파일이 없다고 나옴 | `ls`로 `scripts`, `src`, `매뉴얼.md`가 보이는지 확인합니다. 상위 저장소 폴더가 아닌 `lecture_11` 안에서 실행합니다. |
| Docker `permission denied` | 설치 후 로그아웃·로그인합니다. Brev는 `exit` 후 서버에 다시 접속합니다. |
| `nvidia-smi`가 GPU를 읽지 못함 | [워크스테이션 준비](../student/workstation_setup.md)의 드라이버부터 확인합니다. 컨테이너 안에서만 실패하면 `student/setup_host.sh` 설치 결과를 확인합니다. |
| `DISPLAY`·화면 인증 오류 | 워크스테이션의 Xorg 터미널 또는 Brev 브라우저 데스크톱 안에서 실행합니다. |
| Brev 브라우저가 연결되지 않음 | [GUI 문제 해결](../student/brev_setup.md#gui-troubleshooting)에서 데스크톱과 포트 연결을 순서대로 확인합니다. |

## 장면·메시지·제어기

| 증상 | 확인과 해결 |
|---|---|
| 로봇·카메라가 아직 안 보임 | A의 `LECTURE11_READY`를 기다립니다. 첫 실행은 자산 다운로드가 필요합니다. 에러가 나면 해당 다운로드·GPU 메시지를 확인합니다. |
| MoveIt 패키지를 찾지 못함 | 컨테이너를 시작한 상태에서 `bash scripts/build_moveit.sh`를 완료한 뒤 launch를 다시 실행합니다. |
| 제어기 조회가 계속 기다림 | 조회를 Ctrl+C로 끝내고 B의 launch 오류를 확인합니다. Isaac Sim 준비 후 MoveIt을 켜야 합니다. [3-4](../매뉴얼.md#practice-4)의 active 확인을 다시 진행합니다. |
| 카메라에 새 영상이 오지 않음 | Play 상태를 확인하고 [3-2](../매뉴얼.md#practice-2)의 RGB topicName과 뷰어 명령 끝의 수신 토픽을 맞춥니다. 위 영상만 바뀌면 RenderProduct의 cameraPrim도 확인합니다. |
| 시뮬레이션 재시작 뒤 계획이 안 됨 | 시뮬레이션 시간이 처음으로 돌아갔다면 MoveIt도 종료 후 다시 실행합니다. |
| 직접 관절 명령이 충돌함 | RViz 창만 닫지 말고 MoveIt launch 터미널을 Ctrl+C로 끝냅니다. [3-3](../매뉴얼.md#practice-3)의 준비 순서를 따릅니다. |

## 계획·집기·기록

| 증상 | 확인과 해결 |
|---|---|
| 목표 마커가 빨갛거나 Plan 실패 | Goal State를 current로 되돌리고 가까운 목표부터 다시 정합니다. [3-4](../매뉴얼.md#practice-4)을 참고합니다. |
| `baseline_response.json` 등을 찾지 못함 | [3-5](../매뉴얼.md#practice-5)의 prepare와 compare가 성공한 뒤 같은 출력 폴더로 inspect를 실행합니다. |
| 장애물 비교 실패 | 시작·목표가 장애물에 걸리는지 확인합니다. 실패한 조건을 기록하고 restore 후 새 폴더에서 비교합니다. |
| 상자가 들리지 않음 | A는 `sim --pick-lift`, B는 `env L11_PICK_LIFT=1` 설정인지 확인합니다. 두 프로그램을 종료 후 [3-6](../매뉴얼.md#practice-6) 순서로 새 장면을 켭니다. |
| 기록 폴더가 이미 있음 | 같은 명령을 실행하면 새 회차가 생깁니다. 터미널의 **이번 기록:**을 확인합니다. prepare 이후 compare·show·restore는 같은 기본 이름으로 최신 회차를 이어서 사용합니다. |
| 저장한 bag의 영상이 안 나옴 | bag info에 카메라 토픽이 있는지 확인합니다. [3-6 기록 재생](../매뉴얼.md#practice-6)처럼 뷰어를 먼저 켜고 두 터미널의 ROS_DOMAIN_ID를 맞춥니다. |
| 영상 파일이 아직 완성되지 않음 | 카메라 프로그램을 Ctrl+C로 끝내 저장을 마감합니다. MP4는 `--video` 옵션을 넣었을 때 생성됩니다. |

문제를 해결한 뒤 해당 절의 관찰 결과까지 확인합니다. [매뉴얼 목차로 돌아가기](../매뉴얼.md).
